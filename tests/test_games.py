from __future__ import annotations

import json
from pathlib import Path

import pytest

from scrape_catalog.__main__ import game_schema
from scrape_catalog.games import GameFileError, load_games

ROOT = Path(__file__).parents[1]

GAME: dict[str, object] = {
    'id': 'arsenal',
    'name': 'Arsenal',
    'place_id': 1,
    'universe_id': 2,
    'maintainers': [{'name': 'Sky', 'github': 'CfwSky'}],
    'repo': 'fleasion/scrape-arsenal',
}


def write(directory: Path, file_name: str, **changes: object) -> None:
    (directory / file_name).write_text(json.dumps(GAME | changes), encoding='utf-8')


def test_reviewed_games_load() -> None:
    assert load_games(ROOT / 'games')


def test_editor_schema_is_current() -> None:
    assert (ROOT / 'schema/game.schema.json').read_text(encoding='utf-8') == game_schema()


@pytest.mark.parametrize(
    'changes',
    [
        {'id': 'Arsenal'},
        {'id': 'other'},
        {'universe_id': None},
        {'maintainers': []},
        {'repo': 'https://github.com/fleasion/scrape-arsenal'},
        {'pin': 'main'},
        {'Replacement': 'typo'},
    ],
)
def test_invalid_games_fail(tmp_path: Path, changes: dict[str, object]) -> None:
    write(tmp_path, 'arsenal.json', **changes)

    with pytest.raises(GameFileError):
        load_games(tmp_path)


def test_scrapes_without_a_game_come_first(tmp_path: Path) -> None:
    write(tmp_path, 'arsenal.json')
    write(tmp_path, 'town.json', id='town', name='Town', place_id=3)
    write(tmp_path, 'roblox.json', id='roblox', name='Roblox', place_id=None, universe_id=None)

    assert [game.name for game in load_games(tmp_path)] == ['Roblox', 'Arsenal', 'Town']


@pytest.mark.parametrize('changes', [{'place_id': 3}, {'name': 'Other'}])
def test_duplicates_fail(tmp_path: Path, changes: dict[str, object]) -> None:
    write(tmp_path, 'arsenal.json')
    write(tmp_path, 'other.json', id='other', **changes)

    with pytest.raises(GameFileError, match='share'):
        load_games(tmp_path)
