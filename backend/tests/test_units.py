import asyncio
import json

import httpx
import pytest

from app.ai import AIError, Analysis, Application, GeminiClient
from app.checks import confirmed_terms, find_banned, unsupported_terms, keyword_coverage, unsupported_numbers
from app.config import load_settings
from app.documents import DocumentError, extract_text
from app.security import RateLimiter, SessionStore


def minimal_pdf(text):
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objs = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
            b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
            b"<</Length %d>>stream\n%s\nendstream" % (len(stream), stream),
            b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, offsets = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj%s endobj\n" % (i, o)
    xref = len(out)
    out += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % o for o in offsets)
    return out + b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % xref


def test_pdf_text():
    text = "Ana Silva Backend Engineer at Acme since 2022"
    assert extract_text("cv.pdf", minimal_pdf(text), "CV") == text


@pytest.mark.parametrize("data", [b"%PDF-1.4 broken", b"PK broken", b"hello"])
def test_damaged_files_give_a_clean_error(data):
    with pytest.raises(DocumentError):
        extract_text("cv.docx", data, "CV")


def test_terms_match_whole_words_and_symbols():
    assert keyword_coverage(["C", "C++", "Java", ".NET"], "C++ and JavaScript, .NET")["matched"] == ["C++", ".NET"]
    assert find_banned("A Dynamic team; dynamics") == ["dynamic"]


def test_unsupported_numbers():
    assert unsupported_numbers("Grew 40% to 1,200 users in Jan 2022", "1200 users, 01/22") == ["40"]
    assert unsupported_numbers("Raised 3.5M", "raised 3.5M") == []


def test_rate_limiter_window_and_store_expiry():
    now = [0.0]
    rl = RateLimiter([(1, 60)], clock=lambda: now[0])
    rl.hit("a")
    assert rl.exceeded("a") and not rl.exceeded("b")
    store = SessionStore(60, clock=lambda: now[0])
    sid = store.create({"x": 1})
    now[0] = 61
    assert not rl.exceeded("a")
    assert store.take(sid) is None and len(store) == 0


def test_settings_validation():
    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        load_settings({})
    with pytest.raises(ValueError, match="MAX_FILE_MB"):
        load_settings({"GEMINI_API_KEY": "k", "MAX_FILE_MB": "big"})


def gemini(handler, models=("m",)):
    return GeminiClient("SECRET", models, "https://g.example/v1beta", 5, httpx.MockTransport(handler), retry_delay=0)


def reply(text, reason="STOP"):
    return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": text}]}, "finishReason": reason}]})


def test_gemini_sends_key_in_header_and_retries_bad_json():
    seen = []

    def handler(req):
        seen.append(req)
        return reply("not json" if len(seen) == 1 else json.dumps({"keywords": ["Python"]}))

    result = asyncio.run(gemini(handler).generate("hi", Analysis))
    assert result.keywords == ["Python"] and len(seen) == 2
    assert "SECRET" not in str(seen[0].url) and seen[0].headers["x-goog-api-key"] == "SECRET"


@pytest.mark.parametrize("response, message", [
    (httpx.Response(404), "GEMINI_MODEL"),
    (httpx.Response(429), "rate-limited"),
    (reply("{", "MAX_TOKENS"), "too long"),
    (httpx.Response(200, json={}), "empty"),
    (reply("{}"), "incomplete"),
])
def test_gemini_failures_are_explained(response, message):
    with pytest.raises(AIError, match=message):
        asyncio.run(gemini(lambda _: response).generate("hi", Application))


def scripted(plan):
    """plan: model -> list of outcomes, one per call."""
    calls = []

    def handler(req):
        model = req.url.path.split("/models/")[1].split(":")[0]
        calls.append(model)
        step = plan[model].pop(0)
        if step == "slow":
            raise httpx.ReadTimeout("t")
        return reply(json.dumps({"keywords": [model]})) if step == 200 else httpx.Response(step)

    return calls, gemini(handler, list(plan))


@pytest.mark.parametrize("plan, expected", [
    ({"a": ["slow"], "b": [404], "c": [503], "d": [200]}, ["a", "b", "c", "d"]),
    ({"a": ["slow"], "b": [503, 200]}, ["a", "b", "b"]),
])
def test_model_fallback(plan, expected):
    calls, client = scripted(plan)
    assert asyncio.run(client.generate("hi", Analysis)).keywords == [expected[-1]]
    assert calls == expected


def test_bad_key_fails_at_once():
    calls, client = scripted({"a": [400], "b": [200]})
    with pytest.raises(AIError, match="HTTP 400"):
        asyncio.run(client.generate("hi", Analysis))
    assert calls == ["a"]


def test_slow_model_is_tried_last_next_time():
    calls, client = scripted({"a": ["slow"], "b": [200, 200]})

    async def twice():
        await client.generate("hi", Analysis)
        await client.generate("hi", Analysis)

    asyncio.run(twice())
    assert calls == ["a", "b", "b"]


def test_silent_model_is_overtaken_cancelled_and_then_avoided():
    calls, cancelled = [], []

    async def handler(req):
        model = req.url.path.split("/models/")[1].split(":")[0]
        calls.append(model)
        if model == "silent":
            try:
                await asyncio.sleep(30)
            except asyncio.CancelledError:
                cancelled.append(model)
                raise
        return reply(json.dumps({"keywords": [model]}))

    client = GeminiClient("k", ["silent", "quick"], "https://g.example/v1beta", 60, httpx.MockTransport(handler), hedge=0.02)

    async def twice():
        return [(await client.generate("hi", Analysis)).keywords for _ in range(2)]

    assert asyncio.run(twice()) == [["quick"], ["quick"]]
    assert calls == ["silent", "quick", "quick"] and cancelled == ["silent"]


def test_numeric_ids_and_nulls_are_accepted():
    # Real answers from gemini-3.6-flash number the questions 1, 2, 3
    body = {"keywords": ["SQL", None], "gaps_found": None, "questions": [{"id": 1, "question": "Q?", "context": None}]}
    client = gemini(lambda _: reply(json.dumps(body)))
    result = asyncio.run(client.generate("hi", Analysis))
    assert (result.keywords, result.gaps_found, result.questions[0].context) == (["SQL"], [], "")


@pytest.mark.parametrize("question, answer, expected", [
    ("Have you used Kubernetes?", "Yes, I ran 7 clusters", ["Kubernetes"]),
    ("Have you used Kubernetes?", "No, never", []),
    ("Have you used Kubernetes?", "I haven't", []),
    ("Have you used Kubernetes?", "I've never touched it", []),
    ("Have you used Kubernetes?", "I did not", []),
    ("Have you used Kubernetes?", "I haven’t", []),
    ("Have you used Kubernetes?", "Notably, yes", ["Kubernetes"]),
    ("Have you used Kubernetes?", "Not yet, but I am learning", []),
    ("Have you used Kubernetes or dbt?", "Yes", []),
])
def test_confirmed_terms(question, answer, expected):
    assert confirmed_terms(["Kubernetes", "dbt"], [(question, answer)]) == expected


@pytest.mark.parametrize("term, source, flagged", [
    ("reporting", "automated weekly sales reports", False),
    ("Data modelling", "built models of sales data", False),
    ("Power BI", "power user of big data", True),
    ("Airflow", "airport logistics", True),
    ("Java", "JavaScript", True),
])
def test_unsupported_terms_understand_word_forms(term, source, flagged):
    assert bool(unsupported_terms([term], f"Skilled in {term}", source)) == flagged


def test_structured_text_is_flattened():
    # Real answers sometimes split the strategy into parts
    body = {"cv_ats_version": ["line " * 30, "end"], "cv_human_version": "x" * 100, "cover_letter": "y" * 50,
            "application_strategy": {"who": "Hiring manager", "steps": ["Email", "Follow up"]}}
    result = asyncio.run(gemini(lambda _: reply(json.dumps(body))).generate("hi", Application))
    assert result.application_strategy == "Who: Hiring manager\nSteps: Email\nFollow up"
    assert result.cv_ats_version.endswith("\nend")
