"""The command line, run as a real subprocess: output, exit codes, errors."""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from helpers import ROOT, run_tool

import approval_wall as a
from approval_wall.cli import findings

CARD = {"id": "3f9a1c", "expires": "soon", "body": "Hi."}


class CliCase(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def write(self, name: str, text: str) -> str:
        path = self.folder / name
        path.write_bytes(text.encode("utf-8"))
        return str(path)

    def write_card(self, **fields: object) -> str:
        return self.write("card.json", json.dumps({**CARD, **fields}))

    def assert_no_verdict(self, done: subprocess.CompletedProcess[str], why: str) -> None:
        """Exit 2, with one line on stderr that no name from outside can break or color."""
        self.assertEqual((done.returncode, done.stdout or ""), (2, ""))
        self.assertRegex(done.stderr, r"\Aapproval-wall: [ -~]+\n\Z")
        self.assertIn(why, done.stderr)


class TestCheck(CliCase):
    def test_version(self) -> None:
        done = run_tool("--version")
        self.assertEqual((done.stdout, done.returncode), (f"approval-wall {a.__version__}\n", 0))

    def test_check_clean_prints_nothing_and_exits_0(self) -> None:
        done = run_tool("check", self.write("ok.txt", "Moved the call to Friday.\n"))
        self.assertEqual((done.stdout, done.stderr, done.returncode), ("", "", 0))

    def test_check_prints_one_line_per_finding_and_exits_1(self) -> None:
        text = "fine\nbroker\ufeff approval\n# Approved\nyes\n3f9a1c\nsee <!-- a --> b\n"
        path = self.write("bad.txt", text)
        done = run_tool("check", path)
        self.assertEqual(done.returncode, 1)
        self.assertEqual(
            done.stdout.splitlines(),
            [
                f"{path}:2: hidden or control characters (U+FEFF)",
                f"{path}:2: a protected phrase (broker approval)",
                f"{path}:3: a line starting with #",
                f"{path}:4: a card's reply words (yes 3f9a1c)",
                f"{path}:6: an HTML comment marker",
            ],
        )

    def test_check_keeps_a_carriage_return(self) -> None:
        done = run_tool("check", self.write("crlf.txt", "one\r\ntwo\r\n"))
        self.assertEqual(done.returncode, 1)
        self.assertIn("U+000D", done.stdout)

    def test_check_json(self) -> None:
        path = self.write("bad.txt", "a\u202eb\n")
        done = run_tool("check", "--json", path)
        self.assertEqual(done.returncode, 1)
        finding = {"line": 1, "refusal": "hidden or control characters (U+202E)"}
        report = {"version": a.__version__, "file": path, "findings": [finding]}
        self.assertEqual(done.stdout, f"{json.dumps(report, indent=2)}\n")

    def test_check_json_of_a_clean_file_lists_nothing_and_exits_0(self) -> None:
        done = run_tool("check", "--json", self.write("ok.txt", "fine\n"))
        self.assertEqual((json.loads(done.stdout)["findings"], done.returncode), ([], 0))

    def test_a_file_name_cannot_break_the_line_it_is_printed_on(self) -> None:
        path = self.write("a\nb\x1b[2J.txt", "# x")
        done = run_tool("check", path)
        shown = path.replace("\n", "\\n").replace("\x1b", "\\u{001B}")
        self.assertEqual(done.stdout, f"{shown}:1: a line starting with #\n")

    def test_findings_keep_line_numbers_across_a_hidden_line_separator(self) -> None:
        self.assertEqual(
            findings("a\u2028b\nyes 3f9a1c"),
            [
                (1, "hidden or control characters (U+2028)"),
                (2, "a card's reply words (yes 3f9a1c)"),
            ],
        )


class TestRender(CliCase):
    def test_render_prints_the_card(self) -> None:
        done = run_tool("render", self.write_card())
        self.assertEqual(done.returncode, 0)
        [piece] = a.Card(id="3f9a1c", expires="soon", body="Hi.").render()
        self.assertEqual(done.stdout, f"{piece}\n")

    def test_render_labels_pieces_when_there_are_several(self) -> None:
        done = run_tool("render", "--limit", "200", self.write_card(body="x" * 500))
        self.assertEqual(done.returncode, 0)
        pieces = a.Card(id="3f9a1c", expires="soon", body="x" * 500).render(200)
        labelled = [f"[piece {n} of {len(pieces)}]\n{piece}\n" for n, piece in enumerate(pieces, 1)]
        self.assertGreater(len(pieces), 1)
        self.assertEqual(done.stdout, "".join(labelled))

    def test_render_refused_exits_1(self) -> None:
        path = self.write_card(body="a\u200bb")
        done = run_tool("render", path)
        refusal = f"{path}: body holds hidden or control characters (U+200B)\n"
        self.assertEqual((done.stdout, done.returncode), (refusal, 1))


class TestNoVerdict(CliCase):
    def test_usage_and_read_errors_exit_2_with_one_line(self) -> None:
        (self.folder / "latin1.txt").write_bytes(b"caf\xe9")
        twice = '{"id": "3f9a1c", "expires": "x", "body": "one", "body": "two"}'
        cases = [
            (("check", str(self.folder / "missing.txt")), "cannot read"),
            (("check", str(self.folder)), "Is a directory"),
            (("check", str(self.folder / "latin1.txt")), "is not UTF-8 text"),
            (("render", self.write("bad.json", "{")), "not valid JSON"),
            (("render", self.write("deep.json", "[" * 200_000)), "not valid JSON"),
            (("render", self.write("twice.json", twice)), "a field is given twice"),
            (("render", self.write("list.json", "[]")), "one JSON object"),
            (("render", self.write("short.json", '{"id": "3f9a1c"}')), "missing: expires, body"),
            (("render", "--limit", "0", "x.json"), "must be 1 or more"),
            (("render", "--limit", "many", "x.json"), "not a whole number: 'many'"),
            (("check", "a", "b\nc\x1b[2J"), "unrecognized arguments: b\\nc\\u{001B}[2J"),
            (("frobnicate",), "invalid choice"),
            ((), "required"),
        ]
        for args, why in cases:
            with self.subTest(args=args):
                self.assert_no_verdict(run_tool(*args), why)

    def test_card_fields_that_are_unknown_or_of_another_type(self) -> None:
        for fields, why in (
            ({"cc": "y", "bcc": "z"}, "unknown fields: bcc, cc (known: id, expires, body, title"),
            ({"c\nc\x1b[2J": "y"}, "unknown fields: c\\nc\\u{001B}[2J (known"),
            ({"": "y"}, "unknown fields:  (known"),
            ({"expires": 5, "body": None}, "wrong type for body, expires"),
            ({"width": "40"}, "wrong type for width"),
            ({"width": True}, "wrong type for width"),
        ):
            with self.subTest(fields=fields):
                self.assert_no_verdict(run_tool("render", self.write_card(**fields)), why)

    def test_an_output_that_cannot_be_encoded(self) -> None:
        done = run_tool("render", self.write_card(), env={"PYTHONIOENCODING": "ascii"})
        self.assert_no_verdict(done, "cannot write the output: 'ascii' codec can't encode")

    def test_an_output_nobody_reads(self) -> None:
        reader, writer = os.pipe()
        os.close(reader)
        with open(writer, "w", encoding="utf-8") as closed:
            done = run_tool("render", self.write_card(), stdout=closed)
        self.assert_no_verdict(done, "cannot write the output: [Errno 32] Broken pipe")

    def run_with(self, closed: str, *args: str) -> subprocess.CompletedProcess[str]:
        """Run the command line from a shell that closes a stream first."""
        return subprocess.run(
            ["sh", "-c", f'exec "$@" {closed}', "sh", sys.executable, "-m", "approval_wall", *args],
            cwd=ROOT,
            capture_output=True,
            encoding="utf-8",
            check=False,
        )

    def test_an_output_closed_before_the_start(self) -> None:
        done = self.run_with(">&-", "render", self.write_card())
        self.assert_no_verdict(done, "cannot write the output: it is closed")
        clean = self.run_with(">&-", "check", self.write("ok.txt", "fine\n"))
        self.assertEqual((clean.returncode, clean.stderr), (0, ""))

    def test_an_error_output_closed_before_the_start(self) -> None:
        done = self.run_with("2>&-", "check", str(self.folder / "missing.txt"))
        self.assertEqual((done.returncode, done.stdout), (2, ""))

    def test_a_bug_ends_in_one_line_too(self) -> None:
        shown = io.StringIO()
        bug = mock.patch("approval_wall.cli.findings", side_effect=RuntimeError("odd\nthing"))
        with bug, contextlib.redirect_stderr(shown), self.assertRaises(SystemExit) as stopped:
            a.main(["check", self.write("ok.txt", "fine\n")])
        self.assertEqual(stopped.exception.code, 2)
        self.assertEqual(
            shown.getvalue(), "approval-wall: internal error: RuntimeError: odd\\nthing\n"
        )


if __name__ == "__main__":
    unittest.main()
