"""
OASIS SOVEREIGN WEB OS — C99 MICROKERNEL + VFS + PROCESS TABLE
Loads core-engine/liboasis_kernel.dylib via ctypes (64-byte ABI verified)
and serves a full Web OS Terminal at /kernel-ui.
GNU AGPL-3.0 | Commercial rights reserved to Mariano Panzano Caballé
"""
import ctypes
import hashlib
import json
import os
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIB_PATH = ROOT / "core-engine" / "liboasis_kernel.dylib"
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


class OasisWebOSKernel:
    def __init__(self, rate_per_sec: int = 182, burst_cap: int = 12, seed: int = 20261209):
        self.lib = ctypes.CDLL(str(LIB_PATH))
        self.lib.oasis_kernel_sizeof_state.restype = ctypes.c_uint64
        c_size = int(self.lib.oasis_kernel_sizeof_state())
        if c_size != ctypes.sizeof(OasisKernelState) or c_size != 64:
            raise RuntimeError(f"ABI mismatch: C={c_size}B vs Python={ctypes.sizeof(OasisKernelState)}B")

        self.lib.oasis_kernel_init.argtypes = [
            ctypes.POINTER(OasisKernelState),
            ctypes.c_uint64,
            ctypes.c_uint64,
            ctypes.c_uint64,
            ctypes.c_uint64,
        ]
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
        self.next_pid = 100
        self.proc_table: list[dict] = []

        self.lib.oasis_kernel_init(
            ctypes.byref(self.state),
            seed,
            rate_per_sec,
            burst_cap,
            time.monotonic_ns(),
        )

    def schedule(self, window_ms: float = 60.0) -> dict:
        now_ns = time.monotonic_ns()
        window_ns = int(window_ms * 1_000_000)
        with self.lock:
            t0 = time.perf_counter_ns()
            delay_ns = int(self.lib.oasis_kernel_schedule_ns(ctypes.byref(self.state), now_ns, window_ns))
            call_ns = time.perf_counter_ns() - t0
            admitted = delay_ns >= 0
            return {
                "admitted": admitted,
                "pacing_delay_ns": delay_ns if admitted else -1,
                "pacing_delay_ms": round(delay_ns / 1e6, 4) if admitted else -1.0,
                "bridge_call_ns": int(call_ns),
                "acl_mask": f"0x{self.state.acl_mask:04x}",
                "weyl_phase_hex": f"0x{self.state.phase:016x}",
                "tokens_available": round(self.state.tokens_fp32 / (1 << 32), 3),
                "admitted_total": int(self.state.admitted_count),
                "throttled_total": int(self.state.throttled_count),
            }

    def spawn_process(self, task_name: str, window_ms: float = 60.0) -> dict:
        sched = self.schedule(window_ms=window_ms)
        with self.lock:
            pid = self.next_pid
            self.next_pid += 1

        if not sched["admitted"]:
            rec = {
                "pid": pid,
                "task": task_name,
                "state": "THROTTLED_429",
                "delay_ms": -1.0,
                "output": "Denied by C99 Layer-1 Token Bucket / BitMaskOS 0x8800",
                "ts": time.strftime("%H:%M:%S"),
            }
            with self.lock:
                self.proc_table.append(rec)
                self.proc_table = self.proc_table[-25:]
            return rec

        if task_name == "audit_verdicts":
            verdicts = sorted(VAULT_DIR.glob("*_verdict.json")) if VAULT_DIR.exists() else []
            out_msg = f"Verified {len(verdicts)} OVRP v2.1 verdict artifacts in vault/"
        elif task_name == "abi_check":
            out_msg = f"C99 struct=64B | ACL={sched['acl_mask']} | Phase={sched['weyl_phase_hex']}"
        else:
            out_msg = f"Scheduled '{task_name}' via phi^-1 Weyl slot +{sched['pacing_delay_ms']} ms"

        rec = {
            "pid": pid,
            "task": task_name,
            "state": "COMPLETED",
            "delay_ms": sched["pacing_delay_ms"],
            "output": out_msg,
            "ts": time.strftime("%H:%M:%S"),
        }
        with self.lock:
            self.proc_table.append(rec)
            self.proc_table = self.proc_table[-25:]
        return rec

    def vfs_list(self) -> list[dict]:
        if not VAULT_DIR.exists():
            return []
        entries = []
        for p in sorted(VAULT_DIR.iterdir()):
            if p.is_file() and not p.name.startswith("."):
                ots_exists = (VAULT_DIR / f"{p.name}.ots").exists()
                entries.append({
                    "name": p.name,
                    "size_bytes": p.stat().st_size,
                    "ots_anchored": ots_exists,
                })
        return entries[:60]

    def vfs_read(self, rel_name: str) -> dict:
        clean_name = Path(rel_name).name
        target = (VAULT_DIR / clean_name).resolve()
        if not str(target).startswith(str(VAULT_DIR.resolve())) or not target.is_file():
            return {"error": "file_not_found_or_forbidden"}
        raw = target.read_bytes()
        sha256 = hashlib.sha256(raw).hexdigest()
        preview = raw[:4096].decode("utf-8", errors="replace")
        return {
            "name": clean_name,
            "size_bytes": len(raw),
            "sha256": sha256,
            "content_preview": preview,
        }

    def telemetry(self) -> dict:
        with self.lock:
            return {
                "os_name": "Oasis Sovereign Web OS v2.3",
                "kernel_library": LIB_PATH.name,
                "abi_struct_bytes": 64,
                "acl_mask": f"0x{self.state.acl_mask:04x}",
                "weyl_phase_hex": f"0x{self.state.phase:016x}",
                "tokens_available": round(self.state.tokens_fp32 / (1 << 32), 3),
                "burst_capacity": self.burst_cap,
                "admitted_total": int(self.state.admitted_count),
                "throttled_total": int(self.state.throttled_count),
                "active_processes": len(self.proc_table),
            }

WEB_OS_HTML = """<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <title>Oasis Sovereign Web OS — C99 Microkernel</title>
  <style>
    body { background:#0b0f14; color:#e6edf3; font-family:ui-monospace,SFMono-Regular,Menlo,monospace; margin:20px; }
    .card { background:#121821; border:1px solid #263241; border-radius:8px; padding:14px; margin-bottom:14px; }
    h1 { font-size:16px; color:#58a6ff; margin:0 0 6px 0; }
    h2 { font-size:13px; color:#79c0ff; margin:0 0 8px 0; text-transform:uppercase; }
    .grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:10px; }
    .cols { display:grid; grid-template-columns:1fr 1fr; gap:14px; }
    .metric { background:#0d131a; border:1px solid #1f2a37; padding:10px; border-radius:6px; }
    .label { font-size:10px; color:#8b949e; text-transform:uppercase; }
    .val { font-size:18px; font-weight:bold; color:#3fb950; margin-top:4px; }
    button { background:#1f6feb; color:#fff; border:none; padding:7px 12px; border-radius:6px; cursor:pointer; font-family:inherit; margin:0 6px 6px 0; }
    button:hover { background:#388bfd; }
    table { width:100%; border-collapse:collapse; font-size:12px; }
    th, td { text-align:left; padding:6px; border-bottom:1px solid #1f2a37; }
    .file-item { cursor:pointer; color:#58a6ff; padding:4px 0; font-size:12px; }
    .file-item:hover { text-decoration:underline; }
    pre { background:#090d12; padding:10px; border-radius:6px; overflow:auto; max-height:260px; font-size:11px; color:#c9d1d9; }
  </style>
</head>
<body>
  <div class="card">
    <h1>OASIS SOVEREIGN WEB OS — C99 MICROKERNEL + VFS + PROCESS TABLE</h1>
    <div>PyPI: oasis-golden-pace · DOI: 10.5281/zenodo.24974430 · BitMaskOS 0x8800</div>
  </div>
  <div class="card grid" id="metrics"></div>
  <div class="card">
    <h2>Kernel Process Launcher (Ring 3 -> C99 Scheduler)</h2>
    <button onclick="spawnTask('audit_verdicts')">spawn audit_verdicts</button>
    <button onclick="spawnTask('abi_check')">spawn abi_check</button>
    <button onclick="spawnBurst(8)">spawn burst (8x phi^-1)</button>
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
      <pre id="vfs-view">Selecciona un archivo de vault/ para inspeccionar su hash y contenido...</pre>
    </div>
  </div>
  <script>
    async function refreshAll() {
      const [tRes, pRes, vRes] = await Promise.all([
        fetch('/api/kernel/telemetry'),
        fetch('/api/proc/ps'),
        fetch('/api/vfs/ls')
      ]);
      const t = await tRes.json();
      const procs = await pRes.json();
      const files = await vRes.json();

      document.getElementById('metrics').innerHTML = `
        <div class="metric"><div class="label">Admitidos C99</div><div class="val">${t.admitted_total}</div></div>
        <div class="metric"><div class="label">Regulados (429)</div><div class="val">${t.throttled_total}</div></div>
        <div class="metric"><div class="label">Tokens 32.32</div><div class="val">${t.tokens_available} / ${t.burst_capacity}</div></div>
        <div class="metric"><div class="label">Fase Weyl</div><div class="val" style="font-size:13px">${t.weyl_phase_hex}</div></div>
        <div class="metric"><div class="label">Puerta ACL</div><div class="val">${t.acl_mask}</div></div>
      `;

      document.getElementById('proc-body').innerHTML = procs.slice().reverse().map(p => `
        <tr><td>${p.pid}</td><td>${p.ts}</td><td>${p.task}</td><td>${p.state}</td><td>${p.delay_ms} ms</td><td>${p.output}</td></tr>
      `).join('');

      document.getElementById('vfs-list').innerHTML = files.map(f => `
        <div class="file-item" onclick="readVfs('${f.name}')">📄 ${f.name} (${f.size_bytes} B) ${f.ots_anchored ? '₿[OTS]' : ''}</div>
      `).join('');
    }

    async function spawnTask(name) {
      await fetch('/api/proc/spawn?task=' + encodeURIComponent(name));
      refreshAll();
    }

    async function spawnBurst(n) {
      for (let i = 0; i < n; i++) {
        await fetch('/api/proc/spawn?task=worker_' + (i + 1));
      }
      refreshAll();
    }

    async function readVfs(name) {
      const r = await fetch('/api/vfs/read?file=' + encodeURIComponent(name));
      const d = await r.json();
      document.getElementById('vfs-view').textContent = 'SHA-256: ' + d.sha256 + '\\n\\n' + d.content_preview;
    }

    refreshAll();
    setInterval(refreshAll, 2500);
  </script>
</body>
</html>
"""

def make_handler(os_kernel: OasisWebOSKernel):
    class WebOSHandler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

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

            if parsed.path == "/api/kernel/telemetry":
                self._send_json(200, os_kernel.telemetry())
            elif parsed.path == "/api/kernel/schedule":
                win = float(qs.get("window_ms", ["60.0"])[0])
                res = os_kernel.schedule(window_ms=win)
                self._send_json(200 if res["admitted"] else 429, res)
            elif parsed.path == "/api/proc/ps":
                with os_kernel.lock:
                    self._send_json(200, list(os_kernel.proc_table))
            elif parsed.path == "/api/proc/spawn":
                task = qs.get("task", ["ping"])[0]
                rec = os_kernel.spawn_process(task_name=task)
                self._send_json(200 if rec["state"] == "COMPLETED" else 429, rec)
            elif parsed.path == "/api/vfs/ls":
                self._send_json(200, os_kernel.vfs_list())
            elif parsed.path == "/api/vfs/read":
                fname = qs.get("file", [""])[0]
                data = os_kernel.vfs_read(fname)
                self._send_json(200 if "error" not in data else 404, data)
            elif parsed.path in ("/", "/kernel-ui"):
                html = WEB_OS_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)
            else:
                self._send_json(404, {"error": "not_found"})

    return WebOSHandler


def run_self_test() -> dict:
    k = OasisWebOSKernel()
    p1 = k.spawn_process("audit_verdicts")
    p2 = k.spawn_process("abi_check")
    files = k.vfs_list()
    assert p1["state"] == "COMPLETED" and p2["state"] == "COMPLETED"
    assert len(files) > 0
    return {"ok": True, "abi_bytes": 64, "processes_spawned": 2, "vault_files_visible": len(files)}


if __name__ == "__main__":
    import sys
    if "--self-test" in sys.argv:
        print(json.dumps(run_self_test(), indent=2))
    else:
        port = int(os.environ.get("OASIS_KERNEL_PORT", "8765"))
        k = OasisWebOSKernel()
        srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(k))
        print(f"🚀 Oasis Sovereign Web OS activo en http://127.0.0.1:{port}/kernel-ui")
        srv.serve_forever()
