"""The entry grammar: notes one program writes and another reads back.

A bot appends entries to a file, and some of an entry's text is a model's words. The reader must
tell the bot's own lines from the model's, and no list of characters can decide that: look-alikes
from a script nobody listed get past any list, and so does plain ASCII. So the reader fails closed
on grammar instead. An entry is exactly

    ## 2026-10-12T09:30:00Z - <title>
    <!-- begin <name> k=<key> -->
    <text, any number of lines>
    <!-- end <name> k=<key> -->

byte for byte, in ASCII, and every line that is not part of an exact entry is labelled as the
model's. The key is drawn after the text is fixed, so no text can hold its own entry's end line and
close the entry early. A begin line with no end line after it leaves the rest of the file as the
model's.

The grammar trusts its writer: model text must reach the file only through Entry.text. A program
that writes the file directly can forge a complete entry with its own key, and no reader can tell.
"""

from __future__ import annotations

import re
import secrets
from dataclasses import dataclass
from typing import NamedTuple

from .characters import hidden_refusal, marked

# ASCII only: [0-9], never \d, which takes any script's digits.
TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
NAME = re.compile(r"[A-Za-z0-9._-]+")
HEADER = re.compile(rf"## {TIME.pattern} - .*")
BEGIN = re.compile(rf"<!-- begin ({NAME.pattern}) k=([0-9a-f]{{8}}) -->")

FRAME, ENTRY, MODEL = "frame", "entry", "model"


class Line(NamedTuple):
    """One line of a notes file and who it belongs to."""

    role: str  # FRAME for an entry's header, begin and end lines, ENTRY for its text, else MODEL
    entry: str | None  # the entry's name, for FRAME and ENTRY lines
    text: str  # the line as written
    shown: str  # the line with each hidden character written out


def _end(name: str, key: str) -> str:
    return f"<!-- end {name} k={key} -->"


@dataclass(frozen=True)
class Entry:
    """One entry, written by render(). The time is UTC, as 2026-10-12T09:30:00Z."""

    time: str
    title: str
    name: str
    text: str

    def refusal(self) -> str | None:
        """Say why this entry cannot be written, or return None."""
        if not isinstance(self.time, str) or not TIME.fullmatch(self.time):
            return "time must read like 2026-10-12T09:30:00Z"
        if not isinstance(self.name, str) or not NAME.fullmatch(self.name):
            return "name must be ASCII letters, digits, dot, underscore or hyphen"
        if not isinstance(self.title, str) or self.title.splitlines() not in ([], [self.title]):
            return "title must be one line of text"
        why = hidden_refusal(self.title)
        if why:
            return f"title holds {why}"
        return None if isinstance(self.text, str) else "text must be text"

    def render(self) -> str:
        """Return the entry as lines ending in a newline, ready to append.

        Raises ValueError when a field is refused.
        """
        why = self.refusal()
        if why:
            raise ValueError(why)
        key = secrets.token_hex(4)
        while _end(self.name, key) in self.text:  # 1 in 4 billion, and still never
            key = secrets.token_hex(4)
        begin = f"<!-- begin {self.name} k={key} -->"
        lines = (f"## {self.time} - {self.title}", begin, self.text, _end(self.name, key))
        return "\n".join(lines) + "\n"


def label_lines(text: str) -> list[Line]:
    """Return every line of a notes file with its role.

    Lines split on the newline only, so a line separator or a carriage return stays inside its line
    and shows as a marked hidden character.
    """
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()
    owners: list[tuple[str, str | None]] = [(MODEL, None)] * len(lines)
    at = 0
    while at + 1 < len(lines):
        begin = BEGIN.fullmatch(lines[at + 1]) if HEADER.fullmatch(lines[at]) else None
        if begin is None:
            at += 1
            continue
        try:
            end = lines.index(_end(*begin.groups()), at + 2)
        except ValueError:
            break  # never closed: the rest stays the model's
        frame, inside = (FRAME, begin[1]), (ENTRY, begin[1])
        owners[at : end + 1] = [frame, frame, *[inside] * (end - at - 2), frame]
        at = end + 1
    return [Line(*owner, line, marked(line)) for owner, line in zip(owners, lines)]
