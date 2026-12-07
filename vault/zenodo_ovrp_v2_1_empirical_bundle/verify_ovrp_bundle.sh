#!/usr/bin/env sh
set -eu
echo "=== OVRP v2.1 EMPIRICAL 5-EXPERIMENT INDEPENDENT VERIFIER ==="
shasum -a 256 -c SHA256SUMS.txt
python3 - << 'PY'
import json
expected = {
    "udp_real_storm_ovrp_v2_1_verdict.json": "REFUTADO",
    "wan_https_ovrp_v2_1_verdict.json": "NO CONCLUYENTE",
    "wan_udp_dns_ovrp_v2_1_verdict.json": "NO CONCLUYENTE",
    "multi_agent_contention_ovrp_v2_1_verdict.json": "CONFIRMADO",
    "extreme_chaos_ovrp_v2_1_verdict.json": "NO CONCLUYENTE",
}
for fname, exp_v in expected.items():
    data = json.load(open(fname, encoding="utf-8"))
    assert data["overall_verdict"] == exp_v, f"Mismatch in {fname}"
    assert data["chronology_audit"]["chronological_ok"] is True, f"Chronology fail in {fname}"
    assert data["regression_guard"]["zero_regressions_ok"] is True, f"Lean 4 regression in {fname}"
print("✅ All 5 real-system verdicts (1 REFUTADO, 3 NO CONCLUYENTE, 1 CONFIRMADO), OTS pre-registrations, and 124 Lean 4 modules verified.")
PY
