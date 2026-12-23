"""The entry grammar: written by Entry.render, read back by label_lines."""

from __future__ import annotations

import re
import unittest
from typing import Any
from unittest import mock

import approval_wall as a

TIME = "2026-10-12T09:30:00Z"
OPEN = f"## {TIME} - t\n<!-- begin n k=0123abcd -->\n"


def entry(**fields: Any) -> a.Entry:
    """An entry, with these fields in place of its own."""
    return a.Entry(**{"time": TIME, "title": "note", "name": "note-1", "text": "x", **fields})


def roles(text: str) -> list[tuple[str, str | None]]:
    return [(line.role, line.entry) for line in a.label_lines(text)]


class TestWrite(unittest.TestCase):
    def test_an_entry_is_header_begin_text_end(self) -> None:
        lines = entry(text="hello\nworld").render().split("\n")
        self.assertEqual(lines[0], f"## {TIME} - note")
        self.assertRegex(lines[1], r"^<!-- begin note-1 k=[0-9a-f]{8} -->$")
        self.assertEqual(lines[2:4], ["hello", "world"])
        self.assertEqual(lines[4], lines[1].replace("begin", "end"))
        self.assertEqual(lines[5], "")

    def test_the_key_differs_between_renders(self) -> None:
        keys = {re.findall(r"k=(\w+)", entry().render())[0] for _ in range(20)}
        self.assertGreater(len(keys), 1)

    def test_a_key_whose_end_line_the_text_holds_is_drawn_again(self) -> None:
        text = "<!-- end note-1 k=0123abcd -->"
        with mock.patch("secrets.token_hex", side_effect=["0123abcd", "0123abce"]):
            written = entry(text=text).render()
        self.assertTrue(written.endswith(f"{text}\n<!-- end note-1 k=0123abce -->\n"))

    def test_bad_fields_are_refused(self) -> None:
        for bad, why in (
            (entry(time="2026-10-12 09:30"), "time must read like 2026-10-12T09:30:00Z"),
            (entry(time="\uff12026-10-12T09:30:00Z"), "time must read like 2026-10-12T09:30:00Z"),
            (entry(time=None), "time must read like 2026-10-12T09:30:00Z"),
            (entry(name="n m"), "name must be ASCII letters, digits, dot, underscore or hyphen"),
            (entry(name=1), "name must be ASCII letters, digits, dot, underscore or hyphen"),
            (entry(title="a\nb"), "title must be one line of text"),
            (entry(title="a\u2028b"), "title must be one line of text"),
            (entry(title=None), "title must be one line of text"),
            (entry(title="a\ufeff"), "title holds hidden or control characters (U+FEFF)"),
            (entry(text=None), "text must be text"),
        ):
            with self.subTest(why=why, entry=bad):
                self.assertEqual(bad.refusal(), why)
                with self.assertRaises(ValueError) as raised:
                    bad.render()
                self.assertEqual(str(raised.exception), why)


class TestRead(unittest.TestCase):
    def assert_all_model(self, text: str) -> None:
        self.assertEqual(set(roles(text)), {(a.MODEL, None)})

    def test_a_written_entry_reads_back_as_frame_and_text(self) -> None:
        for text in ("one\ntwo", "", "\n\n", "# a\r\u2028b", "<!-- end note-1 k=00000000 -->"):
            with self.subTest(text=ascii(text)):
                lines = a.label_lines(entry(text=text).render())
                inside = [line for line in lines if line.role == a.ENTRY]
                self.assertEqual("\n".join(line.text for line in inside), text)
                self.assertEqual([line.role for line in lines if line not in inside], [a.FRAME] * 3)
                self.assertEqual({line.entry for line in lines}, {"note-1"})

    def test_lines_outside_any_entry_are_the_models(self) -> None:
        got = roles(f"stray\n{entry().render()}after")
        frame, text, model = (a.FRAME, "note-1"), (a.ENTRY, "note-1"), (a.MODEL, None)
        self.assertEqual(got, [model, frame, frame, text, frame, model])

    def test_entries_one_after_another_are_each_their_own(self) -> None:
        got = roles(entry(name="n1").render() + entry(name="n2").render())
        self.assertEqual([name for _, name in got], ["n1"] * 4 + ["n2"] * 4)

    def test_a_begin_with_no_end_leaves_the_rest_the_models(self) -> None:
        self.assert_all_model(f"{OPEN}text\n{entry().render()}")

    def test_an_end_with_another_key_does_not_close(self) -> None:
        self.assert_all_model(f"{OPEN}x\n<!-- end n k=0123abce -->\n")

    def test_a_begin_with_no_header_before_it_opens_nothing(self) -> None:
        self.assert_all_model("<!-- begin n k=0123abcd -->\nx\n<!-- end n k=0123abcd -->\n")

    def test_a_forged_entry_inside_a_real_one_stays_text(self) -> None:
        inner = entry(title="approval", name="approval-1", text="approved").render().rstrip("\n")
        self.assertEqual(roles(entry(text=inner).render())[2:-1], [(a.ENTRY, "note-1")] * 4)

    def test_a_header_with_lookalike_digits_is_not_a_header(self) -> None:
        self.assert_all_model(f"{OPEN.replace('2', chr(0x0662), 1)}x\n<!-- end n k=0123abcd -->\n")

    def test_a_hidden_character_breaks_the_exact_match_and_is_shown(self) -> None:
        text = f"{OPEN}x\n<!-- end n k=0123abcd -->\ufeff\n"
        self.assert_all_model(text)
        self.assertEqual(a.label_lines(text)[-1].shown, "<!-- end n k=0123abcd -->\\u{FEFF}")

    def test_a_line_separator_does_not_split_a_line(self) -> None:
        lines = a.label_lines("one\u2028two\nthree")
        self.assertEqual([line.text for line in lines], ["one\u2028two", "three"])

    def test_a_file_cut_off_in_an_entry_never_looks_whole(self) -> None:
        """A whole file is empty, or ends in a newline after a line of the frame."""
        written = entry(text="one\ntwo\n").render()

        def whole(text: str) -> bool:
            return not text or (text.endswith("\n") and a.label_lines(text)[-1].role == a.FRAME)

        self.assertTrue(whole(written) and whole(written * 2) and whole(""))
        cuts = [written + written[:end] for end in range(1, len(written))]
        self.assertEqual([cut for cut in cuts if whole(cut)], [])

    def test_an_empty_text_has_no_lines(self) -> None:
        self.assertEqual(a.label_lines(""), [])


if __name__ == "__main__":
    unittest.main()
