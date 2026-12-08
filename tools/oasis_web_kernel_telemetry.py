"""
OASIS SOVEREIGN WEB TERMINAL KERNEL BRIDGE
Loads core-engine/liboasis_kernel.dylib via ctypes with ABI sizeof verification
and exposes JSON telemetry + Web Terminal monitor at /kernel-ui.
GNU AGPL-3.0, Mariano Panzano Caballé
"""
import ctypes
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIB_PATH = ROOT / "core-engine" / "liboasis_kernel.dylib"

class OasisKernelState(ctypes.Structure):
    _fields_ = [
        ("phase", ctypes.c_uint64),
        ("tokens_fp32", ctypes.c_uint64),
        ("max_tokens_fp32", ctypes.c_uint64),
        ("refill_per_ns_fp32", ctypes.c_uint64),
        ("last_ns", ctypes.c_uint64),
        ("admitted_count", ctypes.c_uint64),
        ("throttled_count", ctypes.c_uint64),
        ("acl_mask", ctypes.c_uint16),
        ("_pad", ctypes.c_uint16 * 3),
    ]

class C99KernelBridge:
    def __init__(self, rate_per_sec: int = 182, burst_cap: int = 8, seed: int = 20261208):
        self.lib = ctypes.CDLL(str(LIB_PATH))
        self.lib.oasis_kernel_sizeof_state.argtypes = []
        self.lib.oasis_kernel_sizeof_state.restype = ctypes.c_uint64

        c_size = int(self.lib.oasis_kernel_sizeof_state())
        py_size = ctypes.sizeof(OasisKernelState)
        if c_size != py_size or c_size != 64:
            raise RuntimeError(f"ABI struct mismatch: C sizeof={c_size}, ctypes sizeof={py_size}")

        self.lib.oasis_kernel_init.argtypes = [
            ctypes.POINTER(OasisKernelState),
            ctypes.c_uint64,
            ctypes.c_uint64,
            ctypes.c_uint64,
            ctypes.c_uint64,
        ]
        self.lib.oasis_kernel_init.restype = None

        self.lib.oasis_kernel_set_acl.argtypes = [
            ctypes.POINTER(OasisKernelState),
            ctypes.c_uint16,
        ]
        self.lib.oasis_kernel_set_acl.restype = None

        self.lib.oasis_kernel_schedule_ns.argtypes = [
            ctypes.POINTER(OasisKernelState),
            ctypes.c_uint64,
            ctypes.c_uint64,
        ]
        self.lib.oasis_kernel_schedule_ns.restype = ctypes.c_int64

        self.state = OasisKernelState()
        self.lock = threading.Lock()
        self.rate_per_sec = rate_per_sec
        self.burst_cap = burst_cap
        self.lib.oasis_kernel_init(
            ctypes.byref(self.state),
            seed,
            rate_per_sec,
            burst_cap,
            time.monotonic_ns(),
        )

    def set_acl(self, mask: int) -> None:
        with self.lock:
            self.lib.oasis_kernel_set_acl(ctypes.byref(self.state), mask & 0xFFFF)

    def schedule(self, window_ms: float = 60.0) -> dict:
        now_ns = time.monotonic_ns()
        window_ns = int(window_ms * 1_000_000)
        with self.lock:
            t0 = time.perf_counter_ns()
            delay_ns = self.lib.oasis_kernel_schedule_ns(
                ctypes.byref(self.state),
                now_ns,
                window_ns,
            )
            bridge_call_ns = time.perf_counter_ns() - t0
            admitted = delay_ns >= 0
            return {
                "admitted": admitted,
                "pacing_delay_ns": int(delay_ns) if admitted else -1,
                "pacing_delay_ms": round(delay_ns / 1e6, 4) if admitted else -1.0,
                "bridge_call_ns": int(bridge_call_ns),
                "acl_mask": f"0x{self.state.acl_mask:04x}",
                "phase_hex": f"0x{self.state.phase:016x}",
                "tokens_available": round(self.state.tokens_fp32 / (1 << 32), 3),
                "admitted_total": int(self.state.admitted_count),
                "throttled_total": int(self.state.throttled_count),
            }

    def telemetry(self) -> dict:
        with self.lock:
            total = self.state.admitted_count + self.state.throttled_count
            adm_pct = round(100.0 * self.state.admitted_count / total, 2) if total else 100.0
            return {
                "kernel_library": str(LIB_PATH.name),
                "abi_struct_bytes": ctypes.sizeof(OasisKernelState),
                "ovrp_engine": "OVRP v2.1.0",
                "dois": {
                    "ovrp_v2_1": "10.5281/zenodo.24948470",
                    "regime_map_5": "10.5281/zenodo.24950196",
                    "complete_study_8": "10.5281/zenodo.24951632",
                    "master_compendium": "10.5281/zenodo.24936323",
                },
                "rate_limit_req_s": self.rate_per_sec,
                "burst_capacity": self.burst_cap,
                "acl_mask": f"0x{self.state.acl_mask:04x}",
                "weyl_phase_hex": f"0x{self.state.phase:016x}",
                "tokens_available": round(self.state.tokens_fp32 / (1 << 32), 3),
                "admitted_total": int(self.state.admitted_count),
                "throttled_total": int(self.state.throttled_count),
                "admission_rate_pct": adm_pct,
            }

WEB_TERMINAL_KERNEL_HTML = """<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <title>Oasis Sovereign Web Terminal — C99 Kernel Telemetry</title>
  <style>
    body { background:#0b0f14; color:#e6edf3; font-family:ui-monospace,SFMono-Regular,Menlo,monospace; margin:24px; }
    .card { background:#121821; border:1px solid #263241; border-radius:8px; padding:16px; margin-bottom:16px; }
    h1 { font-size:18px; color:#58a6ff; margin:0 0 8px 0; }
    .grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:12px; }
    .metric { background:#0d131a; border:1px solid #1f2a37; padding:12px; border-radius:6px; }
    .label { font-size:11px; color:#8b949e; text-transform:uppercase; }
    .val { font-size:20px; font-weight:bold; color:#3fb950; margin-top:4px; }
    button { background:#1f6feb; color:#fff; border:none; padding:8px 14px; border-radius:6px; cursor:pointer; font-family:inherit; margin-right:8px; }
    button:hover { background:#388bfd; }
    pre { background:#090d12; padding:12px; border-radius:6px; overflow-x:auto; font-size:12px; color:#c9d1d9; }
  </style>
</head>
<body>
  <div class="card">
    <h1>OASIS SOVEREIGN WEB TERMINAL — C99 MICROKERNEL LIVE MONITOR</h1>
    <div>DOIs: 10.5281/zenodo.24948470 (OVRP v2.1) · 10.5281/zenodo.24951632 (Empirical Study) · BitMaskOS 0x8800</div>
  </div>
  <div class="card grid" id="metrics"></div>
  <div class="card">
    <button onclick="dispatchBurst(12)">Simular ráfaga de 12 agentes (φ⁻¹ C99)</button>
    <pre id="log">Esperando telemetría del kernel C99...</pre>
  </div>
  <script>
    async function refreshTelemetry() {
      const r = await fetch('/api/kernel/telemetry');
      const d = await r.json();
      document.getElementById('metrics').innerHTML = `
        <div class="metric"><div class="label">Admitidas (HTTP 200)</div><div class="val">${d.admitted_total}</div></div>
        <div class="metric"><div class="label">Reguladas / Denegadas</div><div class="val">${d.throttled_total}</div></div>
        <div class="metric"><div class="label">Tokens Disponibles</div><div class="val">${d.tokens_available} / ${d.burst_capacity}</div></div>
        <div class="metric"><div class="label">Fase Weyl 64-bit</div><div class="val" style="font-size:14px">${d.weyl_phase_hex}</div></div>
        <div class="metric"><div class="label">Puerta Hardware</div><div class="val">${d.acl_mask}</div></div>
      `;
    }
    async function dispatchBurst(n) {
      const out = [];
      for (let i = 0; i < n; i++) {
        const r = await fetch('/api/kernel/schedule?window_ms=60');
        out.push(await r.json());
      }
      document.getElementById('log').textContent = JSON.stringify(out, null, 2);
      refreshTelemetry();
    }
    refreshTelemetry();
    setInterval(refreshTelemetry, 2000);
  </script>
</body>
</html>
"""

def make_handler(bridge: C99KernelBridge):
    class KernelTelemetryHandler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def _send_json(self, code: int, payload: dict):
            body = json.dumps(payload, indent=2).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path.startswith("/api/kernel/telemetry"):
                self._send_json(200, bridge.telemetry())
            elif self.path.startswith("/api/kernel/schedule"):
                window_ms = 60.0
                if "window_ms=" in self.path:
                    try:
                        window_ms = float(self.path.split("window_ms=")[1].split("&")[0])
                    except ValueError:
                        window_ms = 60.0
                res = bridge.schedule(window_ms=window_ms)
                self._send_json(200 if res["admitted"] else 429, res)
            elif self.path.startswith("/kernel-ui"):
                html = WEB_TERMINAL_KERNEL_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)
            else:
                self._send_json(404, {"error": "not_found"})

    return KernelTelemetryHandler

def run_self_test() -> dict:
    bridge = C99KernelBridge(rate_per_sec=182, burst_cap=8, seed=20261208)
    # 1. Prueba positiva con ACL 0x8800 activa
    allowed = bridge.schedule(window_ms=60.0)
    assert allowed["admitted"] is True and allowed["pacing_delay_ns"] >= 0

    # 2. Prueba negativa revocando ACL a 0x0000
    bridge.set_acl(0x0000)
    denied = bridge.schedule(window_ms=60.0)
    assert denied["admitted"] is False and denied["pacing_delay_ns"] == -1

    # 3. Restaurar ACL 0x8800 y probar HTTP /api/kernel/telemetry
    bridge.set_acl(0x8800)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(bridge))
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        import urllib.request
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/kernel/telemetry", timeout=3.0) as resp:
            tel = json.loads(resp.read().decode("utf-8"))
        assert tel["abi_struct_bytes"] == 64
        assert tel["admitted_total"] == 1
        assert tel["throttled_total"] == 1
        return {"ok": True, "abi_bytes": 64, "acl_allow_and_deny_verified": True, "telemetry": tel}
    finally:
        srv.shutdown()
        srv.server_close()

if __name__ == "__main__":
    import sys
    if "--self-test" in sys.argv:
        print(json.dumps(run_self_test(), indent=2))
    else:
        port = int(os.environ.get("OASIS_KERNEL_PORT", "8765"))
        bridge = C99KernelBridge()
        srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(bridge))
        print(f"🚀 Oasis Web Terminal Kernel Bridge activo en http://127.0.0.1:{port}/kernel-ui")
        srv.serve_forever()
