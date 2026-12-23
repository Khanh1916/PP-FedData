"""Phase 6: cost measurements - time per round and in total, bytes per round, peak RAM.

A single-machine simulation measures the compute part of cryptographic cost but not network latency; bytes per round
are computed analytically from the model size (and the SecAgg expansion factor), which is exact for the payload.
"""
from __future__ import annotations

import time


def peak_rss_gb(previous: float = 0.0) -> float:
    try:
        import psutil
        mi = psutil.Process().memory_info()
        # Windows reports the true peak (peak_wset); elsewhere fall back to the current RSS
        return max(previous, max(mi.rss, getattr(mi, "peak_wset", 0)) / 1e9)
    except ImportError:
        return previous


class Timer:
    """Context manager: `with Timer() as t: ...; t.seconds`."""

    def __enter__(self):
        self._t0 = time.perf_counter()
        return self

    def __exit__(self, *exc):
        self.seconds = time.perf_counter() - self._t0
        return False


def bytes_per_round(model_size_bytes: int, n_clients: int, expansion: float = 1.0) -> int:
    """Payload of one round: every client downloads the global model and uploads an update of the same size.
    `expansion` > 1 models SecAgg (masked, quantised integers are larger than float32 weights)."""
    return int(model_size_bytes * n_clients * 2 * expansion)
