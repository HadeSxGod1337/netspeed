"""CLI tests — typer CliRunner + respx."""
from __future__ import annotations

import json
from pathlib import Path

import httpx
import respx
from typer.testing import CliRunner

from netspeed.cli import _short_url, app

_URL = "https://example.com/file.bin"
_PAYLOAD = b"x" * (1 * 1024 * 1024)  # 1 MB

runner = CliRunner()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _mock_ok():
    return respx.get(_URL).mock(return_value=httpx.Response(200, content=_PAYLOAD))


# ---------------------------------------------------------------------------
# Pretty output (default)
# ---------------------------------------------------------------------------

@respx.mock
def test_pretty_exits_zero_on_success() -> None:
    _mock_ok()
    result = runner.invoke(app, [_URL, "-n", "2"])
    assert result.exit_code == 0


@respx.mock
def test_pretty_output_contains_summary() -> None:
    _mock_ok()
    result = runner.invoke(app, [_URL, "-n", "2"])
    assert "Summary" in result.output
    assert "Avg speed" in result.output


@respx.mock
def test_pretty_exits_nonzero_on_all_failures() -> None:
    respx.get(_URL).mock(return_value=httpx.Response(503))
    result = runner.invoke(app, [_URL, "-n", "2"])
    assert result.exit_code != 0


# ---------------------------------------------------------------------------
# JSON output
# ---------------------------------------------------------------------------

@respx.mock
def test_json_output_is_valid_json() -> None:
    _mock_ok()
    result = runner.invoke(app, [_URL, "-n", "2", "-o", "json"])
    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert "stats" in payload
    assert "requests" in payload


@respx.mock
def test_json_output_stats_keys() -> None:
    _mock_ok()
    result = runner.invoke(app, [_URL, "-n", "2", "-o", "json"])
    stats = json.loads(result.output)["stats"]
    for key in ("total_requests", "successful", "failed", "mean_speed_mbps",
                 "mean_time_s", "median_time_s", "p95_time_s", "stdev_time_s",
                 "min_time_s", "max_time_s", "total_mb"):
        assert key in stats, f"missing key: {key}"


@respx.mock
def test_json_requests_count_matches_n() -> None:
    _mock_ok()
    result = runner.invoke(app, [_URL, "-n", "3", "-o", "json"])
    payload = json.loads(result.output)
    assert len(payload["requests"]) == 3
    assert payload["stats"]["total_requests"] == 3


@respx.mock
def test_json_stdout_is_clean_json_no_extra_output() -> None:
    """stdout must contain only JSON — no progress bar or log noise."""
    _mock_ok()
    result = runner.invoke(app, [_URL, "-n", "2", "-o", "json"])
    # Must parse without error — any extra text would break this.
    json.loads(result.output)


# ---------------------------------------------------------------------------
# --save flag
# ---------------------------------------------------------------------------

def _saved_file(tmp_path: Path) -> Path:
    files = list((tmp_path / "reports").glob("netspeed_*.json"))
    assert len(files) == 1, f"expected 1 report file, got {files}"
    return files[0]


@respx.mock
def test_save_creates_file(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    _mock_ok()
    result = runner.invoke(app, [_URL, "-n", "2", "--save"])
    assert result.exit_code == 0
    assert (tmp_path / "reports").is_dir()
    assert len(list((tmp_path / "reports").glob("*.json"))) == 1


@respx.mock
def test_save_file_contains_valid_json(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    _mock_ok()
    runner.invoke(app, [_URL, "-n", "2", "--save"])
    payload = json.loads(_saved_file(tmp_path).read_text(encoding="utf-8"))
    assert "stats" in payload
    assert "requests" in payload


@respx.mock
def test_save_with_pretty_output(tmp_path, monkeypatch) -> None:
    """--save combined with default pretty output: both work."""
    monkeypatch.chdir(tmp_path)
    _mock_ok()
    result = runner.invoke(app, [_URL, "-n", "2", "--save"])
    assert "Summary" in result.output
    json.loads(_saved_file(tmp_path).read_text(encoding="utf-8"))


@respx.mock
def test_save_with_json_output(tmp_path, monkeypatch) -> None:
    """--save combined with -o json: file is written, exit code is 0."""
    monkeypatch.chdir(tmp_path)
    _mock_ok()
    result = runner.invoke(app, [_URL, "-n", "2", "-o", "json", "--save"])
    assert result.exit_code == 0
    json.loads(_saved_file(tmp_path).read_text(encoding="utf-8"))


@respx.mock
def test_save_file_request_fields(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    _mock_ok()
    runner.invoke(app, [_URL, "-n", "1", "--save"])
    req = json.loads(_saved_file(tmp_path).read_text(encoding="utf-8"))["requests"][0]
    for key in ("index", "success", "bytes", "elapsed_s", "speed_mbps", "error"):
        assert key in req, f"missing key: {key}"


@respx.mock
def test_save_filename_contains_timestamp(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    _mock_ok()
    runner.invoke(app, [_URL, "-n", "1", "--save"])
    name = _saved_file(tmp_path).name
    # netspeed_YYYYMMDD_HHMMSS.json
    assert name.startswith("netspeed_")
    assert name.endswith(".json")
    assert len(name) == len("netspeed_20260101_120000.json")


@respx.mock
def test_save_oserror_does_not_crash(tmp_path, monkeypatch) -> None:
    """If writing fails, prints an error but doesn't crash."""
    monkeypatch.chdir(tmp_path)
    _mock_ok()
    # Make reports/ a file so mkdir fails with OSError
    (tmp_path / "reports").write_text("oops")
    result = runner.invoke(app, [_URL, "-n", "1", "--save"])
    assert result.exit_code == 0


# ---------------------------------------------------------------------------
# URL validation at CLI level
# ---------------------------------------------------------------------------

def test_invalid_url_scheme_exits_with_error() -> None:
    result = runner.invoke(app, ["ftp://example.com/file.bin", "-n", "1"])
    assert result.exit_code != 0


# ---------------------------------------------------------------------------
# Partial failures in pretty output
# ---------------------------------------------------------------------------

@respx.mock
def test_pretty_fail_row_on_partial_failure() -> None:
    """When some requests fail, the table must show a FAIL row and exit non-zero."""
    respx.get(_URL).mock(side_effect=[
        httpx.Response(200, content=_PAYLOAD),
        httpx.Response(503),
    ])
    result = runner.invoke(app, [_URL, "-n", "2"])
    assert result.exit_code != 0
    assert "FAIL" in result.output


# ---------------------------------------------------------------------------
# _short_url unit tests
# ---------------------------------------------------------------------------

def test_short_url_short_passthrough() -> None:
    url = "https://example.com/file.bin"
    assert _short_url(url) == url


def test_short_url_truncates_long_url() -> None:
    url = "https://example.com/" + "a" * 60
    result = _short_url(url)
    assert len(result) < len(url)
    assert result.startswith("https://example.com/")
    assert "…" in result
