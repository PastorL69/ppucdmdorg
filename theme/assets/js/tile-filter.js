/*
 * The colorizations of a display page (/displays/<id>/): a search over the tiles already in the page.
 * Without JavaScript, all tiles show and the search box stays hidden.
 */
(function () {
  "use strict";

  var form = document.querySelector("[data-tile-filter]");
  var list = document.querySelector("[data-tiles]");
  if (!form || !list) return;
  var tiles = Array.prototype.slice.call(list.children);
  var count = form.querySelector("[data-tile-count]");
  var empty = document.querySelector("[data-tile-empty]");

  form.hidden = false;
  form.addEventListener("submit", function (e) { e.preventDefault(); });

  function apply() {
    var words = form.elements.q.value.toLowerCase().split(/\s+/).filter(Boolean);
    var shown = 0;
    tiles.forEach(function (tile) {
      var text = tile.getAttribute("data-search") || "";
      var hit = words.every(function (w) { return text.indexOf(w) !== -1; });
      tile.hidden = !hit;
      if (hit) shown++;
    });
    count.textContent = shown === tiles.length ? tiles.length + " colorizations" : shown + " of " + tiles.length;
    if (empty) empty.hidden = shown !== 0;
  }

  form.elements.q.addEventListener("input", apply);
  apply();
})();
