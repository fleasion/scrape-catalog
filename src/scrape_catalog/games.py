"""Loading of the reviewed game files."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pydantic import ValidationError

from .models import Game

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path


class GameFileError(ValueError):
    """A file in ``games/`` is invalid."""


def load_game(path: Path) -> Game:
    try:
        game = Game.model_validate_json(path.read_bytes())
    except ValidationError as exc:
        msg = f'{path}: {exc}'
        raise GameFileError(msg) from exc

    if path.name != f'{game.id}.json':
        msg = f'{path}: the file must be named {game.id}.json'
        raise GameFileError(msg)
    return game


def load_games(directory: Path) -> list[Game]:
    """Load every game, sorted by name, with scrapes that aren't tied to one game first."""
    games = [load_game(path) for path in sorted(directory.glob('*.json'))]
    if not games:
        msg = f'{directory}: no game files found'
        raise GameFileError(msg)

    _reject_duplicates('name', (game.name.casefold() for game in games))
    _reject_duplicates('place_id', (game.place_id for game in games if game.place_id is not None))

    return sorted(games, key=lambda game: (game.place_id is not None, game.name.casefold()))


def _reject_duplicates(field: str, values: Iterable[str | int]) -> None:
    seen: set[str | int] = set()
    for value in values:
        if value in seen:
            msg = f'Two games share the {field} {value!r}'
            raise GameFileError(msg)
        seen.add(value)
