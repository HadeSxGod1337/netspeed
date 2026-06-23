"""CLI entry point — typer app with rich output."""
from __future__ import annotations

import json
import logging
import sys
from datetime import datetime
from enum import IntEnum, StrEnum
from pathlib import Path
from typing import Annotated
from urllib.parse import urlparse

import typer
from rich.console import Console
from rich.logging import RichHandler
from rich.panel import Panel
from rich.progress import BarColumn, Progress, SpinnerColumn, TaskProgressColumn, TextColumn
from rich.table import Table
from rich.text import Text

from .constants import DEFAULT_REQUESTS, DEFAULT_TIMEOUT, MAX_REQUESTS, MIN_TIMEOUT
from .runner import RequestResult, run_benchmark
from .stats import BenchmarkStats, compute

app = typer.Typer(
    name="netspeed",
    help="Measure internet download speed by benchmarking sequential HTTP requests.",
    add_completion=False,
)
console = Console(stderr=False)
err_console = Console(stderr=True)


class OutputFormat(StrEnum):
    pretty = "pretty"
    json = "json"


class ExitCode(IntEnum):
    SUCCESS = 0
    FAILURE = 1


@app.command()
def main(
    url: Annotated[str, typer.Argument(help="URL to download repeatedly (e.g. a large image).")],
    n: Annotated[
        int,
        typer.Option(
            "--requests", "-n", min=1, max=MAX_REQUESTS, help="Number of sequential requests."
        ),
    ] = DEFAULT_REQUESTS,
    timeout: Annotated[
        float,
        typer.Option("--timeout", "-t", min=MIN_TIMEOUT, help="Per-request timeout in seconds."),
    ] = DEFAULT_TIMEOUT,
    output: Annotated[
        OutputFormat,
        typer.Option("--output", "-o", help="Output format."),
    ] = OutputFormat.pretty,
    verbose: Annotated[
        bool,
        typer.Option("--verbose", "-v", help="Enable debug logging to stderr."),
    ] = False,
    save: Annotated[
        bool,
        typer.Option("--save", "-s", help="Save results as JSON to reports/<timestamp>.json."),
    ] = False,
) -> None:
    log_console = err_console if output == OutputFormat.json else console
    _configure_logging(verbose, log_console)

    progress_console = err_console if output == OutputFormat.json else console
    try:
        results = _run_with_progress(url, n, timeout, progress_console)
    except ValueError as exc:
        err_console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(ExitCode.FAILURE) from exc

    try:
        stats = compute(results)
    except ValueError as exc:
        err_console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(ExitCode.FAILURE) from exc

    if output == OutputFormat.json:
        _print_json(results, stats)
    else:
        _print_pretty(results, stats)

    if save:
        _save_json(results, stats, err_console)

    if stats.failed > 0:
        raise typer.Exit(ExitCode.FAILURE)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _configure_logging(verbose: bool, rich_console: Console) -> None:
    handler = RichHandler(
        console=rich_console,
        show_time=False,
        show_path=False,
    )
    handler.setFormatter(logging.Formatter("%(name)s  %(message)s"))
    logger = logging.getLogger("netspeed")
    logger.setLevel(logging.DEBUG if verbose else logging.WARNING)
    logger.addHandler(handler)


def _short_url(url: str, max_chars: int = 60) -> str:
    if len(url) <= max_chars:
        return url
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}/…"


def _run_with_progress(
    url: str, n: int, timeout: float, rich_console: Console
) -> list[RequestResult]:
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        TextColumn("[cyan]{task.completed}/{task.total}"),
        console=rich_console,
        transient=True,
    ) as progress:
        task_id = progress.add_task(f"[bold]Benchmarking[/bold] {_short_url(url)}", total=n)

        def _on_result(r: RequestResult) -> None:
            progress.advance(task_id)

        return run_benchmark(url, n=n, timeout=timeout, on_result=_on_result)


def _print_pretty(results: list[RequestResult], stats: BenchmarkStats) -> None:
    table = Table(title="Request Log", show_lines=False, border_style="dim")
    table.add_column("#", justify="right", style="dim", width=4)
    table.add_column("Size (MB)", justify="right")
    table.add_column("Time (s)", justify="right")
    table.add_column("Speed (MB/s)", justify="right")
    table.add_column("Status", justify="center")

    for r in results:
        if r.success:
            status = Text("OK", style="bold green")
            size_str = f"{r.mb:.3f}"
            time_str = f"{r.elapsed:.3f}"
            speed_str = f"{r.speed_mbps:.2f}"
        else:
            status = Text("FAIL", style="bold red")
            size_str = "—"
            time_str = f"{r.elapsed:.3f}"
            speed_str = "—"

        table.add_row(str(r.index), size_str, time_str, speed_str, status)

    console.print()
    console.print(table)

    success_ratio = f"{stats.successful}/{stats.total_requests}"
    failed_note = "" if stats.failed == 0 else f"  [red]({stats.failed} failed)[/red]"

    summary_lines = [
        f"[bold cyan]Avg speed  [/bold cyan]  {stats.mean_speed_mbps:.2f} MB/s",
        f"[bold]Total DL   [/bold]  {stats.total_mb:.2f} MB",
        f"[bold]Requests   [/bold]  {success_ratio}{failed_note}",
        "",
        f"  Mean     {stats.mean_time:.3f} s",
        f"  Median   {stats.median_time:.3f} s",
        f"  p95      {stats.p95_time:.3f} s",
        f"  Stdev    {stats.stdev_time:.3f} s",
        f"  Min      {stats.min_time:.3f} s",
        f"  Max      {stats.max_time:.3f} s",
    ]

    console.print(Panel("\n".join(summary_lines), title="[bold]Summary[/bold]", expand=False))


def _build_json_payload(results: list[RequestResult], stats: BenchmarkStats) -> dict:
    return {
        "stats": {
            "total_requests": stats.total_requests,
            "successful": stats.successful,
            "failed": stats.failed,
            "total_mb": round(stats.total_mb, 4),
            "mean_speed_mbps": round(stats.mean_speed_mbps, 4),
            "mean_time_s": round(stats.mean_time, 4),
            "median_time_s": round(stats.median_time, 4),
            "p95_time_s": round(stats.p95_time, 4),
            "stdev_time_s": round(stats.stdev_time, 4),
            "min_time_s": round(stats.min_time, 4),
            "max_time_s": round(stats.max_time, 4),
        },
        "requests": [
            {
                "index": r.index,
                "success": r.success,
                "bytes": r.bytes_downloaded,
                "elapsed_s": round(r.elapsed, 4),
                "speed_mbps": round(r.speed_mbps, 4),
                "error": r.error,
            }
            for r in results
        ],
    }


def _print_json(results: list[RequestResult], stats: BenchmarkStats) -> None:
    sys.stdout.write(json.dumps(_build_json_payload(results, stats), indent=2) + "\n")


def _save_json(
    results: list[RequestResult],
    stats: BenchmarkStats,
    rich_console: Console,
) -> None:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = Path("reports") / f"netspeed_{timestamp}.json"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(_build_json_payload(results, stats), indent=2) + "\n", encoding="utf-8"
        )
        rich_console.print(f"[dim]Report saved to {path}[/dim]")
    except OSError as exc:
        rich_console.print(f"[bold red]Error:[/bold red] could not write report: {exc}")
