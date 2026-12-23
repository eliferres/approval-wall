"""approval-wall: keep an approval card from being forged by the text inside it.

Three parts, each usable alone:

- the text rule (characters.py, text.py): hidden and reordering characters are found and refused,
  never stripped, and a text is read the way a person reads it (its skeleton) before it is compared
  with any protected phrase;
- the card (card.py): a frame that keeps every row of the body behind a bar, cut to a transport
  limit without ever cutting the frame;
- the entry grammar (entry.py): notes one program writes and another reads back, where every line
  outside an exact entry is labelled as the model's.

The names hidden, hidden_in, skeleton, marked, note_refusal, hidden_refusal, starts_header,
has_marker, names, CONFUSABLES and NOTICE_WORDS are kept from the module this package grew out of,
so code written against it imports this package unchanged.
"""

from __future__ import annotations

from .card import LIMIT, RULE, Card, Refused
from .characters import hidden, hidden_in, hidden_refusal, marked, names
from .cli import main
from .entry import ENTRY, FRAME, MODEL, Entry, Line, label_lines
from .fields import one_line_refusal
from .layout import GUTTER, spaces_shown, units
from .text import (
    CONFUSABLES,
    NOTICE_WORDS,
    REPLY_WORDS,
    has_marker,
    note_refusal,
    reads_as,
    refusal,
    skeleton,
    starts_header,
)
from .version import __version__ as __version__

__all__ = [
    "CONFUSABLES",
    "ENTRY",
    "FRAME",
    "GUTTER",
    "LIMIT",
    "MODEL",
    "NOTICE_WORDS",
    "REPLY_WORDS",
    "RULE",
    "Card",
    "Entry",
    "Line",
    "Refused",
    "has_marker",
    "hidden",
    "hidden_in",
    "hidden_refusal",
    "label_lines",
    "main",
    "marked",
    "names",
    "note_refusal",
    "one_line_refusal",
    "reads_as",
    "refusal",
    "skeleton",
    "spaces_shown",
    "starts_header",
    "units",
]
