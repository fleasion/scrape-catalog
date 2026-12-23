"""The full check a game must pass before review."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

from .publish import build_entry
from .remote import RemoteError
from .scrape import ScrapeError

if TYPE_CHECKING:
    from collections.abc import Sequence

    from .models import Game
    from .remote import Remote
    from .scrape import ScrapeReport

log = logging.getLogger(__name__)

ORG = 'fleasion'
MAX_WARNINGS = 10


async def check_games(games: Sequence[Game], remote: Remote) -> bool:
    """Check games against GitHub and Roblox, and return whether all of them passed."""
    results = await asyncio.gather(*(_check_game(game, remote) for game in games))
    return all(results)


async def _check_game(game: Game, remote: Remote) -> bool:
    try:
        await _check_universe_id(game, remote)
        _, reports = await build_entry(game, remote)
    except (RemoteError, ScrapeError) as exc:
        log.error(f'{game.id}: {exc}')  # ruff: ignore[logging-error-instead-of-exception]
        return False

    for file, report in reports.items():
        await _log_report(f'{game.id} {file}', report, remote)
    return True


async def _check_universe_id(game: Game, remote: Remote) -> None:
    if game.place_id is None:
        return

    universe_id = await remote.universe_id(game.place_id)
    if universe_id != game.universe_id:
        msg = f'universe_id should be {universe_id}'
        raise ScrapeError(msg)


async def _log_report(label: str, report: ScrapeReport, remote: Remote) -> None:
    dead = await remote.dead_links(report.links)
    warnings = [*report.warnings, *(f'dead link: {link}' for link in dead)]

    log.info(f'{label}: {report.ids} asset IDs, {len(report.links)} links')
    for repo, count in report.linked_repos().most_common():
        if not repo.startswith(f'{ORG}/'):
            log.info(f'{label}: {count} links outside the org, in {repo}')

    for warning in warnings[:MAX_WARNINGS]:
        log.warning(f'{label}: {warning}')
    if len(warnings) > MAX_WARNINGS:
        log.warning(f'{label}: {len(warnings) - MAX_WARNINGS} more warnings')
