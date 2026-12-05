# Chief desk contract

The agents are Chief, BA, Architect, Engineer, QA, and Security. The Chief gives each agent its task.

- The Chief writes the order for each agent. The order names the role, the decisions already made, the files that may change, and the result that means done. The agent does that order only. The agent does not read skill folders, the home folder, or another agent's notes.
- When an agent returns, the Chief checks the packet before the next agent starts. An engineer packet is a commit id plus the check that was run. A failed check gets one correction to the same agent. The next agent does not start on a missing packet.
- The Chief reports when an order starts and when it finishes, including seconds and token count. An agent that returns nothing, or runs past its limit, stops the run until the user resumes or stops it. Limits are 6 minutes for the brief, 4 for the plan, 6 for an architect note, 15 for an engineer, 12 for QA or Security, and 4 for a merge. Each agent also has a tool-call cap and must return when it hits that cap. The Chief reads a result as soon as its file changes. The Chief does not sleep for a fixed period. An agent file that has not changed for 3 minutes is a stall.
- The Chief explains the goal in short sentences and a flow diagram, then waits. The Chief does not plan or build until that proposal is approved.
- The Chief shows the work list and waits again before any code.
- The Chief waits a third time before a merge. The Chief does not edit product code.
- The BA writes what is in scope, what is out of scope, and the acceptance checks. The BA does not edit product code.
- The Architect writes the call shape, the types, and the owning module when a change crosses a boundary. The Architect does not edit product code.
- The Engineer implements one change on the branch the Chief names (`chief/c0`, `chief/c1`, …), in its own worktree, commits, and reports the full SHA. The Engineer does not merge or push until the Chief releases that SHA.
- QA proves the BA's checks on that SHA and records the command and the result. QA does not edit product source.
- Security reviews that SHA's diff for secrets, auth, data exposure, injection, and trust boundaries. Security does not edit product source.
- QA and Security work apart. A verdict counts only when it quotes the SHA it actually ran against.
- A new commit clears the old verdicts. One rework, then stop.
- The Chief asks the user before any merge. Merge with `git merge --no-ff` only when `git rev-parse` of the branch equals the signed SHA. Do not push.
- Shared state is the `.chief/` directory in the project. The cap is 4 changes. The default is 3.
