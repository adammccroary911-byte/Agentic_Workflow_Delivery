---
change: c1
branch: feature/c1-containerfile
base: a0c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9
sha: b1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0
check: podman build -t localhost/guessing-game:test . && podman run --rm localhost/guessing-game:test python -m pytest -q
result: pass
self_verify: pass
files: Containerfile, .dockerignore
acs: AC-6
---

# Handoff

## Not done

nothing
