"""Slice B tests: the gallery UI contract (web/ + root redirect).

Static checks over the shipped files: immediate loading state, the
exact fetch path, no external resources, the honest header label,
designed empty/error states, family filter, keyboard access and
reduced-motion support.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"

HONEST_LABEL = (
    "Programmatic generation — template-bounded prototypes, "
    "real smoke tests."
)

EXTERNAL_RE = re.compile(
    r"https?://|//cdn|url\(\s*['\"]?https?:|@import|"
    r"<(?:script|link|img)[^>]+(?:src|href)\s*=\s*['\"](?:https?:)?//",
    re.IGNORECASE,
)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


class TestGalleryPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = read(WEB / "index.html")
        cls.css = read(WEB / "gallery.css")
        cls.js = read(WEB / "gallery.js")

    def test_honest_header_label_exact(self):
        self.assertIn(HONEST_LABEL, self.html)

    def test_immediate_loading_state_never_blank(self):
        # Present in the static HTML, before any JavaScript runs.
        self.assertIn('id="gallery-loading"', self.html)
        self.assertIn("Loading prototypes", self.html)
        self.assertIn("Loading the gallery index", self.html)
        self.assertNotIn('id="gallery-loading" hidden', self.html)
        self.assertIn("<noscript>", self.html)

    def test_fetch_path_and_prototype_links(self):
        self.assertIn('"../prototypes/index.json"', self.js)
        self.assertIn("fetch(", self.js)
        self.assertIn('"../prototypes/"', self.js)

    def test_no_external_resources_anywhere(self):
        for name, text in (
            ("web/index.html", self.html),
            ("web/gallery.css", self.css),
            ("web/gallery.js", self.js),
            ("index.html", read(ROOT / "index.html")),
        ):
            self.assertIsNone(EXTERNAL_RE.search(text), name)
        # Only the two local assets are referenced.
        self.assertIn('href="gallery.css"', self.html)
        self.assertIn('src="gallery.js"', self.html)

    def test_designed_empty_and_error_states(self):
        self.assertIn('id="gallery-empty"', self.html)
        self.assertIn("Nothing has hatched yet", self.html)
        self.assertIn('id="gallery-error"', self.html)
        self.assertIn('role="alert"', self.html)
        self.assertIn('id="gallery-retry"', self.html)
        # JS drives all three states and a filtered-empty variant.
        for marker in ("showError", "gallery-empty", "Try again",
                       "No ", "prototypes yet"):
            self.assertIn(marker, self.html + self.js)

    def test_family_filter_and_live_status(self):
        self.assertIn('id="family-filter"', self.html)
        self.assertIn("All families", self.html)
        self.assertIn("aria-pressed", self.html)
        self.assertIn('aria-live="polite"', self.html)
        self.assertIn("activeFamily", self.js)

    def test_cards_carry_idea_card_info(self):
        for marker in ("family-badge", "pitch", "Domain", "Mechanic",
                       "Twist", "Hatched ", "Hatch date not recorded",
                       "Open prototype"):
            self.assertIn(marker, self.js)
        # Index text is inserted as text, never parsed as HTML.
        self.assertIn("textContent", self.js)
        self.assertNotIn("innerHTML", self.js)

    def test_keyboard_access_and_reduced_motion(self):
        # Cards are real links, filters real buttons, focus is visible.
        self.assertIn('el("a", "card")', self.js)
        self.assertIn('el("button", "filter-button"', self.js)
        self.assertIn(":focus-visible", self.css)
        self.assertIn("@media (prefers-reduced-motion: reduce)", self.css)


class TestRootRedirect(unittest.TestCase):
    def test_root_index_redirects_to_web(self):
        html = read(ROOT / "index.html")
        self.assertIn('url=web/', html)
        self.assertIn('href="web/"', html)


if __name__ == "__main__":
    unittest.main()
