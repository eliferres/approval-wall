"""What a text draws, apart from what it says.

A person sees the card's rule wherever something draws an unbroken line, whatever characters it is
made of, and a pile of combining marks leaves ink on the lines above and below its own. Neither is
safe behind a gutter or in a field, so both are refused.
"""

from __future__ import annotations

import re
import unicodedata

from .characters import MARKS, hidden

PILE = 8  # marks on one character: twice what UTS #39 allows, and as many as Tibetan stacks


def _chars(*codes: int) -> str:
    return "".join(map(chr, codes))


# Any combining mark, once a text is reduced to its ink.
_MARK = chr(0x0301)
# The short and the long stroke: over a blank they draw a dash.
_STROKES = _chars(0x0335, 0x0336)
# Blanks thinner than the gap some fonts leave between two dashes: six-per-em, thin, hair and
# narrow no-break.
_THIN_BLANKS = _chars(0x2006, 0x2009, 0x200A, 0x202F)

# What joins into one line in the fonts that ship with macOS: the em dash and the horizontal bar;
# dashes as long as two or three of those; and the figure dash, the en dash, the horizontal line
# extension, the scan lines and the black rectangle.
_DASHES = _chars(0x2014, 0x2015)
_LONG_DASHES = _chars(0x2E3A, 0x2E3B)
_EN_DASH = chr(0x2013)
_LINES = _DASHES + _EN_DASH + _chars(0x2012, 0x23AF, 0x23BA, 0x23BB, 0x23BC, 0x23BD, 0x25AC)
_BOX = f"{chr(0x2500)}-{chr(0x259F)}"  # box drawing and block elements

# Each pattern reads a text's ink, and the words after it say what the text holds.
_DRAWINGS = (
    (
        re.compile(f"[{_DASHES}]{_MARK}*[{_DASHES}]|[{_LONG_DASHES}]|(?:[{_LINES}]{_MARK}*){{3,}}"),
        "the card's rule glyphs",
    ),
    (
        re.compile(f"(?:[{_LINES}{_BOX}]{_MARK}*){{3,}}"),
        "a run of 3 or more line-drawing characters (U+2500 to U+259F)",
    ),
    (
        re.compile(f"{_MARK}{{{PILE + 1},}}"),
        f"more than {PILE} combining marks on one character, which draw over the lines around it",
    ),
)


def _inked(ch: str) -> str:
    """Return what one character leaves on the page: nothing, a mark or itself."""
    if hidden(ch):
        return ""
    return _MARK if unicodedata.category(ch) in MARKS else ch


def _ink(text: str) -> str:
    """Reduce a text to its ink, so that nothing unseen can part the pieces of a line."""
    text = text.translate(dict.fromkeys(map(ord, _THIN_BLANKS)))
    text = unicodedata.normalize("NFKD", text)
    for stroke in _STROKES:
        text = text.replace(f" {stroke}", _EN_DASH)
    return text.translate({ord(ch): _inked(ch) for ch in set(text)})


def drawn(text: str) -> str | None:
    """Name what a text draws that could pass for the card's frame or cover it, or return None."""
    if text.isascii():
        return None
    ink = _ink(text)
    return next((what for pattern, what in _DRAWINGS if pattern.search(ink)), None)
