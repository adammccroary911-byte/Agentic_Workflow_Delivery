# Chief desk

This repo is the Chief delivery desk. The agents are Chief, BA, Architect, Engineer, QA, and Security.

When the user asks to deliver a goal, follow `skills/chief/SKILL.md`. The contract is `skills/chief/references/contract.md`. Stages and exit checks are in `skills/chief/references/stages.md`. On Grok, run the `chief` workflow instead of improvising the loop.

Do not edit product code from the Chief, BA, Architect, QA, or Security agents. Every agent runs `skills/chief/scripts/check_artifacts.py` for its stage before it hands off. QA and Security sign a commit SHA. The user approves before that branch merges. Do not push.

To change this repo, run `python3 test_harness.py` before you commit.
