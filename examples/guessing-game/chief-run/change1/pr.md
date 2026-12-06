---
change: change1
sha: b1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0
---

# Add a Containerfile that runs the tests

## Summary

The image runs the app as a non-root user. The same image runs the test suite.

## Changes

- Containerfile, .dockerignore

## Acceptance

- AC-6: podman build, then pytest in the image

## Risks

low: image is local only and never pushed.

## Rollback

git revert -m 1 of the merge commit. No data step.
