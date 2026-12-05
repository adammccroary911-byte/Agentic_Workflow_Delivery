# Agentic Workflow Delivery

A Chief desk you can install in Claude, Grok, Codex, Cursor, or any CLI that reads `SKILL.md` or `AGENTS.md`.

The Chief splits the goal and releases the merge. The BA, the Architect, the Engineer, QA, and Security each hand one artifact up. A change merges only after QA and Security have both signed the same commit.

The agents live in [`skills/`](skills/). The contract is [`skills/chief/references/contract.md`](skills/chief/references/contract.md). Grok also has a runner at [`.grok/workflows/chief.rhai`](.grok/workflows/chief.rhai) that enforces the SHA gate.

## Agents

| Agent | Skill | Hands up |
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

The Chief stops three times. Resume to approve. Stop the run to reject.

You also get a progress line when each agent starts and when it finishes. If an agent returns nothing, or runs past its limit, the run stops and says which agent stalled. Resume to continue. Stop the run to end it. Limits are 6 minutes for the brief, 4 for the plan, 6 for an architect note, 15 for an engineer, 12 for QA or Security, and 4 for a merge.

While an agent is still inside its work, the runner cannot speak. `scripts/agent-watch.py` covers that gap. Point it at the run's `state.json`. It prints a line when that file changes. It does not sleep between checks. A `STALL` line means that agent file has not changed for 3 minutes.

`python3 test_harness.py` checks the agents, the workflow, the install script, the monitor, and the Chief's orders. It does not start an agent. Exit 0 means those checks passed. GitHub runs this file on every push and on every pull request into `main`.

1. A short proposal and one flow diagram, before any plan or code.
2. The work list, before any code.
3. The signed commits, before a merge.

Other CLIs follow the same three stops in the Chief skill. The desk does not push.

## Flow

```mermaid
flowchart TD
    goal[You give a goal] --> ba[BA writes what is in and out]
    ba --> proposal[1. Proposal and a flow diagram]
    proposal --> you1{You approve?}
    you1 -->|No| stop1[Desk stops]
    you1 -->|Yes| plan[Chief lists the work]
    plan --> you2{2. You approve the list?}
    you2 -->|No| stop2[Desk stops]
    you2 -->|Yes| order[Chief gives each agent a short order]
    order --> build[That agent does only the order]
    build --> packet{Chief accepts the packet?}
    packet -->|No| once[Same agent gets one correction]
    once --> packet
    packet -->|Yes| check[QA and Security check the same commit]
    check --> you3{3. You approve the merge?}
    you3 -->|No| stop3[Branches stay unmerged]
    you3 -->|Yes| merge[Desk merges. It does not push]
```

## Check

The Grok workflow's canned-host smoke check completes one change as signed and unmerged. That check does not spawn live agents, and it does not merge.
