"""Gemini REST client and the shapes its answers must have."""

import json
from typing import Protocol, TypeVar

import httpx
from pydantic import BaseModel, Field, ValidationError


class AIError(RuntimeError):
    """The model call failed; the message is safe to show to the user."""


class Question(BaseModel):
    id: str = ""
    question: str
    context: str = ""


class Tip(BaseModel):
    tip: str
    source: str = ""
    source_url: str = ""
    action_taken: str = ""


class Analysis(BaseModel):
    keywords: list[str] = Field(default_factory=list)
    gaps_found: list[str] = Field(default_factory=list)
    auto_fixes: list[str] = Field(default_factory=list)
    linkedin_contradictions: list[str] = Field(default_factory=list)
    top_priorities: list[str] = Field(default_factory=list)
    questions: list[Question] = Field(default_factory=list)
    heads_up_tips: list[Tip] = Field(default_factory=list)


class LinkedInTip(BaseModel):
    section: str
    current_issue: str = ""
    recommended_text: str = ""
    why: str = ""


class Change(BaseModel):
    original: str = ""
    changed_to: str = ""
    reason: str = ""


class Application(BaseModel):
    cv_ats_version: str = Field(min_length=100)
    cv_human_version: str = Field(min_length=100)
    cover_letter: str = Field(min_length=50)
    linkedin_tips: list[LinkedInTip] = Field(default_factory=list)
    change_log: list[Change] = Field(default_factory=list)
    application_strategy: str = ""


T = TypeVar("T", bound=BaseModel)


class AIClient(Protocol):
    async def generate(self, prompt: str, shape: type[T]) -> T: ...


class GeminiClient:
    def __init__(self, api_key: str, model: str, base_url: str, timeout: int,
                 transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._url = f"{base_url}/models/{model}:generateContent"
        self._model = model
        self._http = httpx.AsyncClient(
            timeout=timeout, transport=transport, headers={"x-goog-api-key": api_key})

    async def generate(self, prompt: str, shape: type[T]) -> T:
        """Ask for JSON and validate it against `shape`, retrying once if it does not fit."""
        for _ in range(2):
            text = await self._call(prompt)
            try:
                return shape.model_validate_json(text)
            except ValidationError:
                continue
        raise AIError("The AI returned an incomplete answer. Please try again.")

    async def _call(self, prompt: str) -> str:
        body = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.4, "maxOutputTokens": 32768, "responseMimeType": "application/json"},
        }
        try:
            res = await self._http.post(self._url, json=body)
        except httpx.TimeoutException as e:
            raise AIError("The AI took too long to respond. Please try again.") from e
        except httpx.HTTPError as e:
            raise AIError("Could not reach the AI service.") from e

        if res.status_code == 404:
            raise AIError(f"Model '{self._model}' is not available. Set GEMINI_MODEL to a current model.")
        if res.status_code == 429:
            raise AIError("The AI service is rate-limited right now. Try again in a minute.")
        if res.is_error:
            raise AIError(f"The AI service returned an error (HTTP {res.status_code}).")
        try:
            candidate = res.json()["candidates"][0]
            text = "".join(p.get("text", "") for p in candidate["content"]["parts"])
        except (json.JSONDecodeError, KeyError, IndexError, TypeError) as e:
            raise AIError("The AI returned an empty answer. Please try again.") from e
        if candidate.get("finishReason") == "MAX_TOKENS":
            raise AIError("The answer was too long to finish. Try a shorter CV or job description.")
        return text

    async def close(self) -> None:
        await self._http.aclose()
