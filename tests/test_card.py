"""The card: its frame, its fields, and how it is cut into pieces."""

from __future__ import annotations

import unittest

from helpers import body_rows, card, why

import approval_wall as a

WHOLE_TEAM = "the assistant, on behalf of the whole team"


class TestFrame(unittest.TestCase):
    def test_a_card_reads_head_rule_body_rule_release(self) -> None:
        [text] = card(
            body="Hi Sam,\n\nSee you Monday.",
            sender="dana@example.com",
            sender_name="Dana Reyes",
            recipient="sam@example.com",
            subject="Monday",
            author="the assistant",
        ).render()
        self.assertEqual(
            text.split("\n"),
            [
                "Ready to send",
                "From: Dana Reyes (dana@example.com)",
                "To: sam@example.com",
                "Subject: Monday",
                a.RULE,
                f"{a.GUTTER}Hi Sam,",
                a.GUTTER,
                f"{a.GUTTER}See you Monday.",
                a.RULE,
                "Written by: the assistant",
                "Expires in 60 minutes (14:05 UTC).",
                'Reply "yes 3f9a1c" to approve,',
                '"no 3f9a1c" to drop.',
            ],
        )

    def test_the_sender_line_shows_what_it_was_given(self) -> None:
        self.assertEqual(card(sender="dana@example.com").head()[1], "From: dana@example.com")
        self.assertEqual(card(sender_name="Dana Reyes").head()[1], "From: Dana Reyes")
        self.assertEqual(card().head(), ["Ready to send", a.RULE])

    def test_every_body_line_has_the_gutter_blank_ones_too(self) -> None:
        rows = body_rows(card(body="\n\none\n\n").render())
        self.assertEqual(rows, [a.GUTTER, a.GUTTER, f"{a.GUTTER}one", a.GUTTER, a.GUTTER])

    def test_the_release_lines_are_last(self) -> None:
        last = card().render()[-1].split("\n")[-2:]
        self.assertEqual(last, ['Reply "yes 3f9a1c" to approve,', '"no 3f9a1c" to drop.'])

    def test_an_empty_body_still_renders_the_whole_frame(self) -> None:
        self.assertEqual(body_rows(card(body="").render()), [a.GUTTER])
        self.assertTrue(card(body="").is_whole())

    def test_rendering_twice_gives_the_same_pieces(self) -> None:
        self.assertEqual(card().render(), card().render())


class TestFields(unittest.TestCase):
    def test_a_clean_card_passes(self) -> None:
        self.assertIsNone(card(subject="Invoice 1042", recipient="+1 845 555 0100").refusal())

    def test_an_id_must_be_lowercase_hex(self) -> None:
        for bad in ("3F9A1C", "12345", "zzzzzz", "3f9a1c\n", "a" * 33):
            with self.subTest(id=bad):
                self.assertEqual(why(id=bad), "id must be 6 to 32 lowercase hex characters")
        self.assertEqual(why(id="a" * 32, width=60), "")

    def test_non_text_fields_are_refused(self) -> None:
        for field in ("body", "expires", "title", "subject", "author"):
            with self.subTest(field=field):
                self.assertEqual(why(**{field: None}), f"{field} must be text")

    def test_each_refusal_names_the_field_and_what_it_holds(self) -> None:
        for value, held in (
            ("a\nb", "a line break, and the card shows it on one line"),
            ("a\u200bb", "hidden or control characters (U+200B)"),
            ("a   b", "a run of 3 or more spaces, which can push words onto a line of their own"),
            ("=?x?q?a?=", "an encoded word (=?charset?...?=), which a mail client shows decoded"),
            ("&#8212;", "an HTML character reference, which an HTML transport shows decoded"),
            ("<b>", "an HTML tag or comment, which an HTML transport does not show as written"),
            (a.RULE, "the card's rule glyphs"),
            (
                "______",
                "a run of dashes or other flat strokes, which could pass for the card's rule",
            ),
            ("yes 3f9a1c", "the card's own reply words (yes, no or send and an id)"),
        ):
            with self.subTest(value=ascii(value)):
                self.assertEqual(why(subject=value), f"subject holds {held}")
                self.assertEqual(a.one_line_refusal("subject", value), f"subject holds {held}")

    def test_render_raises_refused(self) -> None:
        with self.assertRaisesRegex(a.Refused, "^subject holds a line break"):
            card(subject="a\nb").render()

    def test_an_author_line_wider_than_the_width_is_refused(self) -> None:
        wide = card(author=WHOLE_TEAM)
        self.assertEqual(
            wide.refusal(),
            f"the footer line 'Written by: {WHOLE_TEAM}' "
            "is 54 columns, wider than the card's width of 36",
        )
        self.assertFalse(wide.is_whole())
        with self.assertRaises(a.Refused):
            wide.render()
        self.assertEqual(why(author=WHOLE_TEAM, width=60), "")

    def test_an_expiry_line_wider_than_the_width_is_refused(self) -> None:
        wide = card(expires="in 60 minutes, at 14:05 UTC on Monday 12 October")
        self.assertIn("is 57 columns, wider than the card's width of 36", wide.refusal() or "")
        self.assertFalse(wide.is_whole())

    def test_a_long_id_needs_a_wider_card(self) -> None:
        self.assertIn("wider than the card's width", why(id="3f9a1c0b2d4e6f"))
        self.assertEqual(why(id="3f9a1c0b2d4e", expires="x" * 27), "")

    def test_a_long_head_line_wraps_with_its_other_rows_behind_the_gutter(self) -> None:
        subject = "Deposit for the venue, the caterer and the band, due Friday"
        sent = card(title="Ready to send to all " + "x" * 20, sender="d" * 40, subject=subject)
        head = [
            "Ready to send to all",
            f"{a.GUTTER}{'x' * 20}",
            f"From: {'d' * 30}",
            f"{a.GUTTER}{'d' * 10}",
            "Subject: Deposit for the venue, the",
            f"{a.GUTTER}caterer and the band, due Friday",
            a.RULE,
        ]
        self.assertEqual(sent.head(), head)
        self.assertEqual(sent.render()[0].split("\n")[: len(head)], head)
        self.assertEqual(card(subject=subject, width=68).head()[1], f"Subject: {subject}")

    def test_a_tab_in_the_body_is_refused(self) -> None:
        self.assertEqual(why(body="a\tb"), "body holds hidden or control characters (U+0009)")

    def test_the_width_must_be_a_whole_number_of_at_least_30(self) -> None:
        for bad in (29, 20, 0, True, 36.0, "36", None):
            with self.subTest(width=bad):
                held = "width must be a whole number of at least 30"
                self.assertEqual(why(width=bad, expires="soon"), held)
        self.assertEqual(why(width=30, expires="soon"), "")


class TestCut(unittest.TestCase):
    def test_every_piece_fits_the_limit(self) -> None:
        pieces = card(body="word " * 3000).render(500)
        self.assertGreater(len(pieces), 1)
        self.assertLessEqual(max(map(a.units, pieces)), 500)

    def test_the_frame_is_never_cut(self) -> None:
        pieces = card(body="\n".join(f"line {n}" for n in range(400))).render(300)
        self.assertTrue(pieces[0].startswith(f"Ready to send\n{a.RULE}\n"))
        self.assertTrue(pieces[-1].endswith('"no 3f9a1c" to drop.'))
        self.assertIn(a.RULE, pieces[-1].split("\n"))
        for piece in pieces[1:]:
            self.assertTrue(piece.startswith((a.GUTTER, a.RULE)))

    def test_a_long_line_wraps_at_a_space_within_the_width(self) -> None:
        rows = body_rows(card(body="alpha beta gamma delta epsilon zeta eta theta").render())
        self.assertEqual(
            rows, [f"{a.GUTTER}alpha beta gamma delta epsilon", f"{a.GUTTER}zeta eta theta"]
        )

    def test_a_long_line_wraps_at_an_ideographic_space(self) -> None:
        rows = body_rows(card(body="\u6f22" * 10 + "\u3000" + "\u5b57" * 10).render())
        self.assertEqual(rows, [a.GUTTER + "\u6f22" * 10, a.GUTTER + "\u5b57" * 10])

    def test_a_run_with_no_space_is_cut_hard_at_the_width(self) -> None:
        rows = body_rows(card(body="x" * 80, width=30, expires="soon").render())
        self.assertEqual([len(row) - len(a.GUTTER) for row in rows], [28, 28, 24])

    def test_a_row_is_full_at_the_width_and_at_the_limit(self) -> None:
        for size, width, limit in ((34, 36, a.LIMIT), (117, 1000, 120)):
            with self.subTest(size=size):
                whole, over = (
                    body_rows(card(body="x" * n, width=width).render(limit))
                    for n in (size, size + 1)
                )
                self.assertEqual(whole, [a.GUTTER + "x" * size])
                self.assertEqual(over, [a.GUTTER + "x" * size, f"{a.GUTTER}x"])

    def test_no_body_text_is_lost_in_the_cut(self) -> None:
        body = "".join(chr(0x41 + n % 26) for n in range(5000))
        rows = body_rows(card(body=body).render(400))
        self.assertEqual("".join(row[len(a.GUTTER) :] for row in rows), body)

    def test_is_whole_is_false_when_the_frame_cannot_fit(self) -> None:
        tight = card(subject="s" * 200)
        self.assertFalse(tight.is_whole(150))
        with self.assertRaisesRegex(a.Refused, "head or footer does not fit in 150 UTF-16 units"):
            tight.render(150)
        self.assertTrue(tight.is_whole())

    def test_the_smallest_limit_that_holds_the_frame_is_enough(self) -> None:
        sent = card(body="word " * 50)
        smallest = a.units("\n".join(sent.foot()))
        self.assertLessEqual(max(map(a.units, sent.render(smallest))), smallest)
        self.assertFalse(sent.is_whole(smallest - 1))

    def test_is_whole_is_false_for_a_refused_card(self) -> None:
        self.assertFalse(card(body="\ufeff").is_whole())


if __name__ == "__main__":
    unittest.main()
