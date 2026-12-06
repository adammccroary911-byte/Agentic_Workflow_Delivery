let meta = #{
    name: "chief",
    description: "Deliver a goal through the Chief team. Propose in plain language with a flow diagram and wait for approval before planning, before code, and before merge.",
    when_to_use: "Use when a coding goal should be proposed in plain language, approved, then built and released only after QA and Security sign the same commit.",
    phases: [
        #{ title: "Brief", detail: "BA writes scope and acceptance" },
        #{ title: "Propose", detail: "plain explanation and a flow diagram, then wait" },
        #{ title: "Plan", detail: "Chief splits the brief, then waits again" },
        #{ title: "Shape", detail: "Architect settles boundary changes" },
        #{ title: "Build", detail: "one Engineer per change" },
        #{ title: "Verify", detail: "QA and Security on each commit" },
        #{ title: "Rework", detail: "Engineer fixes a failed verdict, once" },
        #{ title: "Release", detail: "merge only signed commits" },
    ],
};

// Canned smoke host uses agent_id "stub". Live agents do not.
fn is_canned(r) {
    if r == () { return false; }
    if r.agent_id != "stub" { return false; }
    if type_of(r.output) != "map" { return false; }
    r.output.stub == true
}

fn sha_ok(s) {
    if type_of(s) != "string" { return false; }
    if s.len() < 7 { return false; }
    if s.len() > 64 { return false; }
    true
}

fn verdict_ok(r, sha, round, role) {
    if r == () || r.success != true || type_of(r.output) != "map" { return false; }
    if is_canned(r) { return round > 0; }
    if r.output.passed != true { return false; }
    if r.output.sha != sha { return false; }
    if type_of(r.output.evidence) != "string" { return false; }
    if r.output.evidence.len() < 20 { return false; }
    if role == "security" && !r.output.evidence.contains("gitleaks: pass") { return false; }
    r.output.evidence.contains(sha)
}

fn evidence_of(r) {
    if r == () || type_of(r.output) != "map" { return ""; }
    if type_of(r.output.evidence) != "string" { return ""; }
    r.output.evidence
}

// Display slug from a package title. Lowercase words, single hyphens, 3 to 30 characters.
fn slug_of(title) {
    let raw = title.to_lower();
    let cleaned = "";
    let dash = false;
    for ch in raw {
        let ok = (ch >= "a" && ch <= "z") || (ch >= "0" && ch <= "9");
        if ok {
            cleaned += ch;
            dash = false;
        } else if cleaned != "" && dash == false {
            cleaned += "-";
            dash = true;
        }
    }
    if cleaned.ends_with("-") {
        cleaned = cleaned.sub_string(0, cleaned.len() - 1);
    }
    if cleaned.len() > 30 {
        cleaned = cleaned.sub_string(0, 30);
        if cleaned.ends_with("-") {
            cleaned = cleaned.sub_string(0, cleaned.len() - 1);
        }
    }
    if cleaned.len() < 3 { cleaned = "pkg"; }
    cleaned
}

fn seat_rules(seat) {
    let p = "Chief order. You are the " + seat + " agent. The Chief gave you this " + seat + " task. Do this order only. ";
    p += "Do not read skill folders, the home folder, or another agent's notes. Do not search for instructions. The rules you need are in this order. ";
    if seat == "ba" {
        p += "Return what is in scope, what is out of scope, and the acceptance checks. Each check is an action and a result a person can see. Do not edit product code. Do not write files. ";
    }
    if seat == "chief" {
        p += "Split the work into at most the cap. Do not edit product code. Do not write files. ";
    }
    if seat == "architect" {
        p += "Name the caller, the callee, the types, and the owning module. Do not edit product code. Do not write files. ";
    }
    if seat == "engineer" {
        p += "Change only the project directory. Commit on the named branch. Do not merge. Do not push. ";
    }
    if seat == "qa" {
        p += "You did not write the code. Run the checks on the named commit. Do not edit product source. A pass names that commit, the command, and the result. ";
    }
    if seat == "security" {
        p += "You did not write the code. Read the diff of the named commit for secrets, auth, data exposure, injection, and trust boundaries. Do not edit product source. ";
    }
    p
}

fn tool_cap(max_tools) {
    "Work budget: at most " + max_tools.to_string() + " tool calls. Do not read the same file twice. Do not list parent directories. If you hit the budget, return the best result and stop. "
}

fn seconds_of(result) {
    if result == () { return 0; }
    let ms = result.duration_ms;
    let kind = type_of(ms);
    if kind == "()" || kind == "string" || kind == "map" || kind == "array" || kind == "bool" { return 0; }
    ms / 1000
}

fn report_seat(label, result, limit_s) {
    if is_canned(result) {
        log("Progress: " + label + " finished.");
        return;
    }
    let secs = seconds_of(result);
    let tokens = 0;
    if result != () {
        let t = result.tokens_used;
        let tk = type_of(t);
        if tk != "()" && tk != "string" && tk != "map" && tk != "array" && tk != "bool" { tokens = t; }
    }
    log("Progress: " + label + " finished in " + secs.to_string() + "s, tokens " + tokens.to_string() + ".");
    if result == () || result.success != true || secs > limit_s {
        let why = label + " stalled. It did not return a usable result.";
        if result != () && result.success == true {
            why = label + " stalled. It took " + secs.to_string() + "s, past the " + limit_s.to_string() + "s limit.";
        }
        await_user("user", why + " Resume to continue. Stop the run to end it.");
    }
}

fn report_panel(label, results, limit_s) {
    let stalled = "";
    let i = 0;
    for result in results {
        i += 1;
        if is_canned(result) {
            log("Progress: " + label + " " + i.to_string() + " finished.");
        } else {
            let secs = seconds_of(result);
            log("Progress: " + label + " " + i.to_string() + " finished in " + secs.to_string() + "s.");
            if result == () || result.success != true || secs > limit_s {
                stalled += label + " " + i.to_string() + " took " + secs.to_string() + "s. ";
            }
        }
    }
    if stalled != "" {
        await_user("user", "Stall. " + stalled + "Resume to continue. Stop the run to end it.");
    }
}

let brief_schema = #{
    "type": "object",
    "required": ["summary", "in_scope", "out_of_scope", "acceptance"],
    "properties": #{
        "summary": #{ "type": "string" },
        "in_scope": #{ "type": "array", "maxItems": 8, "items": #{ "type": "string" } },
        "out_of_scope": #{ "type": "array", "maxItems": 8, "items": #{ "type": "string" } },
        "acceptance": #{ "type": "array", "maxItems": 8, "items": #{ "type": "string" } },
        "diagram": #{ "type": "string" },
    },
};
let plan_schema = #{
    "type": "object",
    "required": ["changes"],
    "properties": #{
        "changes": #{
            "type": "array",
            "maxItems": 4,
            "items": #{
                "type": "object",
                "required": ["title", "detail", "crosses_boundary"],
                "properties": #{
                    "title": #{ "type": "string" },
                    "detail": #{ "type": "string" },
                    "crosses_boundary": #{ "type": "boolean" },
                    "acceptance": #{ "type": "array", "maxItems": 6, "items": #{ "type": "string" } },
                    "files": #{ "type": "array", "maxItems": 12, "items": #{ "type": "string" } },
                    "depends_on": #{ "type": "array", "maxItems": 3, "items": #{ "type": "integer" } },
                },
            },
        },
    },
};
let shape_schema = #{
    "type": "object",
    "required": ["shape"],
    "properties": #{
        "shape": #{ "type": "string" },
    },
};
let build_schema = #{
    "type": "object",
    "required": ["sha", "evidence"],
    "properties": #{
        "sha": #{ "type": "string" },
        "evidence": #{ "type": "string" },
    },
};
let verdict_schema = #{
    "type": "object",
    "required": ["passed", "sha", "evidence"],
    "properties": #{
        "passed": #{ "type": "boolean" },
        "sha": #{ "type": "string" },
        "evidence": #{ "type": "string" },
    },
};
let merge_schema = #{
    "type": "object",
    "required": ["merged", "sha", "evidence"],
    "properties": #{
        "merged": #{ "type": "boolean" },
        "sha": #{ "type": "string" },
        "evidence": #{ "type": "string" },
    },
};

let goal = if args == () { () } else { args.goal };
if goal == () || goal == "" {
    pause("verification", "Pass args.goal — the outcome the team should deliver. Optional args.project is the directory engineers may edit. Optional args.max_changes is 1 to 4.");
}

let project = ".";
if args != () && type_of(args.project) == "string" && args.project != "" {
    project = args.project;
}

let cap = 3;
if args != () && args.max_changes != () {
    let raw = args.max_changes;
    let raw_type = type_of(raw);
    if raw_type != "string" && raw_type != "map" && raw_type != "array" && raw_type != "bool" {
        if raw > 4 { cap = 4; }
        else { if raw < 1 { cap = 1; } else { cap = raw; } }
    }
}

let goal_json = json_encode(goal);
let project_json = json_encode(project);

phase("Brief");
log("Chief order: BA. Read only the project directory. Return scope and acceptance. Do not write product code. Limit 6 minutes.");
let ba_prompt = tool_cap(8) + seat_rules("ba") + "You are the BA on the Chief team. Read the project before you write. ";
ba_prompt += "Use read_file and grep only inside the project directory. Do not list parent folders. Do not edit files. Do not write files. The return value is the brief. ";
ba_prompt += "Project directory: " + project_json + ". ";
ba_prompt += "Goal: " + goal_json + ". ";
ba_prompt += "Return a brief a Chief can split. summary is a few sentences. ";
ba_prompt += "in_scope lists the user-visible outcomes this goal includes. ";
ba_prompt += "out_of_scope lists nearby work this goal does not include. ";
ba_prompt += "acceptance lists checks a QA engineer can run on the real app or the project's own test command. ";
ba_prompt += "Each acceptance line is AC-n, a kind in brackets (happy, edge, error, run, persist, or security), the action, an arrow ->, and the observable result. ";
ba_prompt += "Include at least one check that is not happy path: a bad input, a failure, how the app is started, or saved data. ";
ba_prompt += "diagram is one mermaid flowchart body (no fences) of what the person does, what the computer does, and what is saved. ";
ba_prompt += "An empty acceptance list is valid only after you have read the project and the goal has no behavior to exercise. ";
let ba = agent(ba_prompt, #{
    label: "ba",
    capability_mode: "read-only",
    output_schema: brief_schema,
});
report_seat("BA", ba, 360);

let summary = "";
let in_scope = [];
let out_of_scope = [];
let acceptance = [];
if is_canned(ba) {
    summary = "Smoke brief.";
    in_scope = ["one stub change"];
    out_of_scope = ["everything else"];
    acceptance = ["the project's check names this commit"];
} else {
    if ba == () || ba.success != true || type_of(ba.output) != "map" || type_of(ba.output.summary) != "string" || ba.output.summary == "" {
        complete(#{ status: "blocked", stage: "brief", summary: "BA did not return a brief." });
    }
    summary = ba.output.summary;
    if type_of(ba.output.in_scope) == "array" { in_scope = ba.output.in_scope; }
    if type_of(ba.output.out_of_scope) == "array" { out_of_scope = ba.output.out_of_scope; }
    if type_of(ba.output.acceptance) == "array" { acceptance = ba.output.acceptance; }
}
let brief = #{
    summary: summary,
    in_scope: in_scope,
    out_of_scope: out_of_scope,
    acceptance: acceptance,
};
let brief_json = json_encode(brief);
log("BA brief is in. Acceptance checks: " + acceptance.len().to_string());

phase("Propose");
let explanation = "";
let diagram = "";
let ba_diagram = "";
if ba != () && type_of(ba.output) == "map" && type_of(ba.output.diagram) == "string" { ba_diagram = ba.output.diagram; }
if is_canned(ba) {
    explanation = "Smoke proposal. One small change, then a check.";
    diagram = "flowchart TD\n  start[Start] --> done[Done]";
} else {
    explanation = summary;
    if ba_diagram != "" {
        diagram = ba_diagram;
    } else {
        diagram = "flowchart TD\n  goal[The goal] --> brief[BA brief and checks]\n  brief --> build[Engineer changes]\n  build --> checks[QA and Security sign the commit]";
    }
}
if is_canned(ba) != true {
    let proposal_gate = "1. Proposal. Resume to approve it. Stop the run to reject it.\n\n";
    proposal_gate += explanation;
    proposal_gate += "\n\n```mermaid\n";
    proposal_gate += diagram;
    proposal_gate += "\n```";
    await_user("user", proposal_gate);
}

phase("Plan");
log("Chief order: split the brief into at most " + cap.to_string() + " changes. Do not write product code. Limit 4 minutes.");
let plan_prompt = tool_cap(8) + seat_rules("chief") + "You are the Chief. You split work. You do not edit product code. Do not write files. The return value is the split. ";
plan_prompt += "Read the project with read_file and grep under " + project_json + " before you split. ";
plan_prompt += "Goal: " + goal_json + ". Brief: " + brief_json + ". ";
plan_prompt += "Return at most " + cap.to_string() + " changes. Each change is one Engineer, one commit, one pull-request-sized slice. ";
plan_prompt += "title is short. detail says what to change and what to leave alone. ";
plan_prompt += "crosses_boundary is true when the change crosses a function, module, or service boundary and an Architect must settle the call shape first. ";
plan_prompt += "acceptance copies the brief checks this change must satisfy. Every brief check belongs to one change. ";
plan_prompt += "files lists every file the change may edit. A file belongs to one change only, unless that change depends on the other. ";
plan_prompt += "depends_on lists the indexes (0-based) of earlier changes this one needs. Use it instead of copying another change's files. Independent changes leave it empty and build in parallel. ";
plan_prompt += "Leave extra work out. A later run can take the rest.";
let plan = agent(plan_prompt, #{
    label: "chief",
    capability_mode: "read-only",
    output_schema: plan_schema,
});
report_seat("Plan", plan, 240);

let raw_changes = [];
if is_canned(plan) {
    raw_changes = [#{
        title: "Stub change",
        detail: "Name one file inside the project and describe a no-op note a smoke run can ignore.",
        crosses_boundary: true,
        acceptance: ["the project's check names this commit"],
    }];
} else {
    if plan != () && plan.success == true && type_of(plan.output) == "map" && type_of(plan.output.changes) == "array" {
        raw_changes = plan.output.changes;
    }
}
if raw_changes.len() == 0 {
    complete(#{ status: "blocked", stage: "plan", summary: "Chief did not split the brief into changes.", brief: brief });
}

let work = [];
let dropped = 0;
let seen = 0;
for c in raw_changes {
    if seen >= cap {
        dropped += 1;
    } else {
        if type_of(c) == "map" && type_of(c.title) == "string" && c.title != "" && type_of(c.detail) == "string" && c.detail != "" {
            let acc = [];
            if type_of(c.acceptance) == "array" { acc = c.acceptance; }
            let files = [];
            if type_of(c.files) == "array" { files = c.files; }
            let deps = [];
            if type_of(c.depends_on) == "array" {
                for d in c.depends_on {
                    if type_of(d) == "i64" && d >= 0 && d < seen { deps.push(d); }
                }
            }
            let slug = slug_of(c.title);
            let branch = "feature/c" + seen.to_string() + "-" + slug;
            log("branch " + branch);
            work.push(#{
                slot: seen,
                slug: slug,
                branch: branch,
                title: c.title,
                detail: c.detail,
                crosses_boundary: c.crosses_boundary == true,
                acceptance: acc,
                files: files,
                deps: deps,
                shape: "",
                sha: "",
                build_evidence: "",
                qa_passed: false,
                qa_evidence: "",
                sec_passed: false,
                sec_evidence: "",
                merged: false,
                merge_evidence: "",
            });
            seen += 1;
        } else {
            dropped += 1;
        }
    }
}
if work.len() == 0 {
    complete(#{ status: "blocked", stage: "plan", summary: "Chief split produced no usable change.", brief: brief });
}
if dropped > 0 {
    log("Chief team kept " + work.len().to_string() + " changes and left " + dropped.to_string() + " unscheduled.");
}
if is_canned(ba) != true {
    let list_gate = "2. Work list. Resume to let the Engineers build these changes. Stop the run to reject them.\n\n";
    let step_no = 1;
    for w in work {
        list_gate += step_no.to_string() + ". " + w.title + " (" + w.branch + ")\n";
        step_no += 1;
    }
    await_user("user", list_gate);
}

phase("Shape");
let shape_jobs = [];
let shape_slots = [];
for w in work {
    if w.crosses_boundary == true {
        shape_slots.push(w.slot);
        let shape_prompt = tool_cap(12) + seat_rules("architect") + "You are the Architect. Settle the shape before anyone edits. Do not edit product code. Do not write files. The return value is the shape. ";
        shape_prompt += "Read the project under " + project_json + " with read_file and grep. ";
        shape_prompt += "Change: " + json_encode(w.title) + ". Detail: " + json_encode(w.detail) + ". ";
        shape_prompt += "Brief: " + brief_json + ". ";
        shape_prompt += "shape names the caller, the callee, the types, and the module that owns the behavior. ";
        shape_prompt += "Keep it short enough for one Engineer to build in one commit. ";
        shape_jobs.push(#{
            prompt: shape_prompt,
            label: "architect:" + w.branch,
            capability_mode: "read-only",
            output_schema: shape_schema,
        });
    }
}
if shape_jobs.len() > 0 {
    log("Chief order: Architect. Write the call shape for " + shape_jobs.len().to_string() + " boundary change(s). Do not write product code. Limit 6 minutes each.");
    let shape_results = parallel(shape_jobs);
    report_panel("Architect", shape_results, 360);
    let si = 0;
    for slot in shape_slots {
        let note = "";
        if si < shape_results.len() {
            let sr = shape_results[si];
            if is_canned(sr) {
                note = "Stub shape: one module, one call, no new boundary.";
            } else {
                if sr != () && sr.success == true && type_of(sr.output) == "map" && type_of(sr.output.shape) == "string" {
                    note = sr.output.shape;
                }
            }
        }
        if note == "" {
            log(work[slot].branch + " has no Architect note. It will not be built.");
        } else {
            work[slot].shape = note;
        }
        si += 1;
    }
}

phase("Build");
// Waves: a change builds once every change it depends on has a sha.
// Changes in one wave run in parallel, each in its own worktree.
let attempted = [];
let wave = 0;
while wave < 4 {
    let build_jobs = [];
    let build_slots = [];
    let finished = attempted;
    for w in work {
        if !attempted.contains(w.slot) {
            let shaped = w.crosses_boundary != true || w.shape != "";
            let deps_ready = true;
            let dep_failed = false;
            let dep_branches = [];
            for d in w.deps {
                if work[d].sha == "" {
                    deps_ready = false;
                    if finished.contains(d) { dep_failed = true; }
                } else {
                    dep_branches.push(work[d].branch);
                }
            }
            if !shaped || dep_failed {
                attempted.push(w.slot);
                if dep_failed { log(w.branch + " is not built. A change it depends on has no commit."); }
            } else {
                if deps_ready {
                    attempted.push(w.slot);
                    build_slots.push(w.slot);
                    let build_prompt = tool_cap(40) + seat_rules("engineer") + "You are the Engineer. Implement one change on your own branch in this worktree. ";
                    build_prompt += "Project directory: " + project_json + ". Edit files only under that directory. ";
                    build_prompt += "Goal: " + goal_json + ". Brief: " + brief_json + ". ";
                    build_prompt += "Your change: " + json_encode(w.title) + ". Detail: " + json_encode(w.detail) + ". ";
                    build_prompt += "Acceptance: " + json_encode(w.acceptance) + ". ";
                    if w.files.len() > 0 {
                        build_prompt += "Files you own: " + json_encode(w.files) + ". Edit only these. If you need another file, return an empty sha and say BLOCKED and the path in evidence. ";
                    }
                    if w.shape != "" { build_prompt += "Architect note: " + json_encode(w.shape) + ". Build to that note. "; }
                    build_prompt += "Branch name, already chosen by the Chief: " + w.branch + ". ";
                    build_prompt += "Create the worktree with worktree.sh add c" + w.slot.to_string() + " " + w.slug + ". ";
                    if dep_branches.len() > 0 {
                        build_prompt += "Create that branch from " + dep_branches[0] + ". ";
                        if dep_branches.len() > 1 { build_prompt += "Then merge " + json_encode(dep_branches) + " into it. "; }
                        build_prompt += "Their code is already there. Do not copy their files. ";
                    } else {
                        build_prompt += "Create or check out that branch from current trunk. ";
                    }
                    build_prompt += "Commit the change there with a subject and a body. ";
                    build_prompt += "Do not merge. Do not push. Do not edit trunk. ";
                    build_prompt += "Write tests for the acceptance checks this change covers. Run the project's own check before you return. If it fails, fix it, at most twice. ";
                    build_prompt += "sha must be the full git rev-parse HEAD of that branch after the commit. ";
                    build_prompt += "evidence must include the commit command's result and the check you ran. ";
                    build_prompt += "If you cannot commit, return an empty sha and say why in evidence. ";
                    build_prompt += "Also write .chief/c" + w.slot.to_string() + "/handoff.md with that sha and the check result.";
                    build_jobs.push(#{
                        prompt: build_prompt,
                        label: "engineer:" + w.branch,
                        capability_mode: "all",
                        isolation_worktree: true,
                        output_schema: build_schema,
                    });
                }
            }
        }
    }
    if build_jobs.len() == 0 { break; }
    log("Chief order: Engineer, wave " + (wave + 1).to_string() + ". Build " + build_jobs.len().to_string() + " change(s) on the named branch. Done when the commit sha and the check result are returned. Limit 15 minutes each.");
    let build_results = parallel(build_jobs);
    report_panel("Engineer", build_results, 900);
    let bi = 0;
    for slot in build_slots {
        if bi < build_results.len() {
            let br = build_results[bi];
            if is_canned(br) {
                work[slot].sha = "stubsha1";
                work[slot].build_evidence = "stub evidence";
            } else {
                if br != () && br.success == true && type_of(br.output) == "map" && sha_ok(br.output.sha) {
                    work[slot].sha = br.output.sha;
                    work[slot].build_evidence = evidence_of(br);
                    log("Chief check passed for " + work[slot].branch + ".");
                } else {
                    log("Chief check failed for " + work[slot].branch + ". The commit packet is missing. One correction to the same engineer.");
                    let fix_prompt = tool_cap(20) + seat_rules("engineer");
                    fix_prompt += "Chief check failed. Finish the same branch. ";
                    fix_prompt += "Project directory: " + project_json + ". Branch: " + work[slot].branch + ". ";
                    fix_prompt += "sha must be the full git rev-parse of that branch. evidence must include the check command and its result. Do not merge. Do not push.";
                    let prior = "";
                    if br != () && type_of(br.agent_id) == "string" { prior = br.agent_id; }
                    let fixed = ();
                    if prior != "" {
                        fixed = agent(fix_prompt, #{
                            label: "engineer:" + work[slot].branch + ":correction",
                            capability_mode: "all",
                            isolation_worktree: true,
                            resume_from: prior,
                            output_schema: build_schema,
                        });
                    } else {
                        fixed = agent(fix_prompt, #{
                            label: "engineer:" + work[slot].branch + ":correction",
                            capability_mode: "all",
                            isolation_worktree: true,
                            output_schema: build_schema,
                        });
                    }
                    report_seat("Engineer correction " + work[slot].branch, fixed, 900);
                    if fixed != () && fixed.success == true && type_of(fixed.output) == "map" && sha_ok(fixed.output.sha) {
                        work[slot].sha = fixed.output.sha;
                        work[slot].build_evidence = evidence_of(fixed);
                        log("Chief check passed for " + work[slot].branch + " after one correction.");
                    } else {
                        log("Chief check failed again for " + work[slot].branch + ". QA will not start for it.");
                    }
                }
            }
        }
        bi += 1;
    }
    wave += 1;
}

let round = 0;
while round < 2 {
    let verify_jobs = [];
    let verify_slots = [];
    let verify_roles = [];
    for w in work {
        if w.sha != "" && (w.qa_passed != true || w.sec_passed != true) {
            let qa_prompt = tool_cap(25) + seat_rules("qa") + "You are QA. You did not write this change. Prove it on the running project or the project's own check. ";
            qa_prompt += "Project directory: " + project_json + ". Do not edit project source. Do not merge or push. ";
            qa_prompt += "Branch: " + w.branch + ". Commit sha you must inspect: " + w.sha + ". ";
            qa_prompt += "Change: " + json_encode(w.title) + ". Acceptance: " + json_encode(w.acceptance) + ". ";
            qa_prompt += "Brief: " + brief_json + ". ";
            qa_prompt += "Use git to show that commit. If a verify skill or feature map exists in the project, follow it. ";
            qa_prompt += "Run the check from a worktree or checkout of that exact sha. ";
            qa_prompt += "passed is true only when every acceptance check you could run passed on that sha. ";
            qa_prompt += "sha must echo the commit you actually ran. evidence must include that sha, the command, and the result. ";
            qa_prompt += "A missing check, a failed command, or a different sha is passed false. ";
            qa_prompt += "Also write .chief/c" + w.slot.to_string() + "/qa.md with the same sha, command, and result.";
            verify_jobs.push(#{
                prompt: qa_prompt,
                label: "qa:" + w.branch,
                capability_mode: "execute",
                isolation_worktree: true,
                output_schema: verdict_schema,
            });
            verify_slots.push(w.slot);
            verify_roles.push("qa");

            let sec_prompt = tool_cap(15) + seat_rules("security") + "You are Security. You did not write this change. Review that commit's diff. ";
            sec_prompt += "Project directory: " + project_json + ". Do not edit project source. Do not merge or push. ";
            sec_prompt += "Branch: " + w.branch + ". Commit sha: " + w.sha + ". ";
            sec_prompt += "Change: " + json_encode(w.title) + ". Detail: " + json_encode(w.detail) + ". ";
            sec_prompt += "Run git show and git diff for that sha. Look for secrets, auth gaps, data exposure, injection, and trust-boundary mistakes. ";
            sec_prompt += "Run gitleaks git --redact --log-opts=" + w.sha + "~1.." + w.sha + " on the project. Report findings as rule and file only. Never print a secret value. ";
            sec_prompt += "evidence must contain the exact text gitleaks: pass, gitleaks: fail, or gitleaks: missing. ";
            sec_prompt += "passed is true only when gitleaks passed and you found no issue of that kind on this diff. ";
            sec_prompt += "sha must echo the commit you reviewed. evidence must quote that sha and the diff command. ";
            sec_prompt += "If the sha is missing from the repo, passed is false. ";
            sec_prompt += "Also write .chief/c" + w.slot.to_string() + "/security.md with the same sha and diff command.";
            verify_jobs.push(#{
                prompt: sec_prompt,
                label: "security:" + w.branch,
                capability_mode: "execute",
                isolation_worktree: true,
                output_schema: verdict_schema,
            });
            verify_slots.push(w.slot);
            verify_roles.push("security");
        }
    }

    if verify_jobs.len() > 0 {
        phase("Verify");
        log("Chief order: QA and Security. Check the named commit only. A pass must quote that commit. Limit 12 minutes each.");
        let verify_results = parallel(verify_jobs);
        report_panel("Verify", verify_results, 720);
        let vi = 0;
        for slot in verify_slots {
            if vi < verify_results.len() {
                let vr = verify_results[vi];
                let passed = verdict_ok(vr, work[slot].sha, round, verify_roles[vi]);
                let ev = evidence_of(vr);
                if is_canned(vr) { ev = "stub evidence " + work[slot].sha; }
                if verify_roles[vi] == "qa" {
                    work[slot].qa_passed = passed;
                    work[slot].qa_evidence = ev;
                } else {
                    work[slot].sec_passed = passed;
                    work[slot].sec_evidence = ev;
                }
            }
            vi += 1;
        }
    }

    let open_slots = [];
    for w in work {
        if w.sha != "" && (w.qa_passed != true || w.sec_passed != true) {
            open_slots.push(w.slot);
        }
    }
    if open_slots.len() == 0 {
        round = 2;
    } else {
        if round == 0 {
            phase("Rework");
            log("Chief order: same Engineer, one correction. The QA or Security check failed. Return a new commit sha. Limit 15 minutes each.");
            let rework_jobs = [];
            for slot in open_slots {
                let w = work[slot];
                let rework_prompt = tool_cap(40) + seat_rules("engineer") + "You are the Engineer. QA or Security rejected your commit. Fix that branch once. ";
                rework_prompt += "Project directory: " + project_json + ". Edit files only under that directory. ";
                rework_prompt += "Branch: " + w.branch + ". Previous sha: " + w.sha + ". ";
                rework_prompt += "Change: " + json_encode(w.title) + ". Detail: " + json_encode(w.detail) + ". ";
                rework_prompt += "QA passed: " + json_encode(w.qa_passed) + ". QA evidence: " + json_encode(w.qa_evidence) + ". ";
                rework_prompt += "Security passed: " + json_encode(w.sec_passed) + ". Security evidence: " + json_encode(w.sec_evidence) + ". ";
                rework_prompt += "Check out " + w.branch + ", fix the finding, commit again. Do not merge. Do not push. ";
                rework_prompt += "sha is the new full rev-parse HEAD. evidence includes the new check result. ";
                rework_prompt += "A new commit is required. Returning the previous sha leaves the change unsigned. ";
                rework_prompt += "Rewrite .chief/c" + w.slot.to_string() + "/handoff.md with the new sha.";
                rework_jobs.push(#{
                    prompt: rework_prompt,
                    label: "engineer:rework:" + w.branch,
                    capability_mode: "all",
                    isolation_worktree: true,
                    output_schema: build_schema,
                });
            }
            let rework_results = parallel(rework_jobs);
            report_panel("Rework", rework_results, 900);
            let ri = 0;
            for slot in open_slots {
                if ri < rework_results.len() {
                    let rr = rework_results[ri];
                    if is_canned(rr) {
                        work[slot].sha = "stubsha1";
                        work[slot].build_evidence = "stub rework";
                        work[slot].qa_passed = false;
                        work[slot].sec_passed = false;
                    } else {
                        if rr != () && rr.success == true && type_of(rr.output) == "map" && sha_ok(rr.output.sha) && rr.output.sha != work[slot].sha {
                            work[slot].sha = rr.output.sha;
                            work[slot].build_evidence = evidence_of(rr);
                            work[slot].qa_passed = false;
                            work[slot].sec_passed = false;
                            work[slot].qa_evidence = "";
                            work[slot].sec_evidence = "";
                        } else {
                            log(work[slot].branch + " rework did not produce a new sha.");
                        }
                    }
                }
                ri += 1;
            }
        }
        round += 1;
    }
}

phase("Release");
let releasing = [];
for w in work {
    if w.qa_passed == true && w.sec_passed == true && sha_ok(w.sha) {
        let deps_signed = true;
        for d in w.deps {
            if !releasing.contains(d) { deps_signed = false; }
        }
        if deps_signed {
            releasing.push(w.slot);
        } else {
            log(w.branch + " is signed but a change it depends on is not. It stays unmerged.");
        }
    }
}

if releasing.len() > 0 && is_canned(ba) != true {
    let gate = "3. Release. QA and Security signed " + releasing.len().to_string() + " change(s). Resume to merge those branches into the current branch. Stop the run to leave them unmerged. ";
    for slot in releasing {
        gate += work[slot].branch + " at " + work[slot].sha + ". ";
    }
    await_user("user", gate);
}

let merge_stopped = false;
if releasing.len() > 0 {
    for slot in releasing {
        let w = work[slot];
        if merge_stopped { continue; }
        log("Chief order: merge " + w.branch + " with --no-ff only if git rev-parse matches the signed sha. Do not push. Limit 4 minutes.");
        let merge_prompt = tool_cap(8) + seat_rules("engineer") + "You are the Engineer carrying out the Chief's release. ";
        merge_prompt += "Merge branch " + w.branch + " into the current branch only if git rev-parse " + w.branch + " equals " + w.sha + ". ";
        merge_prompt += "Project directory: " + project_json + ". ";
        merge_prompt += "Use git merge --no-ff. Do not push. Do not rebase away the signed commit. ";
        merge_prompt += "If the sha does not match, do not merge. On a conflict run git merge --abort and return merged false. ";
        merge_prompt += "merged is true only after that merge succeeds and HEAD contains " + w.sha + ". ";
        merge_prompt += "evidence includes the rev-parse output and the merge output.";
        let mr = agent(merge_prompt, #{
            label: "engineer:merge:" + w.branch,
            capability_mode: "all",
            output_schema: merge_schema,
        });
        report_seat("Merge " + w.branch, mr, 240);
        if is_canned(mr) {
            work[slot].merged = false;
            work[slot].merge_evidence = "smoke path does not merge";
        } else {
            if mr != () && mr.success == true && type_of(mr.output) == "map" && mr.output.merged == true && mr.output.sha == w.sha {
                work[slot].merged = true;
            } else {
                merge_stopped = true;
                log(w.branch + " did not merge. The Chief stops merging the rest.");
            }
            work[slot].merge_evidence = evidence_of(mr);
        }
    }
}

// One check on the joined result, after the last merge.
let integration = "";
let any_merged = false;
for w in work { if w.merged == true { any_merged = true; } }
if any_merged {
    log("Chief order: QA. Run the project's own check once on the merged HEAD. Limit 12 minutes.");
    let int_prompt = tool_cap(12) + seat_rules("qa") + "Run the project's own check on the current HEAD after the merges. ";
    int_prompt += "Project directory: " + project_json + ". Do not edit files. Do not push. ";
    int_prompt += "sha is git rev-parse HEAD. passed is true only when the check passed. evidence has the sha, the command, and the result.";
    let ir = agent(int_prompt, #{
        label: "qa:integration",
        capability_mode: "execute",
        output_schema: verdict_schema,
    });
    report_seat("Integration check", ir, 720);
    if ir != () && type_of(ir.output) == "map" && ir.output.passed == true {
        integration = "passed. " + evidence_of(ir);
    } else {
        integration = "failed. " + evidence_of(ir);
        await_user("user", "The merged HEAD failed the project check. Nothing was pushed. Resume to finish the report. Do not fix on trunk.");
    }
}

let lines = "# Chief team\n\n";
lines += "Goal: " + goal + "\n\n";
lines += "Project: " + project + "\n\n";
lines += "## Brief\n\n" + summary + "\n\n";
lines += "## Changes\n\n";
let signed = 0;
let merged_n = 0;
let rows = [];
for w in work {
    lines += "### " + w.branch + " — " + w.title + "\n\n";
    lines += w.detail + "\n\n";
    if w.shape != "" { lines += "Architect: " + w.shape + "\n\n"; }
    lines += "SHA: " + w.sha + "\n\n";
    lines += "QA: " + json_encode(w.qa_passed) + "\n\n";
    if w.qa_evidence != "" { lines += w.qa_evidence + "\n\n"; }
    lines += "Security: " + json_encode(w.sec_passed) + "\n\n";
    if w.sec_evidence != "" { lines += w.sec_evidence + "\n\n"; }
    lines += "Merged: " + json_encode(w.merged) + "\n\n";
    if w.merge_evidence != "" { lines += w.merge_evidence + "\n\n"; }
    if w.qa_passed == true && w.sec_passed == true { signed += 1; }
    if w.merged == true { merged_n += 1; }
    rows.push(#{
        branch: w.branch,
        title: w.title,
        sha: w.sha,
        qa_passed: w.qa_passed,
        sec_passed: w.sec_passed,
        merged: w.merged,
    });
}
if integration != "" { lines += "## Integration check\n\n" + integration + "\n\n"; }
lines += "## Release notes\n\n";
for w in work {
    if w.merged == true { lines += "- " + w.title + " (" + w.branch + " at " + w.sha.sub_string(0, 7) + ")\n"; }
}
if merged_n == 0 { lines += "- Nothing merged.\n"; }
lines += "\n";
if out_of_scope.len() > 0 {
    lines += "## Left out\n\n";
    for item in out_of_scope {
        if type_of(item) == "string" { lines += "- " + item + "\n"; }
    }
    lines += "\n";
}

let status = "blocked";
if merged_n > 0 { status = "released"; }
else { if signed > 0 { status = "signed"; } }

let report_path = write_scratch_file("chief-report.md", lines);
complete(#{
    status: status,
    path: report_path,
    summary: merged_n.to_string() + " merged, " + signed.to_string() + " signed, " + work.len().to_string() + " scheduled",
    changes: rows,
});
