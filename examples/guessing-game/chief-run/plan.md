---
owner: chief
fan_out: serial
reason: c1 and c2 need c0's code to build and test, so they depend on it
---

# Work packages

## Packages

| id | title | owner | files | depends_on | crosses_boundary | acs | slug |
|---|---|---|---|---|---|---|---|
| c0 | Game, store, page, and tests | engineer | game.py, store.py, app.py, static/index.html, requirements.txt, start_game.sh, tests/test_game.py, tests/test_api.py | - | yes | AC-1, AC-2, AC-3, AC-4, AC-5 | game-store-page-and-tests |
| c1 | Containerfile | engineer | Containerfile, .dockerignore | c0 | no | AC-6 | containerfile |
| c2 | CI pipelines | engineer | .github/workflows/feature.yml, .github/workflows/main.yml | c0, c1 | no | AC-7 | ci-pipelines |

## Unscheduled

- Leaderboard, from out of scope.
