from __future__ import annotations
from pathlib import Path
import base64
import hashlib
import json
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from artemis_reader.build import verify_reader, write_reader
from artemis_reader.corpus import build_corpus
from artemis_reader.images import inventory_images
from ast_factory import MANIFEST, write_sample_corpus

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
CONFIG = {
    "title": "Synthetic Reader", "language": "en",
    "volumes": [
        {"number": 1, "title": "Volume 1", "chapters": ["01_prologue.ast", "02_branch.ast"]},
        {"number": 2, "title": "Volume 2", "chapters": ["03_epilogue.ast"]},
    ],
}

class EndToEndTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.ast = self.root / "ast"
        write_sample_corpus(self.ast)

    def tearDown(self): self.temp.cleanup()

    def test_corpus_shape_and_inventory(self):
        corpus = build_corpus(self.ast, CONFIG)
        self.assertEqual(len(corpus["records"]), 7)
        self.assertEqual(corpus["meta"]["optionCount"], 2)
        self.assertEqual(corpus["meta"]["chapterCount"], 3)
        self.assertEqual(corpus["meta"]["volumeCount"], 2)
        select = corpus["chapters"][1]["records"][0]
        self.assertEqual([option["target"]["block"] for option in select["options"]], [2, 3])
        inventory = inventory_images(corpus)
        self.assertEqual(len(inventory["candidates"]), 2)
        self.assertEqual(sum(len(item["occurrences"]) for item in inventory["candidates"]), 2)
        for item in inventory["candidates"]:
            occurrence = item["occurrences"][0]
            expected = MANIFEST[occurrence["file"]]["images"][0]
            self.assertEqual(occurrence["block"], expected["block"])
            self.assertEqual(item["resource"], expected["resource"])
            self.assertEqual(item["ast_path"], expected["path"])

    def _whitelist(self):
        corpus = build_corpus(self.ast, CONFIG)
        images = []
        for candidate in inventory_images(corpus)["candidates"]:
            relative = "media/" + candidate["resource"] + ".png"
            target = self.root / relative
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(PNG)
            images.append({**candidate, "path": relative, "caption": "Synthetic " + candidate["resource"],
                           "sha256": hashlib.sha256(PNG).hexdigest()})
        path = self.root / "whitelist.json"
        path.write_text(json.dumps({"images": images}), encoding="utf-8")
        return path

    def test_build_and_verify_with_images(self):
        whitelist = self._whitelist()
        output = self.root / "reader.html"
        built = write_reader(self.ast, CONFIG, whitelist, output)
        self.assertEqual(built["recordCount"], 7)
        self.assertEqual(built["optionCount"], 2)
        self.assertEqual(built["imageCount"], 2)
        self.assertEqual(built["imageOccurrenceCount"], 2)
        report = verify_reader(self.ast, CONFIG, whitelist, output, self.root / "qa.json")
        self.assertTrue(report["passed"], report["issues"])
        self.assertTrue(report["final_ready"])
        self.assertGreaterEqual(report["checks_total"], 25)
        text = output.read_text(encoding="utf-8")
        self.assertIn("A paper moon rises over the sink.", text)
        self.assertIn('lang="en"', text)
        self.assertNotIn("tsReader", text)

    def test_text_only_build_and_tamper_detection(self):
        output = self.root / "reader.html"
        write_reader(self.ast, CONFIG, None, output)
        report = verify_reader(self.ast, CONFIG, None, output)
        self.assertTrue(report["passed"], report["issues"])
        text = output.read_text(encoding="utf-8")
        output.write_text(text.replace("A paper moon rises", "A plastic moon rises"), encoding="utf-8")
        tampered = verify_reader(self.ast, CONFIG, None, output)
        self.assertFalse(tampered["passed"])
        self.assertIn("exact-source-payload-equality", tampered["issues"][0])

if __name__ == "__main__": unittest.main()
