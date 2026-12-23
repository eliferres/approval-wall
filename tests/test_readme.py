"""What the documents state is what the code and the suite do."""

from __future__ import annotations

import ast
import json
import re
import unittest

from helpers import ROOT

import approval_wall as a

README = (ROOT / "README.md").read_text(encoding="utf-8")


class TestReadme(unittest.TestCase):
    def test_the_forgery_count_is_the_number_of_forgery_tests(self) -> None:
        tree = ast.parse((ROOT / "tests" / "test_forgery.py").read_text(encoding="utf-8"))
        functions = [node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)]
        count = sum(name.startswith("test_") for name in functions)
        self.assertEqual(re.findall(r"holds (\d+) named tests", README), [str(count)])

    def test_the_first_run_output_is_the_recorded_demo_output(self) -> None:
        shown = README.split("check demo/forged.txt\n```\n\n```text\n")[1].split("\n```")[0]
        transcript = (ROOT / "demo" / "transcript.json").read_text(encoding="utf-8")
        recorded = json.loads(transcript)[0]["out"]
        self.assertEqual(shown, recorded.rsplit("\nexit ", 1)[0])

    def test_the_library_examples_give_the_answers_shown(self) -> None:
        examples = re.findall(r"^((?:refusal|reads_as)\(.*\)) +# (.*)$", README, re.MULTILINE)
        self.assertEqual(len(examples), 2)
        for call, answer in examples:
            with self.subTest(call=call):
                self.assertEqual(repr(eval(call, vars(a))), answer)

    def test_the_opener_is_under_forty_words(self) -> None:
        self.assertLess(len(README.split("\n\n")[1].split()), 40)

    def test_the_prose_holds_no_em_or_en_dash(self) -> None:
        self.assertNotIn(chr(0x2014), README)
        self.assertNotIn(chr(0x2013), README)


class TestSources(unittest.TestCase):
    def test_no_source_or_document_holds_a_hidden_character(self) -> None:
        paths = [
            path
            for pattern in ("*.md", "approval_wall/*.py", "tests/*.py")
            for path in ROOT.glob(pattern)
        ]
        self.assertGreater(len(paths), 20)
        for path in paths:
            with self.subTest(path=path.name):
                self.assertEqual(a.hidden_in(path.read_text(encoding="utf-8")), [])


if __name__ == "__main__":
    unittest.main()
