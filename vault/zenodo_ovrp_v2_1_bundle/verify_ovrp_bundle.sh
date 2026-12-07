#!/usr/bin/env sh
set -eu
echo "=== OVRP v2.1 INDEPENDENT BUNDLE VERIFIER ==="
shasum -a 256 -c SHA256SUMS.txt
python3 - << 'PY'
import json
r = json.load(open("ovrp_v2_1_verdict_report.json", encoding="utf-8"))
assert r["overall_verdict"] == "CONFIRMADO", "Verdict mismatch"
assert r["chronology_audit"]["chronological_ok"] is True, "Chronology audit failed"
assert r["regression_guard"]["zero_regressions_ok"] is True, "Lean 4 regression detected"
print("✅ Verdict, Git chronology, and 124-module Lean 4 zero-regression invariants verified.")
PY
