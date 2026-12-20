/* maßklar discovery: homepage search + Ratgeber search/filter.
   Progressive enhancement only - all cards stay in the HTML for SEO
   and remain usable when this file never loads. */
(function () {
  "use strict";
  function norm(s) {
    return (s || "").toLowerCase()
      .replace(/ä/g, "ae").replace(/ö/g, "oe").replace(/ü/g, "ue")
      .replace(/ß/g, "ss").normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  }
  document.querySelectorAll("[data-discovery]").forEach(function (root) {
    var input = root.querySelector("input[type='search']");
    var mode = root.getAttribute("data-discovery");
    var cards = Array.prototype.slice.call(
      document.querySelectorAll(root.getAttribute("data-cards")));
    var status = root.querySelector("[data-discovery-status]");
    var results = root.querySelector("[data-discovery-results]");
    var chips = Array.prototype.slice.call(root.querySelectorAll("[data-filter]"));
    var activeCat = "alle";
    if (!input || !cards.length) return;

    function cardText(c) {
      var t = c.querySelector(".tool-title");
      var d = c.querySelector(".tool-desc");
      return { title: t ? t.textContent.trim() : c.textContent.trim(),
               desc: d ? d.textContent.trim() : "" };
    }
    function matches(c, q) {
      var hay = norm(c.textContent + " " + (c.getAttribute("data-search") || ""));
      return q.split(/\s+/).every(function (w) { return hay.indexOf(w) !== -1; });
    }
    function announce(n) {
      if (!status) return;
      status.textContent = n === 0 ? "Kein Treffer. Versuch es mit einem anderen Wort."
        : n === 1 ? "1 Treffer" : n + " Treffer";
    }
    function render() {
      var q = norm(input.value.trim());
      if (mode === "results") {
        if (!results) return;
        results.innerHTML = "";
        if (q.length < 2) { results.hidden = true; if (status) status.textContent = ""; return; }
        var hits = cards.filter(function (c) { return matches(c, q); }).slice(0, 8);
        hits.forEach(function (c) {
          var info = cardText(c);
          var a = document.createElement("a");
          a.href = c.getAttribute("href");
          a.className = "discovery-hit";
          var strong = document.createElement("strong");
          strong.textContent = info.title;
          var span = document.createElement("span");
          span.textContent = info.desc;
          a.appendChild(strong); a.appendChild(span);
          results.appendChild(a);
        });
        results.hidden = false;
        announce(hits.length);
      } else {
        var shown = 0;
        cards.forEach(function (c) {
          var ok = (activeCat === "alle" || c.getAttribute("data-cat") === activeCat) &&
                   (q === "" || matches(c, q));
          c.hidden = !ok;
          if (ok) shown++;
        });
        announce(shown);
      }
    }
    input.addEventListener("input", render);
    input.addEventListener("keydown", function (e) {
      if (e.key === "Enter") {
        e.preventDefault();
        var first = mode === "results" && results
          ? results.querySelector("a")
          : cards.filter(function (c) { return !c.hidden; })[0];
        if (first) window.location.href = first.getAttribute("href");
      }
      if (e.key === "Escape") { input.value = ""; render(); }
    });
    chips.forEach(function (chip) {
      chip.addEventListener("click", function () {
        activeCat = chip.getAttribute("data-filter");
        chips.forEach(function (c) {
          var on = c === chip;
          c.classList.toggle("is-active", on);
          c.setAttribute("aria-pressed", on ? "true" : "false");
        });
        render();
      });
    });
    if (mode === "filter") render();
  });
})();
