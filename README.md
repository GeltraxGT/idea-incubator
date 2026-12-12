# Idea Incubator

**Crazy Concepts series (GeltraxGT).** An agent that invents one crazy
micro-project per run, prototypes it as a small playable page, smoke-tests
it for real, and commits it to a growing gallery. A GitHub Actions workflow
hatches a new prototype every day — the repo builds itself, one honest
micro-project at a time.

**Live gallery:** https://geltraxgt.github.io/idea-incubator/

![The gallery](docs/screenshots/gallery.png)

![Filtering the gallery and opening a prototype](docs/screenshots/gallery.gif)

> Programmatic generation — template-bounded prototypes, real smoke tests.
> No LLM is required or called. Real dates only: nothing is backdated.

## How hatching works

1. **Invent.** An idea is a combination of a *domain* × a *mechanic* × a
   *twist*, drawn deterministically from curated lists (28 × 28 × 28 =
   21,952 combinations). The seed defaults to the ISO date, so the same
   day always invents the same idea — and tomorrow invents a different one.
   Example: *pirate weather forecasters × falling-object catcher × the
   narrator keeps spoiling the ending.*
2. **Prototype.** The mechanic determines a family — `mini-game`,
   `visual-toy`, `data-tool` or `text-toy` — and a template strategy
   generates a standalone `index.html` (no external resources) parameterised
   by the idea's title, palette and flavour text, plus an `idea.json` card.
   Prototypes are genuinely interactive: catchers, reflex duels, particle
   constellations, budget explorers, haiku forges.
3. **Smoke-test.** Every prototype ships a `window.__selfTest()` that checks
   its core logic. The smoke harness verifies files exist, `idea.json`
   matches the contract, the HTML has no external URLs, and executes the
   self-test for real (via `node` when available). A failed smoke test
   means the prototype is **not** added to the gallery — never a faked pass.
4. **Commit.** On success the prototype lands in `prototypes/<id>/` and the
   gallery index is rebuilt. The daily workflow
   (`.github/workflows/hatch.yml`, 06:17 UTC) does exactly this and commits
   as `github-actions[bot]` with the real date. Already hatched today?
   Green no-op.

## Seed gallery

Six prototypes hatched via the CLI on 2026-12-12, across all four
families, each smoke-tested before it was allowed in:

| Prototype | Family | Seed |
| --- | --- | --- |
| Captain Brine's Reflex Duel | mini-game | `seed-eta` |
| The Pirate Weather Forecasters Falling-Object Catcher | mini-game | `seed-zeta` |
| Chief Tumbleweed's Generative Particle Constellation | visual-toy | `seed-iota` |
| Inspector Fern's Orbiting Glyph Garden | visual-toy | `seed-beta` |
| The Crystal Cave Cartographers Budget Breakdown Explorer | data-tool | `seed-epsilon` |
| The Interdimensional Customs Officers Acronym Inventor | text-toy | `2026-12-12` |

![A hatched mini-game](docs/screenshots/prototype.png)

## Run it yourself

```bash
git clone https://github.com/GeltraxGT/idea-incubator.git
cd idea-incubator

python3 -m incubator hatch                 # hatch today's idea
python3 -m incubator hatch --seed my-seed  # hatch a specific seed
python3 -m incubator gallery               # rebuild the gallery index

python3 -m http.server 8000                # then open http://127.0.0.1:8000/
```

Exit codes: `0` hatched, `2` smoke test failed or already hatched for that
seed, `1` usage/IO error. `bin/incubator` is a convenience wrapper for the
same CLI. Tests: `python3 -m unittest discover -s tests` (62 tests).

## Honest limits

- **Template-bounded.** Ideas are combinatorial and prototypes come from
  four family templates. The flavour is endless; the underlying mechanics
  repeat with new parameters. This is a toy factory, not general code
  synthesis.
- **No LLM.** Nothing here calls a model. Titles and pitches are assembled
  from the domain/mechanic/twist lists, which is exactly as smart as it
  sounds — and occasionally funnier for it.
- **Smoke tests check logic, not fun.** A prototype that passes
  `__selfTest()` works; whether it's *good* is for the gallery visitor to
  judge. Winners can be picked and grown into real projects by hand.
- **One per day, honestly dated.** The daily hatch uses the real UTC date
  as its seed. The gallery's history is the repo's real history.

## What it could become

- **Winner promotion:** a "grow this" flow that scaffolds a winning
  prototype into its own repo (Agent Factory-style) with tests and CI.
- **More families:** audio toys, physics sandboxes, generative typography —
  each a new template strategy behind the same contract.
- **LLM flavour (opt-in):** bring-your-own-key generation of titles/pitches
  or prototype code, clearly labelled, smoke tests still mandatory.
- **Seasonal lists:** domains/mechanics/twists that rotate with the
  calendar, so December hatches feel different from June ones.
- **Gallery curation:** favourites, family seasons, and a "prototype of the
  month" picked from real play counts.

## The Crazy Concepts series

Real working demos, honestly labelled: Ask My Repos and Commit
Archaeologist (RAG), CI Healer (self-healing CI agent), Paper-to-Playable
(paper → interactive demo), Agent Swarm Theatre (watch multi-agent builds,
mistakes and fixes included), Agent Arena, Agent Factory, Decision Memory,
Repo Pet — and this incubator, hatching daily.

MIT licensed. See `CONTRACT.md` for the binding build contract.
