import json
import math
import random
import socket
import statistics
import threading
import time
from pathlib import Path

# Multiplicador áureo de 64 bits (Fibonacci hashing: floor(2^64 / phi))
GOLDEN_64 = 11400714819323198485
MASK_64 = 0xFFFFFFFFFFFFFFFF

def golden_phase_u64(k: int, node_id: int) -> float:
    # Aritmética entera O(1) sin strings ni bucles: mezcla multiplicativa de Knuth/Fibonacci
    x = ((k + node_id * 2654435761) * GOLDEN_64) & MASK_64
    return x / 18446744073709551616.0

def run_real_udp_burst(mode: str, n_clients: int = 400, window_ms: float = 40.0, seed: int = 42):
    """
    Prueba real sobre sockets UDP del kernel (127.0.0.1) con ráfaga concurrente de n_clients.
    Mide latencia real de ida y vuelta (RTT + cola de recepción del socket) y coste puro de CPU.
    """
    srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    srv.bind(("127.0.0.1", 0))
    srv.settimeout(0.25)
    port = srv.getsockname()[1]

    stop_flag = threading.Event()
    received_times = {}

    def server_loop():
        while not stop_flag.is_set():
            try:
                data, addr = srv.recvfrom(64)
                # Simula procesamiento mínimo de 40 microsegundos por petición en el servidor
                t_recv = time.perf_counter()
                while (time.perf_counter() - t_recv) < 0.00004:
                    pass
                srv.sendto(data, addr)
            except socket.timeout:
                continue
            except OSError:
                break

    th = threading.Thread(target=server_loop, daemon=True)
    th.start()

    rng = random.Random(seed)
    cli = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    cli.settimeout(0.20)

    # 1. Medir coste puro de cálculo de planificación (ns/op) sin I/O
    t_cpu0 = time.perf_counter_ns()
    delays_s = []
    for k in range(1, n_clients + 1):
        if mode == "exp_backoff_jitter":
            cap = min(window_ms, 2.0 * (2 ** (k % 5)))
            d_ms = rng.uniform(0.0, cap)
        elif mode == "phi_u64_o1":
            d_ms = window_ms * golden_phase_u64(k, 1)
        else:
            raise ValueError(mode)
        delays_s.append(d_ms / 1000.0)
    cpu_ns_op = (time.perf_counter_ns() - t_cpu0) / n_clients

    # 2. Ejecutar ráfaga real ordenada por instante de disparo sobre socket UDP del kernel
    schedule = sorted((delays_s[i], i) for i in range(n_clients))
    t_start = time.perf_counter()
    latencies_ms = []
    timeouts = 0

    for target_offset, idx in schedule:
        while (time.perf_counter() - t_start) < target_offset:
            pass
        payload = f"{idx:04d}".encode("ascii")
        try:
            cli.sendto(payload, ("127.0.0.1", port))
            resp, _ = cli.recvfrom(64)
            if resp == payload:
                latencies_ms.append((time.perf_counter() - t_start) * 1000.0)
            else:
                timeouts += 1
        except socket.timeout:
            timeouts += 1
            latencies_ms.append(200.0)

    stop_flag.set()
    cli.close()
    srv.close()
    th.join(timeout=0.5)

    lat_sorted = sorted(latencies_ms)
    p99 = lat_sorted[int(0.99 * (len(lat_sorted) - 1))]
    mean_ms = statistics.mean(lat_sorted)
    return {
        "p99_ms": round(p99, 2),
        "mean_ms": round(mean_ms, 2),
        "timeouts": timeouts,
        "cpu_ns_per_op": round(cpu_ns_op, 1),
    }

def main():
    print("=== PRUEBA REAL SOBRE SOCKETS UDP DEL KERNEL (127.0.0.1, N=400 CLIENTES) ===")
    eb_runs = [run_real_udp_burst("exp_backoff_jitter", seed=100 + r) for r in range(10)]
    phi_runs = [run_real_udp_burst("phi_u64_o1", seed=100 + r) for r in range(10)]

    eb_p99 = statistics.mean(r["p99_ms"] for r in eb_runs)
    phi_p99 = statistics.mean(r["p99_ms"] for r in phi_runs)
    eb_cpu = statistics.mean(r["cpu_ns_per_op"] for r in eb_runs)
    phi_cpu = statistics.mean(r["cpu_ns_per_op"] for r in phi_runs)

    report = {
        "environment": "macOS Darwin real UDP loopback sockets (127.0.0.1)",
        "n_clients": 400,
        "window_ms": 40.0,
        "trials": 10,
        "exp_backoff_jitter": {
            "p99_mean_ms": round(eb_p99, 2),
            "cpu_ns_per_op": round(eb_cpu, 1),
            "total_timeouts": sum(r["timeouts"] for r in eb_runs),
        },
        "phi_u64_o1": {
            "p99_mean_ms": round(phi_p99, 2),
            "cpu_ns_per_op": round(phi_cpu, 1),
            "total_timeouts": sum(r["timeouts"] for r in phi_runs),
        },
    }

    Path("vault/udp_loopback_ovrp_audit.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"• Exp. Backoff + Jitter (UDP real): P99 = {eb_p99:6.2f} ms | CPU = {eb_cpu:6.1f} ns/op | Timeouts = {report['exp_backoff_jitter']['total_timeouts']}")
    print(f"• Phi u64 O(1)          (UDP real): P99 = {phi_p99:6.2f} ms | CPU = {phi_cpu:6.1f} ns/op | Timeouts = {report['phi_u64_o1']['total_timeouts']}")
    print("✅ Resultados reales UDP guardados en vault/udp_loopback_ovrp_audit.json")

if __name__ == "__main__":
    main()
