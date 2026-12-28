"""Gemini REST client and the shapes its answers must have."""

import asyncio
import json
import logging
import time
from collections.abc import Sequence
from typing import Protocol, TypeVar

import httpx
from pydantic import BaseModel, Field, ValidationError


log = logging.getLogger("applysharp")


class AIError(RuntimeError):
    """The model call failed; the message is safe to show to the user."""


class SlowModel(AIError):
    """Timed out or retired: try another model, but not this one again."""


class BusyModel(AIError):
    """Failed fast on a temporary problem: worth a second try."""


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
COOLDOWN = 300  # seconds a slow or missing model stays at the back of the queue


class AIClient(Protocol):
    async def generate(self, prompt: str, shape: type[T]) -> T: ...


class GeminiClient:
    def __init__(self, api_key: str, models: Sequence[str], base_url: str, timeout: int,
                 transport: httpx.AsyncBaseTransport | None = None, retry_delay: float = 2) -> None:
        self._base_url = base_url
        self._models = models
        self._retry_delay = retry_delay
        self._avoid_until: dict[str, float] = {}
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
        """Try each model in order, then give the ones that failed fast a second chance."""
        error = AIError("No AI model is configured.")
        now = time.monotonic()
        queue = sorted(self._models, key=lambda m: self._avoid_until.get(m, 0) > now)
        for attempt in range(2):
            if attempt and queue:
                await asyncio.sleep(self._retry_delay)
            busy: list[str] = []
            for model in queue:
                try:
                    return await self._call_model(model, prompt)
                except (SlowModel, BusyModel) as e:
                    log.warning("model %s failed: %s", model, e)
                    error = e
                    if isinstance(e, BusyModel):
                        busy.append(model)
                    else:
                        self._avoid_until[model] = time.monotonic() + COOLDOWN
            queue = busy
        raise error

    async def _call_model(self, model: str, prompt: str) -> str:
        body = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.4, "maxOutputTokens": 32768, "responseMimeType": "application/json"},
        }
        try:
            res = await self._http.post(f"{self._base_url}/models/{model}:generateContent", json=body)
        except httpx.TimeoutException as e:
            raise SlowModel("The AI took too long to respond. Please try again.") from e
        except httpx.HTTPError as e:
            raise BusyModel("Could not reach the AI service.") from e

        if res.status_code == 404:
            raise SlowModel(f"Model '{model}' is not available. Set GEMINI_MODEL to a current model.")
        if res.status_code == 429:
            raise BusyModel("The AI service is rate-limited right now. Try again in a minute.")
        if res.status_code >= 500:
            raise BusyModel("The AI service is overloaded right now. Try again in a minute.")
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
