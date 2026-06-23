"""Unit tests for statistics computation."""
import pytest

from netspeed.runner import RequestResult
from netspeed.stats import compute


def _make_ok(index: int, mb: float, elapsed: float) -> RequestResult:
    return RequestResult(
        index=index,
        bytes_downloaded=int(mb * 1024 * 1024),
        elapsed=elapsed,
        success=True,
    )


def _make_fail(index: int) -> RequestResult:
    return RequestResult(
        index=index, bytes_downloaded=0, elapsed=0.5, success=False, error="timeout"
    )


class TestCompute:
    def test_basic_stats(self) -> None:
        results = [_make_ok(i, mb=1.0, elapsed=float(i)) for i in range(1, 6)]
        stats = compute(results)

        assert stats.total_requests == 5
        assert stats.successful == 5
        assert stats.failed == 0
        assert abs(stats.total_mb - 5.0) < 0.01
        assert stats.min_time == 1.0
        assert stats.max_time == 5.0
        assert abs(stats.mean_time - 3.0) < 1e-9

    def test_median_odd(self) -> None:
        results = [_make_ok(i, 1.0, float(i)) for i in [1, 2, 3, 4, 5]]
        assert compute(results).median_time == 3.0

    def test_median_even(self) -> None:
        results = [_make_ok(i, 1.0, float(i)) for i in [1, 2, 3, 4]]
        assert compute(results).median_time == 2.5

    def test_p95(self) -> None:
        # 20 values: sorted index at 95% → index 19 (last element = 20.0)
        results = [_make_ok(i, 1.0, float(i)) for i in range(1, 21)]
        stats = compute(results)
        assert stats.p95_time == 20.0

    def test_stdev_single_value(self) -> None:
        results = [_make_ok(1, 1.0, 2.0)]
        assert compute(results).stdev_time == 0.0

    def test_speed_calculation(self) -> None:
        # 10 MB downloaded in 2 s total → 5 MB/s
        results = [_make_ok(1, 5.0, 1.0), _make_ok(2, 5.0, 1.0)]
        stats = compute(results)
        assert abs(stats.mean_speed_mbps - 5.0) < 0.01

    def test_partial_failures(self) -> None:
        results = [_make_ok(1, 1.0, 1.0), _make_fail(2), _make_ok(3, 1.0, 1.0)]
        stats = compute(results)
        assert stats.total_requests == 3
        assert stats.successful == 2
        assert stats.failed == 1

    def test_all_failed_raises(self) -> None:
        results = [_make_fail(i) for i in range(1, 4)]
        with pytest.raises(ValueError, match="All requests failed"):
            compute(results)
