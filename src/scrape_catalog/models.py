"""The reviewed game files and the catalogue published from them."""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, StringConstraints, model_validator

SCHEMA_VERSION = 1

ORIGINALS_FILE = 'originals.json'
REPLACEMENTS_FILE = 'replacements.json'

type Slug = Annotated[str, StringConstraints(pattern=r'^[a-z0-9]+(-[a-z0-9]+)*$')]
type Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
type GitHubLogin = Annotated[str, StringConstraints(pattern=r'^[A-Za-z0-9-]{1,39}$')]
type GitHubRepo = Annotated[str, StringConstraints(pattern=r'^[A-Za-z0-9-]{1,39}/[\w.-]{1,100}$')]
type CommitSha = Annotated[str, StringConstraints(pattern=r'^[0-9a-f]{40}$')]
type JsonPath = Annotated[str, StringConstraints(pattern=r'^[^/].*\.json$')]


class Maintainer(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)

    name: Text
    """Name credited on the game's card"""

    github: GitHubLogin


class ScrapeFiles(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)

    originals: JsonPath
    replacements: JsonPath | None = None


class Game(BaseModel):
    """One reviewed file in ``games/``."""

    model_config = ConfigDict(extra='forbid', frozen=True)

    schema_path: str | None = Field(default=None, alias='$schema')
    """Lets editors complete and check the file"""

    id: Slug
    """Permanent identifier, equal to the file name"""

    name: Text

    place_id: PositiveInt | None
    """Null for scrapes that aren't tied to one game"""

    universe_id: PositiveInt | None

    maintainers: tuple[Maintainer, ...] = Field(min_length=1)

    repo: GitHubRepo

    files: ScrapeFiles | None = None
    """Paths in a repo that hasn't moved to the standard file names yet"""

    pin: CommitSha | None = None
    """Holds the game at one commit, to roll back a bad scrape"""

    @model_validator(mode='after')
    def _check_roblox_ids(self) -> Self:
        if (self.place_id is None) != (self.universe_id is None):
            msg = 'place_id and universe_id must both be set or both be null'
            raise ValueError(msg)
        return self


class CatalogEntry(BaseModel):
    """One game in the published catalogue."""

    model_config = ConfigDict(frozen=True)

    id: Slug
    name: Text
    place_id: PositiveInt | None
    universe_id: PositiveInt | None
    maintainers: tuple[Maintainer, ...]
    repo: GitHubRepo
    commit: CommitSha

    originals: str
    """URL pinned to ``commit``, so its content never changes"""

    replacements: str | None


class Catalog(BaseModel):
    """The file Fleasion downloads."""

    model_config = ConfigDict(frozen=True)

    schema_version: Literal[1] = SCHEMA_VERSION
    games: tuple[CatalogEntry, ...]
