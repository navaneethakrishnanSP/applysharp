"""Deterministic checks on CV text. None of these rely on the model."""

import re

BANNED_WORDS = (
    "spearheaded", "leveraged", "orchestrated", "streamlined", "pioneered", "facilitated", "fostered",
    "cultivated", "navigated", "synergize", "synergy", "dynamic", "results-driven", "passionate",
    "detail-oriented", "proactive", "innovative",
)
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def _has_term(text: str, term: str) -> bool:
    # \b fails on terms like "C++" and ".NET", so check the neighbours directly
    return re.search(rf"(?<![\w]){re.escape(term)}(?![\w+#])", text, re.IGNORECASE) is not None


def find_banned(text: str) -> list[str]:
    return [w for w in BANNED_WORDS if _has_term(text, w)]


def keyword_coverage(keywords: list[str], text: str) -> dict[str, list[str]]:
    matched = [k for k in keywords if _has_term(text, k)]
    return {"matched": matched, "missing": [k for k in keywords if k not in matched]}


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in NUMBER.findall(text)}


def unsupported_numbers(generated: str, *sources: str) -> list[str]:
    """Numbers in the generated text that appear in none of the candidate's own sources."""
    known = _numbers("\n".join(sources))
    known |= {f"20{n}" for n in known if len(n) == 2}  # "01/22" supports "Jan 2022"
    known |= {n.lstrip("0") for n in known}
    found = dict.fromkeys(n.replace(",", "") for n in NUMBER.findall(generated))
    return [n for n in found if n not in known and n.lstrip("0") not in known]
