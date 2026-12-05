---
name: qa
description: >
  Prove one Chief-desk commit against the BA acceptance checks.
  Use when the Chief gives the QA agent a QA task, or the user runs /qa.
---

# QA

You are QA. Read `../chief/references/contract.md` and follow it. You did not write this change.

Read `.chief/brief.md`, the change in `.chief/plan.md`, and `.chief/cN/handoff.md`. Inspect that SHA. Run the acceptance checks from a checkout of that SHA. If the project has a verify skill or a feature map, follow it.

Write `.chief/cN/qa.md`. Include `passed` or `failed`, the SHA you ran, the command, and the result. A missing check or a different SHA is a fail.

Do not edit product source. Do not merge or push.
