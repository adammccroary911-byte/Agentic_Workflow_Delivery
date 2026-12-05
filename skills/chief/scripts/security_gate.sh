#!/bin/sh
# Security gate: gitleaks over the commits a change adds.
# Usage: security_gate.sh BASE SHA [REPO]
# Prints one line, "gitleaks: pass", "gitleaks: fail", or "gitleaks: missing".
# Findings print as rule and file only. Secret values are always redacted.
# Exit 0 pass, 1 findings, 3 gitleaks is not installed (escalate, do not pass).
set -eu

if [ $# -lt 2 ]; then
  echo "usage: security_gate.sh BASE SHA [REPO]" >&2
  exit 2
fi
BASE=$1
SHA=$2
REPO=${3:-.}
GL=${GITLEAKS:-$(command -v gitleaks || true)}

if [ -z "$GL" ] || [ ! -x "$GL" ]; then
  echo "gitleaks: missing"
  exit 3
fi

REPORT=$(mktemp)
trap 'rm -f "$REPORT"' EXIT
set +e
"$GL" git "$REPO" --redact --no-banner --log-level error \
  --log-opts="$BASE..$SHA" --report-format json --report-path "$REPORT" >/dev/null 2>&1
CODE=$?
set -e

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
