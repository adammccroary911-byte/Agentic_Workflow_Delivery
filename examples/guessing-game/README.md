# Worked example: the guessing game

This is one full plan, stage by stage, for the goal "Build a 1 to 100 guessing game in the browser with saved games, a container image, and CI". It replays Adam's first run in `guessing_game_agentic_pipeline` with the upgraded team. The SHAs are illustrative.

The files in `chief-run/` are what the agents leave in `.chief/` in a real project. The folder has another name here because `.chief/` is ignored by git.

| Stage | Owner | File | Exit check |
|---|---|---|---|
| Intake | Chief | [job.md](chief-run/job.md) | `intake` |
| Requirements | BA | [brief.md](chief-run/brief.md) | `brief` |
| Proposal | Chief | [proposal.md](chief-run/proposal.md) | stop 1 |
| Plan | Chief | [plan.md](chief-run/plan.md) | `plan`, stop 2 |
| Design | Architect | [change0/shape.md](chief-run/change0/shape.md) | `shape change0` |
| Build | Engineer | [change0/handoff.md](chief-run/change0/handoff.md), [change0/pr.md](chief-run/change0/pr.md) | `build change0` |
| Test | QA | [change0/qa.md](chief-run/change0/qa.md) | `verify change0` |
| Security | Security | [change0/security.md](chief-run/change0/security.md) | `verify change0` |
| Release | Chief | [release-notes.md](chief-run/release-notes.md), [report.md](chief-run/report.md) | `release` |

Check the whole run:

```sh
python3 skills/chief/scripts/check_artifacts.py --dir examples/guessing-game/chief-run all
```

What changed from the first run:

- The plan lists files and `depends_on`, so change1 (container) and change2 (CI) branch from change0 instead of copying the game files. The first run copied them and needed a hand-resolved merge.
- The brief has error, run, and persist checks (AC-3 to AC-6). The first run found those gaps after merge and needed a follow-up pull request.
- change2 waits for change0 and change1, so it runs serially. change0 has to land first, so this run does not fan out.
