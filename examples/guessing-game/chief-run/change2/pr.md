---
change: change2
sha: c2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0e1
---

# Add feature and main CI pipelines

## Summary

Feature branches run gitleaks on the pushed range, tests, and the image build. Main runs full-history gitleaks and the same checks.

## Changes

- .github/workflows/feature.yml
- .github/workflows/main.yml

## Acceptance

- AC-7: actionlint passes; workflow runs on push

## Risks

low: read-only token, no secrets, no publish.

## Rollback

git revert -m 1 of the merge commit. No data step.
