// The country page: a tooltip beside each mark. Every mark is a link and
// carries the same words as its accessible name, so nothing depends on this.
(function () {
  "use strict";
  var tip = document.getElementById("tip"), shown = null, touch = false, closing = 0;
  if (!tip) return;
  function show(el) {
    clearTimeout(closing);
    shown = el; tip.textContent = el.dataset.tip; tip.hidden = false;
    var r = el.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight, vw = document.documentElement.clientWidth;
    var y = r.top - h - 8;
    if (y < 72) y = r.bottom + 8;
    tip.style.left = Math.max(12, Math.min(vw - w - 12, r.left + r.width / 2 - w / 2)) + window.scrollX + "px";
    tip.style.top = y + window.scrollY + "px";
  }
  function hide() { clearTimeout(closing); shown = null; tip.hidden = true; }
  // Leaves time to move the pointer onto the tooltip, which then stays open.
  function hideSoon() { clearTimeout(closing); closing = setTimeout(hide, 300); }
  tip.addEventListener("pointerenter", function () { clearTimeout(closing); });
  tip.addEventListener("pointerleave", function (e) { if (e.pointerType !== "touch") hideSoon(); });
  document.addEventListener("pointerdown", function (e) { touch = e.pointerType === "touch"; }, true);
  document.querySelectorAll("[data-tip]").forEach(function (el) {
    el.addEventListener("pointerenter", function (e) { if (e.pointerType !== "touch") show(el); });
    el.addEventListener("pointerleave", function (e) { if (e.pointerType !== "touch") hideSoon(); });
    el.addEventListener("focus", function () { if (!touch) show(el); });
    el.addEventListener("blur", hide);
    // On a touch screen the first tap names the mark and the second opens it.
    el.addEventListener("click", function (e) { if (touch && shown !== el) { e.preventDefault(); show(el); } });
  });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") hide(); });
  document.addEventListener("click", function (e) { if (!e.target.closest("[data-tip], #tip")) hide(); });
})();
