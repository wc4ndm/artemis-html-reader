"""Regression tests for safe rendering and strict local-input validation."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from test_end_to_end import CONFIG, PNG
from ast_factory import write_sample_corpus
from artemis_reader.build import MARKER, render_html, verify_reader, write_reader
from artemis_reader.config import load_config
from artemis_reader.corpus import build_corpus
from artemis_reader.images import inventory_images, load_whitelist
import hashlib


class IntegrityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.ast = self.root / "ast"
        write_sample_corpus(self.ast)

    def test_render_round_trip_with_script_end_and_template_tokens(self):
        title = '</script><div>synthetic & text</div> __LANGUAGE__ __READER_DATA__'
        payload = {
            "title": title,
            "sample": "__TITLE__ __LANGUAGE__ __READER_DATA__ \u2028 \u2029",
        }
        html = render_html(payload, "en")
        start = html.index(MARKER) + len(MARKER)
        end = html.index("</script>", start)
        self.assertEqual(json.loads(html[start:end]), payload)
        self.assertNotIn("<", html[start:end])
        self.assertNotIn("&", html[start:end])
        self.assertNotIn("\u2028", html[start:end])
        self.assertNotIn("\u2029", html[start:end])
        self.assertIn('lang="en"', html)
        self.assertIn("&lt;/script&gt;", html)

    def test_build_and_verify_special_title(self):
        config = deepcopy(CONFIG)
        config["title"] = "Synthetic </script> & __TITLE__ __LANGUAGE__"
        output = self.root / "reader.html"
        write_reader(self.ast, config, None, output)
        report = verify_reader(self.ast, config, None, output)
        self.assertTrue(report["passed"], report["issues"])

    def test_verify_detects_static_template_tampering(self):
        output = self.root / "reader.html"
        write_reader(self.ast, CONFIG, None, output)
        original = output.read_text(encoding="utf-8")
        altered = original.replace("var DATA=", "var DATA =")
        self.assertNotEqual(original, altered)
        output.write_text(altered, encoding="utf-8")
        report = verify_reader(self.ast, CONFIG, None, output)
        self.assertFalse(report["passed"])
        self.assertTrue(report["checks"]["exact-source-payload-equality"])
        self.assertFalse(report["checks"]["exact-rendered-html-equality"])

    def test_invalid_config_fields(self):
        path = self.root / "game.toml"
        for language, title, chapter in [
            ("42", '"Volume"', '"01_prologue.ast"'),
            ('" "', '"Volume"', '"01_prologue.ast"'),
            ('"en"', 'false', '"01_prologue.ast"'),
            ('"en"', '"Volume"', r"'nested\01_prologue.ast'"),
            ('"en"', '"Volume"', '"../01_prologue.ast"'),
        ]:
            with self.subTest(language=language, title=title, chapter=chapter):
                path.write_text(
                    f'title = "Synthetic"\nlanguage = {language}\n'
                    f'[[volumes]]\ntitle = {title}\nchapters = [{chapter}]\n',
                    encoding="utf-8",
                )
                with self.assertRaises(ValueError):
                    load_config(path)

    def test_invalid_and_duplicate_image_occurrences(self):
        corpus = build_corpus(self.ast, CONFIG)
        entry = deepcopy(inventory_images(corpus)["candidates"][0])
        media = self.root / "sample.png"
        media.write_bytes(PNG)
        entry.update(path=media.name, sha256=hashlib.sha256(PNG).hexdigest())
        whitelist = self.root / "whitelist.json"

        def load(entries):
            whitelist.write_text(json.dumps({"images": entries}), encoding="utf-8")
            return load_whitelist(whitelist, corpus)

        self.assertEqual(len(load([entry])[1]), 1)
        duplicate = deepcopy(entry)
        duplicate["id"] = "second-id"
        with self.assertRaisesRegex(ValueError, "Duplicate image occurrence"):
            load([entry, duplicate])
        for invalid in [None, {"file": [], "block": 1, "command_index": 0},
                        {**entry["occurrences"][0], "block": True}]:
            with self.subTest(occurrence=invalid):
                bad = deepcopy(entry)
                bad["occurrences"] = [invalid]
                with self.assertRaises(ValueError):
                    load([bad])


if __name__ == "__main__":
    unittest.main()
