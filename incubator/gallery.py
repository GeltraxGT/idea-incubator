"""Gallery index builder for Idea Incubator (Slice B).

``build_index(prototypes_dir)`` scans the immediate subdirectories of
``prototypes_dir`` for ``idea.json`` records (written by Slice A's
prototype generator and stamped with a real ``hatched`` date by Slice
C's CLI), and writes ``<prototypes_dir>/index.json`` in the contract
shape::

    {
      "generated_from": "prototypes/",
      "count": <int>,
      "prototypes": [
        {"id", "title", "pitch", "family", "domain", "mechanic",
         "twist", "hatched" (ISO date or null), "path": "<id>/"},
        ...
      ]
    }

Entries are sorted newest first: ``hatched`` date descending, entries
with no recorded hatch date last, ties broken by ``id`` ascending.

Tolerance is honest, never inventive: a prototype directory whose
``idea.json`` is missing fields, holds non-string values, records an
invalid hatch date, or is not parseable JSON at all still appears in
the index with the unknown fields as ``null`` (and ``id`` taken from
the directory name) instead of crashing the build or being silently
dropped. Directories without an ``idea.json`` are not prototypes and
are ignored, as are plain files. ``path`` is the directory's real
relative location (``"<dirname>/"``), which equals ``"<id>/"`` for
every prototype the CLI hatches, so the gallery UI can always link
``../prototypes/<path>`` and land on the page that exists.

Programmatic generation — template-bounded prototypes, real smoke
tests. No LLM required or called.
"""

from __future__ import annotations

import datetime
import json
from pathlib import Path

GENERATED_FROM = "prototypes/"

# Contract fields copied from idea.json, in index order.
_TEXT_FIELDS = ("title", "pitch", "family", "domain", "mechanic", "twist")


def _text_or_none(value):
    """A non-empty string field, or None when missing/not text."""
    if isinstance(value, str) and value.strip():
        return value
    return None


def _hatched_or_none(value):
    """A real ISO ``YYYY-MM-DD`` hatch date, or None.

    Anything else — missing, null (not yet stamped by the CLI), a
    non-string, or a string that is not a real calendar date in dashed
    form — is honestly reported as no recorded hatch date.
    """
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.date.fromisoformat(value)
    except ValueError:
        return None
    if parsed.isoformat() != value:
        return None
    return value


def _entry(proto_dir: Path) -> dict:
    """One index entry for a prototype directory holding an idea.json."""
    try:
        data = json.loads((proto_dir / "idea.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = None
    if not isinstance(data, dict):
        data = {}

    entry = {"id": _text_or_none(data.get("id")) or proto_dir.name}
    for field in _TEXT_FIELDS:
        entry[field] = _text_or_none(data.get(field))
    entry["hatched"] = _hatched_or_none(data.get("hatched"))
    entry["path"] = f"{proto_dir.name}/"
    return entry


def _sort_key(entry: dict):
    """Newest first: hatched desc, undated last, then id ascending."""
    hatched = entry["hatched"]
    ordinal = (
        datetime.date.fromisoformat(hatched).toordinal() if hatched else 0
    )
    return (hatched is None, -ordinal, entry["id"])


def build_index(prototypes_dir) -> dict:
    """Rebuild ``<prototypes_dir>/index.json`` and return the index dict.

    ``prototypes_dir`` may be a ``str`` or ``Path`` (the CLI passes a
    ``Path``). A missing directory is created and yields an empty
    index, so ``incubator gallery`` works on a fresh checkout.
    """
    root = Path(prototypes_dir)
    root.mkdir(parents=True, exist_ok=True)

    entries = [
        _entry(child)
        for child in sorted(root.iterdir(), key=lambda p: p.name)
        if child.is_dir() and (child / "idea.json").is_file()
    ]
    entries.sort(key=_sort_key)

    index = {
        "generated_from": GENERATED_FROM,
        "count": len(entries),
        "prototypes": entries,
    }
    (root / "index.json").write_text(
        json.dumps(index, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return index
