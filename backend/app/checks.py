"""Deterministic checks on CV text. None of these rely on the model."""

import re

BANNED_WORDS = (
    "spearheaded", "leveraged", "orchestrated", "streamlined", "pioneered", "facilitated", "fostered",
    "cultivated", "navigated", "synergize", "synergy", "dynamic", "results-driven", "passionate",
    "detail-oriented", "proactive", "innovative",
)
NEGATIVE = re.compile(
    r"\s*(?:no|nope|not|never|none|n/?a|unfortunately|haven't|(?:i|we)\s+(?:never|cannot|can't)|"
    r"(?:i|we)(?:'ve|\s+have|\s+had|\s+did|\s+do|\s+am|\s+was)(?:n't|\s+not|\s+never))\b", re.IGNORECASE)
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def _has_term(text: str, term: str) -> bool:
    # \b fails on terms like "C++" and ".NET", so check the neighbours directly
    return re.search(rf"(?<![\w]){re.escape(term)}(?![\w+#])", text, re.IGNORECASE) is not None


def find_banned(text: str) -> list[str]:
    return [w for w in BANNED_WORDS if _has_term(text, w)]


def keyword_coverage(keywords: list[str], text: str) -> dict[str, list[str]]:
    matched = [k for k in keywords if _has_term(text, k)]
    return {"matched": matched, "missing": [k for k in keywords if k not in matched]}


def _mentions(text: str, term: str) -> bool:
    """Whether every word of `term` appears in some form: "reports" supports "reporting"."""
    def form(word: str) -> str:
        if len(word) <= 5 or not word.isalpha():
            return rf"(?<!\w){re.escape(word)}(?![\w+#])"
        return rf"(?<!\w){re.escape(word[:max(5, len(word) - 4)])}"

    return all(re.search(form(w), text, re.IGNORECASE) for w in term.split())


def unsupported_terms(terms: list[str], generated: str, source: str) -> list[str]:
    """Job keywords that the generated text mentions but the candidate never did."""
    return [t for t in terms if _has_term(generated, t) and not _mentions(source, t)]


def confirmed_terms(terms: list[str], answers: list[tuple[str, str]]) -> list[str]:
    """Keywords confirmed by answering a question such as "Have you used X?" without repeating X.

    A question that names several keywords confirms none: "yes" could mean any of them.
    """
    confirmed = []
    for question, answer in answers:
        named = [t for t in terms if _has_term(question, t)]
        if len(named) == 1 and not NEGATIVE.match(answer.replace("’", "'")):
            confirmed += named
    return confirmed


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in NUMBER.findall(text)}


def unsupported_numbers(generated: str, *sources: str) -> list[str]:
    """Numbers in the generated text that appear in none of the candidate's own sources."""
    known = _numbers("\n".join(sources))
    known |= {f"20{n}" for n in known if len(n) == 2}  # "01/22" supports "Jan 2022"
    known |= {n.lstrip("0") for n in known}
    found = dict.fromkeys(n.replace(",", "") for n in NUMBER.findall(generated))
    return [n for n in found if n not in known and n.lstrip("0") not in known]
