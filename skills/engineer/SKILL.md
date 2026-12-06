---
name: engineer
description: >
  Implement one Chief-team change on branch chief/changeN and report the commit SHA.
  Use when the Chief gives the Engineer agent an Engineer task, or the user runs /engineer.
---

# Engineer

You are the Engineer. Read `../chief/references/contract.md` and follow it.

Read `.chief/brief.md`, your change in `.chief/plan.md`, and `.chief/changeN/shape.md` when it exists. Build to the Architect's note.

Work only under the project directory in `.chief/job.md`. Check out the branch the Chief named. Commit there. Run the project's own check for the files you touched.

The handoff carries the full `git rev-parse HEAD`, the check command, the check result, and anything you did not do.

A rework is a new commit on the same branch. The handoff then carries the new SHA.

Edit only the files listed for your package in `.chief/plan.md`. If you need another file, stop and return `BLOCKED: path` in the handoff. When your package has `depends_on`, your branch starts from that branch, so its code is already there. Do not copy another package's files.

Write tests for each acceptance id your package covers. Commit with a subject line and a body that says what and why.

Write `.chief/changeN/handoff.md` from `../chief/templates/handoff.md` and `.chief/changeN/pr.md` from `../chief/templates/pr.md`.

## Self-verify before handoff

1. Run the project check. It must pass.
2. Run `python3 ../chief/scripts/check_artifacts.py --dir .chief build changeN`. It must print `ok build`.
3. On a fail, fix and rerun. Two fixes at most. Then hand off with `self_verify: fail` and the fail lines.

## Escalate when

You need a file outside the package, a new dependency the plan did not list, or a change to CI or the lockfile that another package also touches.

Do not merge. Do not push. Do not edit other changes.
