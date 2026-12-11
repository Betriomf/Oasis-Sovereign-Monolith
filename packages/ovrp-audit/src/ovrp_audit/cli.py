import argparse, json, sys
from pathlib import Path
from .engine import ENGINE_VERSION, evaluate_experiment_v2_1, verify_prereg_chronology

def cmd_verify(args):
    target = Path(args.input)
    if not target.exists():
        print(f"Error: file not found: {target}", file=sys.stderr)
        return 1
    data = json.loads(target.read_text(encoding="utf-8"))
    chron = verify_prereg_chronology(args.prereg) if args.prereg else {"chronological_ok": False, "reason": "no_prereg_supplied"}
    res = evaluate_experiment_v2_1(
        values=[float(x) for x in data["values"]],
        threshold=float(data["threshold"]),
        direction=str(data.get("direction", "less_than")),
        has_internal_control=bool(data.get("has_internal_control", True)),
        chronological_ok=bool(chron.get("chronological_ok", False)),
    )
    min_del = float(data.get("min_delivery_pct", 95.0))
    deliveries = [float(x) for x in data.get("delivery_pcts", [])]
    if deliveries:
        ok = all(d > min_del for d in deliveries)
        res["gate_delivery"] = {"min_required_pct": min_del, "min_observed_pct": min(deliveries), "passed": ok}
        if not ok:
            res["verdict"] = "NO CONCLUYENTE"
            res["reason"] = f"DELIVERY_BELOW_GATE:{min(deliveries):.2f}<= {min_del:.2f}"
    res["chronology_audit"] = chron
    res["auditor_version"] = ENGINE_VERSION
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0

def main(argv=None):
    p = argparse.ArgumentParser(prog="ovrp-audit", description="OVRP v2.1 benchmark verdict auditor.")
    sub = p.add_subparsers(dest="command", required=True)
    pv = sub.add_parser("verify", help="Evaluate per-seed metrics and delivery gates.")
    pv.add_argument("input", help="Path to JSON metrics file")
    pv.add_argument("--prereg", default="", help="Optional pre-registration path")
    pv.set_defaults(func=cmd_verify)
    args = p.parse_args(argv)
    return args.func(args)

if __name__ == "__main__":
    raise SystemExit(main())
