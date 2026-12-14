import random
from typing import Any, Dict, List, Tuple

ENGINE_VERSION = "2.2.1"

def bootstrap_ci95(values: List[float], n_boot: int = 1000, seed: int = 20261214) -> Tuple[float, float]:
    if not values:
        return (0.0, 0.0)
    rng = random.Random(seed)
    n = len(values)
    means = sorted(sum(values[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    lo = means[max(0, int(0.025 * n_boot))]
    hi = means[min(n_boot - 1, int(0.975 * n_boot))]
    return (round(lo, 6), round(hi, 6))

def evaluate_experiment_v2_1(
    values: List[float],
    threshold: float,
    direction: str = "less_than",
    has_internal_control: bool = True,
    chronological_ok: bool = False,
    delivery_pcts: List[float] | None = None,
    min_delivery_pct: float = 95.0,
) -> Dict[str, Any]:
    d_pcts = delivery_pcts if delivery_pcts is not None else [100.0] * len(values)
    min_deliv = min(d_pcts) if d_pcts else 0.0
    gate_ok = min_deliv > min_delivery_pct if min_delivery_pct < 100.0 else min_deliv >= min_delivery_pct
    ci_lo, ci_hi = bootstrap_ci95(values)

    if not gate_ok:
        return {
            "verdict": "NO CONCLUYENTE",
            "reason": f"DELIVERY_BELOW_GATE:{min_deliv:.2f}<= {min_delivery_pct:.2f}",
            "bootstrap_ci95": [ci_lo, ci_hi],
            "gate_delivery": {"min_required_pct": min_delivery_pct, "min_observed_pct": min_deliv, "passed": False},
            "auditor_version": ENGINE_VERSION,
        }

    if not chronological_ok:
        return {
            "verdict": "REFUTADO",
            "reason": "NON_CHRONOLOGICAL_OR_EDITED_PREREG",
            "bootstrap_ci95": [ci_lo, ci_hi],
            "gate_delivery": {"min_required_pct": min_delivery_pct, "min_observed_pct": min_deliv, "passed": True},
            "auditor_version": ENGINE_VERSION,
        }

    passed = all(v < threshold for v in values) if direction == "less_than" else all(v > threshold for v in values)
    if passed and has_internal_control:
        return {
            "verdict": "CONFIRMADO",
            "reason": "ALL_SEEDS_PASSED_WITH_INTERNAL_CONTROL",
            "n_runs": len(values),
            "range_min": min(values),
            "range_max": max(values),
            "bootstrap_ci95": [ci_lo, ci_hi],
            "threshold": threshold,
            "gate_delivery": {"min_required_pct": min_delivery_pct, "min_observed_pct": min_deliv, "passed": True},
            "auditor_version": ENGINE_VERSION,
        }

    return {
        "verdict": "REFUTADO",
        "reason": "ALL_SEEDS_FAILED_THRESHOLD",
        "n_runs": len(values),
        "range_min": min(values),
        "range_max": max(values),
        "bootstrap_ci95": [ci_lo, ci_hi],
        "threshold": threshold,
        "gate_delivery": {"min_required_pct": min_delivery_pct, "min_observed_pct": min_deliv, "passed": True},
        "auditor_version": ENGINE_VERSION,
    }

def render_markdown_report(experiment: str, result: Dict[str, Any]) -> str:
    ci = result.get("bootstrap_ci95", [0.0, 0.0])
    gd = result.get("gate_delivery", {})
    rows = [
        f"### OVRP v2.1 Audit Report — `{experiment}`",
        "",
        "| Metric | Value |",
        "| :--- | :--- |",
        f"| **Verdict** | `{result.get('verdict')}` |",
        f"| **Reason** | `{result.get('reason')}` |",
        f"| **Bootstrap 95% CI** | `[{ci[0]}, {ci[1]}]` |",
        f"| **Delivery Gate** | `{gd.get('min_observed_pct')}%` (min `{gd.get('min_required_pct')}%)` |",
        f"| **Auditor Version** | `{result.get('auditor_version')}` |",
    ]
    return chr(10).join(rows)
