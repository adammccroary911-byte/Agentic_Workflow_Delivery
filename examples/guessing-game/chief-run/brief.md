---
owner: ba
status: ready
---

# Requirements

## Summary

A browser page plays a 1 to 100 guessing game with three tries and Hot, Warm, or Cold hints. Each game and accepted guess is saved in a local Chroma folder. A container image and CI wrap it.

## In scope

- Start a game, guess, see a hint word in its colour, win or lose after three tries.
- Save each game and accepted guess.
- `start_game.sh`, a Containerfile, and a CI workflow.

## Out of scope

- Accounts, leaderboards, and publishing the image.

## Acceptance

- AC-1 [happy] click Start, then guess 6 away from the secret -> status playing and Warm in orange
- AC-2 [happy] guess the secret -> status won and the hint is empty
- AC-3 [error] guess the letter A -> rejected, tries left stays 3, no guess row saved
- AC-4 [persist] start a game, then open the Chroma folder with a new client -> the game row is there
- AC-5 [run] run ./start_game.sh on a fresh checkout -> the page answers on port 8000
- AC-6 [run] build the Containerfile and run the tests in the image -> both exit 0
- AC-7 [run] push a branch -> CI runs the tests, gitleaks, and the image build

## Diagram

flowchart TD
  person[Person clicks Start and types a guess] --> app[Python app judges the guess]
  app --> saved[Game and guess saved in local Chroma]
  saved --> page[Page shows the hint word in its colour]
