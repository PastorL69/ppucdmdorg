/*
 * The About page's key moments: the date bar (.steps) works as tabs for the panels (.moment-panel), so
 * one moment is shown at a time. Click a date, use the arrow keys on the bar, the Earlier / Later
 * buttons, or swipe a panel on a touch screen. The bar fills up to the current moment (--at on .steps).
 * Without JavaScript every panel is shown, one below the other.
 */
(function () {
  "use strict";

  var bar = document.querySelector(".steps");
  var panels = Array.prototype.slice.call(document.querySelectorAll(".moment-panel"));
  var nav = document.querySelector(".moment-nav");
  if (!bar || !panels.length || !nav) return;
  var steps = Array.prototype.slice.call(bar.querySelectorAll(".step"));
  var prev = nav.querySelector(".moment-prev");
  var next = nav.querySelector(".moment-next");
  var current = 0;

  function show(i, focus) {
    current = Math.max(0, Math.min(panels.length - 1, i));
    steps.forEach(function (s, j) {
      var on = j === current;
      s.setAttribute("aria-selected", on ? "true" : "false");
      s.tabIndex = on ? 0 : -1;
      s.classList.toggle("is-past", j < current);
    });
    panels.forEach(function (p, j) {
      p.hidden = j !== current;
    });
    bar.style.setProperty("--at", panels.length > 1 ? current / (panels.length - 1) : 0);
    prev.disabled = current === 0;
    next.disabled = current === panels.length - 1;
    if (focus) steps[current].focus();
    // load the next photo already, so it is there when asked for
    var after = panels[current + 1] && panels[current + 1].querySelector("img");
    if (after) after.loading = "eager";
  }

  steps.forEach(function (s, j) {
    s.addEventListener("click", function () { show(j); });
  });
  bar.addEventListener("keydown", function (e) {
    var to = { ArrowRight: current + 1, ArrowLeft: current - 1, Home: 0, End: panels.length - 1 }[e.key];
    if (to === undefined) return;
    e.preventDefault();
    show(to, true);
  });
  prev.addEventListener("click", function () { show(current - 1); });
  next.addEventListener("click", function () { show(current + 1); });

  // on touch screens, a horizontal swipe over a panel goes to the next or previous moment
  var box = document.querySelector(".moment-panels");
  var x0 = null, y0 = 0;
  box.addEventListener("touchstart", function (e) {
    x0 = e.touches.length === 1 ? e.touches[0].clientX : null;
    y0 = x0 === null ? 0 : e.touches[0].clientY;
  }, { passive: true });
  box.addEventListener("touchend", function (e) {
    if (x0 === null) return;
    var dx = e.changedTouches[0].clientX - x0;
    var dy = e.changedTouches[0].clientY - y0;
    x0 = null;
    if (Math.abs(dx) > 50 && Math.abs(dx) > 1.5 * Math.abs(dy)) show(current + (dx < 0 ? 1 : -1));
  }, { passive: true });

  bar.hidden = false;
  nav.hidden = false;
  document.querySelector(".story").classList.add("is-tabs");
  show(0);
})();
