"""Requests to GitHub, Roblox and the hosts that scrapes link to."""

from __future__ import annotations

import asyncio
import os
from http import HTTPStatus
from typing import TYPE_CHECKING, Self
from urllib.parse import quote

import httpx
from pydantic import BaseModel

if TYPE_CHECKING:
    from collections.abc import Iterable
    from types import TracebackType

MAX_SCRAPE_BYTES = 8 * 1024 * 1024
MAX_CONNECTIONS = 12


class RemoteError(RuntimeError):
    """A remote host failed or answered with something unusable."""


class _PlaceUniverse(BaseModel):
    universeId: int | None  # ruff: ignore[mixed-case-variable-in-class-scope]


def raw_url(repo: str, commit: str, path: str) -> str:
    return f'https://raw.githubusercontent.com/{repo}/{commit}/{quote(path)}'


class Remote:
    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._slots = asyncio.Semaphore(MAX_CONNECTIONS)
        self._client = httpx.AsyncClient(
            transport=transport or httpx.AsyncHTTPTransport(retries=2),
            follow_redirects=True,
            timeout=20,
            headers={'User-Agent': 'scrape-catalog'},
        )

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self._client.aclose()

    async def head_commit(self, repo: str) -> str:
        """Return the latest commit on a repository's default branch."""
        headers = {'Accept': 'application/vnd.github.sha'}
        if token := os.environ.get('GITHUB_TOKEN'):
            headers['Authorization'] = f'Bearer {token}'

        response = await self._get(f'https://api.github.com/repos/{repo}/commits/HEAD', headers)
        if response.status_code != HTTPStatus.OK:
            msg = f'GitHub answered {response.status_code} for {repo}'
            raise RemoteError(msg)
        return response.text.strip()

    async def fetch_scrape(self, url: str) -> bytes | None:
        """Download a scrape file, or return None if it doesn't exist."""
        response = await self._get(url)
        if response.status_code == HTTPStatus.NOT_FOUND:
            return None
        if response.status_code != HTTPStatus.OK:
            msg = f'GitHub answered {response.status_code} for {url}'
            raise RemoteError(msg)
        if len(response.content) > MAX_SCRAPE_BYTES:
            msg = f'{url} is over {MAX_SCRAPE_BYTES // 1024 // 1024} MiB'
            raise RemoteError(msg)
        return response.content

    async def universe_id(self, place_id: int) -> int | None:
        url = f'https://apis.roblox.com/universes/v1/places/{place_id}/universe'
        response = await self._get(url)
        if response.status_code != HTTPStatus.OK:
            msg = f'Roblox answered {response.status_code} for place {place_id}'
            raise RemoteError(msg)
        return _PlaceUniverse.model_validate_json(response.content).universeId

    async def dead_links(self, links: Iterable[str]) -> list[str]:
        """Return the links whose host says the file is gone."""
        ordered = sorted(links)
        async with asyncio.TaskGroup() as group:
            tasks = [group.create_task(self._is_dead(link)) for link in ordered]
        return [link for link, task in zip(ordered, tasks, strict=True) if task.result()]

    async def _is_dead(self, link: str) -> bool:
        try:
            async with self._slots:
                response = await self._client.head(link)
        except httpx.HTTPError, httpx.InvalidURL:
            # An unreachable host says nothing about the file
            return False
        return response.status_code in {HTTPStatus.NOT_FOUND, HTTPStatus.GONE}

    async def _get(self, url: str, headers: dict[str, str] | None = None) -> httpx.Response:
        try:
            async with self._slots:
                return await self._client.get(url, headers=headers)
        except httpx.HTTPError as exc:
            msg = f'{url}: {type(exc).__name__} {exc}'
            raise RemoteError(msg) from exc
