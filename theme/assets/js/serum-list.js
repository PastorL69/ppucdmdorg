/*
 * The colorization list (/serum/colorizations/): search, filter by manufacturer and author, and sort.
 * Works on the rows already in the page; the filters can be set from the address, e.g.
 * ?author=ebor, ?display=128x16 or ?q=tron, and are kept there so a filtered list can be shared.
 */
(function () {
  "use strict";

  var form = document.querySelector("[data-serum-filter]");
  var body = document.querySelector("[data-serum-rows]");
  if (!form || !body) return;
  var rows = Array.prototype.slice.call(body.querySelectorAll("tr"));
  var count = document.querySelector("[data-serum-count]");
  var empty = document.querySelector("[data-serum-empty]");

  form.hidden = false;
  form.addEventListener("submit", function (e) { e.preventDefault(); });

  // Start from the address.
  var params = new URLSearchParams(location.search);
  ["q", "maker", "author", "display", "sort"].forEach(function (k) {
    if (params.has(k) && form.elements[k]) form.elements[k].value = params.get(k);
  });

  function words(s) {
    return s.toLowerCase().split(/\s+/).filter(Boolean);
  }

  function apply() {
    var q = words(form.elements.q.value);
    var maker = form.elements.maker.value;
    var author = form.elements.author.value;
    var display = form.elements.display.value;
    var sort = form.elements.sort.value;

    var shown = 0;
    rows.forEach(function (tr) {
      var d = tr.dataset;
      var ok = (!maker || d.maker === maker) &&
        (!author || (" " + d.authors).indexOf(" " + author + " ") !== -1) &&
        (!display || (" " + d.displays).indexOf(" " + display + " ") !== -1) &&
        q.every(function (w) { return d.search.indexOf(w) !== -1; });
      tr.hidden = !ok;
      if (ok) shown++;
    });

    var sorted = rows.slice().sort(function (a, b) {
      if (sort === "updated") return b.dataset.updated.localeCompare(a.dataset.updated);
      if (sort === "year") return (a.dataset.year || "9999").localeCompare(b.dataset.year || "9999") || a.dataset.game.localeCompare(b.dataset.game);
      return a.dataset.game.localeCompare(b.dataset.game);
    });
    sorted.forEach(function (tr) { body.appendChild(tr); });

    count.textContent = shown === rows.length
      ? rows.length + " colorizations"
      : shown + " of " + rows.length + " colorizations";
    empty.hidden = shown !== 0;

    // Keep the filters in the address (without adding history entries).
    var p = new URLSearchParams();
    if (form.elements.q.value.trim()) p.set("q", form.elements.q.value.trim());
    if (maker) p.set("maker", maker);
    if (author) p.set("author", author);
    if (display) p.set("display", display);
    if (sort !== "game") p.set("sort", sort);
    var qs = p.toString();
    history.replaceState(null, "", location.pathname + (qs ? "?" + qs : "") + location.hash);
  }

  form.addEventListener("input", apply);
  form.addEventListener("change", apply);
  apply();
})();
