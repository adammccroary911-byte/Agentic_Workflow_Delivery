#!/usr/bin/env python3
"""Print Chief run progress when the run file changes, and STALL when an agent goes quiet.

Usage: agent-watch.py [--once] [--stall SECONDS] STATE_JSON

STATE_JSON is the Grok run's state.json. The watcher prints one line when the
phase or status changes, one STALL line when every running agent's log has been
quiet for the stall limit (default 180 s), and exits when the run ends.

On Linux it blocks on inotify, using one descriptor for the whole run, so a
change between two reads is never missed. Elsewhere it compares file mtimes once
per second. It never sleeps for a fixed period before reading the state.
"""

from __future__ import annotations

import json
import os
import select
import sys
import time

STALL_S = 180
ENDED = ("completed", "succeeded", "failed", "cancelled", "interrupted")
LOGS = ("events.jsonl", "chat_history.jsonl", "updates.jsonl")


def load_state(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)["state"]


def child_dir(state_path, agent_id):
    """Agent folders sit beside the session folder: SESSIONS/<agent_id>."""
    session_dir = os.path.dirname(os.path.dirname(os.path.dirname(state_path)))
    return os.path.join(os.path.dirname(session_dir), agent_id)


def running_agents(state_path, state):
    out = []
    for agent in state.get("agents") or []:
        if agent.get("state") == "running":
            out.append((agent.get("label") or "agent", child_dir(state_path, agent.get("agent_id") or "")))
    return out


def latest_activity(agents):
    newest = 0.0
    for _, folder in agents:
        for name in LOGS:
            candidate = os.path.join(folder, name)
            if os.path.isfile(candidate):
                newest = max(newest, os.path.getmtime(candidate))
    return newest


class Inotify:
    """One inotify descriptor for the life of the watcher."""

    MASK = 0x2 | 0x8 | 0x80 | 0x100 | 0x200  # MODIFY CLOSE_WRITE MOVED_TO CREATE DELETE

    def __init__(self):
        import ctypes

        libc = ctypes.CDLL(None, use_errno=True)
        libc.inotify_init1.argtypes = [ctypes.c_int]
        libc.inotify_add_watch.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_uint32]
        self.libc = libc
        self.fd = libc.inotify_init1(0x80000 | 0x800)  # CLOEXEC | NONBLOCK
        if self.fd < 0:
            raise OSError("inotify_init1 failed")
        self.watched = set()

    def watch(self, dirs):
        for directory in dirs:
            if directory in self.watched or not os.path.isdir(directory):
                continue
            if self.libc.inotify_add_watch(self.fd, directory.encode(), self.MASK) >= 0:
                self.watched.add(directory)

    def wait(self, timeout_s):
        ready, _, _ = select.select([self.fd], [], [], max(timeout_s, 0))
        if ready:
            try:
                while os.read(self.fd, 65536):
                    pass
            except BlockingIOError:
                pass
        return bool(ready)


class Poller:
    """Portable fallback: look at mtimes once per second."""

    def __init__(self):
        self.dirs = set()
        self.seen = None

    def watch(self, dirs):
        self.dirs.update(d for d in dirs if os.path.isdir(d))

    def snapshot(self):
        stamp = []
        for directory in sorted(self.dirs):
            try:
                for name in os.listdir(directory):
                    path = os.path.join(directory, name)
                    stamp.append((path, os.path.getmtime(path)))
            except OSError:
                pass
        return stamp

    def wait(self, timeout_s):
        deadline = time.monotonic() + max(timeout_s, 0)
        if self.seen is None:
            self.seen = self.snapshot()
        while True:
            now = self.snapshot()
            if now != self.seen:
                self.seen = now
                return True
            left = deadline - time.monotonic()
            if left <= 0:
                return False
            select.select([], [], [], min(1.0, left))


def make_watcher():
    if sys.platform.startswith("linux") and not os.environ.get("AGENT_WATCH_POLL"):
        try:
            return Inotify()
        except (OSError, AttributeError):
            pass
    return Poller()


def report(name, status, phase, agents):
    labels = ", ".join(label for label, _ in agents) or "none"
    print("Chief monitor: %s is %s in %s. Running: %s." % (name, status, phase, labels), flush=True)


def main(argv):
    once = "--once" in argv
    args = [a for a in argv if a != "--once"]
    stall_s = STALL_S
    if len(args) >= 2 and args[0] == "--stall":
        stall_s = int(args[1])
        args = args[2:]
    if len(args) != 1:
        print("Usage: agent-watch.py [--once] [--stall SECONDS] STATE_JSON", flush=True)
        return 2
    path = args[0]
    watcher = make_watcher()
    state_dir = os.path.dirname(path) or "."
    # Watch before the first read, so a write between read and wait still wakes us.
    watcher.watch([state_dir if os.path.isdir(state_dir) else os.path.dirname(state_dir) or "."])
    seen = None
    stall_sent = False
    while True:
        try:
            state = load_state(path)
        except (OSError, ValueError, KeyError, TypeError):
            if once:
                print("Chief monitor: state file is not ready.", flush=True)
                return 1
            watcher.watch([state_dir])
            watcher.wait(stall_s)
            continue
        name = state.get("name") or "run"
        phase = state.get("current_phase") or "unknown"
        status = state.get("status") or "unknown"
        agents = running_agents(path, state)
        watcher.watch([folder for _, folder in agents])
        if (phase, status) != seen:
            report(name, status, phase, agents)
            seen = (phase, status)
            stall_sent = False
        activity = latest_activity(agents)
        quiet_for = time.time() - activity if activity else 0
        if status == "active" and agents and activity and quiet_for >= stall_s and not stall_sent:
            labels = ", ".join(label for label, _ in agents)
            print("STALL: agent %s had no change for %ss in %s." % (labels, int(quiet_for), phase), flush=True)
            stall_sent = True
        if status in ENDED:
            print("Chief monitor: %s ended as %s in %s." % (name, status, phase), flush=True)
            return 0
        if once:
            return 0
        # Wake on a change, or when the quiet agent would cross the stall limit.
        timeout = stall_s if not activity or stall_sent else max(1, stall_s - quiet_for)
        watcher.wait(timeout)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
