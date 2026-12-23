"""Checks on the content of a scrape file."""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from collections.abc import Iterator

type JsonValue = dict[str, JsonValue] | list[JsonValue] | str | int | float | bool | None

ASSET_IDS = re.compile(r'(rbxassetid://)?\d+([\s,;]+\d+)*[\s,;]*')
GITHUB_REPO = re.compile(r'https://(?:raw\.githubusercontent|github)\.com/([^/]+/[^/]+)/')


class ScrapeError(ValueError):
    """A scrape file can't be shipped to users."""


@dataclass(slots=True)
class ScrapeReport:
    ids: int = 0
    links: set[str] = field(default_factory=set[str])
    warnings: list[str] = field(default_factory=list[str])

    def linked_repos(self) -> Counter[str]:
        """Count the links into each GitHub repository."""
        return Counter(match[1] for link in self.links if (match := GITHUB_REPO.match(link)))


def check_scrape(raw: bytes) -> ScrapeReport:
    """Check one scrape file.

    Raises
    ------
    ScrapeError
        If the file is not a JSON object holding asset IDs or links.
    """
    report = ScrapeReport()

    def build_object(pairs: list[tuple[str, JsonValue]]) -> dict[str, JsonValue]:
        result = dict(pairs)
        if len(result) != len(pairs):
            repeated = [key for key, count in Counter(key for key, _ in pairs).items() if count > 1]
            report.warnings.append(f'repeated keys, only the last one is kept: {repeated}')
        return result

    try:
        data = cast('JsonValue', json.loads(raw.decode('utf-8'), object_pairs_hook=build_object))
        if not isinstance(data, dict):
            msg = 'the top level must be a JSON object'
            raise ScrapeError(msg)
        for path, value in _leaves(data, ()):
            _check_leaf(path, value, report)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        msg = f'invalid JSON: {exc}'
        raise ScrapeError(msg) from exc
    except RecursionError as exc:
        msg = 'nested too deeply'
        raise ScrapeError(msg) from exc

    if not report.ids and not report.links:
        msg = 'contains no asset IDs or links'
        raise ScrapeError(msg)
    return report


def _leaves(value: JsonValue, path: tuple[str, ...]) -> Iterator[tuple[tuple[str, ...], JsonValue]]:
    if isinstance(value, dict):
        for key, child in value.items():
            yield from _leaves(child, (*path, key))
    elif isinstance(value, list):
        for child in value:
            yield from _leaves(child, path)
    else:
        yield path, value


def _check_leaf(path: tuple[str, ...], value: JsonValue, report: ScrapeReport) -> None:
    # Scrapes also carry plain settings, such as animation lengths and loop flags
    if isinstance(value, bool | float):
        return

    if isinstance(value, int):
        report.ids += 1
        return

    text = value.strip() if isinstance(value, str) else ''
    if ASSET_IDS.fullmatch(text):
        report.ids += 1
    elif text.startswith(('https://', 'http://')):
        report.links.add(text)
    else:
        report.warnings.append(f'{" > ".join(path)}: {value!r} is not an asset ID or link')
