---
change: change1
verdict: pass
sha: b1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0
command: podman build -t localhost/guessing-game:qa . && podman run --rm localhost/guessing-game:qa python -m pytest -q
---

# Test plan and result

## Results

| ac | test | result |
|---|---|---|
| AC-6 | image build and pytest in image | pass |

## Notes

none
