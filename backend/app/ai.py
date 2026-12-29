"""Gemini REST client and the shapes its answers must have."""

import asyncio
import json
import logging
import time
from collections.abc import Sequence
from typing import Any, Protocol, TypeVar

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator


log = logging.getLogger("applysharp")


class AIError(RuntimeError):
    """The model call failed; the message is safe to show to the user."""


class SlowModel(AIError):
    """Timed out or retired: try another model, but not this one again."""


class BusyModel(AIError):
    """Failed fast on a temporary problem: worth a second try."""


def _as_text(value: Any) -> Any:
    """Flatten a list or object the model sent where plain text was asked for."""
    if isinstance(value, list):
        return "\n".join(str(_as_text(v)) for v in value if v is not None)
    if isinstance(value, dict):
        return "\n".join(f"{str(k).replace('_', ' ').capitalize()}: {_as_text(v)}" for k, v in value.items() if v is not None)
    return value


class Answer(BaseModel):
    """Base for model output. Tolerates nulls, and numbers, lists or objects where text is expected."""

    model_config = ConfigDict(coerce_numbers_to_str=True)

    @model_validator(mode="before")
    @classmethod
    def _tidy(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        text_fields = {name for name, field in cls.model_fields.items() if field.annotation is str}
        return {k: _as_text(v) if k in text_fields else [x for x in v if x is not None] if isinstance(v, list) else v
                for k, v in data.items() if v is not None}


class Question(Answer):
    id: str = ""
    question: str
    context: str = ""


class Tip(Answer):
    tip: str
    source: str = ""
    source_url: str = ""
    action_taken: str = ""


class Analysis(Answer):
    keywords: list[str] = Field(default_factory=list)
    gaps_found: list[str] = Field(default_factory=list)
    auto_fixes: list[str] = Field(default_factory=list)
    linkedin_contradictions: list[str] = Field(default_factory=list)
    top_priorities: list[str] = Field(default_factory=list)
    questions: list[Question] = Field(default_factory=list)
    heads_up_tips: list[Tip] = Field(default_factory=list)


class LinkedInTip(Answer):
    section: str
    current_issue: str = ""
    recommended_text: str = ""
    why: str = ""


class Change(Answer):
    original: str = ""
    changed_to: str = ""
    reason: str = ""


class Application(Answer):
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
                 transport: httpx.AsyncBaseTransport | None = None, retry_delay: float = 2,
                 hedge: float = 25) -> None:
        self._base_url = base_url
        self._models = models
        self._retry_delay = retry_delay
        self._hedge = hedge
        self._avoid_until: dict[str, float] = {}
        self._http = httpx.AsyncClient(
            timeout=timeout, transport=transport, headers={"x-goog-api-key": api_key})

    async def generate(self, prompt: str, shape: type[T]) -> T:
        """Ask for JSON and validate it against `shape`, retrying once if it does not fit."""
        for _ in range(2):
            text = await self._call(prompt)
            try:
                return shape.model_validate_json(text)
            except ValidationError as e:
                # Field names only: the content is the user's CV
                log.warning("unusable AI answer: %s", [(err["loc"], err["type"]) for err in e.errors()[:5]])
        raise AIError("The AI returned an incomplete answer. Please try again.")

    async def _call(self, prompt: str) -> str:
        now = time.monotonic()
        queue = sorted(self._models, key=lambda m: self._avoid_until.get(m, 0) > now)
        text, busy, error = await self._race(queue, prompt)
        if text is None and busy:  # temporary failures get a second chance
            await asyncio.sleep(self._retry_delay)
            text, _, error = await self._race(busy, prompt)
        if text is None:
            raise error or AIError("No AI model is configured.")
        return text

    async def _race(self, queue: list[str], prompt: str) -> tuple[str | None, list[str], AIError | None]:
        """One pass over the models: (answer, models worth retrying, last error).

        The next model starts when the current one fails or has been silent for `hedge` seconds.
        Slow models keep running and the first answer wins.
        """
        waiting, busy = list(queue), []
        running: dict[asyncio.Task[str], str] = {}
        error: AIError | None = None
        try:
            while waiting or running:
                if waiting:
                    model = waiting.pop(0)
                    running[asyncio.create_task(self._call_model(model, prompt))] = model
                done, _ = await asyncio.wait(
                    running, timeout=self._hedge if waiting else None, return_when=asyncio.FIRST_COMPLETED)
                for task in done:
                    model = running.pop(task)
                    try:
                        text = task.result()
                    except (SlowModel, BusyModel) as e:
                        log.warning("model %s failed: %s", model, e)
                        error = e
                        if isinstance(e, BusyModel):
                            busy.append(model)
                        else:
                            self._avoid(model)
                    else:
                        for other in running.values():
                            if queue.index(other) < queue.index(model):
                                self._avoid(other)  # beaten despite a head start
                        return text, busy, error
        finally:
            for task in running:
                task.cancel()
            await asyncio.gather(*running, return_exceptions=True)
        return None, busy, error

    def _avoid(self, model: str) -> None:
        self._avoid_until[model] = time.monotonic() + COOLDOWN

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
