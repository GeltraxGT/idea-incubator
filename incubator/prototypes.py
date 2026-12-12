"""Prototype generation: one standalone, playable HTML page per idea.

Programmatic generation, template-bounded: each family (mini-game,
visual-toy, data-tool, text-toy) has a real interactive template that is
parameterised by the idea's title, pitch, domain/mechanic/twist flavour,
palette and params. No external resources; the page works from file://.
Every script defines ``window.__selfTest`` returning true only if its core
pure logic works, so the smoke harness can execute it headlessly.
Regenerating the same idea yields byte-identical files (no timestamps,
no ambient randomness).
"""

from __future__ import annotations

import html
import json
import re
from dataclasses import asdict
from pathlib import Path

from .ideas import FAMILIES, Idea

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
_FALLBACK_PALETTE = ["#10101e", "#1c1c33", "#38bdf8", "#fb7185", "#eef2ff"]


def _palette(idea: Idea) -> list:
    palette = [c for c in (idea.palette or []) if isinstance(c, str) and _HEX_RE.match(c)]
    while len(palette) < 5:
        palette.append(_FALLBACK_PALETTE[len(palette)])
    return palette[:5]


def _js_payload(idea: Idea) -> str:
    """Idea as a JS object literal. json.dumps does the string escaping;
    <, > and & are additionally unicode-escaped so a flavour string can
    never break out of the script element."""
    payload = {
        "id": idea.id,
        "title": idea.title,
        "pitch": idea.pitch,
        "domain": idea.domain,
        "mechanic": idea.mechanic,
        "twist": idea.twist,
        "family": idea.family,
        "palette": _palette(idea),
        "params": idea.params or {},
        "seed": idea.seed,
    }
    text = json.dumps(payload, ensure_ascii=True, sort_keys=True)
    return text.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")


_COMMON_JS = """
var IDEA = __PAYLOAD__;
var P = Object.assign({
  rng_seed: 12345, speed: 3, target_score: 12, entity_count: 10,
  particle_count: 120, row_count: 14, gravity: 1, tempo: 100,
  threshold: 40, grid_size: 12, hero: "Captain Brine", unit: "marbles"
}, IDEA.params || {});
function el(id) { return document.getElementById(id); }
function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
function mulberry32(seed) {
  var a = seed >>> 0;
  return function () {
    a = (a + 0x6D2B79F5) >>> 0;
    var t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
function escHtml(s) {
  return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}
function hexToRgba(hex, alpha) {
  var n = parseInt(hex.slice(1), 16);
  return "rgba(" + ((n >> 16) & 255) + "," + ((n >> 8) & 255) + "," +
    (n & 255) + "," + alpha + ")";
}
""".strip()


def _shell(idea: Idea, body: str, script: str) -> str:
    bg, surface, accent, accent2, ink = _palette(idea)
    title = html.escape(idea.title)
    pitch = html.escape(idea.pitch)
    chips = "".join(
        f'<span class="chip">{html.escape(label)}</span>'
        for label in (idea.family, idea.mechanic, idea.domain)
    )
    flavour = (
        f"<p class=\"flavour\">Domain: <strong>{html.escape(idea.domain)}</strong> · "
        f"Mechanic: <strong>{html.escape(idea.mechanic)}</strong> · "
        f"Twist: <strong>{html.escape(idea.twist)}</strong>.</p>"
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} — Idea Incubator</title>
<style>
:root {{
  --bg: {bg}; --surface: {surface}; --accent: {accent};
  --accent2: {accent2}; --ink: {ink};
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0; background: var(--bg); color: var(--ink);
  font-family: ui-rounded, "Avenir Next", "Segoe UI", system-ui, sans-serif;
  line-height: 1.5;
}}
main {{ max-width: 960px; margin: 0 auto; padding: 28px 20px 48px; }}
.honest {{
  text-transform: uppercase; letter-spacing: 0.14em; font-size: 11px;
  opacity: 0.75; margin: 0 0 8px;
}}
h1 {{ font-size: clamp(28px, 5vw, 44px); line-height: 1.08; margin: 0 0 10px; }}
.pitch {{ font-size: 18px; margin: 0 0 14px; max-width: 68ch; }}
.chips {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 18px; }}
.chip {{
  border: 1px solid var(--accent); color: var(--ink); border-radius: 999px;
  padding: 2px 12px; font-size: 13px;
}}
.stage {{
  background: var(--surface); border: 1px solid var(--accent);
  border-radius: 16px; padding: 18px;
}}
canvas {{
  display: block; width: 100%; height: auto; border-radius: 10px;
  background: var(--bg); touch-action: none;
}}
.controls {{
  display: flex; flex-wrap: wrap; gap: 12px; align-items: end;
  margin-top: 14px;
}}
.controls label {{ display: grid; gap: 4px; font-size: 13px; }}
button, select, input[type="search"], textarea {{
  font: inherit; color: var(--ink); background: var(--bg);
  border: 1px solid var(--accent); border-radius: 8px; padding: 8px 12px;
}}
button {{ cursor: pointer; background: var(--accent); color: var(--bg); font-weight: 700; }}
button.secondary {{ background: var(--bg); color: var(--ink); }}
button:hover, select:hover {{ border-color: var(--accent2); }}
:focus-visible {{ outline: 3px solid var(--accent2); outline-offset: 2px; }}
input[type="range"] {{ accent-color: var(--accent); }}
.hud {{ display: flex; flex-wrap: wrap; gap: 18px; font-size: 16px; margin: 12px 0 0; }}
.hud strong {{ color: var(--accent); font-variant-numeric: tabular-nums; }}
.status {{ min-height: 1.5em; margin: 8px 0 0; }}
.flavour {{ opacity: 0.85; margin: 18px 0 0; }}
table {{ width: 100%; border-collapse: collapse; margin-top: 14px; font-variant-numeric: tabular-nums; }}
th, td {{ text-align: left; padding: 6px 10px; border-bottom: 1px solid var(--accent); }}
textarea {{ width: 100%; min-height: 96px; resize: vertical; }}
.output {{
  white-space: pre-wrap; background: var(--bg); border: 1px dashed var(--accent2);
  border-radius: 10px; padding: 14px; min-height: 96px; font-size: 17px;
}}
</style>
</head>
<body>
<main>
<p class="honest">Idea Incubator · programmatic generation — template-bounded prototype</p>
<h1>{title}</h1>
<p class="pitch">{pitch}</p>
<div class="chips">{chips}</div>
<section class="stage">
{body}
</section>
{flavour}
</main>
<script>
{script}
</script>
</body>
</html>
"""


# ---------------------------------------------------------------- mini-game

_MINI_GAME_BODY = """
<canvas id="game" width="640" height="400" aria-label="Playable catching game canvas"></canvas>
<p class="hud">
  <span>Score <strong id="score">0</strong></span>
  <span>Lives <strong id="lives">3</strong></span>
  <span>Target <strong id="target">0</strong></span>
</p>
<p class="status" id="status" role="status"></p>
<div class="controls">
  <button id="startBtn" type="button">Start</button>
  <button id="pauseBtn" type="button" class="secondary">Pause</button>
  <button id="resetBtn" type="button" class="secondary">Restart</button>
</div>
<p>Catch the glowing orbs with the paddle (mouse, touch, or arrow keys).
Dodge the spiked hazards — catching one, or letting an orb fall, costs a life.
Reach the target score to win.</p>
""".strip()

_MINI_GAME_JS = """
var W = 640, H = 400, PADDLE_Y = 368, PADDLE_H = 12;
function createState() {
  return {
    score: 0, lives: 3, target: P.target_score, speed: P.speed,
    paddleX: W / 2, paddleW: 96, orbs: [], spawnIn: 20,
    over: false, won: false, tick: 0
  };
}
function spawnOrb(state, rng) {
  var hazard = rng() < 0.28;
  var orb = {
    x: 24 + rng() * (W - 48), y: -16, r: hazard ? 13 : 12,
    vy: (1.6 + state.speed * 0.55 + rng() * 1.4) * P.gravity,
    hazard: hazard
  };
  state.orbs.push(orb);
  return orb;
}
function movePaddle(state, x) {
  state.paddleX = clamp(x, state.paddleW / 2, W - state.paddleW / 2);
  return state.paddleX;
}
function stepGame(state, rng) {
  if (state.over) return state;
  state.tick += 1;
  state.spawnIn -= 1;
  if (state.spawnIn <= 0) {
    spawnOrb(state, rng);
    state.spawnIn = Math.max(26, 74 - state.speed * 8);
  }
  var kept = [];
  for (var i = 0; i < state.orbs.length; i++) {
    var orb = state.orbs[i];
    orb.y += orb.vy;
    var caught = orb.y + orb.r >= PADDLE_Y && orb.y - orb.r <= PADDLE_Y + PADDLE_H &&
      Math.abs(orb.x - state.paddleX) <= state.paddleW / 2 + orb.r * 0.4;
    if (caught) {
      if (orb.hazard) state.lives -= 1; else state.score += 1;
      continue;
    }
    if (orb.y - orb.r > H) {
      if (!orb.hazard) state.lives -= 1;
      continue;
    }
    kept.push(orb);
  }
  state.orbs = kept;
  if (state.score >= state.target) { state.won = true; state.over = true; }
  if (state.lives <= 0) { state.lives = 0; state.over = true; }
  return state;
}
window.__selfTest = function () {
  var rng = mulberry32(P.rng_seed);
  var s = createState();
  s.spawnIn = 100000;
  s.orbs.push({ x: s.paddleX, y: PADDLE_Y - 8, r: 12, vy: 4, hazard: false });
  stepGame(s, rng);
  if (s.score !== 1) return false;
  s.orbs.push({ x: s.paddleX, y: PADDLE_Y - 8, r: 13, vy: 4, hazard: true });
  stepGame(s, rng);
  if (s.lives !== 2) return false;
  s.score = s.target - 1;
  s.orbs.push({ x: s.paddleX, y: PADDLE_Y - 8, r: 12, vy: 4, hazard: false });
  stepGame(s, rng);
  if (!s.won || !s.over) return false;
  var a = createState(), b = createState();
  var firstA = spawnOrb(a, mulberry32(99)).x;
  var firstB = spawnOrb(b, mulberry32(99)).x;
  if (firstA !== firstB) return false;
  if (movePaddle(s, -500) !== s.paddleW / 2) return false;
  if (movePaddle(s, 5000) !== W - s.paddleW / 2) return false;
  return true;
};
(function initGame() {
  var canvas = el("game");
  if (!canvas || !canvas.getContext) return;
  var ctx = canvas.getContext("2d");
  var rng = mulberry32(P.rng_seed);
  var state = createState();
  var running = false, keys = {};
  el("target").textContent = String(state.target);
  function status(msg) { el("status").textContent = msg; }
  function syncHud() {
    el("score").textContent = String(state.score);
    el("lives").textContent = String(state.lives);
    el("target").textContent = String(state.target);
  }
  function draw() {
    ctx.fillStyle = IDEA.palette[0];
    ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = hexToRgba(IDEA.palette[2], 0.12);
    for (var gx = 0; gx < W; gx += 64) ctx.fillRect(gx, 0, 1, H);
    state.orbs.forEach(function (orb) {
      ctx.beginPath();
      ctx.fillStyle = orb.hazard ? IDEA.palette[3] : IDEA.palette[2];
      ctx.arc(orb.x, orb.y, orb.r, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = IDEA.palette[0];
      ctx.font = "bold 14px sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(orb.hazard ? "!" : "+", orb.x, orb.y + 5);
    });
    ctx.fillStyle = IDEA.palette[4];
    ctx.fillRect(state.paddleX - state.paddleW / 2, PADDLE_Y, state.paddleW, PADDLE_H);
    ctx.fillStyle = IDEA.palette[2];
    ctx.fillRect(state.paddleX - state.paddleW / 2, PADDLE_Y, state.paddleW, 4);
    if (!running) {
      ctx.fillStyle = hexToRgba(IDEA.palette[0], 0.55);
      ctx.fillRect(0, 0, W, H);
      ctx.fillStyle = IDEA.palette[4];
      ctx.font = "bold 26px sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(state.over ? (state.won ? "You win!" : "Game over") : "Ready?",
        W / 2, H / 2);
    }
  }
  function frame() {
    if (!running) return;
    if (keys.ArrowLeft) movePaddle(state, state.paddleX - 7);
    if (keys.ArrowRight) movePaddle(state, state.paddleX + 7);
    stepGame(state, rng);
    syncHud();
    draw();
    if (state.over) {
      running = false;
      status(state.won
        ? P.hero + " wins with " + state.score + " " + P.unit + " caught. Restart to play again."
        : "Out of lives at " + state.score + " of " + state.target + ". Restart and dodge the hazards.");
      draw();
      return;
    }
    requestAnimationFrame(frame);
  }
  function pointerX(event) {
    var rect = canvas.getBoundingClientRect();
    var clientX = event.touches ? event.touches[0].clientX : event.clientX;
    return (clientX - rect.left) * (W / rect.width);
  }
  canvas.addEventListener("pointermove", function (e) { movePaddle(state, pointerX(e)); if (!running) draw(); });
  canvas.addEventListener("touchmove", function (e) { movePaddle(state, pointerX(e)); e.preventDefault(); });
  document.addEventListener("keydown", function (e) { keys[e.key] = true; });
  document.addEventListener("keyup", function (e) { keys[e.key] = false; });
  el("startBtn").addEventListener("click", function () {
    if (state.over) { state = createState(); rng = mulberry32(P.rng_seed); }
    if (!running) { running = true; status("Catch the orbs, dodge the hazards."); requestAnimationFrame(frame); }
  });
  el("pauseBtn").addEventListener("click", function () {
    running = false; status("Paused."); draw();
  });
  el("resetBtn").addEventListener("click", function () {
    state = createState(); rng = mulberry32(P.rng_seed);
    running = false; syncHud(); status("Fresh run. Press Start."); draw();
  });
  syncHud();
  status(P.hero + " guards the " + IDEA.domain + ". Press Start.");
  draw();
})();
""".strip()


# --------------------------------------------------------------- visual-toy

_VISUAL_BODY = """
<canvas id="scene" width="640" height="400" aria-label="Generative animated canvas"></canvas>
<p class="hud">
  <span>Particles <strong id="countOut">0</strong></span>
  <span>Pointer <strong id="pointerOut">idle</strong></span>
</p>
<p class="status" id="status" role="status"></p>
<div class="controls">
  <label>Swirl <input id="swirl" type="range" min="0" max="100" step="1"></label>
  <label>Trail <input id="trail" type="range" min="0" max="95" step="1"></label>
  <label>Particles <input id="count" type="range" min="20" max="400" step="10"></label>
  <button id="burstBtn" type="button">Burst</button>
  <button id="reseedBtn" type="button" class="secondary">Reseed</button>
  <button id="pauseBtn" type="button" class="secondary">Pause</button>
</div>
<p>Move your pointer over the canvas to bend the flow. Every run is seeded
from the idea, so Reseed walks a deterministic sequence of scenes.</p>
""".strip()

_VISUAL_JS = """
var W = 640, H = 400;
function createParticles(count, seed) {
  var rng = mulberry32(seed);
  var particles = [];
  for (var i = 0; i < count; i++) {
    particles.push({
      x: rng() * W, y: rng() * H,
      vx: (rng() - 0.5) * 1.6, vy: (rng() - 0.5) * 1.6,
      size: 1 + rng() * 2.6, tone: i % 2
    });
  }
  return particles;
}
function wrap(v, max) {
  if (v < 0) return v + max;
  if (v >= max) return v - max;
  return v;
}
function stepParticles(particles, pointer, swirl, tick) {
  for (var i = 0; i < particles.length; i++) {
    var p = particles[i];
    var angle = Math.sin((p.x + tick * 0.7) * 0.012) +
      Math.cos((p.y - tick * 0.5) * 0.014);
    p.vx += Math.cos(angle * Math.PI) * 0.03;
    p.vy += Math.sin(angle * Math.PI) * 0.03;
    if (pointer && pointer.active) {
      var dx = p.x - pointer.x, dy = p.y - pointer.y;
      var distSq = dx * dx + dy * dy + 40;
      var pull = (swirl / 100) * 900 / distSq;
      p.vx += (-dy / Math.sqrt(distSq)) * pull;
      p.vy += (dx / Math.sqrt(distSq)) * pull;
    }
    p.vx *= 0.96; p.vy *= 0.96;
    p.x = wrap(p.x + p.vx, W);
    p.y = wrap(p.y + p.vy, H);
  }
  return particles;
}
function averageEnergy(particles) {
  if (!particles.length) return 0;
  var total = 0;
  particles.forEach(function (p) { total += Math.sqrt(p.vx * p.vx + p.vy * p.vy); });
  return total / particles.length;
}
window.__selfTest = function () {
  var a = createParticles(30, 4242);
  var b = createParticles(30, 4242);
  if (a.length !== 30 || a[0].x !== b[0].x || a[0].y !== b[0].y) return false;
  var before = { x: a[0].x, y: a[0].y };
  stepParticles(a, { x: 320, y: 200, active: true }, 70, 12);
  var moved = a.some(function (p) { return p.x !== before.x || p.y !== before.y; });
  if (!moved) return false;
  var bounded = a.every(function (p) {
    return isFinite(p.x) && isFinite(p.y) && p.x >= 0 && p.x < W && p.y >= 0 && p.y < H;
  });
  if (!bounded) return false;
  var edge = [{ x: W - 1, y: 10, vx: 50, vy: 0, size: 2, tone: 0 }];
  stepParticles(edge, null, 0, 0);
  if (!(edge[0].x >= 0 && edge[0].x < W)) return false;
  if (!(averageEnergy(a) >= 0)) return false;
  return true;
};
(function initVisual() {
  var canvas = el("scene");
  if (!canvas || !canvas.getContext) return;
  var ctx = canvas.getContext("2d");
  var seed = P.rng_seed;
  var particles = createParticles(P.particle_count, seed);
  var pointer = { x: W / 2, y: H / 2, active: false };
  var running = true, tick = 0;
  el("swirl").value = String(30 + P.speed * 10);
  el("trail").value = "72";
  el("count").value = String(P.particle_count);
  function syncHud() {
    el("countOut").textContent = String(particles.length);
    el("pointerOut").textContent = pointer.active ? "bending flow" : "idle";
  }
  function paintBackground(alpha) {
    ctx.fillStyle = hexToRgba(IDEA.palette[0], alpha);
    ctx.fillRect(0, 0, W, H);
  }
  function frame() {
    if (!running) return;
    tick += 1;
    var trail = Number(el("trail").value || 72);
    paintBackground(1 - trail / 100);
    stepParticles(particles, pointer, Number(el("swirl").value || 50), tick);
    particles.forEach(function (p) {
      ctx.beginPath();
      ctx.fillStyle = p.tone ? IDEA.palette[3] : IDEA.palette[2];
      ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2);
      ctx.fill();
    });
    if (pointer.active) {
      ctx.beginPath();
      ctx.strokeStyle = IDEA.palette[4];
      ctx.arc(pointer.x, pointer.y, 18, 0, Math.PI * 2);
      ctx.stroke();
    }
    requestAnimationFrame(frame);
  }
  function setPointer(event) {
    var rect = canvas.getBoundingClientRect();
    var clientX = event.touches ? event.touches[0].clientX : event.clientX;
    var clientY = event.touches ? event.touches[0].clientY : event.clientY;
    pointer.x = (clientX - rect.left) * (W / rect.width);
    pointer.y = (clientY - rect.top) * (H / rect.height);
    pointer.active = true;
    syncHud();
  }
  canvas.addEventListener("pointermove", setPointer);
  canvas.addEventListener("touchmove", function (e) { setPointer(e); e.preventDefault(); });
  canvas.addEventListener("pointerleave", function () { pointer.active = false; syncHud(); });
  el("count").addEventListener("input", function () {
    particles = createParticles(Number(el("count").value || P.particle_count), seed);
    paintBackground(1); syncHud();
  });
  el("burstBtn").addEventListener("click", function () {
    particles.forEach(function (p) {
      var dx = p.x - W / 2, dy = p.y - H / 2;
      var d = Math.sqrt(dx * dx + dy * dy) + 10;
      p.vx += (dx / d) * 4; p.vy += (dy / d) * 4;
    });
    el("status").textContent = "Burst from the centre.";
  });
  el("reseedBtn").addEventListener("click", function () {
    seed = (seed * 1103515245 + 12345) % 2147483647;
    particles = createParticles(particles.length, seed);
    paintBackground(1);
    el("status").textContent = "New deterministic scene, seed " + seed + ".";
    syncHud();
  });
  el("pauseBtn").addEventListener("click", function () {
    running = !running;
    el("pauseBtn").textContent = running ? "Pause" : "Resume";
    if (running) requestAnimationFrame(frame);
  });
  paintBackground(1);
  el("status").textContent = P.hero + " tends this " + IDEA.mechanic + ".";
  syncHud();
  requestAnimationFrame(frame);
})();
""".strip()


# ---------------------------------------------------------------- data-tool

_DATA_BODY = """
<canvas id="chart" width="640" height="300" aria-label="Bar chart of filtered data"></canvas>
<p class="hud">
  <span>Rows <strong id="rowOut">0</strong></span>
  <span>Total <strong id="totalOut">0</strong></span>
  <span>Average <strong id="avgOut">0</strong></span>
  <span>Peak <strong id="peakOut">0</strong></span>
</p>
<p class="status" id="status" role="status"></p>
<div class="controls">
  <label>Search <input id="query" type="search" placeholder="filter by name"></label>
  <label>Shift
    <select id="group">
      <option value="">All shifts</option>
      <option value="Dawn shift">Dawn shift</option>
      <option value="Dusk shift">Dusk shift</option>
      <option value="Night shift">Night shift</option>
    </select>
  </label>
  <label>Minimum value <input id="threshold" type="range" min="0" max="100" step="1"></label>
  <label>Sort
    <select id="sort">
      <option value="value-desc">Value, high first</option>
      <option value="value-asc">Value, low first</option>
      <option value="name-asc">Name A-Z</option>
      <option value="delta-desc">Change, high first</option>
    </select>
  </label>
</div>
<table>
  <thead><tr><th>Name</th><th>Shift</th><th>Value</th><th>Change</th></tr></thead>
  <tbody id="rows"></tbody>
</table>
<p>Data is generated deterministically from the idea seed — same seed, same
dataset. Filter, search and sort to explore it.</p>
""".strip()

_DATA_JS = """
var GROUPS = ["Dawn shift", "Dusk shift", "Night shift"];
var PLACES = ["North Depot", "South Depot", "East Pier", "West Pier",
  "Old Market", "New Market", "Hill Station", "River Gate", "Clock Tower",
  "Lantern Row", "Cinder Yard", "Velvet Dock", "Amber Vault", "Frost Annex",
  "Ember Hall", "Tide Office", "Moss Arcade", "Star Counter"];
function generateData(seed, rowCount) {
  var rng = mulberry32(seed);
  var rows = [];
  for (var i = 0; i < rowCount; i++) {
    rows.push({
      name: PLACES[i % PLACES.length],
      group: GROUPS[Math.floor(rng() * GROUPS.length)],
      value: Math.round(5 + rng() * 95),
      delta: Math.round((rng() - 0.45) * 40)
    });
  }
  return rows;
}
function filterRows(rows, threshold, query, group) {
  var q = String(query || "").trim().toLowerCase();
  return rows.filter(function (row) {
    if (row.value < threshold) return false;
    if (group && row.group !== group) return false;
    if (q && row.name.toLowerCase().indexOf(q) === -1) return false;
    return true;
  });
}
function sortRows(rows, mode) {
  var copy = rows.slice();
  var by = {
    "value-desc": function (a, b) { return b.value - a.value; },
    "value-asc": function (a, b) { return a.value - b.value; },
    "name-asc": function (a, b) { return a.name < b.name ? -1 : (a.name > b.name ? 1 : 0); },
    "delta-desc": function (a, b) { return b.delta - a.delta; }
  };
  copy.sort(by[mode] || by["value-desc"]);
  return copy;
}
function summarize(rows) {
  if (!rows.length) return { count: 0, total: 0, average: 0, peak: 0 };
  var total = 0, peak = rows[0].value;
  rows.forEach(function (row) {
    total += row.value;
    if (row.value > peak) peak = row.value;
  });
  return { count: rows.length, total: total, average: total / rows.length, peak: peak };
}
window.__selfTest = function () {
  var a = generateData(777, 14);
  var b = generateData(777, 14);
  if (a.length !== 14 || a[0].value !== b[0].value || a[3].name !== b[3].name) return false;
  if (!a.every(function (r) { return r.value >= 5 && r.value <= 100; })) return false;
  var known = [
    { name: "Alpha", group: GROUPS[0], value: 10, delta: 1 },
    { name: "Beta", group: GROUPS[1], value: 30, delta: -2 },
    { name: "Alpine", group: GROUPS[0], value: 20, delta: 5 }
  ];
  var summary = summarize(known);
  if (summary.count !== 3 || summary.total !== 60 || summary.average !== 20 || summary.peak !== 30) return false;
  if (filterRows(known, 15, "", "").length !== 2) return false;
  if (filterRows(known, 0, "alp", "").length !== 2) return false;
  if (filterRows(known, 0, "", GROUPS[1]).length !== 1) return false;
  var sorted = sortRows(known, "value-asc");
  if (sorted[0].value !== 10 || sorted[2].value !== 30) return false;
  if (known[0].value !== 10) return false;
  return true;
};
(function initData() {
  var canvas = el("chart");
  if (!canvas || !canvas.getContext) return;
  var ctx = canvas.getContext("2d");
  var rows = generateData(P.rng_seed, P.row_count);
  el("threshold").value = "0";
  el("group").value = "";
  el("sort").value = "value-desc";
  function drawChart(visible) {
    var W = 640, H = 300, base = H - 34;
    ctx.fillStyle = IDEA.palette[0];
    ctx.fillRect(0, 0, W, H);
    ctx.strokeStyle = IDEA.palette[4];
    ctx.beginPath(); ctx.moveTo(36, 12); ctx.lineTo(36, base); ctx.lineTo(W - 12, base); ctx.stroke();
    var shown = visible.slice(0, 12);
    if (!shown.length) {
      ctx.fillStyle = IDEA.palette[4];
      ctx.font = "16px sans-serif"; ctx.textAlign = "center";
      ctx.fillText("No rows match these filters.", W / 2, H / 2);
      return;
    }
    var peak = Math.max.apply(null, shown.map(function (r) { return r.value; }));
    var slot = (W - 60) / shown.length;
    shown.forEach(function (row, i) {
      var h = (row.value / peak) * (base - 40);
      ctx.fillStyle = i % 2 ? IDEA.palette[3] : IDEA.palette[2];
      ctx.fillRect(44 + i * slot, base - h, Math.max(8, slot - 10), h);
      ctx.fillStyle = IDEA.palette[4];
      ctx.font = "12px sans-serif"; ctx.textAlign = "center";
      ctx.fillText(String(row.value), 44 + i * slot + slot / 2 - 5, base - h - 6);
      ctx.fillText(row.name.split(" ")[0], 44 + i * slot + slot / 2 - 5, base + 18);
    });
  }
  function render() {
    var visible = sortRows(
      filterRows(rows, Number(el("threshold").value || 0), el("query").value, el("group").value),
      el("sort").value
    );
    var summary = summarize(visible);
    el("rowOut").textContent = String(summary.count);
    el("totalOut").textContent = summary.total + " " + P.unit;
    el("avgOut").textContent = summary.average.toFixed(1);
    el("peakOut").textContent = String(summary.peak);
    el("status").textContent = visible.length
      ? "Showing " + visible.length + " of " + rows.length + " rows for " + IDEA.domain + "."
      : "No rows match — lower the minimum value or clear the search.";
    el("rows").innerHTML = visible.map(function (row) {
      return "<tr><td>" + escHtml(row.name) + "</td><td>" + escHtml(row.group) +
        "</td><td>" + row.value + "</td><td>" +
        (row.delta > 0 ? "+" : "") + row.delta + "</td></tr>";
    }).join("");
    drawChart(visible);
  }
  ["query", "group", "threshold", "sort"].forEach(function (id) {
    el(id).addEventListener("input", render);
    el(id).addEventListener("change", render);
  });
  render();
})();
""".strip()


# ----------------------------------------------------------------- text-toy

_TEXT_BODY = """
<label for="input">Your text</label>
<textarea id="input"></textarea>
<div class="controls">
  <label>Mode
    <select id="mode">
      <option value="poem">Three-line poem</option>
      <option value="acronym">Acronym inventor</option>
      <option value="headline">Headline generator</option>
      <option value="code">Secret-code translator</option>
      <option value="slogan">Slogan remixer</option>
      <option value="story">Story-seed spinner</option>
    </select>
  </label>
  <button id="generateBtn" type="button">Generate</button>
  <button id="surpriseBtn" type="button" class="secondary">Surprise me</button>
  <button id="copyBtn" type="button" class="secondary">Copy output</button>
</div>
<p class="hud">
  <span>Words in <strong id="wordOut">0</strong></span>
  <span>Characters out <strong id="charOut">0</strong></span>
</p>
<p class="status" id="status" role="status"></p>
<div class="output" id="output" aria-live="polite"></div>
<p>Type anything — every mode transforms your words deterministically,
flavoured by this idea's domain and twist.</p>
""".strip()

_TEXT_JS = """
var MODES = ["poem", "acronym", "headline", "code", "slogan", "story"];
function wordsOf(text) {
  return String(text || "").toLowerCase().match(/[a-z0-9']+/g) || [];
}
function hashText(text) {
  var h = 2166136261;
  var s = String(text || "");
  for (var i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}
function titleCase(text) {
  return String(text).replace(/\\b[a-z]/g, function (c) { return c.toUpperCase(); });
}
function acronymOf(text) {
  var words = wordsOf(text);
  if (!words.length) words = wordsOf(IDEA.domain);
  return words.map(function (w) { return w.charAt(0).toUpperCase(); }).join("");
}
function shiftText(text, shift) {
  return String(text).replace(/[a-z]/gi, function (c) {
    var base = c <= "Z" ? 65 : 97;
    return String.fromCharCode(((c.charCodeAt(0) - base + shift) % 26 + 26) % 26 + base);
  });
}
function codeShift() { return (Math.abs(P.rng_seed) % 25) + 1; }
function poemOf(text) {
  var rng = mulberry32(hashText(text) ^ P.rng_seed);
  var mine = wordsOf(text);
  var bank = ["moonlit", "velvet", "quiet", "amber", "wandering", "paper",
    "electric", "sleepy", "golden", "hidden", "gentle", "restless"];
  var nouns = ["harbour", "garden", "signal", "lantern", "river", "machine",
    "meadow", "compass", "window", "orchard", "station", "tide"];
  function pick(list) { return list[Math.floor(rng() * list.length)]; }
  function flavour() { return mine.length && rng() < 0.6 ? pick(mine) : pick(nouns); }
  var lines = [
    pick(bank) + " " + flavour() + " wakes",
    P.hero.split(" ").pop().toLowerCase() + " counts the " + pick(bank) + " " + flavour() + " twice",
    "the " + flavour() + " keeps " + pick(bank) + " hours"
  ];
  return lines.join("\\n");
}
function transformText(text, mode) {
  var clean = String(text || "").trim();
  var seedText = clean || IDEA.domain;
  var rng = mulberry32(hashText(seedText) ^ P.rng_seed);
  function pick(list) { return list[Math.floor(rng() * list.length)]; }
  if (mode === "acronym") {
    return acronymOf(seedText) + " — " + titleCase(seedText);
  }
  if (mode === "code") {
    return shiftText(seedText, codeShift()) +
      "\\n(shifted by " + codeShift() + "; shift back to decode)";
  }
  if (mode === "headline") {
    return titleCase(seedText) + pick([
      ": Experts Blame " + titleCase(IDEA.twist),
      " Stuns " + titleCase(IDEA.domain),
      ", " + P.hero + " Confirms, Against All Advice",
      " — And the " + titleCase(P.unit) + " Are Involved"
    ]);
  }
  if (mode === "slogan") {
    return pick([
      titleCase(seedText) + ". Because " + IDEA.twist + ".",
      "Less ordinary. More " + seedText.toLowerCase() + ".",
      P.hero + " trusts " + seedText.toLowerCase() + ". You should too.",
      titleCase(seedText) + ": now with 20% more " + P.unit + "."
    ]);
  }
  if (mode === "story") {
    return pick([
      "On the morning the " + seedText.toLowerCase() + " arrived, " + P.hero +
        " was already awake, because " + IDEA.twist + ".",
      "Nobody in the " + IDEA.domain + " expected " + seedText.toLowerCase() +
        " to matter. Then " + IDEA.twist + ", and everything changed.",
      P.hero + " kept the " + seedText.toLowerCase() + " in a locked drawer, " +
        "next to " + P.tempo + " " + P.unit + " and a note that read: never on Tuesdays."
    ]);
  }
  return poemOf(seedText);
}
window.__selfTest = function () {
  if (acronymOf("deep sea vents") !== "DSV") return false;
  var secret = "meet at the old harbour";
  if (shiftText(shiftText(secret, codeShift()), -codeShift()) !== secret) return false;
  if (poemOf("paper lanterns").split("\\n").length !== 3) return false;
  if (transformText("paper lanterns", "headline").toLowerCase().indexOf("paper") === -1) return false;
  if (!transformText("", "slogan").length) return false;
  if (transformText("same input", "story") !== transformText("same input", "story")) return false;
  return true;
};
(function initText() {
  var input = el("input");
  if (!input) return;
  input.value = IDEA.domain;
  el("mode").value = "poem";
  function render() {
    var output = transformText(input.value, el("mode").value);
    el("output").textContent = output;
    el("wordOut").textContent = String(wordsOf(input.value).length);
    el("charOut").textContent = String(output.length);
    el("status").textContent = "Mode: " + el("mode").value + " · " + IDEA.mechanic + ".";
  }
  input.addEventListener("input", render);
  el("mode").addEventListener("change", render);
  el("generateBtn").addEventListener("click", render);
  el("surpriseBtn").addEventListener("click", function () {
    var next = MODES[(MODES.indexOf(el("mode").value) + 1) % MODES.length];
    el("mode").value = next;
    render();
  });
  el("copyBtn").addEventListener("click", function () {
    var text = el("output").textContent;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () {
        el("status").textContent = "Copied to clipboard.";
      }, function () {
        el("status").textContent = "Copy was blocked by the browser.";
      });
    } else {
      el("status").textContent = "Clipboard is unavailable here; select the output to copy it.";
    }
  });
  render();
})();
""".strip()


_FAMILY_TEMPLATES = {
    "mini-game": (_MINI_GAME_BODY, _MINI_GAME_JS),
    "visual-toy": (_VISUAL_BODY, _VISUAL_JS),
    "data-tool": (_DATA_BODY, _DATA_JS),
    "text-toy": (_TEXT_BODY, _TEXT_JS),
}


def render_prototype_html(idea: Idea) -> str:
    """Render the standalone HTML page for ``idea`` (pure, deterministic)."""
    if idea.family not in _FAMILY_TEMPLATES:
        raise ValueError(
            f"unknown family {idea.family!r}; expected one of {', '.join(FAMILIES)}"
        )
    body, family_js = _FAMILY_TEMPLATES[idea.family]
    script = _COMMON_JS.replace("__PAYLOAD__", _js_payload(idea)) + "\n" + family_js
    return _shell(idea, body, script)


def idea_record(idea: Idea) -> dict:
    """The idea.json record: every Idea field, plus ``hatched: null``
    (the CLI stamps the real hatch date) and the generating ``seed``."""
    record = asdict(idea)
    record["palette"] = _palette(idea)
    record["params"] = dict(idea.params or {})
    record["hatched"] = None
    record["seed"] = idea.seed
    return record


def generate_prototype(idea: Idea, out_dir) -> Path:
    """Write ``<out_dir>/<idea.id>/index.html`` + ``idea.json``.

    Returns the prototype directory. Idempotent: regenerating the same
    idea produces byte-identical files.
    """
    if not _ID_RE.match(idea.id or ""):
        raise ValueError(f"idea id {idea.id!r} is not a filesystem-safe slug")
    page = render_prototype_html(idea)  # validates family before touching disk
    proto_dir = Path(out_dir) / idea.id
    proto_dir.mkdir(parents=True, exist_ok=True)
    (proto_dir / "index.html").write_text(page, encoding="utf-8", newline="\n")
    record_text = json.dumps(idea_record(idea), indent=2, sort_keys=True) + "\n"
    (proto_dir / "idea.json").write_text(record_text, encoding="utf-8", newline="\n")
    return proto_dir
