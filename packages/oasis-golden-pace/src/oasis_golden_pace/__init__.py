import ctypes
import functools
import platform
import subprocess
import time
from pathlib import Path

__version__ = "0.1.0"
__all__ = ["GoldenPacer", "golden_pace"]
_PKG_DIR = Path(__file__).resolve().parent

def _resolve_native_lib() -> Path:
    ext = ".dylib" if platform.system() == "Darwin" else ".so"
    lib_path = _PKG_DIR / f"liboasis_kernel{ext}"
    if not lib_path.exists():
        c_src = _PKG_DIR / "oasis_kernel_bridge.c"
        subprocess.run(["cc", "-std=c99", "-O3", "-shared", "-fPIC", str(c_src), "-o", str(lib_path)], check=True)
    return lib_path

class _OasisKernelState(ctypes.Structure):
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

class GoldenPacer:
    def __init__(self, rate_per_sec: int = 180, burst_cap: int = 8, seed: int = 20261208):
        self._lib = ctypes.CDLL(str(_resolve_native_lib()))
        self._lib.oasis_kernel_sizeof_state.restype = ctypes.c_uint64
        if int(self._lib.oasis_kernel_sizeof_state()) != 64:
            raise RuntimeError("ABI struct mismatch")
        self._lib.oasis_kernel_init.argtypes = [ctypes.POINTER(_OasisKernelState), ctypes.c_uint64, ctypes.c_uint64, ctypes.c_uint64, ctypes.c_uint64]
        self._lib.oasis_kernel_schedule_ns.argtypes = [ctypes.POINTER(_OasisKernelState), ctypes.c_uint64, ctypes.c_uint64]
        self._lib.oasis_kernel_schedule_ns.restype = ctypes.c_int64
        self._state = _OasisKernelState()
        self._lib.oasis_kernel_init(ctypes.byref(self._state), seed, rate_per_sec, burst_cap, time.monotonic_ns())

    def pace(self, window_ms: float = 60.0, sleep: bool = False) -> dict:
        delay_ns = int(self._lib.oasis_kernel_schedule_ns(ctypes.byref(self._state), time.monotonic_ns(), int(window_ms * 1_000_000)))
        admitted = delay_ns >= 0
        if admitted and sleep and delay_ns > 0:
            time.sleep(delay_ns / 1_000_000_000.0)
        return {"admitted": admitted, "delay_ns": delay_ns, "delay_ms": round(delay_ns / 1e6, 4) if admitted else -1.0}

def golden_pace(rate_per_sec: int = 180, burst_cap: int = 8, window_ms: float = 60.0):
    pacer = GoldenPacer(rate_per_sec=rate_per_sec, burst_cap=burst_cap)
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            if not pacer.pace(window_ms=window_ms, sleep=True)["admitted"]:
                raise RuntimeError("Throttled by Oasis C99 Layer-1 Token Bucket")
            return func(*args, **kwargs)
        return wrapper
    return decorator
