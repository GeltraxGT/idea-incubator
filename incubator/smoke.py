"""Smoke tests for a generated prototype directory.

Checks files, idea.json shape, HTML structure, absence of external URLs,
and — for real — executes the prototype's ``window.__selfTest`` with node
when node is available (script extracted, window/document/canvas stubbed
minimally in a harness). If node is missing the self-test check is
reported not-ok with detail "node unavailable" and ``runner`` is
``"static"``. A pass is never faked.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from .ideas import FAMILIES

_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
_SCRIPT_RE = re.compile(r"<script[^>]*>(.*?)</script>", re.IGNORECASE | re.DOTALL)
_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
_EXTERNAL_PATTERNS = (
    "http://",
    "https://",
    "//cdn",
)
_PROTOCOL_RELATIVE_RE = re.compile(r"""(?:src|href)\s*=\s*["']//""", re.IGNORECASE)

# Minimal browser stubs so the prototype script can initialise headlessly.
# Elements are cached per id; canvas contexts absorb any draw call.
_HARNESS_HEAD = """
const __smokeElements = {};
function __smokeCtx() {
  const store = {};
  return new Proxy(store, {
    get: function (target, prop) {
      if (prop in target) return target[prop];
      if (prop === "measureText") return function () { return { width: 10 }; };
      if (prop === "getImageData") return function () { return { data: [] }; };
      if (typeof prop === "string" && prop.indexOf("create") === 0) {
        return function () { return { addColorStop: function () {} }; };
      }
      return function () { return undefined; };
    },
    set: function (target, prop, value) { target[prop] = value; return true; }
  });
}
function __smokeElement() {
  return {
    style: {}, dataset: {}, children: [],
    classList: {
      add: function () {}, remove: function () {},
      toggle: function () {}, contains: function () { return false; }
    },
    addEventListener: function () {}, removeEventListener: function () {},
    appendChild: function (child) { this.children.push(child); return child; },
    querySelector: function () { return __smokeElement(); },
    querySelectorAll: function () { return []; },
    getContext: function () { return __smokeCtx(); },
    getBoundingClientRect: function () {
      return { left: 0, top: 0, width: 640, height: 400 };
    },
    setAttribute: function () {}, getAttribute: function () { return null; },
    focus: function () {}, click: function () {},
    width: 640, height: 400, value: "", textContent: "", innerHTML: "",
    disabled: false
  };
}
globalThis.window = globalThis;
globalThis.document = {
  getElementById: function (id) {
    if (!__smokeElements[id]) __smokeElements[id] = __smokeElement();
    return __smokeElements[id];
  },
  querySelector: function () { return __smokeElement(); },
  querySelectorAll: function () { return []; },
  createElement: function () { return __smokeElement(); },
  addEventListener: function () {}, removeEventListener: function () {},
  body: __smokeElement(), documentElement: __smokeElement()
};
globalThis.requestAnimationFrame = function () { return 1; };
globalThis.cancelAnimationFrame = function () {};
globalThis.localStorage = {
  getItem: function () { return null; },
  setItem: function () {}, removeItem: function () {}
};
globalThis.navigator = {
  userAgent: "idea-incubator-smoke",
  clipboard: { writeText: function () { return Promise.resolve(); } }
};
globalThis.location = { href: "about:blank", search: "" };
globalThis.devicePixelRatio = 1;
globalThis.innerWidth = 1024;
globalThis.innerHeight = 768;
globalThis.addEventListener = function () {};
globalThis.removeEventListener = function () {};
"""

_HARNESS_TAIL = """
;(function __smokeRun() {
  function report(ok, detail) {
    console.log(JSON.stringify({ ok: ok, detail: detail }));
    process.exit(ok ? 0 : 3);
  }
  if (typeof window.__selfTest !== "function") {
    report(false, "window.__selfTest is not defined");
  }
  let result;
  try {
    result = window.__selfTest();
  } catch (err) {
    report(false, "self-test threw: " + String((err && err.stack) || err));
  }
  if (result === true) report(true, "self-test returned true");
  report(false, "self-test returned " + String(result));
})();
"""


def _check(name: str, ok: bool, detail: str) -> dict:
    return {"name": name, "ok": bool(ok), "detail": detail}


def _validate_record(record, proto_dir: Path) -> list:
    problems = []
    if not isinstance(record, dict):
        return ["idea.json is not a JSON object"]
    for field_name in ("id", "title", "pitch", "domain", "mechanic", "twist"):
        value = record.get(field_name)
        if not isinstance(value, str) or not value.strip():
            problems.append(f"{field_name} missing or not a non-empty string")
    if isinstance(record.get("id"), str) and record["id"] != proto_dir.name:
        problems.append(
            f"id {record['id']!r} does not match directory {proto_dir.name!r}"
        )
    if record.get("family") not in FAMILIES:
        problems.append(f"family {record.get('family')!r} is not a known family")
    palette = record.get("palette")
    if (
        not isinstance(palette, list)
        or len(palette) < 3
        or not all(isinstance(c, str) and _HEX_RE.match(c) for c in palette)
    ):
        problems.append("palette is not a list of at least 3 hex colours")
    if not isinstance(record.get("params"), dict):
        problems.append("params missing or not an object")
    if "hatched" not in record or not (
        record["hatched"] is None or isinstance(record["hatched"], str)
    ):
        problems.append("hatched missing or not a date string / null")
    if not isinstance(record.get("seed"), str):
        problems.append("seed missing or not a string")
    return problems


def _run_self_test(html_text: str, node: str) -> dict:
    scripts = _SCRIPT_RE.findall(html_text)
    if not scripts or not any(script.strip() for script in scripts):
        return _check("self_test", False, "no script found to execute")
    harness = _HARNESS_HEAD + "\n" + "\n".join(scripts) + "\n" + _HARNESS_TAIL
    with tempfile.TemporaryDirectory(prefix="incubator-smoke-") as tmp:
        harness_path = Path(tmp) / "harness.js"
        harness_path.write_text(harness, encoding="utf-8")
        try:
            proc = subprocess.run(
                [node, str(harness_path)],
                capture_output=True,
                text=True,
                timeout=10,
            )
        except subprocess.TimeoutExpired:
            return _check("self_test", False, "self-test timed out after 10s")
        except OSError as exc:
            return _check("self_test", False, f"could not run node: {exc}")
    output = (proc.stdout or "").strip().splitlines()
    if output:
        try:
            verdict = json.loads(output[-1])
            detail = str(verdict.get("detail", ""))[:500]
            return _check("self_test", verdict.get("ok") is True, detail)
        except (ValueError, AttributeError):
            pass
    detail = ((proc.stderr or "") + (proc.stdout or "")).strip()[:500]
    return _check(
        "self_test",
        False,
        f"node exited {proc.returncode}: {detail or 'no output'}",
    )


def smoke_test(proto_dir) -> dict:
    """Run all smoke checks against a prototype directory.

    Returns ``{ok, checks: [{name, ok, detail}], idea_id, runner}`` where
    ``runner`` is ``"node"`` if the self-test was executed with node and
    ``"static"`` if node was unavailable. ``ok`` is true only if every
    check passed.
    """
    proto_dir = Path(proto_dir)
    node = shutil.which("node")
    runner = "node" if node else "static"
    checks = []

    index_path = proto_dir / "index.html"
    record_path = proto_dir / "idea.json"
    missing = [
        name
        for name, path in (("index.html", index_path), ("idea.json", record_path))
        if not path.is_file() or path.stat().st_size == 0
    ]
    checks.append(
        _check(
            "files_exist",
            not missing,
            "index.html and idea.json present"
            if not missing
            else f"missing or empty: {', '.join(missing)}",
        )
    )

    record = None
    record_problems = ["idea.json missing"]
    if record_path.is_file():
        try:
            record = json.loads(record_path.read_text(encoding="utf-8"))
            record_problems = _validate_record(record, proto_dir)
        except (ValueError, UnicodeDecodeError) as exc:
            record_problems = [f"idea.json is not valid JSON: {exc}"]
    checks.append(
        _check(
            "idea_json_valid",
            not record_problems,
            "idea.json matches the contract fields"
            if not record_problems
            else "; ".join(record_problems),
        )
    )
    idea_id = (
        record["id"]
        if isinstance(record, dict) and isinstance(record.get("id"), str)
        else proto_dir.name
    )

    html_text = ""
    if index_path.is_file():
        html_text = index_path.read_text(encoding="utf-8", errors="replace")
    title_match = _TITLE_RE.search(html_text)
    structure_problems = []
    if not title_match or not title_match.group(1).strip():
        structure_problems.append("no non-empty <title>")
    if not re.search(r"<(main|canvas)[\s>]", html_text, re.IGNORECASE):
        structure_problems.append("no <main> or <canvas>")
    if not _SCRIPT_RE.search(html_text):
        structure_problems.append("no <script>")
    checks.append(
        _check(
            "html_structure",
            not structure_problems,
            "title, main/canvas and script present"
            if not structure_problems
            else "; ".join(structure_problems),
        )
    )

    lowered = html_text.lower()
    external = [pattern for pattern in _EXTERNAL_PATTERNS if pattern in lowered]
    if _PROTOCOL_RELATIVE_RE.search(html_text):
        external.append("protocol-relative src/href")
    checks.append(
        _check(
            "no_external_urls",
            bool(html_text) and not external,
            "no external resources referenced"
            if html_text and not external
            else (
                f"external references found: {', '.join(external)}"
                if external
                else "index.html missing, cannot verify"
            ),
        )
    )

    if node:
        checks.append(_run_self_test(html_text, node))
    else:
        checks.append(_check("self_test", False, "node unavailable"))

    return {
        "ok": bool(checks) and all(check["ok"] for check in checks),
        "checks": checks,
        "idea_id": idea_id,
        "runner": runner,
    }
