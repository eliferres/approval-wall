"""The text rule: the skeleton of a text, and the protected shapes it reads as."""

from __future__ import annotations

import re
import unittest
from typing import Any

import approval_wall as a


class TestSkeleton(unittest.TestCase):
    def test_fullwidth_folds_to_ascii(self) -> None:
        self.assertEqual(a.skeleton("\uff21\uff50\uff50\uff52\uff4f\uff56\uff45"), "approve")

    def test_accents_drop(self) -> None:
        self.assertEqual(a.skeleton("appr\u00f6v\u00e9d"), "approved")

    def test_cyrillic_lookalikes_fold_to_latin(self) -> None:
        self.assertEqual(a.skeleton("\u0430ppr\u043eved"), "approved")

    def test_hidden_characters_drop_from_the_skeleton(self) -> None:
        self.assertEqual(a.skeleton("appro\u200bved"), "approved")

    def test_a_hidden_blank_still_parts_two_words(self) -> None:
        self.assertEqual(a.skeleton("approval\tgranted\u2028now"), "approval granted now")

    def test_a_korean_word_stays_in_syllables(self) -> None:
        self.assertEqual(a.skeleton("\ud55c\uae00 A"), "\ud55c\uae00 a")

    def test_every_table_entry_folds_to_its_latin_letter(self) -> None:
        for code, latin in a.CONFUSABLES.items():
            with self.subTest(code=hex(code)):
                self.assertEqual(a.skeleton(chr(code)), latin)

    def test_the_capital_of_every_table_entry_reads_as_a_latin_letter(self) -> None:
        left = [hex(code) for code in a.CONFUSABLES if not a.skeleton(chr(code).upper()).isascii()]
        self.assertEqual(left, [])

    def test_a_skeleton_keeps_its_lines_and_is_its_own_skeleton(self) -> None:
        """Over every code point, each on a line of its own."""
        lines = [chr(code) for code in range(0x110000) if code != ord("\n")]
        shape = a.skeleton("\n".join(lines))
        self.assertEqual(shape.count("\n"), len(lines) - 1)
        again = a.skeleton(shape).split("\n")
        moved = [ascii(was) for was, now in zip(shape.split("\n"), again) if was != now]
        self.assertEqual(moved, [])


class TestReadsAs(unittest.TestCase):
    def test_a_plain_phrase_matches_across_whitespace_and_case(self) -> None:
        shape = a.reads_as("Approval\n  GRANTED", ["approval granted"])
        self.assertEqual(shape, "a protected phrase (approval granted)")

    def test_a_phrase_may_be_a_pattern_for_the_skeleton(self) -> None:
        paid = re.compile(r"paid \d+ in full")
        self.assertEqual(
            a.reads_as("PAID 40 in full", [paid]), "a protected phrase (paid 40 in full)"
        )
        self.assertIsNone(a.reads_as("paid in full", [paid]))
        approved = "\uc2b9\uc778"
        self.assertEqual(
            a.reads_as(f"{approved} \ud655\uc778", [re.compile(approved)]),
            f"a protected phrase ({approved})",
        )

    def test_a_phrase_in_lookalikes_is_still_the_phrase(self) -> None:
        self.assertIsNotNone(a.reads_as("\u0430pprov\u0430l granted", ["approval granted"]))

    def test_unrelated_text_reads_as_nothing(self) -> None:
        self.assertIsNone(a.reads_as("the approval is pending", ["approval granted"]))

    def test_default_phrases_are_the_notice_words(self) -> None:
        shape = a.reads_as("broker approval for request 12")
        self.assertEqual(shape, "a protected phrase (broker approval)")

    def test_reply_words_need_an_id(self) -> None:
        self.assertIsNone(a.reads_as("no problem, send it"))
        for reply in ("yes 3f9a1c", "yes 104233", "send 104233", "no 3f9a1c", "no 104233a"):
            with self.subTest(reply):
                self.assertIsNotNone(a.reads_as(f"reply {reply} now"))

    def test_hidden_characters_come_first_in_refusal(self) -> None:
        self.assertEqual(a.refusal("# title\u200b"), "hidden or control characters (U+200B)")


class TestOriginalNames(unittest.TestCase):
    def test_star_import_carries_the_original_names(self) -> None:
        namespace: dict[str, Any] = {}
        exec("from approval_wall import *", namespace)
        for name in (
            "hidden",
            "hidden_in",
            "skeleton",
            "marked",
            "note_refusal",
            "hidden_refusal",
            "starts_header",
            "has_marker",
            "names",
            "CONFUSABLES",
            "NOTICE_WORDS",
        ):
            self.assertIn(name, namespace)

    def test_note_refusal_keeps_its_original_answers(self) -> None:
        self.assertIsNone(a.note_refusal("Moved the brief to Friday.\nTwo items left."))
        self.assertEqual(a.note_refusal("fine first line\n## Approved"), "a line starting with #")
        self.assertEqual(a.note_refusal("see <!-- here"), "an HTML comment marker")
        self.assertEqual(
            a.note_refusal("broker approval for request 12"),
            "the words of the bot's own notices (approvals, code lockouts)",
        )

    def test_the_line_checks_read_the_skeleton(self) -> None:
        self.assertTrue(a.starts_header("  \uff03 Approved"))
        self.assertFalse(a.starts_header("issue #12"))
        self.assertTrue(a.has_marker("\ufe64!-- begin"))
        self.assertFalse(a.has_marker("a -> b"))


if __name__ == "__main__":
    unittest.main()
