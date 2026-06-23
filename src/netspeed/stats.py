"""Statistics computation over benchmark results."""
from __future__ import annotations

import statistics
from dataclasses import dataclass

from .constants import P95
from .runner import RequestResult


@dataclass
class BenchmarkStats:
    total_requests: int
    successful: int
    total_mb: float
    mean_time: float
    min_time: float
    max_time: float
    median_time: float
    stdev_time: float
    p95_time: float
    mean_speed_mbps: float

    @property
    def failed(self) -> int:
        return self.total_requests - self.successful


def compute(results: list[RequestResult]) -> BenchmarkStats:
    """Compute statistics from a list of :class:`RequestResult` objects.

    Raises:
        ValueError: if every request failed.
    """
    ok = [r for r in results if r.success]
    if not ok:
        raise ValueError("All requests failed — cannot compute statistics.")

    times = [r.elapsed for r in ok]
    sorted_times = sorted(times)
    p95_idx = min(int(len(sorted_times) * P95), len(sorted_times) - 1)
    total_mb = sum(r.mb for r in ok)
    total_elapsed = sum(times)

    return BenchmarkStats(
        total_requests=len(results),
        successful=len(ok),
        total_mb=total_mb,
        mean_time=statistics.mean(times),
        min_time=min(times),
        max_time=max(times),
        median_time=statistics.median(times),
        stdev_time=statistics.stdev(times) if len(times) > 1 else 0.0,
        p95_time=sorted_times[p95_idx],
        mean_speed_mbps=total_mb / total_elapsed,
    )
