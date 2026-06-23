"""Integration-style tests for the HTTP runner (httpx mocked via respx)."""
import httpx
import pytest
import respx

from netspeed.runner import RequestResult, run_benchmark

_URL = "https://example.com/image.jpg"
_PAYLOAD = b"x" * (2 * 1024 * 1024)  # 2 MB


# ---------------------------------------------------------------------------
# URL validation
# ---------------------------------------------------------------------------

def test_unsupported_scheme_raises() -> None:
    with pytest.raises(ValueError, match="Unsupported URL scheme 'ftp'"):
        run_benchmark("ftp://example.com/file.bin")


def test_empty_url_raises() -> None:
    with pytest.raises(ValueError):
        run_benchmark("")


# ---------------------------------------------------------------------------
# Successful requests
# ---------------------------------------------------------------------------

@respx.mock
def test_successful_requests() -> None:
    respx.get(_URL).mock(return_value=httpx.Response(200, content=_PAYLOAD))

    results = run_benchmark(_URL, n=3)

    assert len(results) == 3
    assert all(r.success for r in results)
    assert all(abs(r.mb - 2.0) < 0.01 for r in results)
    assert all(r.elapsed > 0 for r in results)
    assert [r.index for r in results] == [1, 2, 3]


@respx.mock
def test_on_result_callback_called() -> None:
    respx.get(_URL).mock(return_value=httpx.Response(200, content=_PAYLOAD))
    seen: list[RequestResult] = []

    run_benchmark(_URL, n=3, on_result=seen.append)

    assert len(seen) == 3
    assert seen[0].index == 1


@respx.mock
def test_speed_mbps_property() -> None:
    respx.get(_URL).mock(return_value=httpx.Response(200, content=_PAYLOAD))

    results = run_benchmark(_URL, n=1)
    r = results[0]

    assert r.speed_mbps == pytest.approx(r.mb / r.elapsed, rel=1e-6)


# ---------------------------------------------------------------------------
# Error handling — HTTP errors
# ---------------------------------------------------------------------------

@respx.mock
def test_http_error_sets_status_in_message() -> None:
    respx.get(_URL).mock(return_value=httpx.Response(503))

    results = run_benchmark(_URL, n=2)

    assert all(not r.success for r in results)
    assert all(r.bytes_downloaded == 0 for r in results)
    assert all(r.error is not None and r.error.startswith("HTTP 503") for r in results)


@respx.mock
def test_timeout_sets_descriptive_message() -> None:
    respx.get(_URL).mock(side_effect=httpx.ReadTimeout("timed out"))

    results = run_benchmark(_URL, n=1, timeout=5.0)

    assert not results[0].success
    assert results[0].error is not None
    assert "Timed out after 5.0s" in results[0].error


@respx.mock
def test_connection_error_sets_descriptive_message() -> None:
    respx.get(_URL).mock(side_effect=httpx.ConnectError("refused"))

    results = run_benchmark(_URL, n=2)

    assert all(not r.success for r in results)
    assert all(r.error is not None and r.error.startswith("Connection error") for r in results)


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------

def test_speed_mbps_zero_on_failure() -> None:
    r = RequestResult(index=1, bytes_downloaded=0, elapsed=1.0, success=False, error="err")
    assert r.speed_mbps == 0.0


def test_speed_mbps_zero_when_elapsed_zero() -> None:
    r = RequestResult(index=1, bytes_downloaded=1024, elapsed=0.0, success=True)
    assert r.speed_mbps == 0.0


def test_malformed_url_raises() -> None:
    # httpx.URL raises InvalidURL for truly malformed URLs (e.g. unclosed IPv6 bracket)
    with pytest.raises(ValueError, match="Invalid URL"):
        run_benchmark("http://[::1")


@respx.mock
def test_unexpected_exception_sets_error() -> None:
    respx.get(_URL).mock(side_effect=RuntimeError("disk full"))

    results = run_benchmark(_URL, n=1)

    assert not results[0].success
    assert results[0].error is not None
    assert "RuntimeError" in results[0].error
    assert "disk full" in results[0].error
