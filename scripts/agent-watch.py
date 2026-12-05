#!/usr/bin/env python3
"""Print a line when an agent run changes. One line per event.

The agent does not sleep between polls. It reads the state file, then waits
until that file or an agent log changes. A 3 minute silence is a stall.
"""

import json
import os
import select
import sys
import time

STALL_S = 180
_IN_CLOSE_WRITE = 0x00000008
_IN_CREATE = 0x00000100
_IN_DELETE = 0x00000200
_IN_MODIFY = 0x00000002
_IN_MOVED_TO = 0x00000080
_WATCH_MASK = _IN_MODIFY | _IN_CLOSE_WRITE | _IN_CREATE | _IN_DELETE | _IN_MOVED_TO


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


def watch_dirs(state_path, state):
    dirs = set()
    state_dir = os.path.dirname(state_path)
    dirs.add(state_dir if os.path.isdir(state_dir) else os.path.dirname(state_dir))
    for agent in state.get("agents") or []:
        if agent.get("state") != "running":
            continue
        folder = child_dir(state_path, agent.get("agent_id") or "")
        if os.path.isdir(folder):
            dirs.add(folder)
    return [item for item in dirs if item and os.path.isdir(item)]


def wait_for_change(dirs, timeout_s):
    """Block until one watched directory changes, or until timeout_s."""
    import ctypes
    libc = ctypes.CDLL(None, use_errno=True)
    libc.inotify_init1.argtypes = [ctypes.c_int]
    libc.inotify_init1.restype = ctypes.c_int
    libc.inotify_add_watch.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_uint32]
    libc.inotify_add_watch.restype = ctypes.c_int
    fd = libc.inotify_init1(0x80000)
    if fd < 0:
        raise OSError("inotify_init1 failed")
    try:
        for directory in dirs:
            watch = libc.inotify_add_watch(fd, directory.encode(), _WATCH_MASK)
            if watch < 0:
                raise OSError("inotify_add_watch failed for " + directory)
        ready, _, _ = select.select([fd], [], [], timeout_s)
        if not ready:
            return False
        os.read(fd, 4096)
        return True
    finally:
        os.close(fd)


def report(name, status, phase, running_agents):
    print(
        "Chief monitor: %s is %s in %s. Running: %s."
        % (name, status, phase, running_agents),
        flush=True,
    )


def main():
    once = "--once" in sys.argv
    args = [arg for arg in sys.argv[1:] if arg != "--once"]
    if len(args) != 1:
        print("Usage: agent-watch.py [--once] STATE_JSON", flush=True)
        return 2
    path = args[0]
    seen_phase = None
    seen_status = None
    stall_sent = False
    while True:
        try:
            state = load_state(path)
        except (OSError, json.JSONDecodeError, KeyError):
            if once:
                print("Chief monitor: state file is not ready.", flush=True)
                return 1
            parent = os.path.dirname(path) or "."
            wait_for_change([parent if os.path.isdir(parent) else "."], STALL_S)
            continue
        name = state.get("name") or "run"
        phase = state.get("current_phase") or "unknown"
        status = state.get("status") or "unknown"
        running, activity = latest_activity(path, state)
        running_agents = ", ".join(running) if running else "none"
        changed = phase != seen_phase or status != seen_status
        if changed:
            report(name, status, phase, running_agents)
            seen_phase = phase
            seen_status = status
            stall_sent = False
        quiet_for = time.time() - activity if activity else 0
        if status == "active" and running and activity and quiet_for >= STALL_S and not stall_sent:
            print(
                "STALL: agent %s had no change for %ss in %s."
                % (running_agents, int(quiet_for), phase),
                flush=True,
            )
            stall_sent = True
        if status in ("completed", "succeeded", "failed", "cancelled", "interrupted"):
            if not changed:
                print("Chief monitor: %s ended as %s in %s." % (name, status, phase), flush=True)
            return 0
        if once:
            return 0
        wait_for_change(watch_dirs(path, state), STALL_S)


if __name__ == "__main__":
    sys.exit(main())
