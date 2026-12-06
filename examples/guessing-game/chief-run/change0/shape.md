---
change: change0
status: accepted
owner_module: game.py
caller: app.py create_guess
callee: game.judge(game, raw) returning Accepted, Rejected, or Unchanged
---

# ADR: Rules stay pure; the app saves

## Context

The HTTP layer, the rules, and the store are three modules. A guess crosses all three.

## Decision

`game.judge` takes a Game and the raw text and returns a verdict. It never saves. `app.py` saves only on Accepted, through `store.GameStore.put_game` and `put_guess`.

## Consequences

Rules are unit-testable without a server or Chroma. The Engineer must not import the store from `game.py`.
