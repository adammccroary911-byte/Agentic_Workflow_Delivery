# Agentic Workflow Delivery

A Chief desk for shipping one goal. The Chief splits the work and releases the merge. The BA, the Architect, the Engineer, QA, and Security each hand one artifact up. A change merges only after QA and Security have both signed the same commit.

The runnable workflow is [`.grok/workflows/chief.rhai`](.grok/workflows/chief.rhai). In Grok it is `/chief`.

## Seats

| Seat | Owns | Hands up |
|---|---|---|
| Chief | The goal, the split, and the merge decision | The job and the release |
| BA | What is in, what is out, and the checks that prove it | A brief |
| Architect | Call shape, types, and the module that owns the behavior | A short note, and only when a change crosses a boundary |
| Engineer | One change, one worktree, one branch (`chief/c0`, `chief/c1`, …) | A commit SHA |
| QA | Proof that the BA's checks pass on that SHA | A pass or fail with the command and the result |
| Security | Secrets, auth, data exposure, injection, and trust boundaries on that same SHA | A pass or fail with the diff command |

The Chief does not edit code. QA and Security do not share notes. Each verdict has to name the SHA it inspected. A new commit clears the old verdicts. There is one rework round. Green CI does not replace either verdict.

A large goal stays inside a cap of 4 changes (default 3). Anything past the cap is left unscheduled for a later run. That split is the Lead seat: one Engineer per change, not a second planner.

## Flow

```mermaid
flowchart TD
    goal[Goal arrives] --> ba[BA writes the brief]
    ba --> chief[Chief splits it into changes]
    chief --> arch{Crosses a boundary?}
    arch -->|Yes| architect[Architect writes the shape]
    arch -->|No| engineer[Engineer commits on chief/cN]
    architect --> engineer
    engineer --> verify[QA and Security review that SHA]
    verify --> ok{Both signed this SHA?}
    ok -->|No| rework[Engineer reworks once]
    rework --> verify
    ok -->|Yes| gate[Chief asks you to resume]
    gate --> merge[Engineer merges that branch]
```

## Install

Copy the workflow into your user workflows so `/chief` works in every project:

```sh
mkdir -p ~/.grok/workflows
cp .grok/workflows/chief.rhai ~/.grok/workflows/chief.rhai
```

Opening this repo as the workspace also registers `/chief`, because the file lives in `.grok/workflows/`.

## Run

Start Grok in the git repo you want changed, then run `/chief` with:

```json
{
  "goal": "Add a health check to the API",
  "project": ".",
  "max_changes": 3
}
```

`goal` is required. `project` is the only directory the Engineer may edit. `max_changes` is 1 to 4.

The run pauses after QA and Security sign. Resume merges those branches into the current branch. Stop the run to leave them unmerged. The desk does not push.

The report is written to the run scratch file `chief-report.md`.

## What the script refuses

- A brief with no summary.
- A split with no usable change.
- A boundary change whose Architect returned nothing. That change is not built.
- A verdict that omits the SHA, uses a different SHA, or has no evidence.
- A merge when `git rev-parse` on the branch is not the signed SHA.

Worst case is 30 agents: the BA, the Chief, and up to 7 agents per change at the cap of 4.

## Check

The workflow's canned-host smoke check completed one change as signed and unmerged. That check does not spawn live agents, and it does not merge.
