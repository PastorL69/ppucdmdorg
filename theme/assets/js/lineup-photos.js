/*
 * Line-up cards with more than one board photo: every few seconds the next photo fades in ("is-active")
 * and the current one fades out (CSS). The first photo is active in the HTML, so without JavaScript the
 * card simply shows that one. With reduced motion the photos still change, without the fade.
 */
(function () {
  "use strict";

  var HOLD = 8000; // ms each photo stays on screen

  var cards = Array.prototype.slice.call(document.querySelectorAll(".variant-photo"))
    .map(function (box) { return Array.prototype.slice.call(box.querySelectorAll("img")); })
    .filter(function (imgs) { return imgs.length > 1; })
    .map(function (imgs) { return { imgs: imgs, current: 0 }; });
  if (!cards.length) return;

  function loaded(img) {
    return img.complete && img.naturalWidth > 0;
  }

  function step() {
    cards.forEach(function (card) {
      var next = (card.current + 1) % card.imgs.length;
      if (!loaded(card.imgs[next])) return; // try again on the next tick
      card.imgs[card.current].classList.remove("is-active");
      card.imgs[next].classList.add("is-active");
      card.current = next;
    });
  }

  var timer = setInterval(step, HOLD);
  document.addEventListener("visibilitychange", function () {
    clearInterval(timer);
    if (!document.hidden) timer = setInterval(step, HOLD);
  });
})();
