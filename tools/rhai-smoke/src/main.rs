//! Run the Chief workflow against a scripted host. No model calls, no git.
//!
//! Usage: rhai-smoke SCENARIO PATH/TO/chief.rhai
//! Scenarios:
//!   canned          the stub host: one change, signed, not merged
//!   live            two changes, change1 depends on change0, both merged after three stops
//!   gitleaks-missing Security never reports gitleaks: pass, so nothing releases
//!   parse           compile only
//! Exit 0 when the run ends the way the scenario expects.

use rhai::{Array, Dynamic, Engine, EvalAltResult, Map, Position, Scope};
use std::cell::RefCell;
use std::collections::HashMap;
use std::rc::Rc;

#[derive(Default)]
struct Host {
    logs: Vec<String>,
    gates: Vec<String>,
    phases: Vec<String>,
    labels: Vec<String>,
    shas: HashMap<String, String>,
    counter: u32,
    done: Option<Map>,
}

fn map(pairs: &[(&str, Dynamic)]) -> Dynamic {
    let mut m = Map::new();
    for (k, v) in pairs {
        m.insert((*k).into(), v.clone());
    }
    Dynamic::from_map(m)
}

fn strings(items: &[&str]) -> Dynamic {
    Dynamic::from_array(items.iter().map(|s| Dynamic::from(s.to_string())).collect())
}

fn result(output: Dynamic, id: &str) -> Dynamic {
    map(&[
        ("agent_id", Dynamic::from(id.to_string())),
        ("success", Dynamic::from(true)),
        ("output", output),
        ("duration_ms", Dynamic::from(1000_i64)),
        ("tokens_used", Dynamic::from(500_i64)),
    ])
}

fn branch_of(label: &str) -> String {
    label.rsplit(':').next().unwrap_or("").to_string()
}

fn respond(host: &mut Host, scenario: &str, prompt: &str, label: &str) -> Dynamic {
    host.labels.push(label.to_string());
    if scenario == "canned" {
        return result(map(&[("stub", Dynamic::from(true))]), "stub");
    }
    let id = format!("agent-{}", host.labels.len());
    if label == "ba" {
        return result(
            map(&[
                ("summary", Dynamic::from("Add a health check.".to_string())),
                ("in_scope", strings(&["GET /health returns ok"])),
                ("out_of_scope", strings(&["metrics"])),
                ("acceptance", strings(&["AC-1 [happy] GET /health -> 200 ok", "AC-2 [run] start the app -> /health answers"])),
                ("diagram", Dynamic::from("flowchart TD\n  probe[Probe calls /health] --> app[App answers ok]".to_string())),
            ]),
            &id,
        );
    }
    if label == "chief" {
        let change0 = map(&[
            ("title", Dynamic::from("Health route".to_string())),
            ("detail", Dynamic::from("Add GET /health.".to_string())),
            ("crosses_boundary", Dynamic::from(false)),
            ("acceptance", strings(&["AC-1"])),
            ("files", strings(&["app.py", "test_app.py"])),
            ("depends_on", Dynamic::from_array(Array::new())),
        ]);
        let change1 = map(&[
            ("title", Dynamic::from("Start script probes health".to_string())),
            ("detail", Dynamic::from("start.sh waits for /health.".to_string())),
            ("crosses_boundary", Dynamic::from(true)),
            ("acceptance", strings(&["AC-2"])),
            ("files", strings(&["start.sh"])),
            ("depends_on", Dynamic::from_array(vec![Dynamic::from(0_i64)])),
        ]);
        return result(map(&[("changes", Dynamic::from_array(vec![change0, change1]))]), &id);
    }
    if label.starts_with("architect:") {
        return result(map(&[("shape", Dynamic::from("start.sh calls curl /health".to_string()))]), &id);
    }
    if label.starts_with("engineer:merge:") {
        let b = branch_of(label);
        let sha = host.shas.get(&b).cloned().unwrap_or_default();
        return result(
            map(&[
                ("merged", Dynamic::from(true)),
                ("sha", Dynamic::from(sha.clone())),
                ("evidence", Dynamic::from(format!("rev-parse {} merged", sha))),
            ]),
            &id,
        );
    }
    if label.starts_with("engineer:") {
        let b = branch_of(label);
        host.counter += 1;
        let sha = format!("{:040x}", host.counter as u128 * 0x1111_1111_1111_u128);
        host.shas.insert(b.clone(), sha.clone());
        return result(
            map(&[
                ("sha", Dynamic::from(sha.clone())),
                ("evidence", Dynamic::from(format!("committed {} ; python3 test_app.py passed", sha))),
            ]),
            &id,
        );
    }
    if label == "qa:integration" {
        return result(
            map(&[
                ("passed", Dynamic::from(true)),
                ("sha", Dynamic::from("f".repeat(40))),
                ("evidence", Dynamic::from("HEAD ffff python3 test_app.py passed".to_string())),
            ]),
            &id,
        );
    }
    if label.starts_with("qa:") || label.starts_with("security:") {
        let b = branch_of(label);
        let sha = host.shas.get(&b).cloned().unwrap_or_default();
        let mut evidence = format!("checked {} with python3 test_app.py, all passed", sha);
        if label.starts_with("security:") {
            assert!(prompt.contains("gitleaks"), "security order must ask for gitleaks");
            if scenario != "gitleaks-missing" {
                evidence = format!("git show {} reviewed. gitleaks: pass", sha);
            } else {
                evidence = format!("git show {} reviewed. gitleaks: missing", sha);
            }
        }
        return result(
            map(&[
                ("passed", Dynamic::from(true)),
                ("sha", Dynamic::from(sha)),
                ("evidence", Dynamic::from(evidence)),
            ]),
            &id,
        );
    }
    panic!("unexpected agent label {}", label);
}

fn stop(msg: &str) -> Box<EvalAltResult> {
    Box::new(EvalAltResult::ErrorRuntime(Dynamic::from(msg.to_string()), Position::NONE))
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.len() != 3 {
        eprintln!("usage: rhai-smoke canned|live|gitleaks-missing|parse PATH");
        std::process::exit(2);
    }
    let scenario = args[1].clone();
    let source = std::fs::read_to_string(&args[2]).expect("read script");
    let host = Rc::new(RefCell::new(Host::default()));
    let mut engine = Engine::new();
    engine.set_max_expr_depths(256, 256);

    let h = host.clone();
    engine.register_fn("log", move |s: &str| h.borrow_mut().logs.push(s.to_string()));
    let h = host.clone();
    engine.register_fn("phase", move |s: &str| h.borrow_mut().phases.push(s.to_string()));
    let h = host.clone();
    engine.register_fn("await_user", move |_who: &str, s: &str| h.borrow_mut().gates.push(s.to_string()));
    engine.register_fn("pause", |_k: &str, s: &str| -> Result<(), Box<EvalAltResult>> { Err(stop(&format!("pause: {}", s))) });
    let h = host.clone();
    engine.register_fn("complete", move |m: Map| -> Result<(), Box<EvalAltResult>> {
        h.borrow_mut().done = Some(m);
        Err(stop("__complete__"))
    });
    engine.register_fn("json_encode", |d: Dynamic| serde_json::to_string(&d).unwrap_or_default());
    engine.register_fn("write_scratch_file", |name: &str, _body: &str| format!("/tmp/{}", name));
    let (h, sc) = (host.clone(), scenario.clone());
    engine.register_fn("agent", move |prompt: &str, opts: Map| -> Dynamic {
        let label = opts.get("label").map(|d| d.to_string()).unwrap_or_default();
        respond(&mut h.borrow_mut(), &sc, prompt, &label)
    });
    let (h, sc) = (host.clone(), scenario.clone());
    engine.register_fn("parallel", move |jobs: Array| -> Array {
        jobs.into_iter()
            .map(|j| {
                let m = j.cast::<Map>();
                let prompt = m.get("prompt").map(|d| d.to_string()).unwrap_or_default();
                let label = m.get("label").map(|d| d.to_string()).unwrap_or_default();
                respond(&mut h.borrow_mut(), &sc, &prompt, &label)
            })
            .collect()
    });

    let ast = match engine.compile(&source) {
        Ok(ast) => ast,
        Err(e) => {
            eprintln!("FAIL parse: {}", e);
            std::process::exit(1);
        }
    };
    if scenario == "parse" {
        println!("PASS parse");
        return;
    }
    let mut scope = Scope::new();
    let goal = map(&[
        ("goal", Dynamic::from("Add a health check to the API".to_string())),
        ("project", Dynamic::from(".".to_string())),
        ("max_changes", Dynamic::from(3_i64)),
    ]);
    scope.push_dynamic("args", goal);
    if let Err(e) = engine.run_ast_with_scope(&mut scope, &ast) {
        if !e.to_string().contains("__complete__") {
            eprintln!("FAIL run: {}", e);
            std::process::exit(1);
        }
    }
    let host = host.borrow();
    let done = host.done.clone().unwrap_or_default();
    let status = done.get("status").map(|d| d.to_string()).unwrap_or_default();
    let summary = done.get("summary").map(|d| d.to_string()).unwrap_or_default();
    let mut fails: Vec<String> = Vec::new();
    let mut need = |ok: bool, msg: &str| if !ok { fails.push(msg.to_string()) };
    match scenario.as_str() {
        "canned" => {
            need(status == "signed", "canned run ends signed");
            need(host.gates.is_empty(), "canned run does not stop for the user");
        }
        "live" => {
            need(status == "released", &format!("live run ends released, got {} ({})", status, summary));
            need(host.gates.len() == 3, &format!("three stops, got {}", host.gates.len()));
            need(host.gates.first().map_or(false, |g| g.contains("Probe calls /health")), "proposal uses the BA diagram");
            let change0 = host.labels.iter().position(|l| l == "engineer:feature/c0-health-route");
            let change1 = host.labels.iter().position(|l| l == "engineer:feature/c1-start-script-probes-health");
            need(change0.is_some() && change1.is_some() && change0 < change1, "c1 builds after c0");
            need(host.logs.iter().any(|l| l.contains("branch feature/c0-health-route")), "status log names the branch");
            need(host.logs.iter().any(|l| l.contains("wave 2")), "c1 builds in wave 2");
            need(host.labels.iter().any(|l| l == "architect:feature/c1-start-script-probes-health"), "boundary change gets an Architect");
            need(host.labels.iter().any(|l| l == "qa:integration"), "merged HEAD gets one integration check");
            need(summary.starts_with("2 merged"), &format!("both changes merge, got {}", summary));
        }
        "gitleaks-missing" => {
            need(status == "blocked", &format!("no release without gitleaks: pass, got {}", status));
            need(host.labels.iter().any(|l| l.starts_with("engineer:rework:")), "a failed Security verdict gets one rework");
            need(!host.labels.iter().any(|l| l.starts_with("engineer:merge:")), "nothing merges");
        }
        other => {
            eprintln!("unknown scenario {}", other);
            std::process::exit(2);
        }
    }
    if fails.is_empty() {
        println!("PASS {} ({}: {})", scenario, status, summary);
    } else {
        eprintln!("labels: {:?}", host.labels); eprintln!("logs: {:?}", host.logs);
        for f in &fails {
            println!("FAIL {}", f);
        }
        std::process::exit(1);
    }
}
