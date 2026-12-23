"""Building of the published catalogue."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

from .models import ORIGINALS_FILE, REPLACEMENTS_FILE, Catalog, CatalogEntry
from .remote import RemoteError, raw_url
from .scrape import ScrapeError, check_scrape

if TYPE_CHECKING:
    from collections.abc import Sequence

    from .models import Game
    from .remote import Remote
    from .scrape import ScrapeReport

log = logging.getLogger(__name__)


async def build_catalog(
    games: Sequence[Game], previous: Catalog | None, remote: Remote
) -> tuple[Catalog, list[str]]:
    """Build the catalogue, keeping the last good version of any game that fails.

    Returns
    -------
    tuple[Catalog, list[str]]
        The catalogue and the IDs of the games that failed.
    """
    published = {entry.id: entry for entry in previous.games} if previous else {}
    failed: list[str] = []

    async def build(game: Game) -> CatalogEntry | None:
        last_good = published.get(game.id)
        try:
            entry, _ = await build_entry(game, remote)
        except (RemoteError, ScrapeError) as exc:
            outcome = 'keeping the last good version' if last_good else 'left out'
            log.error(f'{game.id}: {exc} ({outcome})')  # ruff: ignore[logging-error-instead-of-exception]
            failed.append(game.id)
            return last_good
        return entry

    entries = await asyncio.gather(*(build(game) for game in games))
    catalog = Catalog(games=tuple(entry for entry in entries if entry is not None))
    return catalog, sorted(failed)


async def build_entry(game: Game, remote: Remote) -> tuple[CatalogEntry, dict[str, ScrapeReport]]:
    """Pin a game to a commit and check its files there."""
    commit = game.pin or await remote.head_commit(game.repo)
    reports: dict[str, ScrapeReport] = {}

    async def pin_file(path: str) -> str | None:
        url = raw_url(game.repo, commit, path)
        raw = await remote.fetch_scrape(url)
        if raw is None:
            return None
        try:
            reports[path] = check_scrape(raw)
        except ScrapeError as exc:
            msg = f'{path}: {exc}'
            raise ScrapeError(msg) from exc
        return url

    originals_path = game.files.originals if game.files else ORIGINALS_FILE
    originals = await pin_file(originals_path)
    if originals is None:
        msg = f'{originals_path} is missing from {game.repo}'
        raise ScrapeError(msg)

    replacements_path = game.files.replacements if game.files else REPLACEMENTS_FILE
    replacements = await pin_file(replacements_path) if replacements_path else None
    if game.files and replacements_path and replacements is None:
        msg = f'{replacements_path} is missing from {game.repo}'
        raise ScrapeError(msg)

    entry = CatalogEntry(
        id=game.id,
        name=game.name,
        place_id=game.place_id,
        universe_id=game.universe_id,
        maintainers=game.maintainers,
        repo=game.repo,
        commit=commit,
        originals=originals,
        replacements=replacements,
    )
    return entry, reports
