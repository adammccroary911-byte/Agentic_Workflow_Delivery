#!/usr/bin/env python3
"""Check Chief team handoff files. Stdlib only. No model calls.

Usage: check_artifacts.py [--dir .chief] STAGE [CHANGE]
STAGE is intake, brief, plan, shape, build, verify, release, or all.
CHANGE is c0, c1, ... and is needed for shape, build, and verify.
Prints "ok STAGE" and exits 0, or prints one "fail ..." line per problem
and exits 1. Exit 2 is a usage error.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

SHA = re.compile(r"^[0-9a-f]{40}$")
PKG = re.compile(r"^c\d+$")
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
AC_LINE = re.compile(r"^- (AC-\d+) \[(happy|edge|error|run|persist|security)\] (.+?) -> (.+)$")
PLACEHOLDER = re.compile(r"<[a-z][a-z _-]*>|\bTODO\b|\bTBD\b")
KINDS_NOT_HAPPY = {"edge", "error", "run", "persist", "security"}
STAGES = ("intake", "brief", "plan", "shape", "build", "verify", "release")


class Report:
    def __init__(self) -> None:
        self.fails: list[str] = []

    def need(self, ok: bool, msg: str) -> bool:
        if not ok:
            self.fails.append(msg)
        return ok


def parse(path: Path) -> tuple[dict[str, str], dict[str, str]]:
    """Return (fields, sections). Fields are front matter key: value lines."""
    text = path.read_text(encoding="utf-8")
    fields: dict[str, str] = {}
    body = text
    if text.startswith("---\n"):
        end = text.find("\n---\n", 4)
        if end > 0:
            for line in text[4:end].splitlines():
                if ":" in line:
                    key, value = line.split(":", 1)
                    fields[key.strip()] = value.strip()
            body = text[end + 5:]
    sections: dict[str, str] = {}
    current = ""
    for line in body.splitlines():
        if line.startswith("## "):
            current = line[3:].strip().lower()
            sections[current] = ""
        elif current:
            sections[current] += line + "\n"
    return fields, sections


def as_list(value: str) -> list[str]:
    value = value.strip()
    if value.startswith("[") and value.endswith("]"):
        value = value[1:-1]
    return [item.strip() for item in value.split(",") if item.strip()]


def load(r: Report, path: Path, fields: tuple[str, ...], sections: tuple[str, ...] = ()):
    if not r.need(path.is_file(), f"fail {path.name}: missing"):
        return None
    text = path.read_text(encoding="utf-8")
    hit = PLACEHOLDER.search(text)
    r.need(hit is None, f"fail {path.name}: placeholder {hit.group(0) if hit else ''}")
    f, s = parse(path)
    for key in fields:
        r.need(bool(f.get(key)), f"fail {path.name}: field {key} is empty")
    for name in sections:
        r.need(bool(s.get(name, "").strip()), f"fail {path.name}: section {name} is empty")
    return f, s


def acceptance(r: Report, d: Path) -> dict[str, str]:
    """AC id -> kind, from brief.md."""
    got = load(r, d / "brief.md", ("owner",), ("summary", "in scope", "out of scope", "acceptance"))
    if got is None:
        return {}
    acs: dict[str, str] = {}
    for line in got[1].get("acceptance", "").splitlines():
        if not line.strip():
            continue
        m = AC_LINE.match(line.strip())
        if not r.need(m is not None, f"fail brief.md: acceptance line not '- AC-n [kind] action -> result': {line.strip()[:60]}"):
            continue
        r.need(m.group(1) not in acs, f"fail brief.md: duplicate {m.group(1)}")
        acs[m.group(1)] = m.group(2)
    r.need(bool(acs), "fail brief.md: no acceptance lines")
    if acs:
        r.need(any(k in KINDS_NOT_HAPPY for k in acs.values()),
               "fail brief.md: every check is happy path; add an edge, error, run, or persist check")
    return acs


def plan(r: Report, d: Path) -> dict[str, dict]:
    got = load(r, d / "plan.md", ("owner", "fan_out", "reason"), ("packages",))
    if got is None:
        return {}
    f, s = got
    r.need(f.get("fan_out") in ("parallel", "serial"), "fail plan.md: fan_out is parallel or serial")
    pkgs: dict[str, dict] = {}
    slugs: dict[str, str] = {}
    for line in s.get("packages", "").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not cells or not PKG.match(cells[0]):
            continue
        pid = cells[0]
        if len(cells) != 8 or not cells[7]:
            r.fails.append(f"fail plan.md: {pid} missing slug")
            continue
        pid, title, owner, files, deps, boundary, acs, slug = cells
        if not SLUG.match(slug) or not 3 <= len(slug) <= 30:
            r.fails.append(f"fail plan.md: {pid} slug is invalid")
            continue
        if slug in slugs:
            r.fails.append(f"fail plan.md: {pid} duplicates slug {slug}")
        else:
            slugs[slug] = pid
        pkgs[pid] = {
            "title": title, "owner": owner, "files": as_list(files),
            "deps": [x for x in as_list(deps) if x != "-"], "boundary": boundary == "yes",
            "acs": as_list(acs), "slug": slug,
        }
    r.need(1 <= len(pkgs) <= 4, f"fail plan.md: {len(pkgs)} packages; 1 to 4 allowed")
    owners: dict[str, str] = {}
    for pid, p in pkgs.items():
        r.need(p["owner"] == "engineer", f"fail plan.md: {pid} owner is engineer")
        r.need(bool(p["files"]), f"fail plan.md: {pid} lists no files")
        r.need(bool(p["acs"]), f"fail plan.md: {pid} covers no acceptance id")
        for dep in p["deps"]:
            r.need(dep in pkgs and dep != pid, f"fail plan.md: {pid} depends on unknown {dep}")
        for path in p["files"]:
            other = owners.get(path)
            if other and other not in p["deps"] and pid not in pkgs.get(other, {}).get("deps", []):
                r.fails.append(f"fail plan.md: {path} is in {other} and {pid} with no depends_on")
            owners[path] = pid
    # cycle check
    seen: dict[str, int] = {}

    def visit(pid: str) -> bool:
        if seen.get(pid) == 1:
            return False
        if seen.get(pid) == 2:
            return True
        seen[pid] = 1
        ok = all(visit(dep) for dep in pkgs.get(pid, {}).get("deps", []) if dep in pkgs)
        seen[pid] = 2
        return ok

    r.need(all(visit(pid) for pid in pkgs), "fail plan.md: depends_on has a cycle")
    if f.get("fan_out") == "parallel":
        r.need(any(not p["deps"] for p in pkgs.values()) and len(pkgs) > 1,
               "fail plan.md: fan_out parallel needs two or more packages")
    return pkgs


def check_intake(r: Report, d: Path) -> None:
    got = load(r, d / "job.md", ("goal", "project", "cap", "owner"), ("problem", "outcome"))
    if got:
        cap = got[0].get("cap", "")
        r.need(cap.isdigit() and 1 <= int(cap) <= 4, "fail job.md: cap is 1 to 4")


def check_shape(r: Report, d: Path, cid: str) -> None:
    load(r, d / cid / "shape.md", ("change", "status", "owner_module", "caller", "callee"),
         ("context", "decision", "consequences"))


def handoff(r: Report, d: Path, cid: str, pkgs: dict[str, dict]):
    got = load(r, d / cid / "handoff.md", ("change", "branch", "sha", "check", "result", "self_verify", "files"))
    if got is None:
        return None
    f = got[0]
    r.need(bool(SHA.match(f.get("sha", ""))), "fail handoff.md: sha is not a full 40-char sha")
    r.need(f.get("result") == "pass", "fail handoff.md: result is not pass")
    r.need(f.get("self_verify") == "pass", "fail handoff.md: self_verify is not pass")
    pkg = pkgs.get(cid)
    if r.need(pkg is not None, f"fail plan.md: no package {cid}") and pkg:
        expected = "feature/" + cid + "-" + pkg["slug"]
        r.need(f.get("branch") == expected, f"fail handoff.md: branch is not {expected}")
        extra = [x for x in as_list(f.get("files", "")) if x not in pkg["files"]]
        r.need(not extra, f"fail handoff.md: edited files outside the package: {', '.join(extra)}")
    load(r, d / cid / "pr.md", ("change", "sha"), ("summary", "changes", "acceptance", "risks", "rollback"))
    pr = d / cid / "pr.md"
    if pr.is_file():
        r.need(parse(pr)[0].get("sha") == f.get("sha"), "fail pr.md: sha differs from handoff")
    return f


def check_verify(r: Report, d: Path, cid: str, pkgs: dict[str, dict]) -> None:
    hand = handoff(r, d, cid, pkgs)
    sha = hand.get("sha") if hand else None
    qa = load(r, d / cid / "qa.md", ("change", "verdict", "sha", "command"), ("results",))
    if qa:
        f, s = qa
        r.need(f.get("verdict") in ("pass", "fail"), "fail qa.md: verdict is pass or fail")
        r.need(f.get("sha") == sha, "fail qa.md: sha differs from handoff")
        rows = {}
        for line in s.get("results", "").splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) == 3 and cells[0].startswith("AC-"):
                rows[cells[0]] = cells[2]
        for ac in pkgs.get(cid, {}).get("acs", []):
            if r.need(ac in rows, f"fail qa.md: {ac} has no test row"):
                if f.get("verdict") == "pass":
                    r.need(rows[ac] == "pass", f"fail qa.md: verdict pass but {ac} is {rows[ac]}")
    sec = load(r, d / cid / "security.md", ("change", "verdict", "sha", "diff_command", "gitleaks"), ("findings",))
    if sec:
        f = sec[0]
        r.need(f.get("verdict") in ("pass", "fail"), "fail security.md: verdict is pass or fail")
        r.need(f.get("sha") == sha, "fail security.md: sha differs from handoff")
        if f.get("verdict") == "pass":
            r.need(f.get("gitleaks") == "pass", "fail security.md: verdict pass needs gitleaks: pass")


def check_release(r: Report, d: Path, pkgs: dict[str, dict]) -> None:
    got = load(r, d / "release-notes.md", ("version", "date"), ("summary", "changes", "checks"))
    if got:
        text = (d / "release-notes.md").read_text(encoding="utf-8")
        for cid in pkgs:
            hand = d / cid / "handoff.md"
            if hand.is_file():
                sha = parse(hand)[0].get("sha", "")
                r.need(sha[:7] in text, f"fail release-notes.md: no mention of {cid} sha {sha[:7]}")
    load(r, d / "report.md", ("status",), ("changes",))


def run(stage: str, cid: str | None, d: Path) -> list[str]:
    r = Report()
    order = STAGES if stage == "all" else STAGES[: STAGES.index(stage) + 1]
    pkgs: dict[str, dict] = {}
    for step in order:
        if step == "intake":
            check_intake(r, d)
        elif step == "brief":
            acs = acceptance(r, d)
        elif step == "plan":
            pkgs = plan(r, d)
            missing = [ac for ac in acs if not any(ac in p["acs"] for p in pkgs.values())]
            r.need(not missing, f"fail plan.md: acceptance not covered: {', '.join(missing)}")
        elif step in ("shape", "build", "verify"):
            ids = [cid] if cid else sorted(pkgs)
            for one in ids:
                p = pkgs.get(one, {})
                if step == "shape" and p.get("boundary"):
                    check_shape(r, d, one)
                elif step == "build" and stage == "build":
                    handoff(r, d, one, pkgs)
                elif step == "verify":
                    check_verify(r, d, one, pkgs)
        elif step == "release":
            check_release(r, d, pkgs)
    return r.fails


def main(argv: list[str]) -> int:
    d = Path(".chief")
    if len(argv) >= 2 and argv[0] == "--dir":
        d = Path(argv[1])
        argv = argv[2:]
    if not argv or argv[0] not in STAGES + ("all",):
        print(__doc__.strip().splitlines()[2])
        return 2
    stage = argv[0]
    cid = argv[1] if len(argv) > 1 else None
    if stage in ("shape", "build", "verify") and cid is None:
        print("usage: " + stage + " needs a change id such as c0")
        return 2
    fails = run(stage, cid, d)
    for line in fails:
        print(line)
    if fails:
        return 1
    print("ok " + stage)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
