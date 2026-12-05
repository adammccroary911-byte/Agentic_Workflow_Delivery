#!/usr/bin/env python3
"""Print desk progress and stall lines. One line per event."""

import json
import os
import sys
import time

HEARTBEAT_S = 120
STALL_S = 180


def load_state(path):
    with open(path) as handle:
        return json.load(handle)["state"]


def child_dir(state_path, agent_id):
    session_dir = os.path.dirname(os.path.dirname(os.path.dirname(state_path)))
    sessions_root = os.path.dirname(session_dir)
    return os.path.join(sessions_root, agent_id)


def latest_activity(state_path, state):
    newest = 0.0
    running = []
    for agent in state.get("agents") or []:
        if agent.get("state") != "running":
            continue
        label = agent.get("label") or "agent"
        running.append(label)
        folder = child_dir(state_path, agent.get("agent_id") or "")
        for name in ("events.jsonl", "chat_history.jsonl", "updates.jsonl"):
            candidate = os.path.join(folder, name)
            if os.path.isfile(candidate):
                newest = max(newest, os.path.getmtime(candidate))
    return running, newest


def main():
    once = "--once" in sys.argv
    args = [arg for arg in sys.argv[1:] if arg != "--once"]
    if len(args) != 1:
        print("Usage: desk-watch.py [--once] STATE_JSON", flush=True)
        return 2
    path = args[0]
    seen_phase = None
    seen_status = None
    last_beat = 0.0
    stall_sent = False
    while True:
        try:
            state = load_state(path)
        except (OSError, json.JSONDecodeError, KeyError):
            time.sleep(5)
            continue
        now = time.time()
        name = state.get("name") or "desk"
        phase = state.get("current_phase") or "unknown"
        status = state.get("status") or "unknown"
        running, activity = latest_activity(path, state)
        running_agents = ", ".join(running) if running else "none"
        if phase != seen_phase or status != seen_status:
            print(
                "Chief monitor: %s is %s in %s. Running: %s."
                % (name, status, phase, running_agents),
                flush=True,
            )
            seen_phase = phase
            seen_status = status
            last_beat = now
            stall_sent = False
        elif status == "active" and now - last_beat >= HEARTBEAT_S:
            age = "no activity yet" if activity == 0 else "%ss since last activity" % int(now - activity)
            print(
                "Chief monitor: %s still in %s. Running: %s. %s."
                % (name, phase, running_agents, age),
                flush=True,
            )
            last_beat = now
        if status == "active" and running and activity > 0 and now - activity >= STALL_S and not stall_sent:
            print(
                "STALL: Chief stopped the %s agent %s. No change for %ss in %s."
                % (name, running_agents, int(now - activity), phase),
                flush=True,
            )
            stall_sent = True
        if status in ("completed", "succeeded", "failed", "cancelled", "interrupted"):
            print("Chief monitor: %s ended as %s in %s." % (name, status, phase), flush=True)
            return 0
        if once:
            return 0
        time.sleep(30)


if __name__ == "__main__":
    sys.exit(main())
