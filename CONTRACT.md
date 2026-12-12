# Idea Incubator — binding contract

Crazy Concepts series (GeltraxGT). An agent invents one crazy micro-project
per run, prototypes it as a small working demo, smoke-tests it for real, and
commits it to a growing playable gallery. Programmatic generation,
template-bounded — labelled honestly everywhere. No LLM required or called.
Real dates only: no backdating, ever.

## Idea generation (`incubator/ideas.py`, Slice A)
- Combinatorial: DOMAIN x MECHANIC x TWIST, from curated lists (>=24 domains,
  >=24 mechanics, >=24 twists).
- `generate_idea(seed: str) -> Idea` deterministic: same seed -> same idea.
  Seed default is the ISO date. Different seeds should usually differ.
- `Idea` fields: `id` (slug, seed-derived, filesystem-safe), `title`, `pitch`
  (one sentence), `domain`, `mechanic`, `twist`, `family`, `palette`
  (list of hex colours), `params` (dict of numbers/names the prototype uses).
- `family` one of: `mini-game`, `visual-toy`, `data-tool`, `text-toy`.
  Mechanic determines family (mapping in code).

## Prototype generation (`incubator/prototypes.py`, Slice A)
- `generate_prototype(idea, out_dir) -> Path` writes
  `<out_dir>/<idea.id>/index.html` (standalone, no external resources,
  playable in browser) and `<out_dir>/<idea.id>/idea.json`.
- Template strategy per family, parameterised by idea (title, palette,
  params, domain/mechanic/twist flavour text). Prototypes must actually do
  something interactive — no placeholder pages.
- Each prototype's script defines `window.__selfTest = function(){...}`
  returning true only if its core logic works (pure-logic checks).
- Idempotent: regenerating same idea yields byte-identical files.

## Smoke tests (`incubator/smoke.py`, Slice A)
- `smoke_test(proto_dir) -> dict` with keys: `ok` (bool), `checks`
  (list of {name, ok, detail}), `idea_id`.
- Checks at minimum: files exist, idea.json valid + matches contract fields,
  HTML has title/canvas-or-main/script, no external URLs, self-test passes.
  Self-test execution: extract script, run with `node` if available
  (stub window/document minimally); if node missing, report that check as
  skipped-not-ok? No: `ok` reflects executed checks; record `runner` field
  (`node` or `static`). Never fake a pass.

## Gallery (`incubator/gallery.py` + `web/`, Slice B)
- `build_index(prototypes_dir) -> dict` writes `prototypes/index.json`:
  {generated_from: "prototypes/", count, prototypes: [{id,title,pitch,
  family,domain,mechanic,twist,hatched (date or null), path}]} sorted
  newest first (by hatched date, then id).
- `web/index.html` + `web/gallery.css` + `web/gallery.js`: vanilla, no
  external resources, immediate loading state (never blank), designed
  empty/error states, fetches `../prototypes/index.json`, cards with idea
  card info, click opens prototype (link to `../prototypes/<id>/`),
  family filter, honest header label "Programmatic generation —
  template-bounded prototypes, real smoke tests."
- Root `index.html` redirects to `web/`.

## CLI + daily hatch (Slice C)
- `python3 -m incubator hatch [--date YYYY-MM-DD] [--seed STR]
  [--out prototypes]` — generate idea, prototype, smoke-test; on smoke
  failure exit 2 and do not add to gallery index; on success update
  `prototypes/index.json`, print idea card. Exit codes: 0 ok, 2 smoke
  failed / already hatched for that seed, 1 usage/io error.
- `python3 -m incubator gallery [--out prototypes]` — rebuild index, print count.
- `.github/workflows/hatch.yml`: daily cron + workflow_dispatch,
  permissions contents:write, runs hatch for today (UTC), commits new
  prototype as github-actions[bot] with honest message, pushes. No-op
  (green) if already hatched.
- Seed gallery: >=5 real hatched prototypes across >=3 families, each
  smoke-tested, hatched via the CLI (seeds/dates recorded in idea.json).

## Tests
- unittest under `tests/`, run `python3 -m unittest discover -s tests`.
- A: determinism, seed variety, family mapping, prototype generation per
  family (files, no external URLs, idempotent), smoke harness pass+fail.
- B: gallery index build/sort/shape, UI contract (loading state, fetch path,
  no external resources).
- C: CLI hatch/gallery exit codes, already-hatched path, workflow YAML shape.

## Ownership
- A: incubator/ideas.py, prototypes.py, smoke.py, tests/test_ideas.py,
  tests/test_prototypes.py, tests/test_smoke.py
- B: incubator/gallery.py, web/*, index.html, tests/test_gallery.py,
  tests/test_ui_contract.py
- C: incubator/cli.py, incubator/__main__.py, bin/incubator,
  .github/workflows/hatch.yml, prototypes/ seeds, tests/test_cli.py
- Coordinator: repo, contract, PR sequencing/merging, README, screenshots,
  Pages, final verification. `incubator/__init__.py` scaffold-owned.
