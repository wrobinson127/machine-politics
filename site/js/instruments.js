// Instruments page enhancements. The server-rendered lists and tables ARE
// the content; the quadrant scrub and the signing map only add sequence.
// Being listed renders as one ink fill; not listed renders as paper, never
// as an opposing color. No motion here encodes valence, and
// every update is an instant state change (reduced-motion safe by design).
(function () {
  "use strict";

  // ---- Quadrant time scrub ----
  var qNode = document.getElementById("quadrant-data");
  var qSvg = document.getElementById("quadrant-svg");
  var qRange = document.getElementById("quadrant-time");
  var qOut = document.getElementById("quadrant-step");
  if (qNode && qSvg && qRange && qOut) {
    var q = JSON.parse(qNode.textContent);
    var dots = {};
    qSvg.querySelectorAll("[data-iso3]").forEach(function (d) {
      dots[d.getAttribute("data-iso3")] = d;
    });
    var applyStep = function (i) {
      var step = q.steps[i];
      qOut.textContent = step.date + " \u00b7 " + step.label;
      q.states.forEach(function (st) {
        var dot = dots[st.iso3];
        if (!dot) return;
        var yes = st.yes.filter(function (d) { return d <= step.date; }).length;
        var endorsed = !!(st.endorsed && st.endorsed <= step.date);
        dot.setAttribute("cx", (q.layout.cols[yes] + st.jx).toFixed(1));
        dot.setAttribute(
          "cy",
          ((endorsed ? q.layout.rowEndorsed : q.layout.rowNot) + st.jy).toFixed(1)
        );
        var title = dot.querySelector("title");
        if (title) {
          title.textContent = st.name + " (" + st.iso3 + "): " + yes +
            " Yes vote" + (yes === 1 ? "" : "s") + "; " +
            (endorsed ? "endorsed" : "not listed") + ", as of " + step.date;
        }
      });
    };
    qRange.disabled = false;
    qRange.addEventListener("input", function () {
      applyStep(Number(qRange.value));
    });
    applyStep(Number(qRange.value));

    // ---- State search (primary nav, DESIGN v2 mobile contract) ----
    // A match rings the state's dot (ink stroke, radius bump, never a color
    // change), scrolls the chart to it when overflowed, and filters the
    // fallback table to that state. Clearing restores everything.
    var qSearch = document.getElementById("quadrant-search");
    var qTable = document.getElementById("quadrant-table");
    var qScroll = qSvg.parentElement;
    if (qSearch) {
      var lookup = {};
      q.states.forEach(function (st) {
        lookup[st.name.toLowerCase()] = st.iso3;
        lookup[st.iso3.toLowerCase()] = st.iso3;
        lookup[(st.name + " (" + st.iso3 + ")").toLowerCase()] = st.iso3;
      });
      var applySearch = function () {
        var hit = lookup[qSearch.value.trim().toLowerCase()] || null;
        Object.keys(dots).forEach(function (iso3) {
          var dot = dots[iso3];
          if (iso3 === hit) {
            dot.classList.add("q-hit");
            dot.setAttribute("r", "7");
          } else {
            dot.classList.remove("q-hit");
            dot.setAttribute("r", "5");
          }
        });
        if (hit && dots[hit]) {
          // Redraw the ringed dot above its neighbors.
          dots[hit].parentNode.appendChild(dots[hit]);
          if (qScroll && qScroll.scrollWidth > qScroll.clientWidth) {
            var vw = qSvg.viewBox.baseVal.width || 1;
            var x = (Number(dots[hit].getAttribute("cx")) / vw) * qScroll.scrollWidth;
            qScroll.scrollLeft = Math.max(0, x - qScroll.clientWidth / 2);
          }
        }
        if (qTable) {
          qTable.querySelectorAll("tr").forEach(function (row) {
            var link = row.querySelector('a[href^="state/"]');
            if (!link) return; // header row always stands
            row.hidden = !!hit &&
              link.getAttribute("href") !== "state/" + hit + ".html";
          });
        }
      };
      qSearch.disabled = false;
      qSearch.addEventListener("input", applySearch);
    }
  }

  // Typing in the quadrant's Find opens the folded table it filters.
  var qFind = document.getElementById("quadrant-search");
  var qFold = document.querySelector(".quadrant-details");
  if (qFind && qFold) {
    qFind.addEventListener("input", function () { if (qFind.value.trim()) qFold.open = true; });
  }

  // ---- Signing map ----
  // The map is server-rendered SVG on the site's own flat projection, so it
  // reads without this script (the first document, latest month). Here the
  // radios and the month scrub only toggle one ink fill per listed state.
  var mNode = document.getElementById("map-data");
  var mSvg = document.getElementById("signing-map");
  var mRange = document.getElementById("map-time");
  var mOut = document.getElementById("map-month");
  if (!mNode || !mSvg || !mRange || !mOut) return;
  var m = JSON.parse(mNode.textContent);
  var marks = {};
  mSvg.querySelectorAll("[data-i]").forEach(function (el) {
    var k = el.getAttribute("data-i");
    (marks[k] = marks[k] || []).push(el);
  });
  function currentInstrument() {
    var checked = document.querySelector('input[name="map-instrument"]:checked');
    if (!checked) return m.instruments[0];
    return m.instruments.filter(function (i) { return i.id === checked.value; })[0];
  }
  function paint() {
    var inst = currentInstrument();
    var month = m.months[Number(mRange.value)];
    mOut.textContent = month;
    var on = {};
    inst.states.forEach(function (st) { if (st.date.slice(0, 7) <= month) on[st.iso3] = true; });
    Object.keys(marks).forEach(function (k) {
      marks[k].forEach(function (el) { el.classList.toggle("sm-on", !!on[k]); });
    });
  }
  mRange.disabled = false;
  mRange.addEventListener("input", paint);
  document.querySelectorAll('input[name="map-instrument"]').forEach(function (r) {
    r.addEventListener("change", paint);
  });
  paint();
})();
