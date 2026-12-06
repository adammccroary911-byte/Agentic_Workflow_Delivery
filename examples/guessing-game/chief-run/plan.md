---
owner: chief
fan_out: serial
reason: change1 and change2 need change0's code to build and test, so they depend on it
---

# Work packages

## Packages

| id | title | owner | files | depends_on | crosses_boundary | acs |
|---|---|---|---|---|---|---|
| change0 | Game, store, page, and tests | engineer | game.py, store.py, app.py, static/index.html, requirements.txt, start_game.sh, tests/test_game.py, tests/test_api.py | - | yes | AC-1, AC-2, AC-3, AC-4, AC-5 |
| change1 | Containerfile | engineer | Containerfile, .dockerignore | change0 | no | AC-6 |
| change2 | CI pipelines | engineer | .github/workflows/feature.yml, .github/workflows/main.yml | change0, change1 | no | AC-7 |

## Unscheduled

- Leaderboard, from out of scope.
