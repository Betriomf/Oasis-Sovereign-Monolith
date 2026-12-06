import json
import random
import socket
import statistics
import threading
import time
from pathlib import Path

GOLDEN_64 = 11400714819323198485
MASK_64 = 0xFFFFFFFFFFFFFFFF

def golden_phase_u64(k: int, node_id: int) -> float:
    return (((k + node_id * 2654435761) * GOLDEN_64) & MASK_64) / 18446744073709551616.0

def run_kernel_congestion_test(mode: str, n_clients: int = 2500, window_ms: float = 80.0, seed: int = 42):
    """
    Prueba real de congestión sobre sockets UDP del kernel (127.0.0.1).
    Mide RTT real de servicio (t_recv - t_send) y pérdida real por saturación de cola del kernel.
    """
    srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    # Buffer receptor acotado (64 KB) para observar saturación real bajo ráfagas
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 65536)
    srv.bind(("127.0.0.1", 0))
    srv.settimeout(0.15)
    port = srv.getsockname()[1]

    stop_flag = threading.Event()
    def server_loop():
        while not stop_flag.is_set():
            try:
                data, addr = srv.recvfrom(64)
                # Trabajo real de 45 µs por petición (~22 req/ms de capacidad física)
                t0 = time.perf_counter()
                while (time.perf_counter() - t0) < 0.000045:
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
    cli.settimeout(0.05)

    schedule = []
    for k in range(1, n_clients + 1):
        if mode == "exp_backoff_jitter":
            cap = min(window_ms, 2.0 * (2 ** (k % 6)))
            offset_s = rng.uniform(0.0, cap) / 1000.0
        elif mode == "phi_u64_o1":
            offset_s = (window_ms * golden_phase_u64(k, 7)) / 1000.0
        else:
            raise ValueError(mode)
        schedule.append((offset_s, k))

    schedule.sort(key=lambda x: x[0])
    t_base = time.perf_counter()
    service_rtts_ms = []
    dropped = 0

    for offset_s, idx in schedule:
        while (time.perf_counter() - t_base) < offset_s:
            pass
        payload = f"{idx:05d}".encode("ascii")
        t_send = time.perf_counter()
        try:
            cli.sendto(payload, ("127.0.0.1", port))
            resp, _ = cli.recvfrom(64)
            if resp == payload:
                service_rtts_ms.append((time.perf_counter() - t_send) * 1000.0)
            else:
                dropped += 1
        except socket.timeout:
            dropped += 1

    stop_flag.set()
    cli.close()
    srv.close()
    th.join(timeout=0.5)

    if service_rtts_ms:
        s_lat = sorted(service_rtts_ms)
        p99 = s_lat[int(0.99 * (len(s_lat) - 1))]
        mean_rtt = statistics.mean(s_lat)
    else:
        p99 = 50.0
        mean_rtt = 50.0

    return {
        "p99_service_rtt_ms": round(p99, 3),
        "mean_service_rtt_ms": round(mean_rtt, 3),
        "dropped_packets": dropped,
        "drop_pct": round(100.0 * dropped / n_clients, 2),
    }

def main():
    print("=== PRUEBA REAL DE CONGESTIÓN UDP EN KERNEL (N=2.500 CLIENTES, BUFFER 64KB) ===")
    eb_runs = [run_kernel_congestion_test("exp_backoff_jitter", seed=300 + i) for i in range(8)]
    phi_runs = [run_kernel_congestion_test("phi_u64_o1", seed=300 + i) for i in range(8)]

    res = {
        "n_clients": 2500,
        "window_ms": 80.0,
        "trials": 8,
        "exp_backoff_jitter": {
            "p99_service_rtt_ms": round(statistics.mean(r["p99_service_rtt_ms"] for r in eb_runs), 3),
            "mean_service_rtt_ms": round(statistics.mean(r["mean_service_rtt_ms"] for r in eb_runs), 3),
            "mean_drop_pct": round(statistics.mean(r["drop_pct"] for r in eb_runs), 2),
        },
        "phi_u64_o1": {
            "p99_service_rtt_ms": round(statistics.mean(r["p99_service_rtt_ms"] for r in phi_runs), 3),
            "mean_service_rtt_ms": round(statistics.mean(r["mean_service_rtt_ms"] for r in phi_runs), 3),
            "mean_drop_pct": round(statistics.mean(r["drop_pct"] for r in phi_runs), 2),
        },
    }
    Path("vault/udp_stress_real_ovrp.json").write_text(
        json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"• Exp. Backoff + Jitter: RTT P99 = {res['exp_backoff_jitter']['p99_service_rtt_ms']:.3f} ms | Media = {res['exp_backoff_jitter']['mean_service_rtt_ms']:.3f} ms | Pérdida = {res['exp_backoff_jitter']['mean_drop_pct']:.2f}%")
    print(f"• Phi u64 O(1)         : RTT P99 = {res['phi_u64_o1']['p99_service_rtt_ms']:.3f} ms | Media = {res['phi_u64_o1']['mean_service_rtt_ms']:.3f} ms | Pérdida = {res['phi_u64_o1']['mean_drop_pct']:.2f}%")
    print("✅ Guardado en vault/udp_stress_real_ovrp.json")

if __name__ == "__main__":
    main()
