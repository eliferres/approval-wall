"""Small builders shared by the tests."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import approval_wall as a

ROOT = Path(__file__).resolve().parent.parent


def card(**fields: Any) -> a.Card:
    """A clean card, with these fields in place of its own."""
    clean = {"id": "3f9a1c", "expires": "in 60 minutes (14:05 UTC)", "body": "Hi Sam."}
    return a.Card(**{**clean, **fields})


def why(**fields: Any) -> str:
    """Why a card with these fields is refused, or "" when it is not."""
    return card(**fields).refusal() or ""


def body_rows(pieces: list[str]) -> list[str]:
    """The rows between a card's two rule lines."""
    rows = "\n".join(pieces).split("\n")
    first, last = (n for n, row in enumerate(rows) if row == a.RULE)
    return rows[first + 1 : last]


def run_tool(*args: str, **options: Any) -> subprocess.CompletedProcess[str]:
    """Run the command line as a user would. Options go to subprocess.run()."""
    environment = {**os.environ, "PYTHONPATH": str(ROOT), **options.pop("env", {})}
    streams = {"stdout": subprocess.PIPE, "stderr": subprocess.PIPE, **options}
    return subprocess.run(
        [sys.executable, "-m", "approval_wall", *args],
        cwd=ROOT,
        env=environment,
        encoding="utf-8",
        check=False,
        **streams,
    )
