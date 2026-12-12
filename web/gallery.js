"use strict";

/* Idea Incubator gallery — vanilla JS, no external resources.
   Fetches ../prototypes/index.json (built by incubator/gallery.py),
   renders one card per hatched prototype, newest first as indexed.
   Loading, empty and error states are designed, never a blank page.
   All index text is inserted with textContent, never as HTML. */

var INDEX_URL = "../prototypes/index.json";
var PROTOTYPES_BASE = "../prototypes/";

var statusEl = document.getElementById("gallery-status");
var loadingEl = document.getElementById("gallery-loading");
var errorEl = document.getElementById("gallery-error");
var errorDetailEl = document.getElementById("gallery-error-detail");
var emptyEl = document.getElementById("gallery-empty");
var emptyHeadingEl = document.getElementById("gallery-empty-heading");
var emptyDetailEl = document.getElementById("gallery-empty-detail");
var clearFilterEl = document.getElementById("gallery-clear-filter");
var gridEl = document.getElementById("card-grid");
var filterEl = document.getElementById("family-filter");

var allPrototypes = [];
var activeFamily = "";

function text(value, fallback) {
  return typeof value === "string" && value.trim() ? value : fallback;
}

function el(tag, className, content) {
  var node = document.createElement(tag);
  if (className) node.className = className;
  if (content != null) node.textContent = content;
  return node;
}

function prototypeHref(proto) {
  var path = text(proto.path, null);
  if (!path) path = text(proto.id, "") + "/";
  return PROTOTYPES_BASE + path;
}

function flavourRow(term, value) {
  var row = document.createElement("div");
  row.appendChild(el("dt", null, term));
  row.appendChild(el("dd", null, value));
  return row;
}

function buildCard(proto) {
  var item = document.createElement("li");
  var card = el("a", "card");
  card.href = prototypeHref(proto);

  var top = el("div", "card-top");
  top.appendChild(el("span", "family-badge", text(proto.family, "Family not recorded")));
  var hatched = text(proto.hatched, null);
  top.appendChild(el("span", "hatched", hatched ? "Hatched " + hatched : "Hatch date not recorded"));
  card.appendChild(top);

  card.appendChild(el("h3", null, text(proto.title, text(proto.id, "Untitled prototype"))));
  card.appendChild(el("p", "pitch", text(proto.pitch, "No pitch recorded.")));

  var flavour = el("dl", "flavour");
  var rows = [
    ["Domain", proto.domain],
    ["Mechanic", proto.mechanic],
    ["Twist", proto.twist]
  ];
  var anyFlavour = false;
  rows.forEach(function (row) {
    var value = text(row[1], null);
    if (value) {
      flavour.appendChild(flavourRow(row[0], value));
      anyFlavour = true;
    }
  });
  if (!anyFlavour) flavour.appendChild(flavourRow("Flavour", "Not recorded."));
  card.appendChild(flavour);

  card.appendChild(el("span", "open-hint", "Open prototype →"));
  item.appendChild(card);
  return item;
}

function showOnly(stateEl) {
  [loadingEl, errorEl, emptyEl].forEach(function (node) {
    node.hidden = node !== stateEl;
  });
}

function render() {
  var visible = activeFamily
    ? allPrototypes.filter(function (proto) { return proto.family === activeFamily; })
    : allPrototypes;

  gridEl.textContent = "";
  visible.forEach(function (proto) {
    gridEl.appendChild(buildCard(proto));
  });

  if (allPrototypes.length === 0) {
    statusEl.textContent = "No prototypes in the gallery yet.";
    emptyHeadingEl.textContent = "Nothing has hatched yet";
    emptyDetailEl.textContent =
      "The incubator is warm but empty. Hatch the first prototype with " +
      "python3 -m incubator hatch and it will appear here.";
    clearFilterEl.hidden = true;
    showOnly(emptyEl);
    return;
  }

  if (visible.length === 0) {
    statusEl.textContent =
      "Showing 0 of " + allPrototypes.length + " prototypes — none in family " + activeFamily + ".";
    emptyHeadingEl.textContent = "No " + activeFamily + " prototypes yet";
    emptyDetailEl.textContent =
      "Other families have hatched, but this one is still incubating.";
    clearFilterEl.hidden = false;
    showOnly(emptyEl);
    return;
  }

  showOnly(null);
  if (activeFamily) {
    statusEl.textContent =
      "Showing " + visible.length + " of " + allPrototypes.length +
      " prototypes · family: " + activeFamily + " · newest first.";
  } else {
    statusEl.textContent =
      allPrototypes.length + (allPrototypes.length === 1 ? " prototype" : " prototypes") +
      " · newest first. Select a card to open it.";
  }
}

function buildFilters() {
  var counts = {};
  var families = [];
  allPrototypes.forEach(function (proto) {
    var family = text(proto.family, null);
    if (family && !counts[family]) {
      counts[family] = 0;
      families.push(family);
    }
    if (family) counts[family] += 1;
  });
  families.sort();

  filterEl.textContent = "";
  var allButton = el("button", "filter-button", "All families (" + allPrototypes.length + ")");
  allButton.type = "button";
  allButton.dataset.family = "";
  filterEl.appendChild(allButton);

  families.forEach(function (family) {
    var button = el("button", "filter-button", family + " (" + counts[family] + ")");
    button.type = "button";
    button.dataset.family = family;
    filterEl.appendChild(button);
  });

  Array.prototype.forEach.call(filterEl.querySelectorAll(".filter-button"), function (button) {
    button.setAttribute("aria-pressed", button.dataset.family === activeFamily ? "true" : "false");
    button.addEventListener("click", function () {
      activeFamily = button.dataset.family;
      Array.prototype.forEach.call(filterEl.querySelectorAll(".filter-button"), function (other) {
        other.setAttribute("aria-pressed", other === button ? "true" : "false");
      });
      render();
    });
  });
}

function showError(detail) {
  gridEl.textContent = "";
  statusEl.textContent = "The gallery could not be loaded.";
  errorDetailEl.textContent = detail;
  showOnly(errorEl);
}

function load() {
  statusEl.textContent = "Loading prototypes…";
  showOnly(loadingEl);

  fetch(INDEX_URL)
    .then(function (response) {
      if (!response.ok) {
        throw new Error("The index request failed with HTTP " + response.status + ".");
      }
      return response.json();
    })
    .then(function (index) {
      if (!index || !Array.isArray(index.prototypes)) {
        throw new Error("The gallery index is not in the expected shape.");
      }
      allPrototypes = index.prototypes;
      if (activeFamily && !allPrototypes.some(function (p) { return p.family === activeFamily; })) {
        activeFamily = "";
      }
      buildFilters();
      render();
    })
    .catch(function (error) {
      showError(
        "Fetching " + INDEX_URL + " failed (" + error.message + "). " +
        "Serve the repository root over HTTP and rebuild the index with " +
        "python3 -m incubator gallery if it is missing."
      );
    });
}

document.getElementById("gallery-retry").addEventListener("click", load);
clearFilterEl.addEventListener("click", function () {
  activeFamily = "";
  buildFilters();
  render();
});

load();
