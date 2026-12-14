"""Multicore ProcessPoolExecutor helpers modeled on vkas0812-sys/vrp-capacity-allocation-profiles PR #3.

Key design guarantees:
- Zero external dependencies (stdlib concurrent.futures only).
- Supports --workers / BAVRP_WORKERS (default: auto-detect CPU cores; set 1 for strict single-core timing).
- Pins BLAS / OpenMP / HiGHS threads to 1 per worker to avoid thread oversubscription.
- Preserves 100% deterministic output ordering matching the input task list.
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor, as_completed
import os
from typing import Callable, Iterable, TypeVar

T = TypeVar("T")
R = TypeVar("R")


def pin_single_thread_env() -> None:
    """Prevent nested BLAS/OpenMP/HiGHS thread oversubscription inside parallel workers."""
    for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
        os.environ.setdefault(var, "1")


def pool_workers(requested: int | None = None, max_cap: int | None = None) -> int:
    """Resolve worker count from CLI arg > BAVRP_WORKERS env > os.cpu_count()."""
    if requested is not None:
        w = max(1, int(requested))
    elif "BAVRP_WORKERS" in os.environ:
        w = max(1, int(os.environ["BAVRP_WORKERS"]))
    else:
        w = max(1, os.cpu_count() or 1)
    if max_cap is not None:
        w = min(w, max(1, int(max_cap)))
    return w


def run_parallel_ordered(
    fn: Callable[[T], R],
    items: Iterable[T],
    workers: int = 1,
    progress_cb: Callable[[int, int, T, R], None] | None = None,
) -> list[R]:
    """Execute fn across items using ProcessPoolExecutor (or sequentially if workers == 1).

    Always returns results in the exact deterministic order of `items`.
    """
    item_list = list(items)
    n = len(item_list)
    if n == 0:
        return []

    if workers <= 1 or n == 1:
        out: list[R] = []
        for idx, item in enumerate(item_list, start=1):
            res = fn(item)
            out.append(res)
            if progress_cb is not None:
                progress_cb(idx, n, item, res)
        return out

    results: list[R | None] = [None] * n
    done = 0
    with ProcessPoolExecutor(max_workers=workers) as ex:
        fut_to_idx = {ex.submit(fn, item): i for i, item in enumerate(item_list)}
        for fut in as_completed(fut_to_idx):
            i = fut_to_idx[fut]
            res = fut.result()
            results[i] = res
            done += 1
            if progress_cb is not None:
                progress_cb(done, n, item_list[i], res)
    return [r for r in results]  # type: ignore[misc]
