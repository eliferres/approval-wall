"""What a text draws, apart from what it says.

A reader can take a flat line for the card's rule, whatever characters it is made of, and a pile of
combining marks leaves ink on the lines above and below its own. A body and a field may hold neither
the glyphs that draw a line as solid as the rule nor such a pile; a field, which is short and has no
gutter on its first row, may not hold a run of other flat strokes either. The glyphs are hand lists.
A font can join others, and what still holds then is the gutter.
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

# What draws a line as solid as the rule, which is four em dashes: the em dash and the horizontal
# bar; dashes as long as two or three of those; and the figure dash, the en dash, the horizontal
# line extension, the scan lines and the black rectangle.
_DASHES = _chars(0x2014, 0x2015)
_LONG_DASHES = _chars(0x2E3A, 0x2E3B)
_EN_DASH = chr(0x2013)
_LINES = _DASHES + _EN_DASH + _chars(0x2012, 0x23AF, 0x23BA, 0x23BB, 0x23BC, 0x23BD, 0x25AC)
_BOX = f"{chr(0x2500)}-{chr(0x259F)}"  # box drawing and block elements

# Flat strokes beside the dashes and low lines, which their category names. A long one is about half
# an em or more, a short one less.
_LONG_STROKES = frozenset(
    _LINES
    + "".join(map(chr, range(0x2500, 0x25A0)))
    + _chars(0x2212, 0x2796)  # minus signs
    + _chars(0x23B4, 0x23B5, *range(0x23DC, 0x23E2))  # brackets that lie on their side
    + _chars(0x2423, *range(0xFE35, 0xFE45), 0xFE47, 0xFE48)
    + _chars(0x23E4, 0x268A, 0x2E0F)  # bars
    + _chars(0x1173, 0x30FC, 0x3127, 0x31D0, 0x4E00)  # letters that are one stroke
)
_SHORT_STROKES = frozenset(
    _chars(0x002D, 0x058A, 0x05BE, 0x1806, 0x2010, 0x2011, 0x2043)  # hyphens
    + _chars(0x02C9, 0x02CD, 0x02D7, 0x02F7)  # macrons, a minus and a tilde for letters
    + _chars(0x0640, 0x07FA, 0xFE73)  # what stretches an Arabic or an NKo word
)
# Read once each long stroke is `_` and each short one `-`: four long ones or eight of any kind come
# to about the length of the rule. One other sign between two strokes does not part them.
_STROKE_RUN = re.compile(r"_(?:\W?_){3,}|[-_](?:\W?[-_]){7,}")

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


def _flat(ch: str) -> str:
    """Return `_` for a character that draws a long flat stroke, `-` for a short one, else ch."""
    if ch in _SHORT_STROKES:
        return "-"
    return "_" if ch in _LONG_STROKES or unicodedata.category(ch) in ("Pd", "Pc") else ch


def _flattened(text: str) -> str:
    return text.translate({ord(ch): _flat(ch) for ch in set(text)})


def stroke_run(text: str) -> str | None:
    """Say so when a text holds a run of flat strokes as long as the card's rule, or return None."""
    # Flattened before NFKD, which makes a short hyphen of a fullwidth one, and again after it, for
    # the forms it takes apart. A mark over a blank counts as a stroke, whichever mark it is.
    ink = re.sub(rf"\s{_MARK}+", "_", _ink(_flattened(text))).replace(_MARK, "")
    if not _STROKE_RUN.search(_flattened(ink)):
        return None
    return "a run of dashes or other flat strokes, which could pass for the card's rule"
