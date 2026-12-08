/*
 * Screenshots of a colorization page: a click opens the screenshot large in a dialog, with the previous
 * and next ones on the arrow buttons and keys. Without JavaScript, a click opens the picture itself.
 */
(function () {
  "use strict";

  var dialog = document.querySelector("[data-shot-viewer]");
  var links = Array.prototype.slice.call(document.querySelectorAll("[data-shot]"));
  if (!dialog || !links.length || typeof dialog.showModal !== "function") return;
  var img = dialog.querySelector("img");
  var count = dialog.querySelector("[data-shot-count]");
  var prev = dialog.querySelector("[data-shot-prev]");
  var next = dialog.querySelector("[data-shot-next]");
  var current = 0;

  if (links.length < 2) { prev.hidden = true; next.hidden = true; }

  function show(i) {
    current = (i + links.length) % links.length;
    var thumb = links[current].querySelector("img");
    img.src = links[current].getAttribute("href");
    img.alt = thumb ? thumb.alt : "";
    count.textContent = links.length > 1 ? (current + 1) + " / " + links.length : "";
  }

  links.forEach(function (a, i) {
    a.addEventListener("click", function (e) {
      if (e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return;
      e.preventDefault();
      show(i);
      dialog.showModal();
    });
  });

  prev.addEventListener("click", function () { show(current - 1); });
  next.addEventListener("click", function () { show(current + 1); });
  dialog.querySelector("[data-shot-close]").addEventListener("click", function () { dialog.close(); });
  // A click on the dark backdrop (the dialog itself, not its picture or buttons) closes it.
  dialog.addEventListener("click", function (e) { if (e.target === dialog) dialog.close(); });
  dialog.addEventListener("keydown", function (e) {
    if (e.key === "ArrowLeft") { e.preventDefault(); show(current - 1); }
    if (e.key === "ArrowRight") { e.preventDefault(); show(current + 1); }
  });
  dialog.addEventListener("close", function () {
    img.removeAttribute("src");
    links[current].focus();
  });
})();
