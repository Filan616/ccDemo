"""CLI renderer: Rich-based terminal output."""
from __future__ import annotations

import sys

from rich.console import Console
from rich.panel import Panel

console = Console()


def print_banner(mode: str, sandbox: str, session_id: str) -> None:
    console.print(
        Panel(
            f"[bold green]Agent Ready[/] [dim]mode={mode} | sandbox={sandbox} | session={session_id[:8]}[/]",
            title="Agent Harness v2.2",
            border_style="blue",
        )
    )


def print_text_delta(text: str) -> None:
    """Print a streaming text chunk inline (no newline). Used during streaming."""
    sys.stdout.write(text)
    sys.stdout.flush()


def print_text_done() -> None:
    """Called once streaming is complete. Prints a final newline."""
    sys.stdout.write("\n")
    sys.stdout.flush()


def print_tool_start(name: str) -> None:
    console.print(f"  [dim]▶ {name}[/]")


def print_tool_end(name: str, preview: str) -> None:
    short = preview[:120].replace("\n", " ")
    console.print(f"  [dim]✓ {name}:[/] {short}")


def print_error(msg: str) -> None:
    console.print(f"[bold red]ERROR:[/] {msg}")


def print_info(msg: str) -> None:
    console.print(f"[dim]{msg}[/]")
