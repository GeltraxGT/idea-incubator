"""Slice B tests: gallery index build, sort order and shape.

Fixtures are temporary directories holding hand-written idea.json
files, so the builder is exercised exactly as the CLI drives it
(``build_index(Path) -> dict``) without depending on Slice A output.
"""

import json
import tempfile
import unittest
from pathlib import Path

from incubator.gallery import build_index

ENTRY_KEYS = [
    "id", "title", "pitch", "family", "domain",
    "mechanic", "twist", "hatched", "path",
]


def write_prototype(root: Path, dirname: str, record) -> Path:
    proto = root / dirname
    proto.mkdir(parents=True)
    text = record if isinstance(record, str) else json.dumps(record)
    (proto / "idea.json").write_text(text, encoding="utf-8")
    (proto / "index.html").write_text("<title>x</title>\n", encoding="utf-8")
    return proto


def full_record(idea_id, hatched, family="mini-game"):
    return {
        "id": idea_id,
        "title": f"Title {idea_id}",
        "pitch": f"Pitch for {idea_id}.",
        "family": family,
        "domain": "sentient vending machines",
        "mechanic": "stacking",
        "twist": "gravity reverses",
        "palette": ["#10101e"],
        "params": {"speed": 3},
        "hatched": hatched,
        "seed": "2026-12-12",
    }


class TestBuildIndex(unittest.TestCase):
    def test_shape_count_and_file_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "prototypes"
            write_prototype(root, "alpha-one", full_record("alpha-one", "2026-12-10"))
            write_prototype(root, "beta-two", full_record("beta-two", "2026-12-12"))

            index = build_index(root)

            self.assertEqual(index["generated_from"], "prototypes/")
            self.assertEqual(index["count"], 2)
            self.assertEqual(len(index["prototypes"]), 2)
            for entry in index["prototypes"]:
                self.assertEqual(list(entry.keys()), ENTRY_KEYS)
            on_disk = json.loads((root / "index.json").read_text(encoding="utf-8"))
            self.assertEqual(on_disk, index)

    def test_entry_fields_and_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "prototypes"
            write_prototype(root, "alpha-one", full_record("alpha-one", "2026-12-10"))

            (entry,) = build_index(root)["prototypes"]

            self.assertEqual(entry["id"], "alpha-one")
            self.assertEqual(entry["title"], "Title alpha-one")
            self.assertEqual(entry["pitch"], "Pitch for alpha-one.")
            self.assertEqual(entry["family"], "mini-game")
            self.assertEqual(entry["domain"], "sentient vending machines")
            self.assertEqual(entry["mechanic"], "stacking")
            self.assertEqual(entry["twist"], "gravity reverses")
            self.assertEqual(entry["hatched"], "2026-12-10")
            # Relative form the UI links as ../prototypes/<path>.
            self.assertEqual(entry["path"], "alpha-one/")

    def test_sorted_newest_first_then_id_undated_last(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "prototypes"
            write_prototype(root, "old-one", full_record("old-one", "2026-12-01"))
            write_prototype(root, "new-b", full_record("new-b", "2026-12-12"))
            write_prototype(root, "new-a", full_record("new-a", "2026-12-12"))
            write_prototype(root, "mid-one", full_record("mid-one", "2026-12-06"))
            write_prototype(root, "undated", full_record("undated", None))

            ids = [e["id"] for e in build_index(root)["prototypes"]]

            self.assertEqual(
                ids, ["new-a", "new-b", "mid-one", "old-one", "undated"]
            )

    def test_missing_and_partial_fields_are_null_not_invented(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "prototypes"
            write_prototype(root, "partial-one", {"id": "partial-one", "title": "Half an idea"})
            write_prototype(root, "empty-record", {})

            entries = {e["id"]: e for e in build_index(root)["prototypes"]}

            partial = entries["partial-one"]
            self.assertEqual(partial["title"], "Half an idea")
            for field in ("pitch", "family", "domain", "mechanic", "twist", "hatched"):
                self.assertIsNone(partial[field], field)
            self.assertEqual(partial["path"], "partial-one/")

            # No id in the record: the directory name is the honest id.
            empty = entries["empty-record"]
            self.assertIsNone(empty["title"])
            self.assertIsNone(empty["hatched"])
            self.assertEqual(empty["path"], "empty-record/")

    def test_invalid_hatched_and_non_string_fields_become_null(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "prototypes"
            record = full_record("wonky-one", "12 Dec 2026")
            record["title"] = 42
            record["family"] = ""
            write_prototype(root, "wonky-one", record)
            write_prototype(
                root, "bad-date", full_record("bad-date", "2026-02-30")
            )

            entries = {e["id"]: e for e in build_index(root)["prototypes"]}

            self.assertIsNone(entries["wonky-one"]["hatched"])
            self.assertIsNone(entries["wonky-one"]["title"])
            self.assertIsNone(entries["wonky-one"]["family"])
            self.assertIsNone(entries["bad-date"]["hatched"])

    def test_unparseable_idea_json_is_tolerated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "prototypes"
            write_prototype(root, "broken-one", "{not json")
            write_prototype(root, "list-record", "[1, 2, 3]")
            write_prototype(root, "fine-one", full_record("fine-one", "2026-12-12"))

            index = build_index(root)

            self.assertEqual(index["count"], 3)
            entries = {e["id"]: e for e in index["prototypes"]}
            self.assertIsNone(entries["broken-one"]["title"])
            self.assertIsNone(entries["broken-one"]["hatched"])
            self.assertEqual(entries["broken-one"]["path"], "broken-one/")
            self.assertEqual(entries["fine-one"]["hatched"], "2026-12-12")

    def test_dirs_without_idea_json_and_plain_files_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "prototypes"
            write_prototype(root, "real-one", full_record("real-one", "2026-12-12"))
            (root / "not-a-prototype").mkdir()
            (root / "notes.txt").write_text("hello\n", encoding="utf-8")

            index = build_index(root)

            self.assertEqual(index["count"], 1)
            self.assertEqual(index["prototypes"][0]["id"], "real-one")

    def test_missing_directory_yields_empty_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "prototypes"

            index = build_index(root)

            self.assertEqual(
                index,
                {"generated_from": "prototypes/", "count": 0, "prototypes": []},
            )
            self.assertTrue((root / "index.json").is_file())

    def test_accepts_string_path_and_rebuild_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "prototypes"
            write_prototype(root, "alpha-one", full_record("alpha-one", "2026-12-10"))

            first = build_index(str(root))
            first_text = (root / "index.json").read_text(encoding="utf-8")
            second = build_index(root)
            second_text = (root / "index.json").read_text(encoding="utf-8")

            self.assertEqual(first, second)
            self.assertEqual(first_text, second_text)


if __name__ == "__main__":
    unittest.main()
