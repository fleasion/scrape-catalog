from __future__ import annotations

import asyncio

import httpx

from scrape_catalog.check import check_games
from scrape_catalog.models import Catalog, Game, Maintainer, ScrapeFiles
from scrape_catalog.publish import build_catalog
from scrape_catalog.remote import Remote

OLD, NEW = 'a' * 40, 'b' * 40
REPO = 'fleasion/scrape-arsenal'

GAME = Game(
    id='arsenal',
    name='Arsenal',
    place_id=1,
    universe_id=2,
    maintainers=(Maintainer(name='Sky', github='CfwSky'),),
    repo=REPO,
)


class Host:
    """Fake GitHub and Roblox, serving files by commit and path."""

    def __init__(self, head: str, files: dict[str, bytes]) -> None:
        self.head = head
        self.files = files

    def __call__(self, request: httpx.Request) -> httpx.Response:
        match request.url.host:
            case 'api.github.com':
                return httpx.Response(200, text=self.head)
            case 'apis.roblox.com':
                return httpx.Response(200, json={'universeId': 2})
            case _:
                path = request.url.path.removeprefix(f'/{REPO}/')
                content = self.files.get(path)
                return (
                    httpx.Response(404) if content is None else httpx.Response(200, content=content)
                )


def publish(
    host: Host, game: Game = GAME, previous: Catalog | None = None
) -> tuple[Catalog, list[str]]:
    async def run() -> tuple[Catalog, list[str]]:
        async with Remote(httpx.MockTransport(host)) as remote:
            return await build_catalog([game], previous, remote)

    return asyncio.run(run())


def check(host: Host, game: Game = GAME) -> bool:
    async def run() -> bool:
        async with Remote(httpx.MockTransport(host)) as remote:
            return await check_games([game], remote)

    return asyncio.run(run())


def test_urls_are_pinned_to_the_commit() -> None:
    catalog, failed = publish(Host(NEW, {f'{NEW}/originals.json': b'{"a": 1}'}))

    assert failed == []
    assert catalog.games[0].commit == NEW
    assert catalog.games[0].originals.endswith(f'/{REPO}/{NEW}/originals.json')
    assert catalog.games[0].replacements is None


def test_a_bad_scrape_keeps_the_last_good_version() -> None:
    good, _ = publish(Host(OLD, {f'{OLD}/originals.json': b'{"a": 1}'}))
    catalog, failed = publish(Host(NEW, {f'{NEW}/originals.json': b'{"a": '}), previous=good)

    assert failed == ['arsenal']
    assert catalog == good


def test_a_bad_new_game_is_left_out() -> None:
    catalog, failed = publish(Host(NEW, {}))

    assert failed == ['arsenal']
    assert catalog.games == ()


def test_a_pin_overrides_the_latest_commit() -> None:
    host = Host(NEW, {f'{OLD}/originals.json': b'{"a": 1}'})
    catalog, failed = publish(host, GAME.model_copy(update={'pin': OLD}))

    assert failed == []
    assert catalog.games[0].commit == OLD


def test_file_overrides_must_exist() -> None:
    files = ScrapeFiles(originals='ar2 new.json', replacements='missing.json')
    host = Host(NEW, {f'{NEW}/ar2 new.json': b'{"a": 1}'})
    _, failed = publish(host, GAME.model_copy(update={'files': files}))

    assert failed == ['arsenal']


def test_check_rejects_a_wrong_universe_id() -> None:
    host = Host(NEW, {f'{NEW}/originals.json': b'{"a": 1}'})

    assert check(host)
    assert not check(host, GAME.model_copy(update={'universe_id': 3}))


def test_dead_links_only_warn() -> None:
    link = f'https://raw.githubusercontent.com/{REPO}/main/gone.ogg'.encode()
    host = Host(
        NEW,
        {
            f'{NEW}/originals.json': b'{"a": 1}',
            f'{NEW}/replacements.json': b'{"a": "' + link + b'"}',
        },
    )

    assert check(host)
