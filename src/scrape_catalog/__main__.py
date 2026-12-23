"""Command line entry point."""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

from cyclopts import App
from cyclopts.types import ExistingFile  # ruff: ignore[typing-only-third-party-import]

from .check import check_games
from .games import GameFileError, load_game, load_games
from .models import Catalog, Game
from .publish import build_catalog
from .remote import Remote

log = logging.getLogger(__name__)

GAMES_DIR = Path('games')
SCHEMA_FILE = Path('schema/game.schema.json')
CATALOG_FILE = Path('dist/catalog.json')

app = App(name='scrape-catalog', help='Check and publish the Fleasion scrape catalogue.')


@app.command
async def check(*paths: ExistingFile) -> bool:
    """Check games against GitHub and Roblox.

    Parameters
    ----------
    paths
        Game files to check, or every game if omitted.
    """
    # Load every game even when checking a few, to catch duplicates
    games = load_games(GAMES_DIR)
    if paths:
        games = [load_game(path) for path in paths]

    async with Remote() as remote:
        return await check_games(games, remote)


@app.command
async def publish(*, output: Path = CATALOG_FILE) -> bool:
    """Update the published catalogue.

    Parameters
    ----------
    output
        Catalogue to update. Failing games keep the version it already holds.
    """
    games = load_games(GAMES_DIR)
    previous = load_catalog(output)

    async with Remote() as remote:
        catalog, failed = await build_catalog(games, previous, remote)

    save_catalog(catalog, output)
    log.info(f'Wrote {len(catalog.games)} games to {output}')
    return not failed


@app.command
def schema() -> None:
    """Regenerate the editor schema after changing the Game model."""
    SCHEMA_FILE.write_text(game_schema(), encoding='utf-8')


def load_catalog(path: Path) -> Catalog | None:
    return Catalog.model_validate_json(path.read_bytes()) if path.exists() else None


def save_catalog(catalog: Catalog, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(catalog.model_dump_json(indent=2) + '\n', encoding='utf-8')


def game_schema() -> str:
    return json.dumps(Game.model_json_schema(), indent=2) + '\n'


def main() -> None:
    logging.basicConfig(level=logging.INFO, format='%(levelname)s %(message)s')
    logging.getLogger('httpx').setLevel(logging.WARNING)

    # Cyclopts exits with 1 when a command returns False
    try:
        app()
    except GameFileError as exc:
        log.error(exc)  # ruff: ignore[logging-error-instead-of-exception]
        sys.exit(1)


if __name__ == '__main__':
    main()
