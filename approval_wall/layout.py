"""How a card's text is laid out: measured, wrapped behind the gutter and packed into pieces.

A long line that wraps on the phone starts its next row flush left, where it could stand as a line
of the card's own. So every line is wrapped to the card's width first, and every row starts with the
gutter, but for the first one of a head line, which starts with the card's own label. The pieces are
cut on UTF-16 units, the unit Telegram and JavaScript count in.
"""

from __future__ import annotations

import math
import re
import unicodedata
from bisect import bisect_right
from collections.abc import Iterable, Iterator
from functools import lru_cache
from itertools import accumulate

from .characters import EMOJI_STYLE, MARKS

# A left-to-right mark keeps a right-to-left body line from flipping the bar to the far side, then a
# heavy vertical bar and a space.
GUTTER = f"{chr(0x200E)}{chr(0x2503)} "

INDENT = 8  # spaces a body line may open with and keep, so an indented list still reads
SPACE_RUN = re.compile(r"\s{3,}")
SPACE_MARK = f"{chr(0x27E8)}%d spaces{chr(0x27E9)}"
BREAKS = (" ", chr(0x3000))  # a row may end at a space or an ideographic space

# What no row may part: a character and the emoji style that may follow it, or a numeric character
# reference, which an HTML transport reads as another character once it is cut short.
_GLYPH = re.compile(rf"&#[xX]?[0-9a-fA-F]{{1,8}};?|.{EMOJI_STYLE}?", re.DOTALL)

# Signs that fonts draw far wider than the column a terminal gives them: the first and last of each
# range, and the columns, of about half an em, that its widest one takes in the fonts of macOS.
_VERY_WIDE = (
    (0xFDFD, 0xFDFD, 13),  # a whole sentence, the longest of the Arabic ligatures
    (0xFD40, 0xFDFF, 5),  # the others that stand for three letters or for whole words
    (0x12000, 0x1254F, 9),  # cuneiform
)


def units(text: str) -> int:
    """Count a text in UTF-16 code units: two for a character outside the BMP."""
    return len(text.encode("utf-16-le", "surrogatepass")) // 2


@lru_cache(maxsize=4096)
def _glyph_columns(glyph: str) -> int:
    if glyph.isascii():
        return len(glyph)
    ch = glyph[0]
    if unicodedata.combining(ch) or unicodedata.category(ch) in (*MARKS, "Cf"):
        return 0
    double = glyph.endswith(EMOJI_STYLE) or unicodedata.east_asian_width(ch) in ("W", "F")
    usual = 2 if double else 1
    return next((wide for first, last, wide in _VERY_WIDE if first <= ord(ch) <= last), usual)


def columns(text: str) -> int:
    """Count the columns a text takes.

    A wide or fullwidth character (East Asian width W or F) and a symbol in emoji style take two, a
    combining mark or a format character none, a sign fonts draw very wide 5 to 13, and anything
    else one.
    """
    return sum(map(_glyph_columns, _GLYPH.findall(text)))


def _atoms(line: str, indent: int = INDENT) -> list[str]:
    """Split a line into what no row may cut: each run of blanks as its mark, each other glyph."""
    lead = re.match(rf" {{0,{indent}}}(?! )", line)
    at = lead.end() if lead else 0
    atoms = list(line[:at])
    for run in SPACE_RUN.finditer(line, at):
        atoms += _GLYPH.findall(line[at : run.start()])
        atoms.append(SPACE_MARK % len(run.group()))
        at = run.end()
    return atoms + _GLYPH.findall(line[at:])


def spaces_shown(line: str, indent: int = INDENT) -> str:
    """Show each run of 3 or more blank characters as a mark naming its length.

    A leading run of up to indent spaces stays, so an indented list still reads, and the blanks
    after it are counted apart. Display only: the text sent is never changed.
    """
    return "".join(_atoms(line, indent))


def wrapped(line: str, opening: str, width: int, limit: float = math.inf) -> Iterator[str]:
    """Yield the rows of one line, each at most width columns and limit units, its start included.

    The first row starts with the opening and every other one with the gutter. A row ends at the
    last blank that fits, which is dropped, or where it is full if it has none. Every atom must fit
    a row by itself.
    """
    atoms = _atoms(line)
    column = list(accumulate(map(columns, atoms), initial=0))  # columns ahead of each atom
    unit = list(accumulate(map(units, atoms), initial=0))
    start = 0
    while True:
        full = min(
            bisect_right(column, column[start] + width - columns(opening)),
            bisect_right(unit, unit[start] + limit - units(opening)),
        )
        end = full - 1  # the first atom that does not fit
        if end == len(atoms):
            break
        blank = next((at for at in range(end, start, -1) if atoms[at] in BREAKS), None)
        yield opening + "".join(atoms[start : end if blank is None else blank])
        start = end if blank is None else blank + 1
        opening = GUTTER
    yield opening + "".join(atoms[start:])


def gutter_rows(body: str, width: int, limit: int) -> Iterator[str]:
    """Yield every row of a body behind its gutter, blank lines included.

    A row takes at most width columns and limit units, the gutter's own included.
    """
    room = min(width - columns(GUTTER), limit - units(GUTTER))
    for line in body.split("\n"):
        if line.isascii() and len(line) <= room and not SPACE_RUN.search(line):
            yield GUTTER + line  # most lines are short and plain, and need no measuring
        else:
            yield from wrapped(line, GUTTER, width, limit)


def pack(blocks: Iterable[str], limit: int) -> list[str]:
    """Join blocks of lines into as few pieces of at most limit units as their order allows.

    No block is ever cut, so each one must fit on its own.
    """
    pieces: list[list[str]] = []
    size = limit  # units in the last piece; full, so the first block opens one
    for block in blocks:
        need = units(block)
        if size + 1 + need > limit:
            pieces.append([block])
            size = need
        else:
            pieces[-1].append(block)
            size += 1 + need
    return ["\n".join(piece) for piece in pieces]
