"""Layout: columns, UTF-16 units, runs of blanks and the packing into pieces."""

from __future__ import annotations

import unittest

import approval_wall as a
from approval_wall.layout import columns, pack


class TestSpaces(unittest.TestCase):
    def test_a_run_of_three_spaces_is_shown_with_its_count(self) -> None:
        self.assertEqual(a.spaces_shown("a   b"), "a\u27e83 spaces\u27e9b")

    def test_two_spaces_stay(self) -> None:
        self.assertEqual(a.spaces_shown("a  b"), "a  b")

    def test_an_indent_of_up_to_eight_stays(self) -> None:
        self.assertEqual(a.spaces_shown("        - item"), "        - item")

    def test_a_deeper_indent_is_marked(self) -> None:
        self.assertEqual(a.spaces_shown(" " * 40 + "approved"), "\u27e840 spaces\u27e9approved")

    def test_other_blanks_after_an_indent_are_counted_apart(self) -> None:
        for typed, shown in (
            (" \u00a0\u00a0item", " \u00a0\u00a0item"),  # as a web page pastes an indent
            ("        \u3000\u3000x", "        \u3000\u3000x"),
            ("        \u3000\u3000\u3000x", "        \u27e83 spaces\u27e9x"),
        ):
            with self.subTest(typed=ascii(typed)):
                self.assertEqual(a.spaces_shown(typed), shown)

    def test_no_break_spaces_count_as_blank(self) -> None:
        self.assertEqual(a.spaces_shown("a\u00a0\u00a0\u00a0b"), "a\u27e83 spaces\u27e9b")

    def test_every_run_on_a_line_is_marked(self) -> None:
        marks = "a\u27e83 spaces\u27e9b\u27e84 spaces\u27e9"
        self.assertEqual(a.spaces_shown("a   b    "), marks)


class TestMeasures(unittest.TestCase):
    def test_columns_follow_the_width_of_each_character(self) -> None:
        for text, count in (
            ("", 0),
            ("plain", 5),
            ("\u6f22\u5b57", 4),
            ("\uff21", 2),
            ("e\u0301", 1),
            ("\u200e\u2503 ", 2),
            ("\u2714", 1),
            ("\u2714\ufe0f", 2),
            ("\u2714\ufe0f\u2714\ufe0f ok", 7),
            ("\U0001f600", 2),
            ("\ufdfd", 13),
            ("\ufdfa\ufd40", 10),
            ("\U0001242b", 9),
            ("\u0633\u0644\u0627\u0645", 4),
        ):
            with self.subTest(text=ascii(text)):
                self.assertEqual(columns(text), count)

    def test_units_count_a_character_outside_the_bmp_twice(self) -> None:
        self.assertEqual(a.units("a\U0001f600"), 3)
        self.assertEqual(a.units("\ud83d"), 1)


class TestPack(unittest.TestCase):
    def test_blocks_fill_each_piece_before_the_next_begins(self) -> None:
        self.assertEqual(pack(["ab", "cd", "ef"], 5), ["ab\ncd", "ef"])
        self.assertEqual(pack(["ab", "cd", "ef"], 8), ["ab\ncd\nef"])
        self.assertEqual(pack(["ab", "cd", "ef"], 4), ["ab", "cd", "ef"])

    def test_a_block_as_long_as_the_limit_is_a_piece_of_its_own(self) -> None:
        self.assertEqual(pack(["a", "b\nccc", "d"], 5), ["a", "b\nccc", "d"])


if __name__ == "__main__":
    unittest.main()
