#!/usr/bin/env python3
import hashlib, json, math, os, platform, sys
from datetime import datetime, timezone
from pathlib import Path

def _env_info() -> dict:
    info = {
        "captured_utc": datetime.now(timezone.utc).isoformat(),
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "platform": platform.platform(),
        "python_version": sys.version,
        "python_implementation": platform.python_implementation(),
        "python_compiler": platform.python_compiler(),
        "float_info_epsilon": float(sys.float_info.epsilon).hex(),
        "threads": {
            "OMP_NUM_THREADS": os.environ.get("OMP_NUM_THREADS"),
            "OPENBLAS_NUM_THREADS": os.environ.get("OPENBLAS_NUM_THREADS"),
            "MKL_NUM_THREADS": os.environ.get("MKL_NUM_THREADS"),
        },
    }
    try:
        import numpy as np
        info["numpy_version"] = np.__version__
    except Exception:
        info["numpy_version"] = None
    return info

def probe_harmonic_sum_stdlib(n: int = 200_000) -> float:
    acc = 0.0
    for k in range(1, n + 1):
        acc += 1.0 / k
    return acc

def probe_libm_transcendental_chain(n: int = 50_000) -> float:
    x = 0.123456789012345
    acc = 0.0
    for k in range(1, n + 1):
        x = math.sin(x + 0.001 * (k % 17)) * math.cos(x) + 0.25
        acc += math.exp(-abs(x) * 0.1) + math.log1p(abs(x))
    return acc

def probe_ill_conditioned_cancellation(n: int = 100_000) -> float:
    big = 1e12
    acc = big
    for k in range(1, n + 1):
        acc += 1.0 / (k + 0.5)
    acc -= big
    return acc

def main() -> None:
    raw_results = {
        "harmonic_sum_stdlib": float(probe_harmonic_sum_stdlib()),
        "libm_transcendental_chain": float(probe_libm_transcendental_chain()),
        "ill_conditioned_cancellation": float(probe_ill_conditioned_cancellation()),
    }
    hex_results = {k: v.hex() for k, v in sorted(raw_results.items())}
    payload = json.dumps(hex_results, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    env = _env_info()
    tag = f"{env['system']}_{env['machine']}".replace(" ", "_")
    report = {
        "probe_version": "1.0",
        "platform_tag": tag,
        "environment": env,
        "results_decimal": {k: raw_results[k] for k in sorted(raw_results)},
        "results_ieee754_hex": hex_results,
        "canonical_sha256_hex": hashlib.sha256(payload).hexdigest(),
    }
    text = json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if len(sys.argv) > 1:
        out_path = Path(sys.argv[1])
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
        print(f"OK: saved {out_path} | platform_tag={tag} | canonical_sha256_hex={report['canonical_sha256_hex']}")
    else:
        print(text)

if __name__ == "__main__":
    main()
