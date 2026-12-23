"""The approval card: a frame that keeps the text inside it apart from the card's own lines.

A card shows a person what they are about to approve, then asks for a reply. The body and the fields
came from someone else (a model, a form, an inbound message), so none of it may pass as the card's
own lines:

- a row that starts at the edge is the card's own. Every body row, blank ones included, and every
  row of a long head line after its first starts with the gutter, so none sits flush with the frame
  or pushes a fake footer into view;
- the glyphs known to draw a line like the rule are not allowed in the body or in a field;
- a field that is shown on one line holds nothing that could end the line or change what it says,
  and neither does a head line made of two of them;
- the body is cut to the transport's limit and the frame never is: the head stays in the first
  piece, and the release line ends the last.

Pure rendering: the caller supplies the id and the expiry text, and sends the pieces. A card is
releasable only when every piece arrived.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, fields

from .fields import body_refusal, line_refusal, one_line_refusal
from .layout import columns, gutter_rows, pack, units, wrapped

RULE = chr(0x2014) * 4  # four em dashes
LIMIT = 4000  # Telegram's cap is 4096 units; the rest is room for its own wrapping
WIDTH = 36  # columns per shown line, the gutter's two included
MIN_WIDTH = 30  # the release line with a six-character id
ID = re.compile(r"[0-9a-f]{6,32}")
ONE_LINE = ("title", "sender", "sender_name", "recipient", "subject", "author", "expires")


class Refused(ValueError):
    """The card cannot be shown as given; the message says which field and why."""


@dataclass(frozen=True)
class Card:
    """One approval card.

    The id is the caller's, 6 to 32 lowercase hex characters, and expires its text, as in "in 60
    minutes (14:05 UTC)". The width is the most columns a shown row takes, the gutter's two
    included; a phone narrower than that wraps the card's rows itself. Every footer line must fit
    the width whole, so at the default of 36 the id is at most 12 characters.
    """

    id: str
    expires: str
    body: str
    title: str = "Ready to send"
    sender: str = ""
    sender_name: str = ""
    recipient: str = ""
    subject: str = ""
    author: str = ""
    width: int = WIDTH

    def refusal(self) -> str | None:
        """Say why this card cannot be shown, or return None."""
        return (
            self._type_refusal()
            or self._field_refusal()
            or self._origin_refusal()
            or self._footer_refusal()
            or body_refusal(self.body)
        )

    def _type_refusal(self) -> str | None:
        """Check each value's type and form, before anything reads it as text."""
        if not isinstance(self.id, str) or not ID.fullmatch(self.id):
            return "id must be 6 to 32 lowercase hex characters"
        whole = isinstance(self.width, int) and not isinstance(self.width, bool)
        if not whole or self.width < MIN_WIDTH:
            return f"width must be a whole number of at least {MIN_WIDTH}"
        for field in fields(self):
            if field.name != "width" and not isinstance(getattr(self, field.name), str):
                return f"{field.name} must be text"
        return None

    def _field_refusal(self) -> str | None:
        if not self.title.strip() or not self.expires.strip():
            return "title and expires must not be empty"
        refusals = (one_line_refusal(key, getattr(self, key)) for key in ONE_LINE)
        return next(filter(None, refusals), None)

    def _origin_refusal(self) -> str | None:
        """Check the From line as it is shown: its two fields can say together what neither does."""
        held = line_refusal(self._origin())
        return f"sender_name and sender together hold {held}" if held else None

    def _footer_refusal(self) -> str | None:
        """Refuse a footer line that would wrap.

        Its second row would stand under the closing rule, the very shape a forged footer takes.
        """
        for line in self.foot()[1:]:
            if columns(line) > self.width:
                return (
                    f"the footer line {line!r} is {columns(line)} columns, "
                    f"wider than the card's width of {self.width}"
                )
        return None

    def _origin(self) -> str:
        if self.sender_name and self.sender:
            return f"{self.sender_name} ({self.sender})"
        return self.sender_name or self.sender

    def head(self) -> list[str]:
        """Return the rows above the body, the opening rule last.

        A line wider than the card is wrapped, and every row of it after the first gets the gutter.
        """
        rows = [*wrapped(self.title, "", self.width)]
        labelled = (("From", self._origin()), ("To", self.recipient), ("Subject", self.subject))
        for label, value in labelled:
            if value:
                rows += wrapped(value, f"{label}: ", self.width)
        return [*rows, RULE]

    def foot(self) -> list[str]:
        """Return the lines below the body, the closing rule first and the release line last.

        The release is split at its comma: with an id of up to 12 characters and an expiry of up to
        27, no line the card writes itself is wider than 36 columns.
        """
        author = [f"Written by: {self.author}"] if self.author else []
        return [
            RULE,
            *author,
            f"Expires {self.expires}.",
            f'Reply "yes {self.id}" to approve,',
            f'"no {self.id}" to drop.',
        ]

    def _frame(self, limit: int) -> tuple[str, str]:
        """Return the head and the footer, each as one block, or raise Refused."""
        why = self.refusal()
        if why:
            raise Refused(why)
        head, foot = "\n".join(self.head()), "\n".join(self.foot())
        if max(units(head), units(foot)) > limit:
            raise Refused(f"the card's head or footer does not fit in {limit} UTF-16 units")
        return head, foot

    def is_whole(self, limit: int = LIMIT) -> bool:
        """Whether the card renders at this limit with its frame whole.

        Every field must pass, and the head and the footer must each fit in one piece.
        """
        try:
            self._frame(limit)
        except Refused:
            return False
        return True

    def render(self, limit: int = LIMIT) -> list[str]:
        """Return the card as pieces of at most limit UTF-16 units each, in order.

        Raises Refused when a field is refused or the frame cannot fit.
        """
        head, foot = self._frame(limit)
        return pack([head, *gutter_rows(self.body, self.width, limit), foot], limit)
