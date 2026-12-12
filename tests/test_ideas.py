import re
import unittest
from datetime import date

from incubator.ideas import (
    DOMAINS,
    FAMILIES,
    MECHANICS,
    MECHANIC_FAMILY,
    PALETTES,
    TWISTS,
    generate_idea,
)

HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")


class TestCuratedLists(unittest.TestCase):
    def test_lists_are_large_and_unique(self):
        for name, values in (
            ("DOMAINS", DOMAINS),
            ("MECHANICS", MECHANICS),
            ("TWISTS", TWISTS),
        ):
            self.assertGreaterEqual(len(values), 24, name)
            self.assertEqual(len(values), len(set(values)), name)
            self.assertTrue(all(isinstance(v, str) and v.strip() for v in values), name)

    def test_mechanic_family_mapping_covers_all_families(self):
        self.assertEqual(set(MECHANIC_FAMILY), set(MECHANICS))
        self.assertEqual(set(MECHANIC_FAMILY.values()), set(FAMILIES))
        for family in FAMILIES:
            count = list(MECHANIC_FAMILY.values()).count(family)
            self.assertGreaterEqual(count, 4, family)

    def test_palettes_are_hex(self):
        self.assertGreaterEqual(len(PALETTES), 8)
        for palette in PALETTES:
            self.assertGreaterEqual(len(palette), 3)
            for colour in palette:
                self.assertRegex(colour, HEX_RE)


class TestGenerateIdea(unittest.TestCase):
    def test_deterministic_same_seed_same_idea(self):
        first = generate_idea("2026-12-12")
        second = generate_idea("2026-12-12")
        self.assertEqual(first, second)

    def test_default_seed_is_today(self):
        idea = generate_idea()
        self.assertEqual(idea.seed, date.today().isoformat())
        self.assertEqual(idea, generate_idea(date.today().isoformat()))

    def test_seed_variety(self):
        ids = {generate_idea(f"seed-{i}").id for i in range(10)}
        self.assertGreaterEqual(len(ids), 8)

    def test_all_families_reachable_across_seeds(self):
        families = {generate_idea(f"family-{i}").family for i in range(200)}
        self.assertEqual(families, set(FAMILIES))

    def test_idea_fields_are_well_formed(self):
        for i in range(50):
            idea = generate_idea(f"shape-{i}")
            self.assertRegex(idea.id, SLUG_RE)
            self.assertTrue(idea.title.strip())
            self.assertTrue(idea.pitch.endswith("."))
            self.assertEqual(idea.pitch.count(". "), 0, "pitch is one sentence")
            self.assertIn(idea.domain, DOMAINS)
            self.assertIn(idea.mechanic, MECHANICS)
            self.assertIn(idea.twist, TWISTS)
            self.assertEqual(idea.family, MECHANIC_FAMILY[idea.mechanic])
            self.assertIn(idea.palette, PALETTES)
            self.assertEqual(idea.seed, f"shape-{i}")
            for key in ("rng_seed", "speed", "target_score", "particle_count",
                        "row_count", "hero", "unit"):
                self.assertIn(key, idea.params)
            self.assertTrue(
                all(isinstance(v, (int, float, str)) for v in idea.params.values())
            )

    def test_id_is_seed_derived(self):
        # Even a seed pair landing on the same combination gets distinct ids,
        # because the id carries a hash of the seed.
        ideas = [generate_idea(f"combo-{i}") for i in range(40)]
        self.assertEqual(len({idea.id for idea in ideas}), len(ideas))
        for idea in ideas:
            self.assertRegex(idea.id.rsplit("-", 1)[1], r"^[0-9a-f]{8}$")

    def test_palette_is_a_copy(self):
        idea = generate_idea("copy-check")
        idea.palette.append("#000000")
        self.assertNotIn("#000000", generate_idea("copy-check").palette)


if __name__ == "__main__":
    unittest.main()
