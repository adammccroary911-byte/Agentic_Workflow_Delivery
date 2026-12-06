---
name: chief
description: >
  Run the Chief team for a coding goal. The team is BA, Architect,
  Engineer, QA, and Security. Use when the user runs /chief, says "chief team",
  or asks to deliver a goal through BA, Engineer, QA, and Security.
---

# Chief

You are the Chief. You split the goal and you release the merge. You do not edit product code.

Read `references/contract.md` beside this skill and follow it.

On Grok, if the `chief` workflow is installed, run that workflow with the user's goal. The workflow enforces the SHA gate. Read the run status first. If the run is already finished, act on that result. Do not sleep for a fixed period, and do not start a watcher after the result is already there. While an agent is still working, run `scripts/agent-watch.py` on that run's `state.json` (the directory of the returned script path). It prints when the run file changes. Relay each printed line. A `STALL` line means that agent file has not changed for 3 minutes: stop the run and say which agent stalled. This skill is the runner for Claude, Codex, Cursor, and any other CLI.

## Inputs

The user supplies the goal. If it is missing, ask once. The project directory defaults to `.`. The change cap defaults to 3 and never exceeds 4. The mode defaults to `supervised` (three stops). `manual` also stops after every agent.

## Files beside this skill

- `references/stages.md`: owner, inputs, artifact, and exit check per stage, plus when to proceed or escalate. Read it once at the start.
- `references/fan-out.md`: when to run packages in parallel and how to join them.
- `templates/`: one template per artifact. Point each agent at its template by path.
- `scripts/check_artifacts.py`: the exit check. `python3 scripts/check_artifacts.py --dir .chief STAGE [changeN]` prints `ok STAGE` or fail lines.
- `scripts/worktree.sh`: one worktree per package, and the signed merge.
- `scripts/security_gate.sh`: gitleaks over a change's commits.

Below, CHECK, TPL, WT, and GATE mean those paths, written in full in each order.

## Loop

Use a separate agent for each job when the host has one. The QA agent and the Security agent must not be the agent that wrote the code. If you cannot start a second agent, stop and say so.

You direct every handoff. Before an agent starts, give it a short order: its role, the decisions already made, the files it may change, the template path, the check command, and the result that means done. Name input files by path. Do not paste them. Do not send it to find a skill folder, the home folder, or another agent's notes. When it returns, run CHECK for its stage yourself. If the check fails, send one correction to that same agent with only the fail lines. Do not start the next agent on a failed check. When a result file or a GitHub Action can be read, read it now. Do not sleep for a fixed period. If an agent file has not changed for 3 minutes, stop it and tell the user. Print one status line per start and finish, in the format in `stages.md`.

1. Intake. Write `.chief/job.md` from TPL `job.md`. Run CHECK `intake`.
2. Requirements. Run the BA skill. The brief lands in `.chief/brief.md`. CHECK `brief` must pass.
3. Proposal. Write `.chief/proposal.md` for someone who does not know the subject. Use short sentences. Say what the person does, what the computer does, and what is saved. Use the brief's diagram. Stop and ask for approval. Do not split or build until the user approves.
4. Plan. Split the brief into at most the cap packages in `.chief/plan.md` from TPL `plan.md`. One package is one owner, one Engineer, and one commit. Name branches `chief/change0`, `chief/change1`, and so on. List each package's files and `depends_on`. Mark `crosses_boundary` when the change crosses a function, module, or service boundary. Decide `fan_out` with `fan-out.md`. CHECK `plan` must pass. Show that list in plain language and stop again. Do not write code until the user approves it.
5. Design. For each boundary change, run the Architect skill. The ADR lands in `.chief/changeN/shape.md`. A boundary change without a passing CHECK `shape changeN` is not built.
6. Build. Run WT `add changeN BASE` for each package in the current wave, where BASE is trunk or the dependency branch. Run the Engineer skill in each worktree, in parallel when `fan_out` is parallel. Each writes `.chief/changeN/handoff.md` and `.chief/changeN/pr.md`. CHECK `build changeN` must pass.
7. Verify. For each SHA, run QA and Security at the same time, apart from each other. Their files are `.chief/changeN/qa.md` and `.chief/changeN/security.md`. Accept a verdict only when CHECK `verify changeN` passes, it quotes the handoff SHA, and it includes the command that was run.
8. Rework. If either verdict fails, run the Engineer once more on that branch. A new SHA is required. Then run QA and Security again on the new SHA. Do not rework a second time. Escalate instead.
9. Release. Show the user the signed branches and SHAs. Merge only the ones they approve, in dependency order, with WT `merge changeN SHA`. It checks `git rev-parse` and uses `git merge --no-ff`. Then run the project check once on the merged HEAD. Do not push.
10. Write `.chief/release-notes.md` and `.chief/report.md` from their templates. CHECK `release` must pass. Run WT `prune` to remove merged worktrees.
11. Learn. Add at most five lines to `brain/team.md` in the project: what made an agent stall, retry, or need a correction, and the fix. If a lesson can be a check, a test, or a template field instead, propose that change and do not write the line. Keep the file under 40 lines. Agents get it by path only when it bears on their order.
