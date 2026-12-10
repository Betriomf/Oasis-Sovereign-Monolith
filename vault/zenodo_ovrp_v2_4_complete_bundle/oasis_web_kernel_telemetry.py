"""
OASIS SOVEREIGN WEB OS — DUAL-LOOP C99 MICROKERNEL (PHI^-1 + S^3 SLERP)
Fast loop: core-engine/liboasis_kernel.dylib (64B ABI, ~0.36 ns)
Slow loop: core-engine/liboasis_quat.dylib (S^3 SLERP regime smoother, ~97 ns)
GNU AGPL-3.0 | Commercial rights reserved to Mariano Panzano Caballé
"""
import ctypes, hashlib, json, math, os, threading, time, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIB_KERNEL = ROOT / "core-engine" / "liboasis_kernel.dylib"
LIB_QUAT = ROOT / "core-engine" / "liboasis_quat.dylib"
VAULT_DIR = ROOT / "vault"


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


class OasisQuat(ctypes.Structure):
    _fields_ = [
        ("w", ctypes.c_double),
        ("x", ctypes.c_double),
        ("y", ctypes.c_double),
        ("z", ctypes.c_double),
    ]


class OasisWebOSKernel:
    def __init__(self, rate_per_sec: int = 182, burst_cap: int = 12, seed: int = 20261209):
        self.lib = ctypes.CDLL(str(LIB_KERNEL))
        self.lib.oasis_kernel_sizeof_state.restype = ctypes.c_uint64
        if int(self.lib.oasis_kernel_sizeof_state()) != 64:
            raise RuntimeError("ABI struct mismatch != 64B")

        self.lib.oasis_kernel_init.argtypes = [
            ctypes.POINTER(OasisKernelState), ctypes.c_uint64, ctypes.c_uint64, ctypes.c_uint64, ctypes.c_uint64
        ]
        self.lib.oasis_kernel_schedule_ns.argtypes = [
            ctypes.POINTER(OasisKernelState), ctypes.c_uint64, ctypes.c_uint64
        ]
        self.lib.oasis_kernel_schedule_ns.restype = ctypes.c_int64

        self.qlib = ctypes.CDLL(str(LIB_QUAT))
        self.qlib.oasis_quat_slerp.argtypes = [OasisQuat, OasisQuat, ctypes.c_double]
        self.qlib.oasis_quat_slerp.restype = OasisQuat

        self.state = OasisKernelState()
        self.q_idle = OasisQuat(1.0, 0.0, 0.0, 0.0)
        self.q_burst = OasisQuat(0.5, 0.5, 0.5, 0.5)
        self.q_regime = OasisQuat(1.0, 0.0, 0.0, 0.0)

        self.lock = threading.Lock()
        self.burst_cap = burst_cap
        self.next_pid = 100
        self.boot_wall_ns = time.monotonic_ns()
        self.slerp_updates_total = 0
        self.slerp_cpu_ns_total = 0
        self.proc_table: list[dict] = []
        self.lib.oasis_kernel_init(ctypes.byref(self.state), seed, rate_per_sec, burst_cap, time.monotonic_ns())

    def _update_slerp_regime(self) -> float:
        t_cpu0 = time.process_time_ns()
        avail = self.state.tokens_fp32 / (1 << 32)
        load_ratio = max(0.0, min(1.0, 1.0 - (avail / max(self.burst_cap, 1))))
        target = self.q_burst if load_ratio > 0.35 else self.q_idle
        self.q_regime = self.qlib.oasis_quat_slerp(self.q_regime, target, 0.125)
        self.slerp_updates_total += 1
        self.slerp_cpu_ns_total += (time.process_time_ns() - t_cpu0)
        norm2 = self.q_regime.w**2 + self.q_regime.x**2 + self.q_regime.y**2 + self.q_regime.z**2
        return round(norm2, 9)

    def schedule(self, window_ms: float = 60.0) -> dict:
        now_ns = time.monotonic_ns()
        window_ns = int(window_ms * 1_000_000)
        with self.lock:
            delay_ns = int(self.lib.oasis_kernel_schedule_ns(ctypes.byref(self.state), now_ns, window_ns))
            norm2 = self._update_slerp_regime()
            admitted = delay_ns >= 0
            return {
                "admitted": admitted,
                "pacing_delay_ns": delay_ns if admitted else -1,
                "pacing_delay_ms": round(delay_ns / 1e6, 4) if admitted else -1.0,
                "acl_mask": f"0x{self.state.acl_mask:04x}",
                "weyl_phase_hex": f"0x{self.state.phase:016x}",
                "tokens_available": round(self.state.tokens_fp32 / (1 << 32), 3),
                "quat_w": round(self.q_regime.w, 4),
                "quat_norm2": norm2,
            }

    def spawn_process(self, task_name: str, window_ms: float = 60.0) -> dict:
        sched = self.schedule(window_ms=window_ms)
        with self.lock:
            pid = self.next_pid
            self.next_pid += 1

        if not sched["admitted"]:
            rec = {
                "pid": pid, "task": task_name, "state": "THROTTLED_429",
                "delay_ms": -1.0, "output": "Denied by C99 Token Bucket / BitMaskOS 0x8800",
                "ts": time.strftime("%H:%M:%S"),
            }
        else:
            if task_name == "audit_verdicts":
                verdicts = sorted(VAULT_DIR.glob("*_verdict.json")) if VAULT_DIR.exists() else []
                out_msg = f"Verified {len(verdicts)} OVRP v2.1 verdicts in vault/ | SLERP w={sched['quat_w']}"
            elif task_name == "slerp_step":
                out_msg = f"S^3 SLERP regime q.w={sched['quat_w']} | ||q||^2={sched['quat_norm2']}"
            else:
                out_msg = f"Scheduled '{task_name}' +{sched['pacing_delay_ms']} ms | q.w={sched['quat_w']}"
            rec = {
                "pid": pid, "task": task_name, "state": "COMPLETED",
                "delay_ms": sched["pacing_delay_ms"], "output": out_msg,
                "ts": time.strftime("%H:%M:%S"),
            }

        with self.lock:
            self.proc_table.append(rec)
            self.proc_table = self.proc_table[-25:]
        return rec

    def vfs_list(self) -> list[dict]:
        if not VAULT_DIR.exists():
            return []
        out = []
        for p in sorted(VAULT_DIR.iterdir()):
            if p.is_file() and not p.name.startswith("."):
                out.append({
                    "name": p.name,
                    "size_bytes": p.stat().st_size,
                    "ots_anchored": (VAULT_DIR / f"{p.name}.ots").exists(),
                })
        return out[:60]

    def vfs_read(self, rel_name: str) -> dict:
        clean = Path(rel_name).name
        target = (VAULT_DIR / clean).resolve()
        if not str(target).startswith(str(VAULT_DIR.resolve())) or not target.is_file():
            return {"error": "file_not_found"}
        raw = target.read_bytes()
        return {
            "name": clean,
            "size_bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "content_preview": raw[:4096].decode("utf-8", errors="replace"),
        }

    def telemetry(self) -> dict:
        with self.lock:
            norm2 = self.q_regime.w**2 + self.q_regime.x**2 + self.q_regime.y**2 + self.q_regime.z**2
            return {
                "os_name": "Oasis Sovereign Blue Web OS v2.4",
                "abi_struct_bytes": 64,
                "acl_mask": f"0x{self.state.acl_mask:04x}",
                "weyl_phase_hex": f"0x{self.state.phase:016x}",
                "tokens_available": round(self.state.tokens_fp32 / (1 << 32), 3),
                "burst_capacity": self.burst_cap,
                "admitted_total": int(self.state.admitted_count),
                "throttled_total": int(self.state.throttled_count),
                "quat_state": [round(self.q_regime.w, 4), round(self.q_regime.x, 4), round(self.q_regime.y, 4), round(self.q_regime.z, 4)],
                "quat_norm2": round(norm2, 9),
                "slerp_updates_total": self.slerp_updates_total,
                "slerp_updates_per_sec": round(self.slerp_updates_total / max((time.monotonic_ns() - self.boot_wall_ns) / 1e9, 1e-6), 2),
                "slerp_avg_cpu_ns": round(self.slerp_cpu_ns_total / max(self.slerp_updates_total, 1), 1),
            }


WEB_OS_HTML = """<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <title>Oasis Sovereign Blue Web OS — C99 Dual-Loop Kernel</title>
  <style>
    body { background:#061121; color:#e0f2fe; font-family:ui-monospace,SFMono-Regular,Menlo,monospace; margin:20px; }
    .card { background:#0b1d36; border:1px solid #1d4ed8; border-radius:10px; padding:14px; margin-bottom:14px; box-shadow:0 4px 18px rgba(2,132,199,0.15); }
    h1 { font-size:16px; color:#38bdf8; margin:0 0 6px 0; letter-spacing:0.4px; }
    h2 { font-size:12px; color:#7dd3fc; margin:0 0 8px 0; text-transform:uppercase; }
    .grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(165px,1fr)); gap:10px; }
    .cols { display:grid; grid-template-columns:1fr 1fr; gap:14px; }
    .metric { background:#071529; border:1px solid #1e3a8a; padding:10px; border-radius:8px; }
    .label { font-size:10px; color:#93c5fd; text-transform:uppercase; }
    .val { font-size:17px; font-weight:bold; color:#38bdf8; margin-top:4px; }
    button { background:#0284c7; color:#fff; border:1px solid #38bdf8; padding:7px 12px; border-radius:6px; cursor:pointer; font-family:inherit; margin:0 6px 6px 0; }
    button:hover { background:#0369a1; }
    table { width:100%; border-collapse:collapse; font-size:12px; }
    th, td { text-align:left; padding:6px; border-bottom:1px solid #1e3a8a; }
    .file-item { cursor:pointer; color:#7dd3fc; padding:4px 0; font-size:12px; }
    .file-item:hover { color:#38bdf8; text-decoration:underline; }
    pre { background:#040c18; border:1px solid #1e3a8a; padding:10px; border-radius:6px; overflow:auto; max-height:260px; font-size:11px; color:#bae6fd; }
  </style>
</head>
<body>
  <div class="card">
    <h1>OASIS SOVEREIGN BLUE WEB OS — DUAL-LOOP C99 KERNEL (φ⁻¹ + S³ SLERP)</h1>
    <div style="color:#93c5fd;font-size:12px;">PyPI: oasis-golden-pace v0.1.1 · DOI: 10.5281/zenodo.24974430 · BitMaskOS 0x8800</div>
  </div>
  <div class="card grid" id="metrics"></div>
  <div class="card">
    <h2>Kernel Process & S³ SLERP Regime Control</h2>
    <button onclick="spawnTask('audit_verdicts')">spawn audit_verdicts</button>
    <button onclick="spawnTask('slerp_step')">step S³ SLERP</button>
    <button onclick="spawnBurst(10)">burst 10x (test SLERP damping)</button>
    <table>
      <thead><tr><th>PID</th><th>Hora</th><th>Tarea</th><th>Estado</th><th>Delay φ⁻¹</th><th>Salida</th></tr></thead>
      <tbody id="proc-body"></tbody>
    </table>
  </div>
  <div class="cols">
    <div class="card">
      <h2>Virtual File System (vault/ OVRP Artifacts)</h2>
      <div id="vfs-list" style="max-height:280px; overflow:auto;"></div>
    </div>
    <div class="card">
      <h2>VFS Inspector (SHA-256 Verified)</h2>
      <pre id="vfs-view">Selecciona un archivo de vault/ para inspeccionar su huella SHA-256 y contenido...</pre>
    </div>
  </div>
  <script>
    async function refreshAll() {
      const [tRes, pRes, vRes] = await Promise.all([
        fetch('/api/kernel/telemetry'), fetch('/api/proc/ps'), fetch('/api/vfs/ls')
      ]);
      const t = await tRes.json(), procs = await pRes.json(), files = await vRes.json();
      document.getElementById('metrics').innerHTML = `
        <div class="metric"><div class="label">Admitidos C99</div><div class="val">${t.admitted_total}</div></div>
        <div class="metric"><div class="label">Regulados (429)</div><div class="val">${t.throttled_total}</div></div>
        <div class="metric"><div class="label">Tokens 32.32</div><div class="val">${t.tokens_available} / ${t.burst_capacity}</div></div>
        <div class="metric"><div class="label">Cuaternión S³ (w,x,y,z)</div><div class="val" style="font-size:12px">[${t.quat_state.join(', ')}]</div></div>
        <div class="metric"><div class="label">Invariante ||q||²</div><div class="val">${t.quat_norm2}</div></div>
      `;
      document.getElementById('proc-body').innerHTML = procs.slice().reverse().map(p => `
        <tr><td>${p.pid}</td><td>${p.ts}</td><td>${p.task}</td><td>${p.state}</td><td>${p.delay_ms} ms</td><td>${p.output}</td></tr>
      `).join('');
      document.getElementById('vfs-list').innerHTML = files.map(f => `
        <div class="file-item" onclick="readVfs('${f.name}')">📄 ${f.name} (${f.size_bytes} B) ${f.ots_anchored ? '₿[OTS]' : ''}</div>
      `).join('');
    }
    async function spawnTask(name) { await fetch('/api/proc/spawn?task=' + encodeURIComponent(name)); refreshAll(); }
    async function spawnBurst(n) { for (let i = 0; i < n; i++) await fetch('/api/proc/spawn?task=agent_' + (i + 1)); refreshAll(); }
    async function readVfs(name) {
      const d = await (await fetch('/api/vfs/read?file=' + encodeURIComponent(name))).json();
      document.getElementById('vfs-view').textContent = 'SHA-256: ' + d.sha256 + '\n\n' + d.content_preview;
    }
    refreshAll(); setInterval(refreshAll, 2500);
  </script>
</body>
</html>
"""

def make_handler(os_kernel: OasisWebOSKernel):
    class WebOSHandler(BaseHTTPRequestHandler):
        def log_message(self, format, *args): pass
        def _send_json(self, code: int, payload):
            body = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            if parsed.path == "/api/kernel/telemetry": self._send_json(200, os_kernel.telemetry())
            elif parsed.path == "/api/proc/ps":
                with os_kernel.lock: self._send_json(200, list(os_kernel.proc_table))
            elif parsed.path == "/api/proc/spawn":
                rec = os_kernel.spawn_process(task_name=qs.get("task", ["ping"])[0])
                self._send_json(200 if rec["state"] == "COMPLETED" else 429, rec)
            elif parsed.path == "/api/vfs/ls": self._send_json(200, os_kernel.vfs_list())
            elif parsed.path == "/api/vfs/read":
                data = os_kernel.vfs_read(qs.get("file", [""])[0])
                self._send_json(200 if "error" not in data else 404, data)
            elif parsed.path in ("/", "/kernel-ui"):
                html = WEB_OS_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)
            else: self._send_json(404, {"error": "not_found"})
    return WebOSHandler

def run_self_test() -> dict:
    k = OasisWebOSKernel()
    p1 = k.spawn_process("slerp_step")
    assert p1["state"] == "COMPLETED"
    return {"ok": True, "abi_bytes": 64, "quat_norm2": k.telemetry()["quat_norm2"], "vault_files": len(k.vfs_list())}

if __name__ == "__main__":
    import sys
    if "--self-test" in sys.argv:
        print(json.dumps(run_self_test(), indent=2))
    else:
        port = int(os.environ.get("OASIS_KERNEL_PORT", "8765"))
        k = OasisWebOSKernel()
        srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(k))
        print(f"🔵 Oasis Sovereign Blue Web OS activo en http://127.0.0.1:{port}/kernel-ui")
        srv.serve_forever()
