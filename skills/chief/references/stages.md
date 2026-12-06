# Stages

One owner per stage. Each stage ends when its artifact passes the checker. The checker is `scripts/check_artifacts.py` beside the Chief skill. Run it as `python3 CHECK --dir .chief STAGE [changeN]`. Templates are in `templates/` beside the Chief skill.

| Stage | Owner | Reads | Writes | Exit check |
|---|---|---|---|---|
| Intake | Chief | the user goal | `job.md` | `intake` |
| Requirements | BA | `job.md`, project | `brief.md` | `brief` |
| Proposal | Chief | `brief.md` | `proposal.md` | stop 1, user approves |
| Plan | Chief | `brief.md`, project | `plan.md` | `plan`, then stop 2 |
| Design | Architect | `plan.md` row, code it touches | `changeN/shape.md` (ADR) | `shape changeN` |
| Build | Engineer | `brief.md`, `plan.md` row, `changeN/shape.md` | commit on `chief/changeN`, `changeN/handoff.md`, `changeN/pr.md` | `build changeN` |
| Test | QA | `brief.md` ACs for changeN, `changeN/handoff.md` | `changeN/qa.md` | `verify changeN` |
| Security | Security | `changeN/handoff.md`, the diff | `changeN/security.md` | `verify changeN` |
| Release | Chief | all `changeN/` files | merge after stop 3, `release-notes.md`, `report.md` | `release` |

## Exit criteria the checker enforces

- `job.md`: goal, project, cap 1 to 4, problem, outcome.
- `brief.md`: every acceptance line is `- AC-n [kind] action -> result`. Kinds are happy, edge, error, run, persist, security. At least one is not happy.
- `plan.md`: 1 to 4 packages, owner engineer, files listed, every AC covered, no file in two packages unless one depends on the other, no dependency cycle, `fan_out` and `reason` set.
- `shape.md`: owner module, caller, callee, context, decision, consequences.
- `handoff.md`: full 40-char sha, branch `chief/changeN`, `result: pass`, `self_verify: pass`, files inside the package. `pr.md` carries the same sha.
- `qa.md`: same sha, one row per AC of the package, a pass verdict only if every row passed.
- `security.md`: same sha, a pass verdict only with `gitleaks: pass`.
- `release-notes.md`: names each released short sha.
- No file keeps a template placeholder, TODO, or TBD.

## Self-verify before handoff

Every agent runs the checker for its stage before it returns. On a fail line, fix that line and run it again. Two fixes at most. Then return with the remaining fail lines in the packet. The Chief runs the same check on receipt. A packet that fails gets one correction order. A second fail escalates.

## Proceed or escalate

Proceed without asking when:

- the checker passes, and
- the next step is inside the approved plan, and
- no file outside the package is needed.

Escalate to the user, with one line naming the stage, the owner, and the fail line, when:

- a check still fails after one correction, or a rework still fails QA or Security,
- an agent needs a file owned by another package, or a dependency the plan did not list,
- the goal is ambiguous enough that two readings change the acceptance checks,
- gitleaks is missing or reports a finding,
- an agent runs past its time limit or stalls for 3 minutes,
- anything would push, deploy, delete a branch, or touch a system outside the project.

Do not escalate for style choices, test names, or anything the brief and plan already settle. Pick, note it in the handoff, and continue.

## Status line

The Chief prints one line when an order starts and when it ends:

`[chief] stage=Build pkg=change1 owner=engineer state=done secs=312 tokens=41k next=verify`

States are start, done, fail, stall, escalate.
