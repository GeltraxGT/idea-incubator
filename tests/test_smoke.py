import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from incubator.ideas import FAMILIES, generate_idea
from incubator.prototypes import generate_prototype
from incubator.smoke import smoke_test

HAS_NODE = shutil.which("node") is not None


def one_idea_per_family():
    found = {}
    for i in range(200):
        idea = generate_idea(f"smoke-{i}")
        found.setdefault(idea.family, idea)
        if len(found) == len(FAMILIES):
            break
    return found


class TestSmokePass(unittest.TestCase):
    def test_generated_prototypes_pass(self):
        ideas = one_idea_per_family()
        self.assertEqual(set(ideas), set(FAMILIES))
        with tempfile.TemporaryDirectory() as tmp:
            for family, idea in ideas.items():
                proto_dir = generate_prototype(idea, tmp)
                result = smoke_test(proto_dir)
                self.assertEqual(result["idea_id"], idea.id)
                self.assertEqual(
                    {c["name"] for c in result["checks"]},
                    {"files_exist", "idea_json_valid", "html_structure",
                     "no_external_urls", "self_test"},
                )
                if HAS_NODE:
                    self.assertEqual(result["runner"], "node")
                    self.assertTrue(result["ok"], f"{family}: {result['checks']}")
                else:
                    # Never fake a pass without node.
                    self.assertEqual(result["runner"], "static")
                    self.assertFalse(result["ok"])

    def test_accepts_string_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            proto_dir = generate_prototype(generate_idea("string-path"), tmp)
            result = smoke_test(str(proto_dir))
            self.assertEqual(result["idea_id"], proto_dir.name)


class TestSmokeFail(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.proto_dir = generate_prototype(
            generate_idea("corrupt-me"), self.tmp.name
        )

    def check(self, result, name):
        return next(c for c in result["checks"] if c["name"] == name)

    def test_missing_directory(self):
        result = smoke_test(Path(self.tmp.name) / "does-not-exist")
        self.assertFalse(result["ok"])
        self.assertFalse(self.check(result, "files_exist")["ok"])
        self.assertEqual(result["idea_id"], "does-not-exist")

    def test_missing_index(self):
        (self.proto_dir / "index.html").unlink()
        result = smoke_test(self.proto_dir)
        self.assertFalse(result["ok"])
        self.assertFalse(self.check(result, "files_exist")["ok"])
        self.assertFalse(self.check(result, "html_structure")["ok"])

    def test_corrupt_idea_json(self):
        (self.proto_dir / "idea.json").write_text("{not json", encoding="utf-8")
        result = smoke_test(self.proto_dir)
        self.assertFalse(result["ok"])
        self.assertFalse(self.check(result, "idea_json_valid")["ok"])

    def test_idea_json_missing_fields(self):
        record = json.loads((self.proto_dir / "idea.json").read_text())
        del record["family"]
        record["palette"] = ["red"]
        (self.proto_dir / "idea.json").write_text(json.dumps(record))
        result = smoke_test(self.proto_dir)
        self.assertFalse(result["ok"])
        detail = self.check(result, "idea_json_valid")["detail"]
        self.assertIn("family", detail)
        self.assertIn("palette", detail)

    def test_external_url_detected(self):
        index = self.proto_dir / "index.html"
        page = index.read_text(encoding="utf-8").replace(
            "</body>",
            '<script src="https://cdn.example.com/lib.js"></script></body>',
        )
        index.write_text(page, encoding="utf-8")
        result = smoke_test(self.proto_dir)
        self.assertFalse(result["ok"])
        self.assertFalse(self.check(result, "no_external_urls")["ok"])

    @unittest.skipUnless(HAS_NODE, "node required to execute self-test")
    def test_failing_self_test_detected(self):
        index = self.proto_dir / "index.html"
        page = index.read_text(encoding="utf-8").replace(
            "</body>",
            "<script>window.__selfTest = function () { return false; };</script></body>",
        )
        index.write_text(page, encoding="utf-8")
        result = smoke_test(self.proto_dir)
        self.assertFalse(result["ok"])
        self_test = self.check(result, "self_test")
        self.assertFalse(self_test["ok"])
        self.assertIn("returned false", self_test["detail"])

    @unittest.skipUnless(HAS_NODE, "node required to execute self-test")
    def test_throwing_script_detected(self):
        index = self.proto_dir / "index.html"
        page = index.read_text(encoding="utf-8").replace(
            "</body>",
            "<script>throw new Error('boom');</script></body>",
        )
        index.write_text(page, encoding="utf-8")
        result = smoke_test(self.proto_dir)
        self.assertFalse(result["ok"])
        self.assertFalse(self.check(result, "self_test")["ok"])

    def test_node_unavailable_never_fakes_pass(self):
        with mock.patch("incubator.smoke.shutil.which", return_value=None):
            result = smoke_test(self.proto_dir)
        self.assertEqual(result["runner"], "static")
        self.assertFalse(result["ok"])
        self_test = self.check(result, "self_test")
        self.assertFalse(self_test["ok"])
        self.assertEqual(self_test["detail"], "node unavailable")
        # The static checks still ran and passed.
        self.assertTrue(self.check(result, "files_exist")["ok"])
        self.assertTrue(self.check(result, "no_external_urls")["ok"])


if __name__ == "__main__":
    unittest.main()
