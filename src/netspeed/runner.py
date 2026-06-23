"""Core HTTP measurement logic."""
from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from time import perf_counter
from typing import Any

import httpx

from . import __version__
from .constants import ALLOWED_SCHEMES, BYTES_PER_MB, DEFAULT_REQUESTS, DEFAULT_TIMEOUT

_log = logging.getLogger(__name__)

_USER_AGENT = f"netspeed/{__version__} (+https://github.com/HadeSxGod1337/netspeed)"


@dataclass
class RequestResult:
    index: int
    bytes_downloaded: int
    elapsed: float  # seconds
    success: bool
    error: str | None = field(default=None)

    @property
    def mb(self) -> float:
        return self.bytes_downloaded / BYTES_PER_MB

    @property
    def speed_mbps(self) -> float:
        if not self.success or self.elapsed <= 0:
            return 0.0
        return self.mb / self.elapsed


def _validate_url(url: str) -> None:
    """Validate URL scheme before starting a benchmark.

    Raises:
        ValueError: if the URL is malformed or uses an unsupported scheme.
    """
    try:
        parsed = httpx.URL(url)
    except httpx.InvalidURL as exc:
        raise ValueError(f"Invalid URL {url!r}: {exc}") from exc
    if parsed.scheme not in ALLOWED_SCHEMES:
        allowed = ", ".join(f"'{s}'" for s in sorted(ALLOWED_SCHEMES))
        raise ValueError(
            f"Unsupported URL scheme {parsed.scheme!r} — allowed schemes: {allowed}."
        )


def run_benchmark(
    url: str,
    n: int = DEFAULT_REQUESTS,
    timeout: float = DEFAULT_TIMEOUT,
    on_result: Callable[[RequestResult], Any] | None = None,
) -> list[RequestResult]:
    """Run *n* sequential GET requests to *url* and return all results.

    Raises:
        ValueError: if *url* is malformed or uses an unsupported scheme.
    """
    _validate_url(url)
    _log.debug("Starting benchmark: %d requests to %s (timeout=%.1fs)", n, url, timeout)

    results: list[RequestResult] = []

    with httpx.Client(
        timeout=timeout,
        follow_redirects=True,
        headers={"User-Agent": _USER_AGENT},
    ) as client:
        for i in range(1, n + 1):
            result = _single_request(client, url, index=i, total=n, timeout=timeout)
            results.append(result)
            if on_result is not None:
                on_result(result)

    successful = sum(1 for r in results if r.success)
    _log.debug("Benchmark complete: %d/%d requests succeeded", successful, n)
    return results


def _single_request(
    client: httpx.Client,
    url: str,
    *,
    index: int,
    total: int,
    timeout: float,
) -> RequestResult:
    start = perf_counter()
    elapsed = 0.0
    error: str | None = None

    try:
        response = client.get(url)
        response.raise_for_status()
        data = response.content
        elapsed = perf_counter() - start
        result = RequestResult(
            index=index,
            bytes_downloaded=len(data),
            elapsed=elapsed,
            success=True,
        )
        _log.debug(
            "Request %d/%d: %.3f MB in %.3fs (%.2f MB/s)",
            index, total, result.mb, elapsed, result.speed_mbps,
        )
        return result

    except httpx.TimeoutException:
        elapsed = perf_counter() - start
        error = f"Timed out after {timeout:.1f}s"
        _log.warning("Request %d/%d timed out (%.1fs)", index, total, elapsed)

    except httpx.HTTPStatusError as exc:
        elapsed = perf_counter() - start
        error = f"HTTP {exc.response.status_code} {exc.response.reason_phrase}"
        _log.warning("Request %d/%d failed: %s", index, total, error)

    except httpx.RequestError as exc:
        elapsed = perf_counter() - start
        error = f"Connection error: {exc}"
        _log.warning("Request %d/%d failed: %s", index, total, exc)

    except Exception as exc:  # noqa: BLE001
        elapsed = perf_counter() - start
        error = f"Unexpected error ({type(exc).__name__}): {exc}"
        _log.error("Request %d/%d raised %s: %s", index, total, type(exc).__name__, exc)

    return RequestResult(
        index=index,
        bytes_downloaded=0,
        elapsed=elapsed,
        success=False,
        error=error,
    )
