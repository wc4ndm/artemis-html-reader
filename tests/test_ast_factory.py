"""Stdlib-only smoke tests for the synthetic AST fixture factory."""

from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ast_factory
from ast_factory import MANIFEST, write_sample_corpus


class AstFactoryTests(unittest.TestCase):
    def setUp(self):
        self._temporary_directory = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._temporary_directory.name)
        self.paths = write_sample_corpus(self.tmp_path)
        self.sources = {
            path.name: path.read_text(encoding="utf-8") for path in self.paths
        }

    def tearDown(self):
        self._temporary_directory.cleanup()

    def test_exact_filenames_and_utf8(self):
        self.assertEqual(
            sorted(path.name for path in self.tmp_path.iterdir()),
            sorted(MANIFEST),
        )
        self.assertEqual(tuple(path.name for path in self.paths), tuple(MANIFEST))
        for path in self.paths:
            raw = path.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf"))
            self.assertEqual(raw.decode("utf-8"), self.sources[path.name])

    def test_fixture_is_small_self_contained_and_synthetic(self):
        factory_source = Path(ast_factory.__file__).read_text(encoding="utf-8")
        self.assertIn("synthetic", factory_source.lower())
        for name, source in self.sources.items():
            with self.subTest(fixture=name):
                self.assertLess(len(source.encode("utf-8")), 4096)
                self.assertNotRegex(source, r"[A-Za-z]:\\\\|/home/|https?://")

    def test_source_delimiters_strings_and_record_alignment(self):
        for name, source in self.sources.items():
            with self.subTest(fixture=name):
                self._assert_balanced_source(source)
                language_ids = [
                    int(value) + 1
                    for value in re.findall(r"\blang=lang_(\d+)\b", source)
                ]
                record_ids = [
                    int(value)
                    for value in re.findall(
                        r"^\s*\[(\d+)\]=\{", source, flags=re.MULTILINE
                    )
                ]
                self.assertEqual(language_ids, record_ids)
                self.assertEqual(record_ids, list(MANIFEST[name]["records"]))

    def test_choice_commands_and_local_labels(self):
        source = self.sources["02_branch.ast"]
        self.assertIn(
            'select={ja={"Follow the firefly" "Read the paper crane"}}', source
        )
        self.assertEqual(len(re.findall(r'\{"select"\s+label=', source)), 2)
        self.assertEqual(len(re.findall(r'\{"select"\s+mode=sys\}', source)), 1)

        actual_labels = {
            name: {"block": int(block), "label": int(label)}
            for name, block, label in re.findall(
                r"\[([a-z][a-z0-9_]*)\]=\{block=(\d+) label=(\d+)\}",
                source,
            )
        }
        self.assertEqual(actual_labels, MANIFEST["02_branch.ast"]["labels"])
        for option in MANIFEST["02_branch.ast"]["options"][1]:
            self.assertIn('{"select" label=' + option["label"] + "}", source)
            self.assertIn(option["label"], actual_labels)

    def test_images_and_special_narrative_syntax(self):
        for name, expected in MANIFEST.items():
            actual = [
                {"resource": resource, "path": path}
                for resource, path in re.findall(
                    r'\{"bg" file=([^\s}]+) path=([^\s}]+)\}', self.sources[name]
                )
            ]
            wanted = [
                {"resource": image["resource"], "path": image["path"]}
                for image in expected["images"]
            ]
            self.assertEqual(actual, wanted)

        prologue = self.sources["01_prologue.ast"]
        self.assertIn('{{"bg" file=event_scene path=:ev/demo/}}', prologue)
        self.assertIn('name={name="Mira"}', prologue)
        self.assertIn("pagebreak=true", prologue)
        self.assertIn('{"ruby" text="pocket"} "lantern" {"/ruby"}', prologue)
        self.assertIn('{"rt2"}', prologue)
        self.assertIn('{"nrt"}', prologue)
        self.assertIn(
            '[2]={ja={{{"rt2"} {"nrt"}}}}', self.sources["03_epilogue.ast"]
        )

    def _assert_balanced_source(self, source):
        """Check tokens independently of both the factory and future package."""

        closing = {"}": "{", "]": "["}
        stack = []
        index = 0
        while index < len(source):
            char = source[index]
            if char == '"':
                start = index
                index += 1
                escaped = False
                while index < len(source):
                    current = source[index]
                    if current == "\n":
                        self.fail("newline inside quoted string")
                    if escaped:
                        escaped = False
                    elif current == "\\":
                        escaped = True
                    elif current == '"':
                        index += 1
                        json.loads(source[start:index])
                        break
                    index += 1
                else:
                    self.fail("unterminated quoted string")
                continue
            if char in "{[":
                stack.append(char)
            elif char in closing:
                self.assertTrue(stack, "unexpected closing delimiter")
                self.assertEqual(stack.pop(), closing[char])
            index += 1
        self.assertEqual(stack, [])


if __name__ == "__main__":
    unittest.main()
