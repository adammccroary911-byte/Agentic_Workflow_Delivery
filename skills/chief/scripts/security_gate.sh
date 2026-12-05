#!/bin/sh
# Security gate: gitleaks over the commits a change adds.
# Usage: security_gate.sh BASE SHA [REPO]
# Prints one line, "gitleaks: pass", "gitleaks: fail", or "gitleaks: missing".
# Findings print as rule and file only. Secret values are always redacted.
# Exit 0 pass, 1 findings or a gitleaks error, 2 bad refs or an empty range,
# 3 gitleaks is not installed (escalate, do not pass).
#
# GITLEAKS, if set, must be an executable whose version output names
# gitleaks. Both `version` and `--version` are checked, because some
# builds print only a number on `version`. A spoof such as
# GITLEAKS=/bin/true is rejected. If GITLEAKS is unset, gitleaks must
# be on PATH and pass the same check.
set -eu

if [ $# -lt 2 ]; then
  echo "usage: security_gate.sh BASE SHA [REPO]" >&2
  exit 2
fi
BASE=$1
SHA=$2
REPO=${3:-.}

fail() {
  echo "gitleaks: fail"
  if [ -n "${1:-}" ]; then
    echo "$1" >&2
  fi
  exit "${2:-1}"
}

# SHA must be a full commit, not HEAD, a branch, or a typo.
echo "$SHA" | grep -Eq '^[0-9a-f]{40}$' || fail "sha must be a full 40-character commit" 2

BASE_SHA=$(git -C "$REPO" rev-parse --verify "$BASE^{commit}" 2>/dev/null) || fail "base is not a commit in $REPO" 2
git -C "$REPO" rev-parse --verify "$SHA^{commit}" >/dev/null 2>&1 || fail "sha is not a commit in $REPO" 2

COUNT=$(git -C "$REPO" rev-list --count "$BASE_SHA..$SHA" 2>/dev/null) || fail "cannot walk $BASE_SHA..$SHA" 2
[ "$COUNT" -ge 1 ] || fail "range $BASE_SHA..$SHA is empty" 2

is_gitleaks() {
  bin=$1
  [ -n "$bin" ] && [ -x "$bin" ] || return 1
  ver=$("$bin" version 2>&1 || true)
  long=$("$bin" --version 2>&1 || true)
  echo "$ver$long" | grep -qi gitleaks
}

if [ -n "${GITLEAKS:-}" ]; then
  GL=$GITLEAKS
else
  GL=$(command -v gitleaks || true)
fi
if ! is_gitleaks "$GL"; then
  echo "gitleaks: missing"
  exit 3
fi

REPORT=$(mktemp)
LOG=$(mktemp)
trap 'rm -f "$REPORT" "$LOG"' EXIT
set +e
"$GL" git "$REPO" --redact --no-banner --log-level error \
  --log-opts="$BASE_SHA..$SHA" --report-format json --report-path "$REPORT" >"$LOG" 2>&1
CODE=$?
set -e

if grep -q ERR "$LOG" "$REPORT" 2>/dev/null; then
  fail "gitleaks log contains ERR" 1
fi

if [ "$CODE" -eq 0 ]; then
  echo "gitleaks: pass"
  exit 0
fi
echo "gitleaks: fail"
python3 - "$REPORT" <<'PY'
import json, sys
try:
    rows = json.load(open(sys.argv[1]))
except Exception:
    rows = []
for row in rows:
    print("finding %s %s" % (row.get("RuleID", "?"), row.get("File", "?")))
PY
exit 1
