"""Optional company and role research through Tavily."""

import asyncio
import logging
from typing import Any

from tavily import TavilyClient

log = logging.getLogger("applysharp")
Source = dict[str, str]


class Researcher:
    """Only the company, role and location are sent; the CV never is."""

    def __init__(self, api_key: str) -> None:
        self._client = TavilyClient(api_key=api_key) if api_key else None

    @property
    def enabled(self) -> bool:
        return self._client is not None

    def _search(self, query: str) -> list[dict[str, Any]]:
        assert self._client is not None
        return self._client.search(query=query, max_results=3).get("results", [])

    async def gather(self, company: str, role: str, location: str) -> list[Source]:
        if not self.enabled:
            return []
        queries = [
            f"{company} hiring process and culture advice from recruiters {location}",
            f"{role} resume skills and requirements {location}",
            f"{role} resume advice from hiring managers",
        ]
        found = await asyncio.gather(
            *(asyncio.to_thread(self._search, q) for q in queries), return_exceptions=True)
        sources: dict[str, Source] = {}
        for result in found:
            if isinstance(result, BaseException):
                log.warning("research query failed: %s", type(result).__name__)
                continue
            for r in result:
                url = str(r.get("url", ""))
                if url.startswith(("https://", "http://")):
                    sources[url] = {"url": url, "title": str(r.get("title", ""))[:200],
                                    "content": str(r.get("content", ""))[:600]}
        return list(sources.values())
