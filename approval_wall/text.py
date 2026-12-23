"""What a text reads as to a person, whatever characters it is spelled with.

A phrase in fullwidth or Cyrillic letters reads the same as the plain one, so every comparison here
runs on a text's skeleton. The look-alike table is short on purpose and is not the defence: letters
from a script nobody listed get past any table, and so does plain rewording. What holds without a
list is the card's frame (card.py) and the entry grammar (entry.py); the checks here are the first
line, and refuse what they know.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from typing import Union

from .characters import MARKS, hidden, hidden_refusal

# Look-alikes of the Latin letters and the # sign, after NFKC: Cyrillic, Greek, Armenian and a few
# Latin variants. ASCII look-alikes (0 for o, I for l) stay distinct, since a monospace display
# tells them apart.
_LOOKALIKES = {
    "a": (0x0430, 0x0410, 0x03B1, 0x0391, 0x0251),
    "b": (0x044C, 0x042C, 0x0412, 0x03B2, 0x0392),
    "c": (0x0441, 0x0421, 0x03F2, 0x03F9),
    "d": (0x0501,),
    "e": (0x0435, 0x0415, 0x03B5, 0x0395),
    "g": (0x0261,),
    "h": (0x04BB, 0x041D, 0x0397),
    "i": (0x0456, 0x0406, 0x03B9, 0x0399, 0x0131),
    "j": (0x0458, 0x0408, 0x03F3),
    "k": (0x043A, 0x041A, 0x03BA, 0x039A),
    "l": (0x04CF, 0x04C0),
    "m": (0x043C, 0x041C, 0x039C),
    "n": (0x043F, 0x0578, 0x03B7, 0x039D),
    "o": (0x043E, 0x041E, 0x03BF, 0x039F, 0x0585),
    "p": (0x0440, 0x0420, 0x03C1, 0x03A1),
    "q": (0x051B,),
    "r": (0x0433, 0x0280),
    "s": (0x0455, 0x0405),
    "t": (0x0442, 0x0422, 0x03C4, 0x03A4),
    "u": (0x057D, 0x03C5),
    "v": (0x0475, 0x0474, 0x03BD),
    "w": (0x051D, 0x03C9),
    "x": (0x0445, 0x0425, 0x03C7, 0x03A7),
    "y": (0x0443, 0x0423, 0x03A5),
    "#": (0x266F,),
}
CONFUSABLES = {code: latin for latin, codes in _LOOKALIKES.items() for code in codes}

# The shapes a notes file's own lines have. Each matches a line at most once.
HEADER = re.compile(r"^[^\S\n]*#", re.MULTILINE)
MARKER = re.compile(r"(?:<!--|-->).*")

# The default protected phrases: the words an approval bot's own notices use. A note written by a
# model must never read as one of them. Pass your own to reads_as() and refusal() for your bot.
NOTICE_WORDS = re.compile(
    r"approved\s+broker\s+request|broker\s+request\s+\S+\s+approved|approved\s+with\s+the\s+code"
    r"|approved\s+on\s+a\s+plain\s+yes|broker\s+approval|wrong\s+codes"
    r"|sends\s+(?:and\s+approvals\s+)?locked"
)
# The words a person replies with on an approval card, and an id. Emphasis marks in or around them
# do not help: a markdown display drops the ones in _y**e**s 3f9`a1c`_ and shows the reply. "No."
# before plain digits numbers an invoice; it passes, since a reply of "no" can at worst drop a card.
_EMPHASIS = r"[*_~`]*"
_YES, _NO, _SEND = (_EMPHASIS.join(word) for word in ("yes", "no", "send"))
_PLAIN_DIGITS = rf"(?:[0-9]{_EMPHASIS})+(?![\w*~`])"
REPLY_WORDS = re.compile(
    rf"(?<!\w)_*(?:{_YES}|{_NO}(?![\W_]+{_PLAIN_DIGITS})|{_SEND})(?=_*\W)"
    rf"[\W_]+(?:[0-9a-f]{_EMPHASIS}){{6,}}(?!_*[^\W_])"
)

Phrase = Union[str, "re.Pattern[str]"]


def _legible(ch: str) -> str:
    """Return what a reader makes of one character of a decomposed text."""
    if hidden(ch):
        return " " if ch.isspace() else ""  # a tab parts two words just as a space does
    return "" if unicodedata.category(ch) in MARKS else ch


def skeleton(text: str) -> str:
    """Return what a reader takes the text to say.

    That is its NFKC form with hidden characters, accents and other marks dropped, look-alike
    letters folded to Latin and case folded. It keeps every newline and adds none.
    """
    # Look-alikes fold three times: before NFKC, which turns the lunate sigma (it looks like c) into
    # a final sigma (it does not); before the case does, since a capital eta looks like H and a
    # small one like n; and after it, for the capitals the table leaves out.
    text = unicodedata.normalize("NFKD", text.translate(CONFUSABLES))
    text = text.translate({ord(ch): _legible(ch) for ch in set(text)})
    text = text.translate(CONFUSABLES).casefold().translate(CONFUSABLES)
    return unicodedata.normalize("NFC", text)  # puts a Korean syllable together again


def _line_shape(shape: str) -> str | None:
    """Name the shape of a notes file's own lines that a skeleton holds, or return None."""
    if HEADER.search(shape):
        return "a line starting with #"
    return "an HTML comment marker" if MARKER.search(shape) else None


def starts_header(line: str) -> bool:
    """Whether the line reads as a markdown header once hidden characters and look-alikes go."""
    return skeleton(line).lstrip().startswith("#")


def has_marker(line: str) -> bool:
    """Whether the line holds an HTML comment marker in its skeleton, so in its NFKC form too."""
    return MARKER.search(skeleton(line)) is not None


def _pattern(phrase: Phrase) -> re.Pattern[str]:
    """Return a phrase as a pattern; a plain one matches across any whitespace."""
    if isinstance(phrase, str):
        return re.compile(r"\s+".join(map(re.escape, skeleton(phrase).split())))
    return phrase


def reads_as(text: str, phrases: Iterable[Phrase] = (NOTICE_WORDS,)) -> str | None:
    """Say which protected shape a text reads as, or return None.

    The shapes are a markdown header line, an HTML comment marker, a card's reply words with an id,
    and the phrases: plain strings, or patterns written for the skeleton's lower case.
    """
    shape = skeleton("\n".join(text.splitlines()))  # a header can follow any kind of line break
    why = _line_shape(shape)
    if why:
        return why
    if REPLY_WORDS.search(shape):
        return "a card's reply words (yes, no or send and an id)"
    matches = (_pattern(phrase).search(shape) for phrase in phrases)
    match = next(filter(None, matches), None)
    return f"a protected phrase ({' '.join(match.group().split())})" if match else None


def refusal(text: str, phrases: Iterable[Phrase] = (NOTICE_WORDS,)) -> str | None:
    """Say why a text is refused, hidden characters before any protected shape, or return None."""
    return hidden_refusal(text) or reads_as(text, phrases)


def note_refusal(text: str) -> str | None:
    """Check a note in the original form of this rule.

    It looks for hidden characters, a header line, a comment marker and the default notice words,
    in that order.
    """
    shape = skeleton(text)
    why = hidden_refusal(text) or _line_shape(shape)
    if why is None and NOTICE_WORDS.search(shape):
        return "the words of the bot's own notices (approvals, code lockouts)"
    return why
