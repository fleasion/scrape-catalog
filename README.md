# Fleasion scrape catalogue

The prescraped games shown in Fleasion. Each file in `games/` describes one game and points to the repository holding its scrape.

Fleasion downloads one generated file:

<https://github.com/fleasion/scrape-catalog/releases/latest/download/catalog.json>

It only holds links. Fleasion downloads a scrape from its own repository when someone opens it.

## How an update reaches users

1. A maintainer pushes to their scrape repository.
2. The `Publish` workflow runs about every 15 minutes, takes the latest commit of each repository and checks its JSON.
3. If the checks pass, a new release points the game to that commit. If they fail, the game stays on its last good version and the run turns red.

To roll back a bad scrape, set `pin` in its game file. Deleting a release doesn't work, because the next run publishes it again.

## Adding a game

Create `games/<id>.json`. Editors that support `$schema` complete the fields.

```json
{
  "$schema": "../schema/game.schema.json",
  "id": "arsenal",
  "name": "Arsenal",
  "place_id": 286090429,
  "universe_id": 111958650,
  "maintainers": [{ "name": "Sky", "github": "CfwSky" }],
  "repo": "fleasion/scrape-arsenal"
}
```

| Field | Meaning |
| --- | --- |
| `id` | Permanent identifier, equal to the file name. |
| `place_id`, `universe_id` | Roblox IDs. `https://apis.roblox.com/universes/v1/places/<place_id>/universe` gives the second one. Both are `null` for a scrape that isn't tied to one game. |
| `maintainers` | People credited on the card, with their GitHub logins. |
| `repo` | Repository holding `originals.json` and, optionally, `replacements.json`. |
| `files` | Temporary. File paths in a repository that hasn't moved to the org yet. |
| `pin` | Optional commit SHA. Holds the game there until removed, to roll back a bad scrape. |

## Scrape repositories

Scrapes live in `fleasion/scrape-<id>`, together with the sounds, images and models their replacements use. Full commercial songs are the exception and stay on the contributor's own account.

Don't move or rename an asset once it's published. Its link is saved in the configs of everyone who picked it.

## Checks

| Problem | Result |
| --- | --- |
| Invalid JSON, a missing file, a file without IDs or links, a wrong `universe_id` | Fails |
| Dead links, repeated keys, values that aren't an asset ID or link | Warning |

Links that point outside the org are listed as information.

```sh
uv run scrape-catalog check                     # Every game
uv run scrape-catalog check games/arsenal.json  # One game
uv run scrape-catalog publish                   # Write dist/catalog.json locally
uv run scrape-catalog schema                    # After changing the Game model
```
