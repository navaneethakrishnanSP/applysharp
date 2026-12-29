import io
import json

import pytest
from docx import Document
from fastapi.testclient import TestClient

from app.ai import AIError, Analysis, Application
from app.config import load_settings
from app.main import create_app
from app.research import Researcher

JD = "We need a backend engineer with Python, Kubernetes and C++ experience. " * 3
CV_LINES = ["Ana Silva", "Experience", "Leveraged Python to cut costs by 12% at Acme, 01/22 to 03/24"]
ANALYSIS = {
    "keywords": ["Python", "Kubernetes", "C++"],
    "gaps_found": ["Kubernetes"],
    "questions": [{"id": "zzz", "question": "Have you used Kubernetes?", "context": "Listed in the job"}],
    "heads_up_tips": [{"tip": "Be brief", "source": "Blog", "source_url": "javascript:alert(1)"},
                      {"tip": "Show impact", "source": "Site", "source_url": "https://real.example/a"}],
}
CV_OUT = "Ana Silva\nExperience\n- Cut costs 12% with Python at Acme, Jan 2022 to Mar 2024\n- Ran 7 Kubernetes clusters " + "x" * 60
OUTPUT = {"cv_ats_version": CV_OUT, "cv_human_version": CV_OUT + "\n- Saved 450 hours",
          "cover_letter": "Dear Acme team, I led 88 people using C++. " + "y" * 60}


class FakeAI:
    def __init__(self):
        self.prompts, self.fail = [], False

    async def generate(self, prompt, shape):
        self.prompts.append(prompt)
        if self.fail:
            raise AIError("AI is down")
        return shape.model_validate(ANALYSIS if shape is Analysis else OUTPUT)


class FakeResearch(Researcher):
    def __init__(self):
        super().__init__("")

    async def gather(self, company, role, location):
        return [{"url": "https://real.example/a", "title": "A", "content": "Show impact"}]


def docx_bytes(lines):
    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def make(**env):
    ai = FakeAI()
    settings = load_settings({"GEMINI_API_KEY": "k", "APP_PASSWORD": "pw", **env})
    return TestClient(create_app(settings, ai, FakeResearch()), headers={"X-App-Password": "pw"}), ai


def analyze(client, lines=CV_LINES, name="cv.docx", **kw):
    data = {"company": "Acme", "role": "Engineer", "location": "Remote", "job_description": JD}
    return client.post("/api/analyze", data=data, files={"cv_file": (name, docx_bytes(lines))}, **kw)


def test_full_flow_and_checks():
    client, ai = make()
    a = analyze(client).json()
    assert a["ai_words_detected"] == ["leveraged"]
    assert a["keyword_coverage"] == {"matched": ["Python"], "missing": ["Kubernetes", "C++"]}
    assert [t["source_url"] for t in a["heads_up_tips"]] == ["", "https://real.example/a"]

    body = {"session_id": a["session_id"], "answers": {"q1": "Yes, 7 clusters"}}
    checks = client.post("/api/generate", json=body).json()["checks"]
    assert "Question: Have you used Kubernetes?\nAnswer: Yes, 7 clusters" in ai.prompts[1]
    assert checks["unsupported_numbers"] == ["450", "88"]
    assert checks["unsupported_skills"] == ["C++"]  # Kubernetes is confirmed by the answer
    assert checks["ai_words_removed"] == ["leveraged"]
    assert checks["coverage_after"]["matched"] == ["Python", "Kubernetes"]
    assert client.post("/api/generate", json=body).status_code == 404  # deleted after success


def test_long_cv_reaches_the_model_whole():
    client, ai = make()
    analyze(client, [*CV_LINES, "filler " * 1500, "FINAL-JOB-MARKER"])
    assert "FINAL-JOB-MARKER" in ai.prompts[0]


def test_oversized_cv_is_rejected_not_truncated():
    client, _ = make()
    res = analyze(client, ["word " * 7000])
    assert res.status_code == 400 and "too long" in res.json()["detail"]


def test_failed_generation_keeps_the_session_for_retry():
    client, ai = make()
    sid = analyze(client).json()["session_id"]
    ai.fail = True
    res = client.post("/api/generate", json={"session_id": sid})
    assert (res.status_code, res.json()["detail"]) == (502, "AI is down")
    ai.fail = False
    assert client.post("/api/generate", json={"session_id": sid}).status_code == 200


def test_failed_analysis_does_not_use_up_the_limit():
    client, ai = make(ANALYSES_PER_HOUR="1")
    ai.fail = True
    assert analyze(client).status_code == 502
    ai.fail = False
    assert analyze(client).status_code == 200
    assert analyze(client).status_code == 429


def test_forged_forwarded_header_does_not_bypass_the_limit():
    client, _ = make(ANALYSES_PER_HOUR="1")
    assert analyze(client, headers={"X-Forwarded-For": "1.1.1.1"}).status_code == 200
    assert analyze(client, headers={"X-Forwarded-For": "2.2.2.2"}).status_code == 429

    proxied, _ = make(ANALYSES_PER_HOUR="1", TRUSTED_PROXY_HOPS="1")
    assert analyze(proxied, headers={"X-Forwarded-For": "1.1.1.1, 9.9.9.9"}).status_code == 200
    assert analyze(proxied, headers={"X-Forwarded-For": "2.2.2.2, 9.9.9.9"}).status_code == 429
    assert analyze(proxied, headers={"X-Forwarded-For": "8.8.8.8"}).status_code == 200


def test_password_guard_and_lockout():
    client, _ = make()
    assert client.post("/api/login").status_code == 200
    for _ in range(10):
        assert client.post("/api/login", headers={"X-App-Password": "no"}).status_code == 401
    assert client.post("/api/login").status_code == 429


@pytest.mark.parametrize("path", ["/api/analyze", "/api/generate", "/api/docx"])
def test_every_endpoint_needs_the_password(path):
    client, _ = make()
    assert client.post(path, headers={"X-App-Password": ""}).status_code == 401


def test_open_mode_without_a_password():
    client, _ = make(APP_PASSWORD="")
    assert client.get("/api/config").json()["password_required"] is False
    assert client.post("/api/login", headers={"X-App-Password": ""}).status_code == 200


def test_bad_uploads():
    client, _ = make(MAX_FILE_MB="0")
    assert analyze(client).status_code == 413
    client, _ = make()
    assert analyze(client, name="cv.txt").status_code == 400


def test_cors_only_allows_listed_origins():
    client, _ = make(ALLOWED_ORIGINS="https://app.example")
    allow = "access-control-allow-origin"
    assert client.get("/health", headers={"Origin": "https://app.example"}).headers[allow] == "https://app.example"
    assert allow not in client.get("/health", headers={"Origin": "https://evil.example"}).headers


def test_docx_download():
    client, _ = make()
    res = client.post("/api/docx", json={"text": "Ana\nExperience\n- Built it\x07"})
    doc = Document(io.BytesIO(res.content))
    assert [(p.text, p.style.name) for p in doc.paragraphs] == [
        ("Ana", "Normal"), ("Experience", "Heading 2"), ("Built it", "List Bullet")]


def test_unexpected_crash_keeps_the_session():
    client, ai = make()
    sid = analyze(client).json()["session_id"]
    real, ai.generate = ai.generate, None
    with pytest.raises(TypeError):
        client.post("/api/generate", json={"session_id": sid})
    ai.generate = real
    assert client.post("/api/generate", json={"session_id": sid}).status_code == 200
