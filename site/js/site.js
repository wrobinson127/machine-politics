// Every page is complete without JavaScript. This opens the menu
// on a phone, and opens the folded item that an address points at.
(function () {
  "use strict";
  var button = document.querySelector(".menu-button"), nav = document.getElementById("site-nav");
  function menu(open) { nav.classList.toggle("open", open); button.setAttribute("aria-expanded", String(open)); }
  button.addEventListener("click", function () { menu(!nav.classList.contains("open")); });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && nav.classList.contains("open")) { menu(false); button.focus(); }
  });
  function openTarget() {
    var el = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if (!el) return;
    for (var d = el.closest("details"); d; d = d.parentElement.closest("details")) d.open = true;
    el.scrollIntoView();
  }
  window.addEventListener("hashchange", openTarget);
  if (location.hash) openTarget();
})();
