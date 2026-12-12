"""Combinatorial crazy-idea generation for the Idea Incubator.

Programmatic generation, template-bounded: an idea is one DOMAIN x one
MECHANIC x one TWIST picked deterministically from curated lists by hashing
the seed. No LLM is required or called. Same seed -> same idea, on every
Python version (the PRNG below is implemented here, not borrowed from
``random``, so its stream cannot drift between releases).
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import date

FAMILIES = ("mini-game", "visual-toy", "data-tool", "text-toy")

DOMAINS = [
    "deep-sea hydrothermal vents",
    "retired lighthouse keepers",
    "sentient vending machines",
    "moonlit mushroom markets",
    "haunted tram depots",
    "competitive cloud watching",
    "subterranean library moles",
    "pirate weather forecasters",
    "antique robot repair shops",
    "floating island post offices",
    "dragon dentistry clinics",
    "time-travelling beekeepers",
    "underwater chess clubs",
    "volcano tour guides",
    "interplanetary lost-and-found offices",
    "ghost-train conductors",
    "crystal cave cartographers",
    "professional puddle inspectors",
    "Martian greenhouse gardeners",
    "clockwork circus performers",
    "iceberg sculptors",
    "nocturnal bakery delivery riders",
    "asteroid miners' unions",
    "enchanted forest rangers",
    "submarine sandwich critics",
    "sky-whale migration trackers",
    "abandoned arcade archaeologists",
    "interdimensional customs officers",
]

# Mechanic -> prototype family. The mechanic determines the family; every
# family has seven mechanics so all four are well represented across seeds.
MECHANIC_FAMILY = {
    # mini-game: playable canvas games with score / win / lose.
    "falling-object catcher": "mini-game",
    "target-tapping sprint": "mini-game",
    "dodge-and-collect arena": "mini-game",
    "timed treasure hunt": "mini-game",
    "reflex duel": "mini-game",
    "orb-defense stand": "mini-game",
    "score-chase gauntlet": "mini-game",
    # visual-toy: animated generative canvases reacting to the pointer.
    "generative particle constellation": "visual-toy",
    "flow-field painting": "visual-toy",
    "kaleidoscope spinner": "visual-toy",
    "ripple pond simulator": "visual-toy",
    "orbiting glyph garden": "visual-toy",
    "aurora wave synthesizer": "visual-toy",
    "cellular bloom automaton": "visual-toy",
    # data-tool: interactive chart/table explorers over generated data.
    "interactive census explorer": "data-tool",
    "budget breakdown explorer": "data-tool",
    "expedition log analyzer": "data-tool",
    "weather-pattern dashboard": "data-tool",
    "inventory forecaster": "data-tool",
    "leaderboard analytics board": "data-tool",
    "habitat survey explorer": "data-tool",
    # text-toy: text generators / transformers with input + output.
    "haiku forge": "text-toy",
    "acronym inventor": "text-toy",
    "headline generator": "text-toy",
    "secret-code translator": "text-toy",
    "story-seed spinner": "text-toy",
    "slogan remixer": "text-toy",
    "fortune-cookie writer": "text-toy",
}

MECHANICS = list(MECHANIC_FAMILY)

TWISTS = [
    "gravity reverses every ten seconds",
    "everything is narrated by a suspicious parrot",
    "the floor is made of jelly",
    "time only moves when you blink",
    "every button complains before working",
    "the moon is taking notes",
    "all measurements are in bananas",
    "a rival keeps copying your homework",
    "the soundtrack is played on kazoos",
    "nothing works on Tuesdays",
    "every object remembers its previous owner",
    "the weather has opinions",
    "scores are awarded by a panel of cats",
    "the map redraws itself when unobserved",
    "everything runs on borrowed batteries",
    "a tiny orchestra follows you around",
    "the rules change after every success",
    "all doors lead to the same broom cupboard",
    "gravity is optional but paperwork is not",
    "every failure produces confetti",
    "the narrator keeps spoiling the ending",
    "objects get heavier when complimented",
    "the sun rises twice on weekends",
    "everything is slightly too large for its container",
    "a mysterious benefactor pays in riddles",
    "the floor plan is drawn by a toddler",
    "all alarms sound like polite coughing",
    "the final level is a committee meeting",
]

# Curated palettes: [background, surface, accent, accent2, ink].
# Ink is chosen to stay readable on the background in every palette.
PALETTES = [
    ["#0b1d2a", "#123243", "#2dd4bf", "#f59e0b", "#e6f4f1"],
    ["#f7f0dd", "#fffaf0", "#b45309", "#0f766e", "#2b2118"],
    ["#221133", "#33194d", "#f472b6", "#facc15", "#f5eefc"],
    ["#10251a", "#1b3a2a", "#a3e635", "#fbbf24", "#ecfdf5"],
    ["#fff1e6", "#ffffff", "#e4572e", "#177e89", "#33231c"],
    ["#10101e", "#1c1c33", "#38bdf8", "#fb7185", "#eef2ff"],
    ["#e8f6f0", "#ffffff", "#0d9488", "#f59e0b", "#12332b"],
    ["#f3e5cf", "#fff8ea", "#c2410c", "#0369a1", "#3a2a1a"],
    ["#2a0a2e", "#3f1245", "#e879f9", "#22d3ee", "#fdf4ff"],
    ["#161a1d", "#22282d", "#a3e635", "#38bdf8", "#f2f5f7"],
    ["#2b1215", "#421d22", "#fb7185", "#fbbf24", "#fff1f2"],
    ["#e6f2f8", "#ffffff", "#0284c7", "#db2777", "#0c2d3d"],
]

_HERO_NAMES = [
    "Captain Brine", "Professor Wobble", "Inspector Fern", "Madame Orbit",
    "Sergeant Sprocket", "Doctor Lullaby", "Baron von Biscuit", "Agent Marigold",
    "Chief Tumbleweed", "Sister Static", "Admiral Puddle", "Wizard Ledger",
    "Pilot Nocturne", "Keeper Ember", "Judge Confetti", "Scout Meridian",
]

_UNIT_NAMES = [
    "bananas", "moonbeams", "buttons", "marbles", "teaspoons", "fireflies",
    "postcards", "acorns", "bubbles", "paperclips", "starlight", "dumplings",
]

_SMALL_WORDS = {"a", "an", "and", "of", "the", "to"}


@dataclass
class Idea:
    """One incubated idea. ``seed`` records what generated it ("" if built
    by hand); the other nine fields are the contract fields."""

    id: str
    title: str
    pitch: str
    domain: str
    mechanic: str
    twist: str
    family: str
    palette: list = field(default_factory=list)
    params: dict = field(default_factory=dict)
    seed: str = ""


class _SplitMix64:
    """Tiny deterministic PRNG; identical stream on every platform/version."""

    _MASK = (1 << 64) - 1

    def __init__(self, state: int) -> None:
        self._state = state & self._MASK

    def next_u64(self) -> int:
        self._state = (self._state + 0x9E3779B97F4A7C15) & self._MASK
        z = self._state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & self._MASK
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & self._MASK
        return z ^ (z >> 31)

    def randbelow(self, n: int) -> int:
        return self.next_u64() % n

    def randint(self, lo: int, hi: int) -> int:
        return lo + self.randbelow(hi - lo + 1)

    def choice(self, seq):
        return seq[self.randbelow(len(seq))]

    def random(self) -> float:
        return self.next_u64() / float(1 << 64)


def _titleize(phrase: str) -> str:
    words = []
    for i, word in enumerate(phrase.split(" ")):
        parts = word.split("-")
        titled = "-".join(
            part if (part in _SMALL_WORDS and i > 0) else part[:1].upper() + part[1:]
            for part in parts
        )
        words.append(titled)
    return " ".join(words)


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    if len(slug) > 48:
        slug = slug[:48].rsplit("-", 1)[0].strip("-")
    return slug or "idea"


def generate_idea(seed: str | None = None) -> Idea:
    """Deterministically generate an idea from ``seed``.

    Same seed -> same idea. The default seed is today's ISO date, so a
    daily hatch gets one idea per day. The id is a title slug plus a short
    hash of the seed, so distinct seeds get distinct, filesystem-safe ids
    even when they land on the same domain/mechanic/twist combination.
    """
    if seed is None:
        seed = date.today().isoformat()
    seed = str(seed)
    digest = hashlib.sha256(seed.encode("utf-8")).digest()
    rng = _SplitMix64(int.from_bytes(digest[:8], "big"))

    domain = rng.choice(DOMAINS)
    mechanic = rng.choice(MECHANICS)
    twist = rng.choice(TWISTS)
    family = MECHANIC_FAMILY[mechanic]
    palette = list(rng.choice(PALETTES))

    hero = rng.choice(_HERO_NAMES)
    params = {
        "rng_seed": rng.randint(1, 2**31 - 1),
        "speed": rng.randint(1, 5),
        "target_score": rng.choice([8, 10, 12, 15, 20]),
        "entity_count": rng.randint(6, 14),
        "particle_count": rng.randint(60, 220),
        "row_count": rng.randint(10, 18),
        "gravity": round(0.5 + rng.random() * 1.5, 2),
        "tempo": rng.randint(60, 160),
        "threshold": rng.randint(20, 70),
        "grid_size": rng.choice([8, 10, 12, 16]),
        "hero": hero,
        "unit": rng.choice(_UNIT_NAMES),
    }

    mechanic_title = _titleize(mechanic)
    domain_title = _titleize(domain)
    title_template = rng.randbelow(3)
    if title_template == 0:
        title = f"{mechanic_title} of the {domain_title}"
    elif title_template == 1:
        title = f"The {domain_title} {mechanic_title}"
    else:
        title = f"{hero}'s {mechanic_title}"

    article = "an" if mechanic[:1].lower() in "aeiou" else "a"
    pitch = (
        f"A {family.replace('-', ' ')} about {domain}, built around "
        f"{article} {mechanic}, except {twist}."
    )
    idea_id = f"{_slugify(title)}-{digest.hex()[:8]}"

    return Idea(
        id=idea_id,
        title=title,
        pitch=pitch,
        domain=domain,
        mechanic=mechanic,
        twist=twist,
        family=family,
        palette=palette,
        params=params,
        seed=seed,
    )
