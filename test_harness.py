#!/usr/bin/env python3
"""Check the Chief desk rules. No model calls. Exit 1 if any check fails."""

import json
import os
import re
import select
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCRIPT = ROOT / ".grok" / "workflows" / "chief.rhai"
WATCH = ROOT / "scripts" / "agent-watch.py"
INSTALL = ROOT / "install.sh"
AGENTS = ("chief", "ba", "architect", "engineer", "qa", "security")
PHASES = ("Brief", "Propose", "Plan", "Shape", "Build", "Verify", "Rework", "Release")
DOCS = [
    ROOT / "README.md",
    ROOT / "AGENTS.md",
    ROOT / "skills" / "chief" / "SKILL.md",
    ROOT / "skills" / "chief" / "references" / "contract.md",
    ROOT / "skills" / "ba" / "SKILL.md",
    ROOT / "skills" / "architect" / "SKILL.md",
    ROOT / "skills" / "engineer" / "SKILL.md",
    ROOT / "skills" / "qa" / "SKILL.md",
    ROOT / "skills" / "security" / "SKILL.md",
]

failures = []


def check(name, ok, detail=""):
    if ok:
        print("pass " + name)
        return
    print("fail " + name + ((" " + detail) if detail else ""))
    failures.append(name)


def read(path):
    return path.read_text(encoding="utf-8")


def main():
    script = read(SCRIPT)
    docs = "\n".join(read(path) for path in DOCS)

    check(
        "orders name the agent and the task",
        "You are the " in script and "agent. The Chief gave you this " in script,
    )
    check(
        "orders forbid skill, home, and other-agent reads",
        "Do not read skill folders, the home folder, or another agent's notes." in script,
    )
    check(
        "docs do not call the helpers seats",
        re.search(r"\bseats?\b", docs, re.I) is None,
    )
    check("stop 1 is the proposal", "1. Proposal. Resume to approve it." in script)
    check("stop 2 is the work list", "2. Work list. Resume to let the Engineers build" in script)
    check("stop 3 is the release", "3. Release. QA and Security signed" in script)
    check(
        "a missing commit gets one correction",
        "The commit packet is missing. One correction to the same engineer." in script
        and "resume_from: prior" in script,
    )
    check(
        "QA does not start without a commit",
        'w.sha != ""' in script and "QA will not start for it." in script,
    )
    for label, limit in (
        ('report_seat("BA", ba, 360)', "brief 6 minutes"),
        ('report_seat("Plan", plan, 240)', "plan 4 minutes"),
        ('report_panel("Architect", shape_results, 360)', "architect 6 minutes"),
        ('report_panel("Engineer", build_results, 900)', "engineer 15 minutes"),
        ('report_panel("Verify", verify_results, 720)', "QA and Security 12 minutes"),
        ('report_seat("Merge "', "merge 4 minutes"),
    ):
        check("limit " + limit, label in script)
    for cap in ("tool_cap(8)", "tool_cap(12)", "tool_cap(15)", "tool_cap(20)", "tool_cap(25)", "tool_cap(40)"):
        check("tool cap " + cap, cap in script)
    check(
        "docs do not tell the agent to wait two minutes",
        "every 2 minutes" not in docs and "every two minutes" not in docs,
    )

    check_agents()
    check_workflow(script)
    check_install()
    check_chief_instructions(script)
    check_push_runs_harness()
    watch_progress_and_stall()

    if failures:
        print(str(len(failures)) + " failed")
        return 1
    print("all checks passed")
    return 0


def frontmatter(text):
    if not text.startswith("---\n"):
        return ""
    end = text.find("\n---\n", 4)
    if end < 0:
        return ""
    return text[4:end]


def check_agents():
    for name in AGENTS:
        path = ROOT / "skills" / name / "SKILL.md"
        check("agent " + name + " has a skill file", path.is_file())
        if not path.is_file():
            continue
        text = read(path)
        meta = frontmatter(text)
        check("agent " + name + " names itself", re.search(r"^name:\s*" + name + r"\s*$", meta, re.M) is not None)
        description = re.search(r"^description:\s*(>\s*)?(.+)", meta, re.M | re.S)
        check(
            "agent " + name + " has a description",
            description is not None and len(description.group(2).strip()) > 20,
        )
        check("agent " + name + " has instructions", len(text.split("---", 2)[-1].strip()) > 80)
    chief = read(ROOT / "skills" / "chief" / "SKILL.md")
    for name in AGENTS:
        if name == "chief":
            continue
        check("Chief skill names the " + name + " agent", name in chief.lower() or name.capitalize() in chief or name.upper() in chief)


def check_workflow(script):
    check("workflow file is in place", SCRIPT.is_file() and script.startswith("let meta = #{"))
    check("workflow name is chief", 'name: "chief"' in script)
    for phase in PHASES:
        check("workflow phase " + phase, 'title: "' + phase + '"' in script)
    check("workflow orders each agent", all('seat == "' + name + '"' in script for name in AGENTS))
    check("workflow has the three approval stops", script.count("await_user") >= 3)


def check_install():
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        real = home / ".grok" / "skills" / "ba"
        real.mkdir(parents=True)
        (real / "keep.txt").write_text("real", encoding="utf-8")
        env = os.environ.copy()
        env["HOME"] = str(home)
        bad = subprocess.run(
            ["sh", str(INSTALL), "nope"],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
        )
        check("install rejects an unknown name", bad.returncode != 0, bad.stderr.strip())
        good = subprocess.run(
            ["sh", str(INSTALL), "grok"],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
        )
        check("install grok exits 0", good.returncode == 0, good.stderr.strip())
        check(
            "install does not replace a real directory",
            (real / "keep.txt").is_file() and not real.is_symlink(),
        )
        for name in AGENTS:
            link = home / ".grok" / "skills" / name
            if name == "ba":
                continue
            check(
                "install links the " + name + " agent",
                link.is_symlink() and link.resolve() == (ROOT / "skills" / name).resolve(),
                str(link),
            )
        copied = home / ".grok" / "workflows" / "chief.rhai"
        check(
            "install copies the workflow",
            copied.is_file() and copied.read_text(encoding="utf-8") == read(SCRIPT),
        )


def check_chief_instructions(script):
    chief = read(ROOT / "skills" / "chief" / "SKILL.md")
    contract = read(ROOT / "skills" / "chief" / "references" / "contract.md")
    check("Chief reads a finished result immediately", "Read the run status first." in chief)
    check("Chief does not sleep for a fixed period", "Do not sleep for a fixed period" in chief)
    check("Chief tells the watcher which file to read", "scripts/agent-watch.py" in chief)
    check("Chief order names the task", "The Chief gave you this " in script)
    check("contract says the Chief writes the order", "The Chief writes the order for each agent." in contract)
    for name in AGENTS:
        check(
            "Chief order includes the " + name + " agent",
            'seat == "' + name + '"' in script,
        )


def check_push_runs_harness():
    workflow = ROOT / ".github" / "workflows" / "test-harness.yml"
    check("push workflow file is in place", workflow.is_file())
    if not workflow.is_file():
        return
    text = read(workflow)
    check("push event runs the harness", "push:" in text and "python3 test_harness.py" in text)
    check("pull request into main runs the harness", "pull_request:" in text and "main" in text)


def write_run(root, phase, agent_id, quiet_s):
    state_path = root / "session" / "workflows" / "wf" / "state.json"
    state_path.parent.mkdir(parents=True, exist_ok=True)
    agent_dir = root / agent_id
    agent_dir.mkdir(parents=True, exist_ok=True)
    events = agent_dir / "events.jsonl"
    events.write_text("{}\n", encoding="utf-8")
    os.utime(events, (time.time() - quiet_s, time.time() - quiet_s))
    state = {
        "state": {
            "name": "desk-test",
            "status": "active",
            "current_phase": phase,
            "agents": [
                {"state": "running", "label": "engineer:chief/c0", "agent_id": agent_id}
            ],
        }
    }
    state_path.write_text(json.dumps(state), encoding="utf-8")
    return state_path


def run_watch(state_path):
    result = subprocess.run(
        ["python3", str(WATCH), "--once", str(state_path)],
        capture_output=True,
        text=True,
        timeout=10,
    )
    return result.stdout + result.stderr


def watch_progress_and_stall():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        brief = write_run(root / "brief", "Brief", "agent-brief", 1)
        plan = write_run(root / "plan", "Plan", "agent-plan", 1)
        quiet = write_run(root / "quiet", "Build", "agent-quiet", 181)
        brief_out = run_watch(brief)
        plan_out = run_watch(plan)
        quiet_out = run_watch(quiet)
    check("monitor prints the brief phase", "in Brief" in brief_out, brief_out.strip())
    check("monitor prints the plan phase", "in Plan" in plan_out, plan_out.strip())
    check("monitor prints STALL when an agent is quiet", "STALL:" in quiet_out, quiet_out.strip())
    watch_text = read(WATCH)
    check("agent watch does not sleep between looks", "time.sleep" not in watch_text)
    wake_on_change()


def wake_on_change():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        state_path = write_run(root, "Brief", "agent-wake", 1)
        proc = subprocess.Popen(
            ["python3", str(WATCH), str(state_path)],
            stdout=subprocess.PIPE,
            text=True,
        )
        try:
            first = proc.stdout.readline()
            state = json.loads(state_path.read_text(encoding="utf-8"))
            state["state"]["current_phase"] = "Plan"
            state_path.write_text(json.dumps(state), encoding="utf-8")
            ready, _, _ = select.select([proc.stdout], [], [], 2)
            if not ready:
                state_path.write_text(json.dumps(state), encoding="utf-8")
                ready, _, _ = select.select([proc.stdout], [], [], 2)
            second = proc.stdout.readline() if ready else ""
        finally:
            proc.kill()
            proc.wait(timeout=5)
    check("agent watch prints the first phase at once", "in Brief" in first, first.strip())
    check("agent watch wakes when the file changes", "in Plan" in second, second.strip())


if __name__ == "__main__":
    raise SystemExit(main())
