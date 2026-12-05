# Proposal

You open a page and click Start. The computer picks a number from 1 to 100. You type a guess. The computer says Hot, Warm, or Cold. You get three tries. Each game and guess is saved in a folder on this machine. One command starts it. A container image and CI check it on every push.

```mermaid
flowchart TD
  person[Person clicks Start and types a guess] --> app[Python app judges the guess]
  app --> saved[Game and guess saved in local Chroma]
  saved --> page[Page shows the hint word in its colour]
```

Approved by the user at stop 1.
