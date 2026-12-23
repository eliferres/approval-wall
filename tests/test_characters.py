"""Hidden characters: which ones they are, and how they are named and shown."""

from __future__ import annotations

import unicodedata
import unittest

import approval_wall as a


class TestHidden(unittest.TestCase):
    def test_each_hidden_category_is_hidden(self) -> None:
        for code, category in (
            (0x200B, "Cf"),
            (0x0007, "Cc"),
            (0xE000, "Co"),
            (0xD83D, "Cs"),
            (0x2028, "Zl"),
            (0x2029, "Zp"),
        ):
            with self.subTest(code=hex(code)):
                self.assertEqual(unicodedata.category(chr(code)), category)
                self.assertTrue(a.hidden(chr(code)))

    def test_the_newline_is_the_one_control_allowed(self) -> None:
        self.assertFalse(a.hidden("\n"))
        self.assertTrue(a.hidden("\r"))
        self.assertTrue(a.hidden("\t"))

    def test_invisible_letters_outside_the_categories_are_hidden(self) -> None:
        for code in (0x034F, 0x115F, 0x1160, 0x17B4, 0x2800, 0x3164, 0xFFA0, 0xFFFC, 0x1D159):
            with self.subTest(code=hex(code)):
                self.assertNotIn(unicodedata.category(chr(code))[0], "C")
                self.assertTrue(a.hidden(chr(code)))

    def test_unassigned_default_ignorables_are_hidden(self) -> None:
        for code in (0x2065, 0xFFF0, 0xE0000, 0xE0002, 0xE0FFF):
            with self.subTest(code=hex(code)):
                self.assertTrue(a.hidden(chr(code)))

    def test_all_66_code_points_that_are_never_characters_are_hidden(self) -> None:
        planes = range(0, 0x110000, 0x10000)
        never = [
            *range(0xFDD0, 0xFDF0),
            *(plane | last for plane in planes for last in (0xFFFE, 0xFFFF)),
        ]
        self.assertEqual(len(never), 66)
        self.assertEqual([hex(code) for code in never if not a.hidden(chr(code))], [])

    def test_hidden_in_lists_each_character_once_in_order(self) -> None:
        self.assertEqual(a.hidden_in("a\u200bb\ufeffc\u200b"), ["\u200b", "\ufeff"])

    def test_nfkc_neither_makes_nor_removes_a_hidden_character(self) -> None:
        """Over every code point of this Python's Unicode version.

        So a check that reads the NFKC form and one that reads the raw text agree.
        """
        bad = []
        for ch in map(chr, range(0x110000)):
            folded = unicodedata.normalize("NFKC", ch)
            if folded != ch and bool(a.hidden_in(ch)) != bool(a.hidden_in(folded)):
                bad.append(f"U+{ord(ch):04X}")
        self.assertEqual(bad, [], f"Unicode {unicodedata.unidata_version}")


class TestNames(unittest.TestCase):
    def test_names_shows_five_then_and_more(self) -> None:
        self.assertEqual(a.names(["\u200b"]), "U+200B")
        five = "U+200B, U+200C, U+200D, U+200E, U+200F"
        self.assertEqual(a.names([chr(0x200B + n) for n in range(5)]), five)
        self.assertEqual(a.names([chr(0x200B + n) for n in range(6)]), f"{five} and more")

    def test_refusal_names_code_points_beyond_the_bmp(self) -> None:
        self.assertEqual(a.refusal(f"x{chr(0xE0041)}"), "hidden or control characters (U+E0041)")


class TestMarked(unittest.TestCase):
    def test_marked_writes_out_every_hidden_character(self) -> None:
        self.assertEqual(a.marked("a\u202eb\nc"), "a\\u{202E}b\nc")

    def test_marked_takes_a_format(self) -> None:
        self.assertEqual(a.marked("a\ufeffb", "<U+%04X>"), "a<U+FEFF>b")

    def test_marked_writes_out_an_emoji_style_only_where_it_draws_nothing(self) -> None:
        self.assertEqual(a.marked("\u2714\ufe0f a\ufe0f"), "\u2714\ufe0f a\\u{FE0F}")


if __name__ == "__main__":
    unittest.main()
