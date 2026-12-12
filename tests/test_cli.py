"""Slice C tests: CLI hatch/gallery exit codes + hatch workflow shape.

Slice A/B modules (ideas/prototypes/smoke/gallery) are built in parallel
and may not exist in this clone, so every test stubs them via
``sys.modules`` (unittest.mock.patch.dict) before calling the CLI. The
stubs implement only the CONTRACT.md interfaces:

    incubator.ideas.generate_idea(seed)
    incubator.prototypes.generate_prototype(idea, out_dir) -> Path
    incubator.smoke.smoke_test(dir) -> dict{ok, checks, idea_id}
    incubator.gallery.build_index(dir) -> dict{count, prototypes, ...}

That keeps these tests green standalone and after A/B merge (the real
modules are never imported here).
"""

import contextlib
import io
import json
import re
import sys
import tempfile
import types
import unittest
from dataclasses import dataclass, field
from pathlib import Path
from unittest import mock

import incubator
from incubator import cli

REPO_ROOT = Path(__file__).resolve().parent.parent


@dataclass
class FakeIdea:
    id: str
    title: str = "Quantum Teapot Racer"
    pitch: str = "Race teapots that only move while unobserved."
    domain: str = "teapots"
    mechanic: str = "racing"
    twist: str = "observation collapses the track"
    family: str = "mini-game"
    palette: list = field(default_factory=lambda: ["#112233", "#aabbcc"])
    params: dict = field(default_factory=lambda: {"speed": 3})


class StubWorld:
    """Configurable stand-ins for the Slice A/B modules, with call logs."""

    def __init__(self, smoke_ok=True):
        self.smoke_ok = smoke_ok
        self.generate_idea_calls = []
        self.generate_prototype_calls = []
        self.smoke_test_calls = []
        self.build_index_calls = []

    # -- incubator.ideas -------------------------------------------------
    def generate_idea(self, seed):
        self.generate_idea_calls.append(seed)
        slug = re.sub(r"[^a-z0-9]+", "-", str(seed).lower()).strip("-")
        return FakeIdea(id=f"idea-{slug}")

    # -- incubator.prototypes --------------------------------------------
    def generate_prototype(self, idea, out_dir):
        self.generate_prototype_calls.append((idea, Path(out_dir)))
        proto_dir = Path(out_dir) / idea.id
        proto_dir.mkdir(parents=True, exist_ok=True)
        (proto_dir / "index.html").write_text(
            f"<!doctype html><title>{idea.title}</title>"
            "<main></main><script>window.__selfTest=()=>true;</script>\n",
            encoding="utf-8",
        )
        (proto_dir / "idea.json").write_text(
            json.dumps(
                {
                    "id": idea.id,
                    "title": idea.title,
                    "pitch": idea.pitch,
                    "domain": idea.domain,
                    "mechanic": idea.mechanic,
                    "twist": idea.twist,
                    "family": idea.family,
                    "palette": idea.palette,
                    "params": idea.params,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        return proto_dir

    # -- incubator.smoke --------------------------------------------------
    def smoke_test(self, proto_dir):
        proto_dir = Path(proto_dir)
        self.smoke_test_calls.append(proto_dir)
        if self.smoke_ok:
            return {
                "ok": True,
                "idea_id": proto_dir.name,
                "runner": "node",
                "checks": [{"name": "self-test", "ok": True, "detail": "ok"}],
            }
        return {
            "ok": False,
            "idea_id": proto_dir.name,
            "runner": "node",
            "checks": [
                {"name": "files exist", "ok": True, "detail": "ok"},
                {"name": "self-test", "ok": False, "detail": "returned false"},
            ],
        }

    # -- incubator.gallery ------------------------------------------------
    def build_index(self, prototypes_dir):
        prototypes_dir = Path(prototypes_dir)
        self.build_index_calls.append(prototypes_dir)
        entries = []
        for child in sorted(prototypes_dir.iterdir()):
            idea_json = child / "idea.json"
            if child.is_dir() and idea_json.exists():
                data = json.loads(idea_json.read_text(encoding="utf-8"))
                entries.append(
                    {
                        "id": data["id"],
                        "title": data["title"],
                        "pitch": data["pitch"],
                        "family": data["family"],
                        "domain": data["domain"],
                        "mechanic": data["mechanic"],
                        "twist": data["twist"],
                        "hatched": data.get("hatched"),
                        "path": f"{child.name}/",
                    }
                )
        index = {
            "generated_from": "prototypes/",
            "count": len(entries),
            "prototypes": entries,
        }
        (prototypes_dir / "index.json").write_text(
            json.dumps(index, indent=2) + "\n", encoding="utf-8"
        )
        return index

    def modules(self):
        def make(name, **attrs):
            module = types.ModuleType(name)
            for key, value in attrs.items():
                setattr(module, key, value)
            return module

        return {
            "incubator.ideas": make(
                "incubator.ideas", generate_idea=self.generate_idea
            ),
            "incubator.prototypes": make(
                "incubator.prototypes",
                generate_prototype=self.generate_prototype,
            ),
            "incubator.smoke": make(
                "incubator.smoke", smoke_test=self.smoke_test
            ),
            "incubator.gallery": make(
                "incubator.gallery", build_index=self.build_index
            ),
        }


@contextlib.contextmanager
def stubbed(world):
    """Install stub A/B modules in sys.modules (+ package attrs), restored after."""
    modules = world.modules()
    sentinel = object()
    saved_attrs = {
        name.rsplit(".", 1)[1]: getattr(incubator, name.rsplit(".", 1)[1], sentinel)
        for name in modules
    }
    with mock.patch.dict(sys.modules, modules):
        for name, module in modules.items():
            setattr(incubator, name.rsplit(".", 1)[1], module)
        try:
            yield world
        finally:
            for attr, value in saved_attrs.items():
                if value is sentinel:
                    if hasattr(incubator, attr):
                        delattr(incubator, attr)
                else:
                    setattr(incubator, attr, value)


def run_cli(argv):
    """Call cli.main(argv), capturing stdout/stderr. Returns (code, out, err)."""
    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = cli.main(argv)
    return code, stdout.getvalue(), stderr.getvalue()


class HatchTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.out = Path(self._tmp.name) / "prototypes"

    def test_hatch_success_exit_0_files_index_and_card(self):
        world = StubWorld(smoke_ok=True)
        with stubbed(world):
            code, stdout, _ = run_cli(
                ["hatch", "--date", "2026-12-12", "--out", str(self.out)]
            )
        self.assertEqual(code, 0)
        # Seed defaults to the date.
        self.assertEqual(world.generate_idea_calls, ["2026-12-12"])
        proto_dir = self.out / "idea-2026-12-12"
        self.assertTrue((proto_dir / "index.html").is_file())
        self.assertTrue((proto_dir / "idea.json").is_file())
        # idea.json stamped with hatched + seed, original fields preserved.
        data = json.loads((proto_dir / "idea.json").read_text(encoding="utf-8"))
        self.assertEqual(data["hatched"], "2026-12-12")
        self.assertEqual(data["seed"], "2026-12-12")
        self.assertEqual(data["title"], "Quantum Teapot Racer")
        self.assertEqual(data["family"], "mini-game")
        self.assertEqual(data["palette"], ["#112233", "#aabbcc"])
        # Smoke ran on the generated dir; index rebuilt for the out dir.
        self.assertEqual(world.smoke_test_calls, [proto_dir])
        self.assertEqual(world.build_index_calls, [self.out])
        self.assertTrue((self.out / "index.json").is_file())
        index = json.loads((self.out / "index.json").read_text(encoding="utf-8"))
        self.assertEqual(index["count"], 1)
        self.assertEqual(index["prototypes"][0]["hatched"], "2026-12-12")
        # Idea card printed: title / pitch / family / path.
        self.assertIn("Quantum Teapot Racer", stdout)
        self.assertIn("Race teapots", stdout)
        self.assertIn("mini-game", stdout)
        self.assertIn(str(proto_dir), stdout)

    def test_hatch_seed_overrides_date_as_seed_but_not_hatched(self):
        world = StubWorld(smoke_ok=True)
        with stubbed(world):
            code, _, _ = run_cli(
                [
                    "hatch",
                    "--date", "2026-12-12",
                    "--seed", "banana",
                    "--out", str(self.out),
                ]
            )
        self.assertEqual(code, 0)
        self.assertEqual(world.generate_idea_calls, ["banana"])
        data = json.loads(
            (self.out / "idea-banana" / "idea.json").read_text(encoding="utf-8")
        )
        self.assertEqual(data["seed"], "banana")
        self.assertEqual(data["hatched"], "2026-12-12")

    def test_hatch_already_hatched_exit_2(self):
        world = StubWorld(smoke_ok=True)
        existing = self.out / "idea-2026-12-12"
        existing.mkdir(parents=True)
        (existing / "idea.json").write_text("{}\n", encoding="utf-8")
        with stubbed(world):
            code, stdout, stderr = run_cli(
                ["hatch", "--date", "2026-12-12", "--out", str(self.out)]
            )
        self.assertEqual(code, 2)
        self.assertIn("Already hatched", stdout + stderr)
        # Nothing regenerated, smoke/index untouched, existing dir intact.
        self.assertEqual(world.generate_prototype_calls, [])
        self.assertEqual(world.smoke_test_calls, [])
        self.assertEqual(world.build_index_calls, [])
        self.assertTrue((existing / "idea.json").is_file())

    def test_hatch_smoke_failure_exit_2_and_dir_removed(self):
        world = StubWorld(smoke_ok=False)
        with stubbed(world):
            code, stdout, stderr = run_cli(
                ["hatch", "--date", "2026-12-12", "--out", str(self.out)]
            )
        self.assertEqual(code, 2)
        self.assertFalse((self.out / "idea-2026-12-12").exists())
        self.assertEqual(world.build_index_calls, [])
        self.assertFalse((self.out / "index.json").exists())
        self.assertIn("Smoke test failed", stdout + stderr)
        self.assertIn("self-test", stdout + stderr)


class GalleryTests(unittest.TestCase):
    def test_gallery_exit_0_and_prints_count(self):
        world = StubWorld()
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "prototypes"
            out.mkdir()
            for name in ("idea-a", "idea-b"):
                proto = out / name
                proto.mkdir()
                (proto / "idea.json").write_text(
                    json.dumps(
                        {
                            "id": name,
                            "title": name,
                            "pitch": "p",
                            "family": "text-toy",
                            "domain": "d",
                            "mechanic": "m",
                            "twist": "t",
                            "hatched": "2026-12-12",
                        }
                    ),
                    encoding="utf-8",
                )
            with stubbed(world):
                code, stdout, _ = run_cli(["gallery", "--out", str(out)])
            self.assertEqual(code, 0)
            self.assertEqual(world.build_index_calls, [out])
            self.assertIn("2", stdout)
            self.assertTrue((out / "index.json").is_file())


class UsageTests(unittest.TestCase):
    def test_no_subcommand_exit_1(self):
        code, _, stderr = run_cli([])
        self.assertEqual(code, 1)
        self.assertIn("error", stderr.lower())

    def test_unknown_subcommand_exit_1(self):
        code, _, _ = run_cli(["explode"])
        self.assertEqual(code, 1)

    def test_unknown_flag_exit_1(self):
        code, _, _ = run_cli(["hatch", "--nope"])
        self.assertEqual(code, 1)

    def test_bad_date_exit_1(self):
        for bad in ("12-12-2026", "2026-13-40", "20261212", "yesterday"):
            with self.subTest(date=bad):
                code, _, _ = run_cli(["hatch", "--date", bad])
                self.assertEqual(code, 1)

    def test_help_exit_0(self):
        code, stdout, _ = run_cli(["--help"])
        self.assertEqual(code, 0)
        self.assertIn("hatch", stdout)
        self.assertIn("gallery", stdout)
        self.assertIn("python3 -m incubator", stdout)


class WorkflowShapeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = (
            REPO_ROOT / ".github" / "workflows" / "hatch.yml"
        ).read_text(encoding="utf-8")

    def test_name_schedule_and_dispatch(self):
        self.assertIn("name: Hatch", self.workflow)
        self.assertIn("schedule:", self.workflow)
        self.assertRegex(self.workflow, r"cron:\s*'17 6 \* \* \*'")
        self.assertIn("workflow_dispatch:", self.workflow)

    def test_permissions_and_concurrency(self):
        self.assertIn("permissions:", self.workflow)
        self.assertIn("contents: write", self.workflow)
        self.assertIn("concurrency:", self.workflow)
        self.assertIn("group: hatch", self.workflow)

    def test_steps_and_python(self):
        self.assertIn("actions/checkout@v4", self.workflow)
        self.assertIn("actions/setup-python@v5", self.workflow)
        self.assertIn("'3.12'", self.workflow)
        self.assertIn("python -m incubator hatch", self.workflow)

    def test_exit_2_is_success_and_commit_is_bot(self):
        # Already-hatched (exit 2) must be a green no-op.
        self.assertIn('"$code" -eq 2', self.workflow)
        # Bot identity + honest commit message, only when changed.
        self.assertIn("github-actions[bot]", self.workflow)
        self.assertIn(
            "41898282+github-actions[bot]@users.noreply.github.com",
            self.workflow,
        )
        self.assertIn("Hatch: $(date -u +%F) prototype", self.workflow)
        self.assertIn("git diff --cached --quiet", self.workflow)
        self.assertIn("git push", self.workflow)


class EntryPointTests(unittest.TestCase):
    def test_main_module_delegates_to_cli(self):
        text = (REPO_ROOT / "incubator" / "__main__.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("from incubator.cli import main", text)
        self.assertIn("raise SystemExit(main())", text)

    def test_bin_wrapper_shebang_and_delegation(self):
        text = (REPO_ROOT / "bin" / "incubator").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("#!/usr/bin/env python3"))
        self.assertIn("from incubator.cli import main", text)
        self.assertIn("raise SystemExit(main())", text)
        # Documents the canonical invocation (exec bit may be lost).
        self.assertIn("python3 -m incubator", text)


if __name__ == "__main__":
    unittest.main()
