"""Ordinary text: for every refusal, text close to what it refuses that has to pass."""

from __future__ import annotations

import unittest

from helpers import why

import approval_wall as a

# The tallest stack in use, a Tibetan one: a letter under eight marks.
TIBETAN_STACK = "\u0f67\u0f90\u0fb5\u0fa8\u0fb3\u0fba\u0fbc\u0fbb\u0f82"


class TestOrdinaryText(unittest.TestCase):
    def assert_passes(self, *texts: str) -> None:
        """Each text passes as a note, as a card's body and as its subject."""
        for text in texts:
            with self.subTest(text=ascii(text)):
                self.assertIsNone(a.refusal(text))
                self.assertEqual(why(body=text, subject=text), "")

    def test_letters_and_symbols_of_any_script(self) -> None:
        self.assert_passes(
            "plain",
            "",
            "caf\u00e9, 5 \u00b5s, 10 k\u03a9",
            "\u05e9\u05dc\u05d5\u05dd and hello",
            "\u6c49\u5b57\u3000\uff21\uff22",
            "\u2813\u280a",  # Braille with dots
            "\U00013000",  # an Egyptian hieroglyph
        )

    def test_emoji(self) -> None:
        self.assert_passes("done \u2714\ufe0f", "\u2764\ufe0f\u2764\ufe0f", "\U0001f44d\U0001f3fd")

    def test_number_signs_inside_a_line(self) -> None:
        self.assert_passes("issue #12", "C# or F#", "C\u266f minor")

    def test_arrows_and_double_hyphens(self) -> None:
        self.assert_passes("a -> b <- c", "on -- off")
        self.assertIsNone(a.refusal("x<!y"))

    def test_angle_brackets(self) -> None:
        self.assert_passes(
            "a < b and c > d", "5<6", "I <3 you", "a <> b", "x << 2", "<-", "5 << a", "<", "a <"
        )

    def test_addresses_in_angle_brackets(self) -> None:
        self.assert_passes(
            "Dana Reyes <dana@example.com>",
            "Pat <pat.o'neil+id=5@mail.example.co.uk>, Sam <sam@example.com>",
            "Click here<https://example.com/a?b=c&d=e#f>",
            "<mailto:sam@example.com>",
        )

    def test_yes_no_and_send_in_a_sentence(self) -> None:
        self.assert_passes(
            "no problem, send it", "yes, 40 of them", "invoice_no 104233", "eyes 3f9a1c"
        )

    def test_a_number_after_no(self) -> None:
        self.assert_passes("Invoice No. 104233", "PO no 20260302, 3 lines", "INVOICE NO: 7741002")
        self.assert_passes("**Invoice No. 104233**", "*No.* 104_233")

    def test_emphasis_in_a_sentence(self) -> None:
        self.assert_passes("*yes*, **40** of them", "send _all_ of it", "y**e**s 3f9a1")

    def test_words_of_a_notice_in_another_order(self) -> None:
        self.assert_passes("the approval is pending", "approved by the broker", "wrong code")

    def test_dashes_in_a_sentence(self) -> None:
        self.assert_passes(
            "one \u2014 two \u2014 three",
            "one\u2009\u2014\u2009two\u2009\u2014\u2009three",
            "2019\u20132021, pages 3\u20135",
            "none \u2013\u2013",
            "-----",
            "\u2010\u2010\u2010\u2010\u2010",
            "\u2011\u2011\u2011\u2011\u2011",
            "=====",
        )

    def test_a_blank_to_fill_in(self) -> None:
        self.assertEqual(why(body="Signed: ______  Date: __/__/____"), "")
        self.assert_passes("Signed: ___", "snake_case_name", "__init__.py", "--:--")

    def test_words_with_letters_that_are_one_stroke(self) -> None:
        self.assert_passes(
            "\u3161\u3161",  # a frown in a Korean chat
            "\u3059\u3054\u30fc\u30fc\u30fc\u3044",  # Japanese, three long marks in a row
            "\u4e00\u4e00",  # Chinese, one by one
            "\u0639\u0640\u0640\u0640\u0640\u0640\u0627\u062c\u0644",  # Arabic, stretched
        )

    def test_a_field_of_one_short_drawing(self) -> None:
        self.assert_passes("(\uffe3\u30fc\uffe3)", "-_-", "\u00af\\_(\u30c4)_/\u00af")

    def test_a_few_line_drawing_characters(self) -> None:
        self.assert_passes("\u2514\u2500 item", "\u2588\u2588 40%", "\u25ac")

    def test_struck_out_words(self) -> None:
        self.assert_passes("".join(f"{ch}\u0336" for ch in "sold out today"))

    def test_scripts_that_stack_marks(self) -> None:
        self.assert_passes("Vie\u0323\u0302t", "\u05e9\u05c1\u05bc\u05b8\u0591", TIBETAN_STACK)

    def test_two_spaces(self) -> None:
        self.assert_passes("Hello.  Two spaces")

    def test_question_marks_and_equals_signs(self) -> None:
        self.assert_passes("is 2+2=?", "a =? b", "=?really?no?")

    def test_ampersands(self) -> None:
        self.assert_passes("Q&A notes", "AT&T invoice", "R&D; B&B", "Tom & Jerry", "a&b=2", "&#")

    def test_references_in_a_body_that_leave_the_frame_whole(self) -> None:
        for body in ("Fish &amp; chips", "5 &lt; 6", "caf&#233;", "a&nbsp;b", "one&mdash;two"):
            with self.subTest(body=body):
                self.assertEqual(why(body=body), "")

    def test_names(self) -> None:
        for name in ("Dana Reyes", "J.", "3M", "\u05d3\u05e0\u05d4", "\u5f20\u4f1f", "O'Neil & Co"):
            with self.subTest(name=ascii(name)):
                self.assertEqual(why(sender_name=name, author=name), "")
                self.assertEqual(why(sender_name=name, sender="dana@example.com"), "")


if __name__ == "__main__":
    unittest.main()
