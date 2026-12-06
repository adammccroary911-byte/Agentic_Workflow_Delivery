---
change: change0
sha: a0c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9
---

# Add the playable guessing game with saved games

## Summary

One FastAPI app serves the page and the JSON API. Rules are pure and unit-tested; Chroma saves games and accepted guesses.

## Changes

- game.py: rules and hint bands
- store.py: Chroma store with a local hash embedding
- app.py, static/index.html: API and page
- start_game.sh: one-command start
- tests/: unit and API tests

## Acceptance

- AC-1 to AC-4: tests/test_api.py
- AC-5: tests/test_api.py::test_start_script

## Risks

low: new project, no callers.

## Rollback

git revert -m 1 of the merge commit. No data step.
