"""Command-line interface for Idea Incubator (Slice C).

Usage:
    python3 -m incubator hatch [--date YYYY-MM-DD] [--seed STR]
                               [--out DIR]          (default: prototypes)
    python3 -m incubator gallery [--out DIR]        (default: prototypes)

``bin/incubator`` is a thin wrapper around the same entry point; the
canonical invocation is ``python3 -m incubator`` (the wrapper's exec bit
may not survive every distribution path).

Exit codes (binding, see CONTRACT.md):
    0  success
    2  already hatched for that seed, or smoke test failed
       (on smoke failure the generated directory is removed and the
       gallery index is left untouched)
    1  usage or I/O error

The Slice A/B modules (``incubator.ideas``, ``incubator.prototypes``,
``incubator.smoke``, ``incubator.gallery``) are imported lazily, inside
the command handlers, so ``--help`` and usage errors work even before
those modules exist, and so tests can stub them via ``sys.modules``.
"""

from __future__ import annotations

import argparse
import datetime
import importlib
import json
import shutil
import sys
from pathlib import Path

EXIT_OK = 0
EXIT_USAGE = 1
EXIT_ALREADY_OR_SMOKE_FAILED = 2

DEFAULT_OUT = "prototypes"


class _UsageError(Exception):
    """Raised instead of argparse's default exit(2) on a usage error."""


class _Parser(argparse.ArgumentParser):
    """ArgumentParser that reports usage errors as _UsageError.

    argparse normally exits with status 2, but this CLI reserves 2 for
    "already hatched / smoke failed" and maps usage errors to 1.
    """

    def error(self, message):  # noqa: D102 - argparse hook
        raise _UsageError(message)


def _today_utc() -> str:
    """Today's date in UTC as an ISO ``YYYY-MM-DD`` string (real dates only)."""
    return datetime.datetime.now(datetime.timezone.utc).date().isoformat()


def _valid_date(value: str) -> str:
    """argparse type for --date: a real calendar date in YYYY-MM-DD form."""
    try:
        parsed = datetime.date.fromisoformat(value)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"invalid date {value!r}: expected YYYY-MM-DD"
        ) from None
    # fromisoformat on newer Pythons also accepts e.g. YYYYMMDD; the
    # contract spells the format out, so require the dashed form.
    if parsed.isoformat() != value:
        raise argparse.ArgumentTypeError(
            f"invalid date {value!r}: expected YYYY-MM-DD"
        )
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="incubator",
        description=(
            "Idea Incubator: invent one crazy micro-project per run, "
            "prototype it, smoke-test it, and add it to the gallery. "
            "Programmatic generation — template-bounded prototypes, "
            "real smoke tests."
        ),
        epilog=(
            "Run as `python3 -m incubator ...` (or bin/incubator). "
            "Exit codes: 0 ok, 2 already hatched / smoke failed, "
            "1 usage or I/O error."
        ),
    )
    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")

    hatch = subparsers.add_parser(
        "hatch",
        help="generate, prototype and smoke-test one idea",
        description=(
            "Hatch one idea. The seed is --seed if given, else --date, "
            "else today's date (UTC). On smoke failure the generated "
            "directory is removed and the exit code is 2."
        ),
    )
    hatch.add_argument(
        "--date",
        type=_valid_date,
        default=None,
        metavar="YYYY-MM-DD",
        help="hatch date; also the seed unless --seed is given "
        "(default: today, UTC)",
    )
    hatch.add_argument(
        "--seed",
        default=None,
        metavar="STR",
        help="explicit seed string (overrides --date as the seed)",
    )
    hatch.add_argument(
        "--out",
        default=DEFAULT_OUT,
        metavar="DIR",
        help=f"prototypes directory (default: {DEFAULT_OUT})",
    )

    gallery = subparsers.add_parser(
        "gallery",
        help="rebuild the gallery index",
        description="Rebuild <out>/index.json from the prototypes on disk.",
    )
    gallery.add_argument(
        "--out",
        default=DEFAULT_OUT,
        metavar="DIR",
        help=f"prototypes directory (default: {DEFAULT_OUT})",
    )
    return parser


def _field(idea, name, default=None):
    """Read a field from an Idea object (attribute or mapping)."""
    if isinstance(idea, dict):
        return idea.get(name, default)
    return getattr(idea, name, default)


def _load(module_name: str):
    """Import a sibling Slice A/B module, honouring sys.modules stubs."""
    return importlib.import_module(module_name)


def _ensure_out_dir(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)


def _stamp_idea_json(proto_dir: Path, *, hatched: str, seed: str) -> None:
    """Record hatched date + seed in idea.json, preserving other fields."""
    idea_json = proto_dir / "idea.json"
    data = json.loads(idea_json.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{idea_json} does not contain a JSON object")
    data["hatched"] = hatched
    data["seed"] = seed
    idea_json.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _remove_dir(path: Path) -> None:
    shutil.rmtree(path, ignore_errors=True)


def _cmd_hatch(args) -> int:
    hatched = args.date or _today_utc()
    seed = args.seed or args.date or hatched
    out = Path(args.out)

    try:
        ideas = _load("incubator.ideas")
        idea = ideas.generate_idea(seed)
    except Exception as exc:  # missing/broken Slice A module, bad seed, ...
        print(f"error: could not generate idea for seed {seed!r}: {exc}",
              file=sys.stderr)
        return EXIT_USAGE

    idea_id = _field(idea, "id")
    if not idea_id:
        print("error: generated idea has no id", file=sys.stderr)
        return EXIT_USAGE

    proto_dir = out / str(idea_id)
    if proto_dir.exists():
        print(f"Already hatched: {idea_id} ({proto_dir}) — seed {seed!r} "
              "was already incubated; nothing to do.")
        return EXIT_ALREADY_OR_SMOKE_FAILED

    try:
        _ensure_out_dir(out)
        prototypes = _load("incubator.prototypes")
        generated = prototypes.generate_prototype(idea, out)
        if generated is not None:
            proto_dir = Path(generated)
        _stamp_idea_json(proto_dir, hatched=hatched, seed=seed)
    except Exception as exc:
        # Do not leave a half-written prototype behind.
        if proto_dir.exists():
            _remove_dir(proto_dir)
        print(f"error: could not generate prototype {idea_id}: {exc}",
              file=sys.stderr)
        return EXIT_USAGE

    try:
        smoke = _load("incubator.smoke")
        result = smoke.smoke_test(proto_dir)
    except Exception as exc:
        _remove_dir(proto_dir)
        print(f"Smoke test failed for {idea_id}: {exc}", file=sys.stderr)
        print(f"Removed {proto_dir}; gallery index unchanged.",
              file=sys.stderr)
        return EXIT_ALREADY_OR_SMOKE_FAILED

    if not isinstance(result, dict) or not result.get("ok"):
        _remove_dir(proto_dir)
        print(f"Smoke test failed for {idea_id}:", file=sys.stderr)
        checks = result.get("checks") if isinstance(result, dict) else None
        failed = [c for c in checks or []
                  if isinstance(c, dict) and not c.get("ok")]
        for check in failed:
            detail = check.get("detail")
            line = f"  - {check.get('name', 'check')}: FAILED"
            if detail:
                line += f" ({detail})"
            print(line, file=sys.stderr)
        if not failed:
            print(f"  - smoke_test returned {result!r}", file=sys.stderr)
        print(f"Removed {proto_dir}; gallery index unchanged.",
              file=sys.stderr)
        return EXIT_ALREADY_OR_SMOKE_FAILED

    try:
        gallery = _load("incubator.gallery")
        gallery.build_index(out)
    except Exception as exc:
        print(f"error: prototype {idea_id} hatched at {proto_dir} but "
              f"gallery index rebuild failed: {exc}", file=sys.stderr)
        return EXIT_USAGE

    print(f"Hatched: {_field(idea, 'title', idea_id)}")
    pitch = _field(idea, "pitch")
    if pitch:
        print(f"  {pitch}")
    print(f"  family: {_field(idea, 'family', 'unknown')}")
    domain = _field(idea, "domain")
    mechanic = _field(idea, "mechanic")
    twist = _field(idea, "twist")
    flavour = " × ".join(str(x) for x in (domain, mechanic, twist) if x)
    if flavour:
        print(f"  {flavour}")
    print(f"  seed: {seed}  hatched: {hatched}")
    print(f"  path: {proto_dir}")
    return EXIT_OK


def _cmd_gallery(args) -> int:
    out = Path(args.out)
    try:
        _ensure_out_dir(out)
        gallery = _load("incubator.gallery")
        index = gallery.build_index(out)
    except Exception as exc:
        print(f"error: could not build gallery index in {out}: {exc}",
              file=sys.stderr)
        return EXIT_USAGE

    count = None
    if isinstance(index, dict):
        if isinstance(index.get("count"), int):
            count = index["count"]
        elif isinstance(index.get("prototypes"), list):
            count = len(index["prototypes"])
    if count is None:
        print(f"Gallery index rebuilt: {out / 'index.json'}")
    else:
        noun = "prototype" if count == 1 else "prototypes"
        print(f"Gallery index rebuilt: {count} {noun} "
              f"({out / 'index.json'})")
    return EXIT_OK


def main(argv=None) -> int:
    """CLI entry point. Returns the process exit code (see module docstring)."""
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except _UsageError as exc:
        parser.print_usage(sys.stderr)
        print(f"{parser.prog}: error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except SystemExit as exc:
        # argparse --help (and any other argparse exit): map its codes
        # onto ours — help stays 0, anything else is a usage error.
        return EXIT_OK if exc.code == 0 else EXIT_USAGE

    if args.command == "hatch":
        return _cmd_hatch(args)
    if args.command == "gallery":
        return _cmd_gallery(args)

    parser.print_usage(sys.stderr)
    print(f"{parser.prog}: error: a subcommand is required "
          "(hatch or gallery)", file=sys.stderr)
    return EXIT_USAGE


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
