# Agentic Workflow Delivery

A Chief desk you can install in Claude, Grok, Codex, Cursor, or any CLI that reads `SKILL.md` or `AGENTS.md`.

The Chief splits the goal and releases the merge. The BA, the Architect, the Engineer, QA, and Security each hand one artifact up. A change merges only after QA and Security have both signed the same commit.

The seats live in [`skills/`](skills/). The contract is [`skills/chief/references/contract.md`](skills/chief/references/contract.md). Grok also has a runner at [`.grok/workflows/chief.rhai`](.grok/workflows/chief.rhai) that enforces the SHA gate.

## Seats

| Seat | Skill | Hands up |
|---|---|---|
| Chief | `/chief` | The split and the release. No product edits. |
| BA | `/ba` | `.chief/brief.md` |
| Architect | `/architect` | `.chief/cN/shape.md`, and only when a change crosses a boundary |
| Engineer | `/engineer` | `.chief/cN/handoff.md` with the commit SHA on `chief/cN` |
| QA | `/qa` | `.chief/cN/qa.md` for that SHA |
| Security | `/security` | `.chief/cN/security.md` for that SHA |

QA and Security work apart. A verdict counts only when it quotes the SHA it ran. One rework, then stop. The user approves before merge. The desk does not push.

## Install

From a clone:

```sh
git clone git@github.com:adammccroary911-byte/Agentic_Workflow_Delivery.git
cd Agentic_Workflow_Delivery
./install.sh all
```

`./install.sh` takes `claude`, `grok`, `codex`, `cursor`, `agents`, or `all`. It links the skills into that CLI's user skill directory. `agents` is `~/.agents/skills`, the shared location. `grok` also installs the workflow at `~/.grok/workflows/chief.rhai`.

Opening this repo is enough for a CLI that reads project skills. The repo links `skills/` into `.claude/skills`, `.grok/skills`, `.codex/skills`, `.cursor/skills`, and `.agents/skills`. `AGENTS.md` points Codex and other agents at the Chief skill.

Claude, from this repo as a marketplace:

```text
/plugin marketplace add adammccroary911-byte/Agentic_Workflow_Delivery
/plugin install chief-desk@agentic-workflow-delivery
```

Cursor reads `.cursor-plugin/plugin.json`.

## Run

In the git repo you want changed:

- Claude, Codex, or Cursor: `/chief` and the goal.
- Grok: `/chief` with `{ "goal": "Add a health check to the API", "project": ".", "max_changes": 3 }`.

`goal` is required. `project` is the only directory the Engineer may edit. `max_changes` is 1 to 4. The default is 3.

Grok pauses after QA and Security sign. Resume merges those branches. Stop the run to leave them unmerged. Other CLIs ask in the Chief skill before merging.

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

## Check

The Grok workflow's canned-host smoke check completes one change as signed and unmerged. That check does not spawn live agents, and it does not merge.
