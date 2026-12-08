"""Bounded thread-pool concurrency helper for network-bound granule reads."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor


def map_parallel[T, R](fn: Callable[[T], R], items: Sequence[T], max_workers: int = 4) -> list[R]:
    """Execute ``fn`` over ``items`` using up to ``max_workers`` threads while preserving order."""
    if max_workers <= 1 or len(items) <= 1:
        return [fn(item) for item in items]
    with ThreadPoolExecutor(max_workers=min(max_workers, len(items))) as pool:
        return list(pool.map(fn, items))
