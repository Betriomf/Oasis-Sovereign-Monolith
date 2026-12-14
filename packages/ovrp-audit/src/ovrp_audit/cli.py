import argparse, json
from pathlib import Path
from .engine import evaluate_experiment_v2_1, render_markdown_report

def cmd_verify(args: argparse.Namespace) -> int:
    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    chron_ok = bool(args.prereg and Path(args.prereg).exists())
    res = evaluate_experiment_v2_1(
        values=data["values"],
        threshold=data["threshold"],
        direction=data.get("direction", "less_than"),
        has_internal_control=data.get("has_internal_control", True),
        chronological_ok=chron_ok,
        delivery_pcts=data.get("delivery_pcts"),
        min_delivery_pct=data.get("min_delivery_pct", 95.0),
    )
    if args.markdown:
        print(render_markdown_report(data.get("experiment", "EXPERIMENT"), res))
    else:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0

def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="ovrp-audit", description="OVRP v2.1 benchmark verdict auditor.")
    sub = p.add_subparsers(dest="command", required=True)
    pv = sub.add_parser("verify", help="Evaluate per-seed metrics, bootstrap 95-pct CI, and delivery gates.")
    pv.add_argument("input", help="Path to JSON metrics file")
    pv.add_argument("--prereg", default="", help="Optional pre-registration path")
    pv.add_argument("--markdown", action="store_true", help="Render summary table in Markdown")
    pv.set_defaults(func=cmd_verify)
    args = p.parse_args(argv)
    return args.func(args)

if __name__ == "__main__":
    raise SystemExit(main())
