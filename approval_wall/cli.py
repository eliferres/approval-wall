"""The command line: check a text file, or render a card from JSON."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from bisect import bisect_left
from collections.abc import Sequence
from dataclasses import fields
from typing import Any, NamedTuple, NoReturn

from .card import LIMIT, Card, Refused
from .characters import hidden_refusal, marked
from .text import HEADER, MARKER, NOTICE_WORDS, REPLY_WORDS, skeleton
from .version import __version__

PROG = "approval-wall"
CARD_FIELDS = [field.name for field in fields(Card)]
REQUIRED = ("id", "expires", "body")


class UsageError(Exception):
    """Something the command was given cannot be read, or its output cannot be written: exit 2."""


class Finding(NamedTuple):
    """One reason a text is refused, and the line it is on."""

    line: int
    refusal: str


def _on_one_line(text: str) -> str:
    """Show a text that may hold a name from outside, so that it cannot end its line."""
    return marked(text).replace("\n", r"\n")


def findings(text: str) -> list[Finding]:
    """List every finding in a text, sorted by line.

    Hidden characters are looked for line by line and the protected shapes on the skeleton of the
    whole text, so a phrase broken across two lines is still caught.
    """
    refusals = ((n, hidden_refusal(line)) for n, line in enumerate(text.split("\n"), 1))
    found = [Finding(n, why) for n, why in refusals if why]

    shape = skeleton(text)  # it keeps every newline and adds none, so its lines are the text's
    ends = [newline.start() for newline in re.finditer("\n", shape)]
    for pattern, name in (
        (HEADER, "a line starting with #"),
        (MARKER, "an HTML comment marker"),
        (REPLY_WORDS, "a card's reply words ({})"),
        (NOTICE_WORDS, "a protected phrase ({})"),
    ):
        for match in pattern.finditer(shape):
            line = bisect_left(ends, match.start()) + 1
            found.append(Finding(line, name.format(" ".join(match.group().split()))))
    return sorted(found, key=lambda finding: finding.line)


def _read(path: str) -> str:
    try:
        # newline="" keeps a carriage return, which is a control character like any other.
        with open(path, encoding="utf-8", newline="") as file:
            return file.read()
    except UnicodeDecodeError as error:
        raise UsageError(f"{path} is not UTF-8 text") from error
    except OSError as error:
        raise UsageError(f"cannot read {path}: {error.strerror}") from error


def _print(text: str) -> None:
    """Print the output whole, or not at all when it cannot be encoded."""
    if sys.stdout is None:  # closed before the start; print() would say nothing and go on
        raise UsageError("cannot write the output: it is closed")
    try:
        print(text, flush=True)
    except (OSError, UnicodeEncodeError) as error:
        # Python writes what is left in the buffer when it exits, and would fail again there.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        raise UsageError(f"cannot write the output: {error}") from error


def check(path: str, as_json: bool) -> int:
    """Print what is refused in a text file; return 1 if anything is, else 0."""
    found = findings(_read(path))
    if as_json:
        listed = [finding._asdict() for finding in found]
        _print(json.dumps({"version": __version__, "file": path, "findings": listed}, indent=2))
    elif found:
        _print("\n".join(f"{_on_one_line(path)}:{n}: {why}" for n, why in found))
    return 1 if found else 0


def _once_each(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Build a JSON object, refusing a repeated field: programs disagree on which one counts."""
    values = dict(pairs)
    if len(values) < len(pairs):
        raise ValueError("a field is given twice")
    return values


def _right_type(key: str, value: object) -> bool:
    if key == "width":
        return isinstance(value, int) and not isinstance(value, bool)
    return isinstance(value, str)


def _read_object(path: str) -> dict[str, Any]:
    try:
        data = json.loads(_read(path), object_pairs_hook=_once_each)
    except (ValueError, RecursionError) as error:
        raise UsageError(f"{path} is not valid JSON: {error}") from error
    if not isinstance(data, dict):
        raise UsageError(f"{path} must hold one JSON object")
    return data


def load_card(path: str) -> Card:
    """Read a card from a file that holds one JSON object of the card's fields."""
    data = _read_object(path)
    unknown = sorted(data.keys() - set(CARD_FIELDS))
    if unknown:
        known = ", ".join(CARD_FIELDS)
        raise UsageError(f"{path} has unknown fields: {', '.join(unknown)} (known: {known})")
    missing = [key for key in REQUIRED if key not in data]
    if missing:
        raise UsageError(f"{path} is missing: {', '.join(missing)}")
    wrong = sorted(key for key, value in data.items() if not _right_type(key, value))
    if wrong:
        types = "width is a whole number, the rest are strings"
        raise UsageError(f"{path}: wrong type for {', '.join(wrong)} ({types})")
    return Card(**data)


def render(path: str, limit: int) -> int:
    """Print the card a JSON file describes; return 1 if it is refused, else 0."""
    card = load_card(path)
    try:
        pieces = card.render(limit)
    except Refused as error:
        _print(f"{_on_one_line(path)}: {error}")
        return 1
    if len(pieces) > 1:
        pieces = [f"[piece {n} of {len(pieces)}]\n{piece}" for n, piece in enumerate(pieces, 1)]
    _print("\n".join(pieces))
    return 0


def _limit(value: str) -> int:
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a whole number: {value!r}") from None
    if number < 1:
        raise argparse.ArgumentTypeError(f"must be 1 or more: {value!r}")
    return number


def _stop(message: str) -> NoReturn:
    """Say in one line on stderr why there is no verdict, and exit 2."""
    if sys.stderr is not None:  # closed before the start; print() would write to stdout instead
        print(f"{PROG}: {_on_one_line(message)}", file=sys.stderr)
    sys.exit(2)


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        """Report bad usage as every other error is reported."""
        _stop(f"{message} (see --help)")


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    """Read the command line; None means the arguments of this process."""
    description = (
        "Refuse text that could forge an approval card, "
        "and render cards with every row of the body behind a bar."
    )
    parser = _Parser(prog=PROG, description=description)
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(
        dest="command", metavar="{check,render}", required=True, parser_class=_Parser
    )
    checking = commands.add_parser(
        "check", help="refuse hidden characters and protected shapes in a text file"
    )
    checking.add_argument("file")
    checking.add_argument("--json", action="store_true", help="print the findings as JSON")
    rendering = commands.add_parser("render", help="print the card a JSON object describes")
    rendering.add_argument("file")
    rendering.add_argument(
        "--limit", type=_limit, default=LIMIT, help="UTF-16 units per piece (default: %(default)d)"
    )
    return parser.parse_args(argv)


def _run(args: argparse.Namespace) -> int:
    if args.command == "check":
        return check(args.file, args.json)
    return render(args.file, args.limit)


def main(argv: Sequence[str] | None = None) -> NoReturn:
    """Run the command line, then exit 0 (clean), 1 (refused) or 2 (no verdict)."""
    args = parse_args(argv)
    try:
        code = _run(args)
    except UsageError as error:
        _stop(str(error))
    except Exception as error:  # a bug must still end in one line and exit 2, never a traceback
        _stop(f"internal error: {type(error).__name__}: {error}")
    sys.exit(code)
