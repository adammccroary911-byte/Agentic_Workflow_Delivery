# Agentic Workflow Delivery

A Chief team you can install in Claude, Grok, Codex, Cursor, or any CLI that reads `SKILL.md` or `AGENTS.md`. The team is Chief, BA, Architect, Engineer, QA, and Security. The plan takes an engineering problem from intake to release notes: brief, propose, plan, shape, build, verify, and release.

The Chief splits the goal and releases the merge. The BA, the Architect, the Engineer, QA, and Security each hand one short file up. Each file has fixed fields, and a checker decides when a stage is done. A change merges only after QA and Security have both signed the same commit and gitleaks has passed.

The agents live in [`skills/`](skills/). The contract is [`skills/chief/references/contract.md`](skills/chief/references/contract.md). Stages and exit checks are in [`stages.md`](skills/chief/references/stages.md). Parallel work follows [`fan-out.md`](skills/chief/references/fan-out.md). Grok also has a runner at [`.grok/workflows/chief.rhai`](.grok/workflows/chief.rhai) that enforces the SHA gate.

## Quickstart with Claude Code

```sh
git clone git@github.com:adammccroary911-byte/Agentic_Workflow_Delivery.git
cd Agentic_Workflow_Delivery
./install.sh claude
```

Then, in the git repo you want changed:

```sh
cd ~/code/my-project
claude
```

```text
/chief Add a /health endpoint that returns ok, with a test
```

What happens:

1. The Chief writes `.chief/job.md`. The BA writes `.chief/brief.md` with numbered acceptance checks.
2. Stop 1. The Chief shows a plain proposal and one diagram. Say yes to continue.
3. Stop 2. The Chief shows the work packages, their files, and whether they run in parallel. Say yes to build.
4. Each Engineer works in `.worktrees/changeN` on `chief/changeN`, runs the project check, and self-verifies with the checker before handing off.
5. QA and Security check the same SHA, apart from each other. Security runs gitleaks.
6. Stop 3. The Chief lists the signed SHAs. Say yes to merge. The team merges with `--no-ff`, runs the project check once on the result, and writes release notes. It never pushes.

You need git, Python 3.10 or later, and gitleaks on your PATH. Without gitleaks, Security fails closed and the Chief asks you what to do.

Claude, from this repo as a marketplace:

```text
/plugin marketplace add adammccroary911-byte/Agentic_Workflow_Delivery
/plugin install chief-team@agentic-workflow-delivery
```

## Agents

| Agent | Skill | Hands up | Done when |
|---|---|---|---|
| Chief | `/chief` | `job.md`, `plan.md`, `release-notes.md`, `report.md` | checker `intake`, `plan`, `release` |
| BA | `/ba` | `.chief/brief.md` | checker `brief` |
| Architect | `/architect` | `.chief/changeN/shape.md` (ADR), only for a boundary change | checker `shape changeN` |
| Engineer | `/engineer` | commit on `chief/changeN`, `.chief/changeN/handoff.md`, `.chief/changeN/pr.md` | checker `build changeN` |
| QA | `/qa` | `.chief/changeN/qa.md` for that SHA | checker `verify changeN` |
| Security | `/security` | `.chief/changeN/security.md` for that SHA, with gitleaks | checker `verify changeN` |

QA and Security work apart. A verdict counts only when it quotes the SHA it ran. One rework, then escalate. The user approves before merge. The team does not push.

## Install

`./install.sh` takes `claude`, `grok`, `codex`, `cursor`, `agents`, or `all`. It links the skills into that CLI's user skill directory. `agents` is `~/.agents/skills`, the shared location. `grok` also installs the workflow at `~/.grok/workflows/chief.rhai`.

Opening this repo is enough for a CLI that reads project skills. The repo links `skills/` into `.claude/skills`, `.grok/skills`, `.codex/skills`, `.cursor/skills`, and `.agents/skills`. `AGENTS.md` points Codex and other agents at the Chief skill. Cursor reads `.cursor-plugin/plugin.json`.

## Run

- Claude, Codex, or Cursor: `/chief` and the goal.
- Grok: `/chief` with `{ "goal": "Add a health check to the API", "project": ".", "max_changes": 3 }`.

`goal` is required. `project` is the only directory the Engineer may edit. `max_changes` is 1 to 4. The default is 3.

The Chief stops three times. Resume to approve. Stop the run to reject.

You get a status line when each agent starts and finishes. If an agent returns nothing, or runs past its limit, the run stops and says which agent stalled. Limits are 6 minutes for the brief, 4 for the plan, 6 for an architect note, 15 for an engineer, 12 for QA or Security, and 4 for a merge.

While an agent is still inside its work, the Grok runner cannot speak. `scripts/agent-watch.py STATE_JSON` covers that gap. It prints a line when the run file changes and a `STALL` line when the running agent has been quiet for 3 minutes. On Linux it blocks on inotify. On macOS and elsewhere it checks once per second.

## Flow

```mermaid
flowchart TD
    goal[You give a goal] --> intake[Chief writes the problem brief]
    intake --> ba[BA writes checks AC-1, AC-2, ...]
    ba --> proposal[1. Proposal and a flow diagram]
    proposal --> you1{You approve?}
    you1 -->|No| stop1[Team stops]
    you1 -->|Yes| plan[Chief lists packages, files, and depends_on]
    plan --> you2{2. You approve the list?}
    you2 -->|No| stop2[Team stops]
    you2 -->|Yes| shape[Architect ADR for boundary changes]
    shape --> build[Engineers build each wave in its own worktree]
    build --> self[Each agent self-verifies with the checker]
    self --> check[QA and Security check the same commit, gitleaks included]
    check -->|fail| rework[One rework, then escalate]
    rework --> check
    check -->|pass| you3{3. You approve the merge?}
    you3 -->|No| stop3[Branches stay unmerged]
    you3 -->|Yes| merge[Merge in dependency order, check merged HEAD]
    merge --> notes[Release notes and report. No push]
```

## Worked example

[`examples/guessing-game/`](examples/guessing-game/) is one full run with every artifact. Check it with:

```sh
python3 skills/chief/scripts/check_artifacts.py --dir examples/guessing-game/chief-run all
```

## Tests and CI

`python3 test_harness.py` runs the behaviour checks. It does not call a model. It runs the Grok workflow against a scripted host in three scenarios, runs the checker on the worked example and on fifteen broken copies of it, drives the worktree and security scripts in throwaway git repos, installs into a temp home, and drives the watcher. Build the workflow runner once with `cargo build --release --manifest-path tools/rhai-smoke/Cargo.toml`.

| Pipeline | Runs on | Jobs |
|---|---|---|
| [`feature.yml`](.github/workflows/feature.yml) | push to any branch but main, PR into main | gitleaks on commits not on main, harness, Podman build and harness in the image |
| [`main.yml`](.github/workflows/main.yml) | push to main, manual | gitleaks on the full history, harness, Podman build and harness in the image |

Both use a read-only token, no secrets, actions pinned to a full SHA, and checksum-verified tool downloads. Nothing is pushed to a registry.

Locally:

```sh
podman build -t localhost/chief-team:test -f Containerfile .
podman run --rm --network none localhost/chief-team:test
```

## Credits

The run loop, worktree fan-out, stall monitor, and lesson memory adapt ideas from [noodle](https://github.com/poteto/noodle) and [brainmaxxing](https://github.com/poteto/brainmaxxing) by Lauren Tan, both MIT. See [NOTICE](NOTICE).
