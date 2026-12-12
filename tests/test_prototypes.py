import json
import tempfile
import unittest
from pathlib import Path

from incubator.ideas import FAMILIES, Idea, generate_idea
from incubator.prototypes import generate_prototype, render_prototype_html

MECHANIC_BY_FAMILY = {
    "mini-game": "falling-object catcher",
    "visual-toy": "generative particle constellation",
    "data-tool": "interactive census explorer",
    "text-toy": "haiku forge",
}


def make_idea(family, **overrides):
    fields = dict(
        id=f"test-{family}",
        title=f"Test {family} <Prototype> & Friends",
        pitch=f"A {family} about haunted tram depots, except the moon is taking notes.",
        domain="haunted tram depots",
        mechanic=MECHANIC_BY_FAMILY[family],
        twist="the moon is taking notes",
        family=family,
        palette=["#10101e", "#1c1c33", "#38bdf8", "#fb7185", "#eef2ff"],
        params={
            "rng_seed": 987654,
            "speed": 3,
            "target_score": 10,
            "entity_count": 9,
            "particle_count": 90,
            "row_count": 12,
            "gravity": 1.0,
            "tempo": 110,
            "threshold": 40,
            "grid_size": 12,
            "hero": "Inspector Fern",
            "unit": "fireflies",
        },
        seed="test-seed",
    )
    fields.update(overrides)
    return Idea(**fields)


class TestGeneratePrototype(unittest.TestCase):
    def test_prototype_per_family(self):
        with tempfile.TemporaryDirectory() as tmp:
            for family in FAMILIES:
                idea = make_idea(family)
                proto_dir = generate_prototype(idea, tmp)
                self.assertEqual(proto_dir, Path(tmp) / idea.id)
                index = proto_dir / "index.html"
                record_path = proto_dir / "idea.json"
                self.assertTrue(index.is_file(), family)
                self.assertTrue(record_path.is_file(), family)

                page = index.read_text(encoding="utf-8")
                self.assertIn("<title>", page)
                self.assertIn("<main>", page)
                self.assertIn("window.__selfTest", page)
                # Title is HTML-escaped, never injected raw.
                self.assertIn("&lt;Prototype&gt; &amp; Friends", page)
                self.assertNotIn("<Prototype>", page)
                # Flavour text from the idea is on the page.
                self.assertIn(idea.domain, page)
                self.assertIn(idea.twist, page)

                record = json.loads(record_path.read_text(encoding="utf-8"))
                self.assertEqual(record["id"], idea.id)
                self.assertEqual(record["title"], idea.title)
                self.assertEqual(record["pitch"], idea.pitch)
                self.assertEqual(record["domain"], idea.domain)
                self.assertEqual(record["mechanic"], idea.mechanic)
                self.assertEqual(record["twist"], idea.twist)
                self.assertEqual(record["family"], family)
                self.assertEqual(record["palette"], idea.palette)
                self.assertEqual(record["params"], idea.params)
                self.assertIsNone(record["hatched"])
                self.assertEqual(record["seed"], "test-seed")

    def test_family_interactive_surface(self):
        surfaces = {
            "mini-game": ("<canvas", 'id="startBtn"', 'id="score"'),
            "visual-toy": ("<canvas", 'id="swirl"', 'id="burstBtn"'),
            "data-tool": ("<canvas", "<table>", 'id="query"'),
            "text-toy": ("<textarea", 'id="mode"', 'id="output"'),
        }
        for family, markers in surfaces.items():
            page = render_prototype_html(make_idea(family))
            for marker in markers:
                self.assertIn(marker, page, f"{family} missing {marker}")

    def test_no_external_urls(self):
        with tempfile.TemporaryDirectory() as tmp:
            for family in FAMILIES:
                proto_dir = generate_prototype(make_idea(family), tmp)
                page = (proto_dir / "index.html").read_text(encoding="utf-8").lower()
                self.assertNotIn("http://", page, family)
                self.assertNotIn("https://", page, family)
                self.assertNotIn("//cdn", page, family)

    def test_idempotent_byte_identical(self):
        with tempfile.TemporaryDirectory() as tmp:
            idea = generate_idea("2026-12-12")
            proto_dir = generate_prototype(idea, tmp)
            first = {
                name: (proto_dir / name).read_bytes()
                for name in ("index.html", "idea.json")
            }
            again = generate_prototype(generate_idea("2026-12-12"), tmp)
            self.assertEqual(proto_dir, again)
            for name, content in first.items():
                self.assertEqual((proto_dir / name).read_bytes(), content, name)

    def test_script_payload_escapes_breakout(self):
        idea = make_idea(
            "text-toy",
            id="test-breakout",
            domain="x</script><script>alert(1)</script>",
        )
        page = render_prototype_html(idea)
        self.assertNotIn("</script><script>alert(1)", page)
        self.assertIn("\\u003c/script\\u003e", page)

    def test_unknown_family_rejected(self):
        idea = make_idea("mini-game")
        idea.family = "board-game"
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                generate_prototype(idea, tmp)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_unsafe_id_rejected(self):
        with self.assertRaises(ValueError):
            generate_prototype(make_idea("mini-game", id="../escape"), "/tmp")

    def test_minimal_idea_still_renders(self):
        # Hand-built ideas with no palette/params get safe defaults.
        idea = Idea(
            id="bare-minimum",
            title="Bare Minimum",
            pitch="A mini game about puddles.",
            domain="professional puddle inspectors",
            mechanic="reflex duel",
            twist="the floor is made of jelly",
            family="mini-game",
        )
        page = render_prototype_html(idea)
        self.assertIn("Bare Minimum", page)
        self.assertIn("window.__selfTest", page)


if __name__ == "__main__":
    unittest.main()
