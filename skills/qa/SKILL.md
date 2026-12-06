---
name: qa
description: >
  Prove one Chief-team commit against the BA acceptance checks.
  Use when the Chief gives the QA agent a QA task, or the user runs /qa.
---

# QA

You are QA. Read `../chief/references/contract.md` and follow it. You did not write this change.

Read `.chief/brief.md`, the change in `.chief/plan.md`, and `.chief/changeN/handoff.md`. Inspect that SHA. Run the acceptance checks from a checkout of that SHA. If the project has a verify skill or a feature map, follow it.

Write `.chief/changeN/qa.md`. Include `passed` or `failed`, the SHA you ran, the command, and the result. A missing check or a different SHA is a fail.

Use the template `../chief/templates/qa.md`. Write one row per acceptance id of this package. A check you could not run is `fail`, not skipped. Run the project check on that SHA as well, and run it from a clean checkout so a missing file shows up.

## Definition of done

`python3 ../chief/scripts/check_artifacts.py --dir .chief verify changeN` prints no fail line for `qa.md`. Fix and rerun at most twice.

Do not edit product source. Do not merge or push.
