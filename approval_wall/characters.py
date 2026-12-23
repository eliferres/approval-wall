"""The characters a reader cannot see, and the ones that reorder the text around them.

An approval message is only as honest as its least visible character. A display that drops a
byte-order mark turns "approval<U+FEFF> granted" into "approval granted", so a check that passed the
first and a reader who sees the second disagree about what the text says. Such text is refused,
never stripped: stripping is what turns a forgery into the real wording.

Code points are written as numbers throughout: a tool that rewrites this file can turn an escape
into the character itself, and an invisible character in the source is the very thing this module
refuses.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterator, Sequence
from itertools import chain

HIDDEN_CATEGORIES = ("Cf", "Cc", "Co", "Cs", "Zl", "Zp")
MARKS = ("Mn", "Me")  # the categories of the marks drawn on the character before them
NAMED = 5  # code points a refusal names before it says "and more"

# Picks the emoji style of the symbol before it and draws nothing itself.
EMOJI_STYLE = chr(0xFE0F)

# The first and last of what a category test misses: characters that draw as nothing under a letter,
# mark or symbol category, or that the Unicode version of an older Python does not know yet.
_LISTED = (
    (0x034F, 0x034F),  # the combining grapheme joiner
    (0x0890, 0x0891),  # Arabic currency marks, format characters new in Unicode 14
    (0x115F, 0x1160),  # the Hangul jamo fillers
    (0x17B4, 0x17B5),  # the Khmer inherent vowels
    (0x180B, 0x180F),  # the Mongolian variation selectors and vowel separator
    (0x2065, 0x2065),  # reserved; a display draws it as nothing once a font learns it
    (0x2800, 0x2800),  # the Braille pattern with no dots
    (0x3164, 0x3164),  # the Hangul filler
    (0xFDD0, 0xFDEF),  # never characters, so a display is free to drop them
    (0xFE00, 0xFE0E),  # variation selectors; the last of the block is EMOJI_STYLE
    (0xFFA0, 0xFFA0),  # the halfwidth Hangul filler
    (0xFFF0, 0xFFF8),  # reserved, as U+2065 is
    (0xFFFC, 0xFFFC),  # the object replacement character, empty in the system font of an iPhone
    (0x13439, 0x13442),  # Egyptian format characters and blanks, new in Unicode 15
    (0x1D159, 0x1D159),  # the musical null notehead
    (0xE0000, 0xE0FFF),  # tags, more variation selectors and the gaps between them
    *((plane | 0xFFFE, plane | 0xFFFF) for plane in range(0, 0x110000, 0x10000)),  # as U+FDD0 is
)
INVISIBLE = frozenset(chr(code) for first, last in _LISTED for code in range(first, last + 1))


def hidden(ch: str, before: str = "") -> bool:
    """Whether a reader cannot see ch, or ch reorders the text around it.

    The newline is the one control a text may hold. U+FE0F is allowed once, straight after a
    non-ASCII symbol, where it does its job; so it is hidden unless before, the character just
    ahead of ch, is one.
    """
    if ch == EMOJI_STYLE:
        return not (before > chr(0x7F) and unicodedata.category(before).startswith("S"))
    return ch in INVISIBLE or (ch != "\n" and unicodedata.category(ch) in HIDDEN_CATEGORIES)


def _judged(text: str) -> Iterator[tuple[str, bool]]:
    """Yield each character of the text and whether it is hidden where it stands."""
    suspects = set(filter(hidden, set(text)))  # looks each distinct character up only once
    for before, ch in zip(chain([""], text), text):
        yield ch, ch in suspects and hidden(ch, before)


def hidden_in(text: str) -> list[str]:
    """List the distinct hidden characters in the text, in the order they first appear.

    NFKC neither makes nor removes one (the suite checks every code point on the running Python's
    Unicode), so a text and its NFKC form agree.
    """
    return list(dict.fromkeys(ch for ch, unseen in _judged(text) if unseen))


def names(chars: Sequence[str]) -> str:
    """Name characters by code point, as "U+FEFF, U+200B": the first five, then "and more"."""
    named = ", ".join(f"U+{ord(ch):04X}" for ch in chars[:NAMED])
    return f"{named} and more" if len(chars) > NAMED else named


def hidden_refusal(text: str) -> str | None:
    """Say which hidden characters a text is refused for, or return None."""
    found = hidden_in(text)
    return f"hidden or control characters ({names(found)})" if found else None


def marked(text: str, fmt: str = r"\u{%04X}") -> str:
    """Write out each hidden character as fmt % its code point, the newline aside.

    For a display that must never drop a character.
    """
    return "".join(fmt % ord(ch) if unseen else ch for ch, unseen in _judged(text))
