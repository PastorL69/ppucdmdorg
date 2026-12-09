/*
 * Display page pictures: the front and the backs of the board are stacked in the stage; the thumbnails
 * below pick which one shows ("is-active", faded in by CSS). Without JavaScript the thumbnails stay
 * hidden and the stage shows the front.
 */
(function () {
  "use strict";

  Array.prototype.forEach.call(document.querySelectorAll("[data-gallery]"), function (gallery) {
    var pics = gallery.querySelectorAll(".variant-photo img");
    var thumbs = gallery.querySelectorAll(".display-thumb");
    var list = gallery.querySelector(".display-thumbs");
    if (!list || thumbs.length < 2) return;

    function show(index) {
      Array.prototype.forEach.call(pics, function (img, i) {
        img.classList.toggle("is-active", i === index);
        if (i === index) img.removeAttribute("aria-hidden");
        else img.setAttribute("aria-hidden", "true");
      });
      Array.prototype.forEach.call(thumbs, function (btn, i) {
        btn.setAttribute("aria-pressed", i === index ? "true" : "false");
      });
    }

    Array.prototype.forEach.call(thumbs, function (btn, i) {
      btn.addEventListener("click", function () { show(i); });
    });
    list.hidden = false;
  });
})();
