from __future__ import annotations

import pytest

from scrape_catalog.scrape import ScrapeError, check_scrape


def test_counts_ids_and_links() -> None:
    report = check_scrape(
        b'{"a": 1, "b": ["2", "3, 4"], "c": "rbxassetid://5",'
        b' "d": "https://github.com/fleasion/scrape-arsenal/raw/main/a.ogg"}'
    )

    assert report.ids == 4
    assert report.warnings == []
    assert dict(report.linked_repos()) == {'fleasion/scrape-arsenal': 1}


def test_animation_settings_are_not_reported() -> None:
    report = check_scrape(b'{"Equip": {"Id": "1", "Length": 0.66, "Loop": true}}')

    assert report.ids == 1
    assert report.warnings == []


@pytest.mark.parametrize('value', [b'"na"', b'""', b'null', b'"122456453206982k"'])
def test_odd_values_only_warn(value: bytes) -> None:
    report = check_scrape(b'{"Skins": {"Good": 1, "Bad": ' + value + b'}}')

    assert len(report.warnings) == 1
    assert report.warnings[0].startswith('Skins > Bad: ')


def test_repeated_keys_warn() -> None:
    assert check_scrape(b'{"a": 1, "a": 2}').warnings


@pytest.mark.parametrize(
    'raw', [b'{"a": 1,}', b'[1]', b'{}', b'{"a": "na"}', b'\xff', b'{"a":' * 200_000]
)
def test_unusable_files_fail(raw: bytes) -> None:
    with pytest.raises(ScrapeError):
        check_scrape(raw)
