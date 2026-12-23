"""What a card refuses in its one-line fields and in its body.

A one-line field may hold nothing that ends its line, that draws one like the card's rule, or that
says something else once a client decodes it. A body has its gutter, so it is checked only for what
could break the frame.
"""

from __future__ import annotations

import html
import re
from collections.abc import Callable

from .characters import hidden_refusal
from .ink import drawn, stroke_run
from .layout import SPACE_RUN, spaces_shown
from .text import REPLY_WORDS, skeleton

NAMES = ("sender_name", "author")

# Names what it finds in a text, or returns None.
Check = Callable[[str], "str | None"]

# The opening of an RFC 2047 encoded word. Mail clients disagree on what may follow it (some allow
# spaces, which the standard does not), so the opening alone is refused.
ENCODED_WORD = re.compile(r"=\?[^?]*\?[bBqQ]\?")

NUMERIC_REFERENCE = re.compile(r"&#(?:[0-9]|[xX][0-9a-fA-F])")
# More digits than any character needs: a number of thousands of them is slow to read, or an error.
ENDLESS_REFERENCE = re.compile(r"&#[xX]?[0-9a-fA-F]{9}")

# What an HTML reader takes for the start of a tag or a comment, unless a whole address stands in
# the brackets, as ordinary mail writes it: <sam@example.com> or <https://example.com/a>.
TAG = re.compile(r"""<(?=[A-Za-z/!?])(?![A-Za-z][^\s<>"`/@]*(?:@[^\s<>"`/]+|://[^\s<>"'`]+)>)""")


def _line_break(text: str) -> str | None:
    if text.splitlines() in ([], [text]):
        return None
    return "a line break, and the card shows it on one line"


def _space_run(text: str) -> str | None:
    if not SPACE_RUN.search(text):
        return None
    return "a run of 3 or more spaces, which can push words onto a line of their own"


def _encoded_word(text: str) -> str | None:
    if not ENCODED_WORD.search(text):
        return None
    return "an encoded word (=?charset?...?=), which a mail client shows decoded"


def _character_reference(text: str) -> str | None:
    if not NUMERIC_REFERENCE.search(text) and html.unescape(text) == text:
        return None
    return "an HTML character reference, which an HTML transport shows decoded"


def _tag(text: str) -> str | None:
    if not TAG.search(text):
        return None
    return "an HTML tag or comment, which an HTML transport does not show as written"


def _reply_words(text: str) -> str | None:
    if not REPLY_WORDS.search(skeleton(text)):
        return None
    return "the card's own reply words (yes, no or send and an id)"


_ONE_LINE_CHECKS: tuple[Check, ...] = (
    _line_break,
    hidden_refusal,
    _space_run,
    _encoded_word,
    _character_reference,
    _tag,
    drawn,
    stroke_run,
    _reply_words,
)
# What would break the frame if a body line turned into it on the way to the phone.
_FRAME_CHECKS: tuple[Check, ...] = (_line_break, hidden_refusal, _space_run, drawn)


def _first(checks: tuple[Check, ...], text: str) -> str | None:
    """Return what the first check to find anything names, or None."""
    return next(filter(None, (check(text) for check in checks)), None)


def line_refusal(line: str) -> str | None:
    """Name what a line of the card holds that no one-line field may, or return None."""
    return _first(_ONE_LINE_CHECKS, line)


def _is_a_name(value: str) -> bool:
    shape = skeleton(value)
    return "@" not in shape and any(map(str.isalpha, shape))


def one_line_refusal(key: str, value: str) -> str | None:
    """Say why a one-line field is refused, or return None. The card leaves an empty field out."""
    if not value:
        return None
    held = line_refusal(value)
    if held:
        return f"{key} holds {held}"
    if key in NAMES and not _is_a_name(value):
        return f"{key} reads as a number or an address, not a name"
    return None


def _breaks_decoded(line: str) -> bool:
    """Whether a body line that is harmless as sent breaks the frame in an HTML transport."""
    if ENDLESS_REFERENCE.search(line):
        return True
    sent = spaces_shown(line)
    shown = html.unescape(sent)
    return shown != sent and _first(_FRAME_CHECKS, shown.lstrip(" ")) is not None


def body_refusal(body: str) -> str | None:
    """Say what in a body could break the card's frame, or return None."""
    held = hidden_refusal(body) or drawn(body) or _tag(body)
    if held is None and any(_breaks_decoded(line) for line in body.split("\n") if "&" in line):
        held = "an HTML character reference that would break the frame in an HTML transport"
    return f"body holds {held}" if held else None
