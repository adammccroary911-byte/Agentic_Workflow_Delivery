# Chief desk contract

Seats are Chief, BA, Architect, Engineer, QA, and Security.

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
