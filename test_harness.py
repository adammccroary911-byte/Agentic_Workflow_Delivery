#!/usr/bin/env python3
"""Behaviour checks for the Chief team. No model calls. Exit 1 if any check fails.

Runs the Grok workflow against a scripted host, the artifact checker against a
worked example and deliberate mutations, the worktree and security scripts in
throwaway git repos, the installer, the run watcher, and the CI files.

Optional tools are required when their env flag is set (CI sets them):
REQUIRE_RHAI_SMOKE, REQUIRE_GITLEAKS, REQUIRE_ACTIONLINT.
"""

from __future__ import annotations

import json
import os
import re
import select
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CHIEF = ROOT / "skills" / "chief"
SCRIPT = ROOT / ".grok" / "workflows" / "chief.rhai"
WATCH = ROOT / "scripts" / "agent-watch.py"
INSTALL = ROOT / "install.sh"
CHECK = CHIEF / "scripts" / "check_artifacts.py"
WORKTREE = CHIEF / "scripts" / "worktree.sh"
GATE = CHIEF / "scripts" / "security_gate.sh"
EXAMPLE = ROOT / "examples" / "guessing-game" / "chief-run"
AGENTS = ("chief", "ba", "architect", "engineer", "qa", "security")
TEMPLATES = ("job", "brief", "plan", "shape", "handoff", "pr", "qa", "security", "release-notes", "report")

failures: list[str] = []
skips: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    if ok:
        print("pass " + name)
        return
    print("fail " + name + ((": " + detail.strip()[:300]) if detail else ""))
    failures.append(name)


def skip(name: str, flag: str) -> None:
    if os.environ.get(flag):
        check(name, False, flag + " is set but the tool is missing")
    else:
        print("skip " + name)
        skips.append(name)


def run(cmd, cwd=None, env=None, timeout=60):
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)


def git(repo, *args):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    return run(["git", *args], cwd=repo, env=env)


def frontmatter(text: str) -> str:
    if not text.startswith("---\n"):
        return ""
    end = text.find("\n---\n", 4)
    return text[4:end] if end > 0 else ""


# ---------------------------------------------------------------- skills and docs

def check_skills() -> None:
    for name in AGENTS:
        path = ROOT / "skills" / name / "SKILL.md"
        if not path.is_file():
            check("agent " + name + " has a skill file", False)
            continue
        text = path.read_text(encoding="utf-8")
        meta = frontmatter(text)
        check("agent " + name + " names itself", re.search(r"^name:\s*" + name + r"\s*$", meta, re.M) is not None)
        desc = re.search(r"^description:\s*(>\s*)?(.+)", meta, re.M | re.S)
        check("agent " + name + " has a description", desc is not None and len(desc.group(2).strip()) > 20)
        if name in ("ba", "architect", "engineer", "qa", "security"):
            check("agent " + name + " has a definition of done or self-verify",
                  "## Definition of done" in text or "## Self-verify" in text)
            check("agent " + name + " runs the checker", "check_artifacts.py" in text or "security_gate.sh" in text)
    chief = (CHIEF / "SKILL.md").read_text(encoding="utf-8")
    for name in AGENTS[1:]:
        check("Chief skill names the " + name + " agent", name in chief.lower())
    for rel in ("references/contract.md", "references/stages.md", "references/fan-out.md",
                "scripts/check_artifacts.py", "scripts/worktree.sh", "scripts/security_gate.sh"):
        check("Chief ships " + rel, (CHIEF / rel).is_file())
    for name in TEMPLATES:
        check("template " + name, (CHIEF / "templates" / (name + ".md")).is_file())


def markdown_files():
    skip_dirs = {".git", "tools", ".worktrees", ".chief"}
    for path in ROOT.rglob("*.md"):
        if not any(part in skip_dirs for part in path.relative_to(ROOT).parts):
            yield path


def check_docs() -> None:
    bold, seats, links = [], [], []
    for path in markdown_files():
        rel = str(path.relative_to(ROOT))
        in_code = False
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("```"):
                in_code = not in_code
                continue
            if in_code:
                continue
            if "**" in line and not line.lstrip().startswith("#"):
                bold.append(rel)
            if re.search(r"\bseats?\b", line, re.I):
                seats.append(rel)
            for target in re.findall(r"\]\(([^)#:\s]+)(?:#[^)]*)?\)", line):
                if not (path.parent / target).exists():
                    links.append(rel + " -> " + target)
    check("docs have no bold in body text", not bold, ", ".join(sorted(set(bold))))
    check("docs do not call the agents seats", not seats, ", ".join(sorted(set(seats))))
    check("docs links resolve", not links, ", ".join(links))


# ---------------------------------------------------------------- workflow smoke run

def rhai_smoke_binary():
    env = os.environ.get("RHAI_SMOKE")
    if env and Path(env).is_file():
        return env
    built = ROOT / "tools" / "rhai-smoke" / "target" / "release" / "rhai-smoke"
    return str(built) if built.is_file() else None


def check_workflow() -> None:
    binary = rhai_smoke_binary()
    if binary is None:
        skip("workflow smoke run (build tools/rhai-smoke)", "REQUIRE_RHAI_SMOKE")
        return
    for scenario in ("parse", "canned", "live", "gitleaks-missing"):
        out = run([binary, scenario, str(SCRIPT)], timeout=60)
        check("workflow scenario " + scenario, out.returncode == 0 and "PASS" in out.stdout, out.stdout + out.stderr)


# ---------------------------------------------------------------- artifact checker

def checker(directory: Path, *args: str):
    return run([sys.executable, str(CHECK), "--dir", str(directory), *args])


MUTATIONS = [
    # (name, file, old, new, expected fail text)
    ("qa sha differs", "c0/qa.md", "sha: a0c1", "sha: ffff", "qa.md: sha differs"),
    ("qa misses an AC row", "c0/qa.md", "| AC-3 | tests/test_api.py::test_letter_rejected | pass |\n", "", "AC-3 has no test row"),
    ("qa pass with a failed row", "c0/qa.md", "test_win | pass", "test_win | fail", "verdict pass but AC-2"),
    ("security pass without gitleaks", "c1/security.md", "gitleaks: pass", "gitleaks: missing", "needs gitleaks: pass"),
    ("brief is happy path only", "brief.md", ["[error]", "[persist]", "[run]"], "[happy]", "every check is happy path"),
    ("acceptance line has no arrow", "brief.md", "-> status won", "status won", "acceptance line not"),
    ("file shared without depends_on", "plan.md", "| c1 | Containerfile | engineer | Containerfile, .dockerignore | c0 |",
     "| c1 | Containerfile | engineer | Containerfile, app.py | - |", "app.py is in c0 and c1"),
    ("dependency cycle", "plan.md", "| c0 | Game, store, page, and tests | engineer | game.py, store.py, app.py, static/index.html, requirements.txt, start_game.sh, tests/test_game.py, tests/test_api.py | - |",
     "| c0 | Game, store, page, and tests | engineer | game.py, store.py, app.py, static/index.html, requirements.txt, start_game.sh, tests/test_game.py, tests/test_api.py | c2 |", "cycle"),
    ("AC not covered by a package", "plan.md", "| AC-6 |", "| AC-1 |", "not covered: AC-6"),
    ("handoff edits outside its package", "c1/handoff.md", "files: Containerfile, .dockerignore", "files: Containerfile, app.py", "outside the package"),
    ("short sha in handoff", "c2/handoff.md", "sha: c2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0e1", "sha: c2e3f4a", "not a full 40-char sha"),
    ("self verify failed", "c0/handoff.md", "self_verify: pass", "self_verify: fail", "self_verify is not pass"),
    ("placeholder left", "c0/pr.md", "low: new project, no callers.", "TODO", "placeholder TODO"),
    ("release notes miss a sha", "release-notes.md", "(feature/c1-containerfile at b1d2e3f)", "(feature/c1-containerfile)", "no mention of c1"),
    ("ADR without a decision", "c0/shape.md", "`game.judge` takes a Game and the raw text and returns a verdict. It never saves. `app.py` saves only on Accepted, through `store.GameStore.put_game` and `put_guess`.\n", "", "section decision is empty"),
]


def check_checker() -> None:
    out = checker(EXAMPLE, "all")
    check("worked example passes every stage", out.returncode == 0 and "ok all" in out.stdout, out.stdout)
    out = checker(CHIEF / "templates", "all")
    check("unfilled templates fail on placeholders", out.returncode == 1 and "placeholder" in out.stdout)
    out = checker(EXAMPLE, "build")
    check("checker needs a change id for build", out.returncode == 2)
    for name, rel, old, new, expect in MUTATIONS:
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "run"
            shutil.copytree(EXAMPLE, copy)
            target = copy / rel
            text = target.read_text(encoding="utf-8")
            olds = old if isinstance(old, list) else [old]
            if not all(o in text for o in olds):
                check("mutation " + name + " applies", False, str(old))
                continue
            for o in olds:
                text = text.replace(o, new) if isinstance(old, list) else text.replace(o, new, 1)
            target.write_text(text, encoding="utf-8")
            out = checker(copy, "all")
            ok = out.returncode == 1 and (expect is None or expect in out.stdout)
            check("checker catches: " + name, ok, out.stdout)
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "run"
        shutil.copytree(EXAMPLE, copy)
        plan = copy / "plan.md"
        text = plan.read_text(encoding="utf-8")
        text = text.replace("| ci-pipelines |", "| containerfile |")
        plan.write_text(text, encoding="utf-8")
        out = checker(copy, "plan")
        check("checker catches a duplicate slug",
              out.returncode == 1 and "c2 duplicates slug containerfile" in out.stdout, out.stdout)


# ---------------------------------------------------------------- worktree and gates

def new_repo(tmp: str) -> Path:
    repo = Path(tmp) / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    (repo / "a.txt").write_text("one\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "init")
    return repo


def wt(repo: Path, *args: str):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    return run(["sh", str(WORKTREE), *args], cwd=repo, env=env)


def check_worktree() -> None:
    slug = "health-check"
    branch = "feature/c0-" + slug
    with tempfile.TemporaryDirectory() as tmp:
        repo = new_repo(tmp)
        out = wt(repo, "add", "c0", slug)
        check("worktree add creates " + branch,
              out.returncode == 0 and (repo / ".worktrees" / "c0").is_dir()
              and git(repo, "rev-parse", "-q", "--verify", "refs/heads/" + branch).returncode == 0,
              out.stdout + out.stderr)
        check("worktree folder is ignored, not committed", git(repo, "status", "--porcelain").stdout.strip() == "")
        for bad in ("Health", "has space", "a/b", "..", "x" * 31, "", "-leading"):
            out = wt(repo, "add", "c9", bad)
            check("worktree rejects slug " + repr(bad), out.returncode != 0, out.stderr)
        (repo / ".worktrees" / "c0" / "b.txt").write_text("two\n")
        git(repo / ".worktrees" / "c0", "add", ".")
        git(repo / ".worktrees" / "c0", "commit", "-qm", "c0")
        signed = git(repo, "rev-parse", branch).stdout.strip()
        trunk = git(repo, "rev-parse", "HEAD").stdout.strip()
        out = wt(repo, "merge", "c0", trunk)
        check("merge refuses a sha that was not signed", out.returncode != 0
              and git(repo, "rev-parse", "HEAD").stdout.strip() == trunk, out.stderr)
        out = wt(repo, "merge", "c0", signed)
        parents = git(repo, "rev-list", "--parents", "-n1", "HEAD").stdout.split()
        check("merge uses --no-ff on the signed sha", out.returncode == 0 and len(parents) == 3 and signed in parents, out.stderr)
        git(repo, "worktree", "add", "-q", "-b", "stray", str(repo / ".worktrees" / "cache"), "HEAD")
        listed = wt(repo, "list")
        check("list ignores .worktrees/cache",
              listed.returncode == 0 and "cache" not in listed.stdout and "c0" in listed.stdout, listed.stdout)
        out = wt(repo, "prune")
        check("prune removes a merged worktree and keeps the branch",
              not (repo / ".worktrees" / "c0").exists() and (repo / ".worktrees" / "cache").is_dir()
              and git(repo, "rev-parse", "-q", "--verify", "refs/heads/" + branch).returncode == 0,
              out.stdout + out.stderr)
        check("prune ignores .worktrees/cache", "cache" not in out.stdout, out.stdout)
        # conflict: two packages edit the same line
        wt(repo, "add", "c1", "page-style")
        (repo / ".worktrees" / "c1" / "a.txt").write_text("c1\n")
        git(repo / ".worktrees" / "c1", "commit", "-qam", "c1")
        (repo / "a.txt").write_text("trunk\n")
        git(repo, "commit", "-qam", "trunk edit")
        before = git(repo, "rev-parse", "HEAD").stdout.strip()
        out = wt(repo, "merge", "c1", git(repo, "rev-parse", "feature/c1-page-style").stdout.strip())
        check("conflicting merge aborts and leaves trunk unchanged",
              out.returncode != 0 and "conflict" in out.stderr
              and git(repo, "rev-parse", "HEAD").stdout.strip() == before
              and git(repo, "status", "--porcelain").stdout.strip() == "", out.stderr)
        out = wt(repo, "add", "../x", slug)
        check("worktree rejects a bad package id", out.returncode != 0)

    with tempfile.TemporaryDirectory() as tmp:
        repo = new_repo(tmp)
        wt(repo, "add", "c0", slug)
        (repo / ".worktrees" / "c0" / "b.txt").write_text("two\n")
        git(repo / ".worktrees" / "c0", "add", ".")
        git(repo / ".worktrees" / "c0", "commit", "-qm", "c0")
        signed = git(repo, "rev-parse", "refs/heads/" + branch).stdout.strip()
        trunk = git(repo, "rev-parse", "HEAD").stdout.strip()
        out = wt(repo, "merge", "c0", branch)
        check("merge rejects a branch name as the sha",
              out.returncode != 0 and git(repo, "rev-parse", "HEAD").stdout.strip() == trunk, out.stderr)
        out = wt(repo, "merge", "c0", "refs/tags/" + branch)
        check("merge rejects a tag name as the sha",
              out.returncode != 0 and git(repo, "rev-parse", "HEAD").stdout.strip() == trunk, out.stderr)
        (repo / "evil.txt").write_text("tag\n")
        git(repo, "add", "evil.txt")
        git(repo, "commit", "-qm", "tag target")
        tag_sha = git(repo, "rev-parse", "HEAD").stdout.strip()
        git(repo, "tag", branch)
        out = wt(repo, "merge", "c0", signed)
        parents = git(repo, "rev-list", "--parents", "-n1", "HEAD").stdout.split()
        check("merge uses the signed commit when a same-named tag exists",
              out.returncode == 0 and len(parents) == 3 and signed in parents and tag_sha in parents,
              out.stdout + out.stderr)
        check("same-named tag was not treated as the sha",
              git(repo, "merge-base", "--is-ancestor", signed, "HEAD").returncode == 0
              and (repo / "evil.txt").is_file() and (repo / "b.txt").is_file())


def gitleaks_binary():
    found = os.environ.get("GITLEAKS") or shutil.which("gitleaks")
    if not found and Path("/home/box/.local/gl/gitleaks").is_file():
        found = "/home/box/.local/gl/gitleaks"
    return found


def check_security_gate() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        repo = new_repo(tmp)
        base = git(repo, "rev-parse", "HEAD").stdout.strip()
        env = dict(os.environ, GITLEAKS="/nonexistent/gitleaks")
        out = run(["sh", str(GATE), base, "HEAD", str(repo)], env=env)
        check("security gate rejects a symbolic sha", out.returncode != 0 and "gitleaks: pass" not in out.stdout, out.stdout + out.stderr)

        bad = "deadbeef" + "0" * 32
        out = run(["sh", str(GATE), base, bad, str(repo)], env=env)
        check("security gate fails a typo'd sha", out.returncode != 0 and "gitleaks: pass" not in out.stdout, out.stdout + out.stderr)
        out = run(["sh", str(GATE), bad, base, str(repo)], env=env)
        check("security gate fails a typo'd base", out.returncode != 0 and "gitleaks: pass" not in out.stdout, out.stdout + out.stderr)

        out = run(["sh", str(GATE), base, base, str(repo)], env=env)
        check("security gate fails an empty range", out.returncode != 0 and "gitleaks: pass" not in out.stdout, out.stdout + out.stderr)

        empty = Path(tmp) / "not-a-repo"
        empty.mkdir()
        out = run(["sh", str(GATE), base, "a" * 40, str(empty)], env=env)
        check("security gate fails a non-git directory", out.returncode != 0 and "gitleaks: pass" not in out.stdout, out.stdout + out.stderr)

        (repo / "clean.py").write_text("print('hello')\n")
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "clean")
        clean = git(repo, "rev-parse", "HEAD").stdout.strip()
        spoof = dict(os.environ, GITLEAKS="/bin/true")
        out = run(["sh", str(GATE), base, clean, str(repo)], env=spoof)
        check("security gate rejects GITLEAKS=/bin/true", out.returncode != 0 and "gitleaks: pass" not in out.stdout, out.stdout + out.stderr)

        env = dict(os.environ, GITLEAKS="/nonexistent/gitleaks")
        out = run(["sh", str(GATE), base, clean, str(repo)], env=env)
        check("security gate escalates when gitleaks is missing", out.returncode == 3 and "gitleaks: missing" in out.stdout)
        binary = gitleaks_binary()
        if not binary:
            skip("security gate with gitleaks", "REQUIRE_GITLEAKS")
            return
        env = dict(os.environ, GITLEAKS=binary)
        out = run(["sh", str(GATE), base, clean, str(repo)], env=env)
        check("security gate passes a clean change", out.returncode == 0 and out.stdout.startswith("gitleaks: pass"), out.stdout)
        # A fake key built at run time, so this file never holds one.
        fake = "".join(["AKIA", "QZ7X", "MBW2", "R5TK", "D4HJ"])
        secret = "".join(["wJalrXUtnFEMI", "/K7MDENG/bPxRfiCY", "EXAMPLEKEY"])
        (repo / "settings.py").write_text("aws_access_key_id = '%s'\naws_secret_access_key = '%s'\n" % (fake, secret))
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "oops")
        oops = git(repo, "rev-parse", "HEAD").stdout.strip()
        out = run(["sh", str(GATE), base, oops, str(repo)], env=env)
        check("security gate fails a change with a key", out.returncode == 1 and out.stdout.startswith("gitleaks: fail")
              and "settings.py" in out.stdout, out.stdout)
        check("security gate never prints the secret", fake not in out.stdout and secret not in out.stdout
              and fake not in out.stderr and secret not in out.stderr)


# ---------------------------------------------------------------- install

def check_install() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp) / "home"
        real = home / ".grok" / "skills" / "ba"
        real.mkdir(parents=True)
        (real / "keep.txt").write_text("real", encoding="utf-8")
        env = dict(os.environ, HOME=str(home))
        bad = run(["sh", str(INSTALL), "nope"], cwd=ROOT, env=env)
        check("install rejects an unknown name", bad.returncode != 0)
        good = run(["sh", str(INSTALL), "grok"], cwd=ROOT, env=env)
        check("install grok exits 0", good.returncode == 0, good.stderr)
        check("install does not replace a real directory", (real / "keep.txt").is_file() and not real.is_symlink())
        for name in AGENTS:
            if name == "ba":
                continue
            link = home / ".grok" / "skills" / name
            check("install links the " + name + " agent",
                  link.is_symlink() and link.resolve() == (ROOT / "skills" / name).resolve())
        copied = home / ".grok" / "workflows" / "chief.rhai"
        check("install copies the workflow", copied.is_file() and copied.read_text() == SCRIPT.read_text())
        check("installed Chief can reach its checker", (home / ".grok" / "skills" / "chief" / "scripts" / "check_artifacts.py").is_file())


# ---------------------------------------------------------------- run watcher

def write_run(root: Path, phase: str, quiet_s: int, status: str = "active") -> Path:
    state_path = root / "session" / "workflows" / "wf" / "state.json"
    state_path.parent.mkdir(parents=True, exist_ok=True)
    agent_dir = root / "agent-1"
    agent_dir.mkdir(parents=True, exist_ok=True)
    events = agent_dir / "events.jsonl"
    events.write_text("{}\n", encoding="utf-8")
    stamp = time.time() - quiet_s
    os.utime(events, (stamp, stamp))
    state = {"state": {"name": "team-test", "status": status, "current_phase": phase,
                       "agents": [{"state": "running", "label": "engineer:feature/c0-health-route", "agent_id": "agent-1"}]}}
    state_path.write_text(json.dumps(state), encoding="utf-8")
    return state_path


def read_line(proc, timeout_s: float) -> str:
    ready, _, _ = select.select([proc.stdout], [], [], timeout_s)
    return proc.stdout.readline() if ready else ""


def check_watch() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        out = run([sys.executable, str(WATCH), "--once", str(write_run(root / "a", "Brief", 1))])
        check("watcher prints the phase", "in Brief" in out.stdout, out.stdout + out.stderr)
        out = run([sys.executable, str(WATCH), "--once", str(write_run(root / "b", "Build", 181))])
        check("watcher prints STALL after 3 quiet minutes", "STALL:" in out.stdout, out.stdout)
        out = run([sys.executable, str(WATCH), "--once", str(write_run(root / "c", "Build", 10))])
        check("watcher is quiet before the limit", "STALL" not in out.stdout, out.stdout)
        out = run([sys.executable, str(WATCH), str(write_run(root / "d", "Release", 1, "completed"))], timeout=10)
        check("watcher exits when the run ends", out.returncode == 0 and "ended as completed" in out.stdout, out.stdout)
        out = run([sys.executable, str(WATCH), "--once", str(root / "missing" / "state.json")])
        check("watcher reports a missing state file", out.returncode == 1 and "not ready" in out.stdout)
    for mode, env in (("inotify", {}), ("poll", {"AGENT_WATCH_POLL": "1"})):
        with tempfile.TemporaryDirectory() as tmp:
            state_path = write_run(Path(tmp), "Brief", 1)
            proc = subprocess.Popen([sys.executable, str(WATCH), "--stall", "600", str(state_path)],
                                    stdout=subprocess.PIPE, text=True, env=dict(os.environ, **env))
            try:
                first = read_line(proc, 10)
                state = json.loads(state_path.read_text())
                state["state"]["current_phase"] = "Plan"
                state_path.write_text(json.dumps(state))
                second = read_line(proc, 10)
                state["state"]["status"] = "completed"
                state_path.write_text(json.dumps(state))
                third = read_line(proc, 10)
                proc.wait(timeout=10)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=5)
            check("watcher (" + mode + ") wakes on each change and exits at the end",
                  "in Brief" in first and "in Plan" in second and "completed" in third and proc.returncode == 0,
                  repr((first, second, third, proc.returncode)))


# ---------------------------------------------------------------- CI and container

def check_ci() -> None:
    try:
        import yaml
    except ImportError:
        skip("CI files parse as YAML (pip install pyyaml)", "REQUIRE_ACTIONLINT")
        yaml = None
    flows = {name: ROOT / ".github" / "workflows" / name for name in ("feature.yml", "main.yml")}
    for name, path in flows.items():
        check("CI " + name + " exists", path.is_file())
    if yaml and all(p.is_file() for p in flows.values()):
        feature = yaml.safe_load(flows["feature.yml"].read_text())
        main = yaml.safe_load(flows["main.yml"].read_text())
        f_on, m_on = feature.get(True) or feature.get("on"), main.get(True) or main.get("on")
        check("feature CI skips main and runs on PRs into main",
              f_on["push"].get("branches-ignore") == ["main"] and f_on["pull_request"]["branches"] == ["main"])
        check("main CI runs on pushes to main only", m_on["push"].get("branches") == ["main"] and "pull_request" not in m_on)
        for name, flow in (("feature", feature), ("main", main)):
            check(name + " CI token is read-only", flow.get("permissions") == {"contents": "read"})
            text = flows[name + ".yml"].read_text()
            check(name + " CI uses no repository secrets", "${{ secrets." not in text)
            check(name + " CI pins actions to a full sha", all(re.search(r"@[0-9a-f]{40}", line)
                  for line in text.splitlines() if "uses:" in line))
            check(name + " CI runs gitleaks, the harness, and the image", all(
                k in text for k in ("gitleaks git", "python3 test_harness.py", "podman build", "podman run")))
            check(name + " CI never publishes", not re.search(r"podman push|docker push|registry login|docker login", text))
        check("main CI scans the full history", "--log-opts" not in main["jobs"]["secrets"]["steps"][-1]["run"])
    lint = shutil.which("actionlint") or (shutil.which("actionlint", path="/workspace/agentic-workflow-tools"))
    if lint:
        out = run([lint, *[str(p) for p in flows.values()]])
        check("actionlint passes", out.returncode == 0, out.stdout)
    else:
        skip("actionlint", "REQUIRE_ACTIONLINT")
    cf = (ROOT / "Containerfile").read_text() if (ROOT / "Containerfile").is_file() else ""
    check("Containerfile runs the harness as a non-root user",
          "USER runner" in cf and 'CMD ["python3", "test_harness.py"]' in cf)
    check("Containerfile verifies the gitleaks download", "sha256sum -c" in cf)


def main() -> int:
    check_skills()
    check_docs()
    check_workflow()
    check_checker()
    check_worktree()
    check_security_gate()
    check_install()
    check_watch()
    check_ci()
    if skips:
        print(str(len(skips)) + " skipped")
    if failures:
        print(str(len(failures)) + " failed")
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
