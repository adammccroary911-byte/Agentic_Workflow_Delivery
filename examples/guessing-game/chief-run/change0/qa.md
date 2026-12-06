---
change: change0
verdict: pass
sha: a0c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9
command: git worktree add /tmp/qa-change0 a0c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9 && cd /tmp/qa-change0 && python -m pytest -q
---

# Test plan and result

## Results

| ac | test | result |
|---|---|---|
| AC-1 | tests/test_api.py::test_warm_band | pass |
| AC-2 | tests/test_api.py::test_win | pass |
| AC-3 | tests/test_api.py::test_letter_rejected | pass |
| AC-4 | tests/test_api.py::test_game_saved | pass |
| AC-5 | tests/test_api.py::test_start_script | pass |

## Notes

none
