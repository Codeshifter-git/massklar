/* Nav overflow: when the header narrows and nav items no longer fit next
   to brand + CTA, the items that overflow move into a "Mehr" dropdown in
   order; when the window widens they move back out. Below 901px the nav
   is hidden by CSS (existing mobile behaviour) and this does nothing. */
(function () {
  var nav = document.querySelector(".top-nav, .site-nav");
  if (!nav) return;
  var header = nav.closest(".site-header") || nav.parentElement;
  var brand = header.querySelector(".brand");
  var cta = header.querySelector(".header-cta");
  var items = Array.prototype.slice.call(nav.children);
  if (!items.length) return;

  var more = document.createElement("div");
  more.className = "nav-more";
  more.innerHTML =
    '<button class="nav-more-btn" type="button" aria-haspopup="true" aria-expanded="false">Mehr ' +
    '<span class="nav-more-chevron" aria-hidden="true">↓</span></button>' +
    '<div class="nav-more-menu"></div>';
  var btn = more.querySelector(".nav-more-btn");
  var menu = more.querySelector(".nav-more-menu");
  nav.appendChild(more);

  btn.addEventListener("click", function () {
    var open = more.classList.toggle("open");
    btn.setAttribute("aria-expanded", open ? "true" : "false");
  });
  document.addEventListener("click", function (e) {
    if (!more.contains(e.target)) {
      more.classList.remove("open");
      btn.setAttribute("aria-expanded", "false");
    }
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") {
      more.classList.remove("open");
      btn.setAttribute("aria-expanded", "false");
    }
  });

  function gap() {
    var g = parseFloat(getComputedStyle(nav).columnGap);
    return isNaN(g) ? 37 : g;
  }

  function layout() {
    if (window.innerWidth <= 900 || getComputedStyle(nav).display === "none") {
      return; /* mobile: nav hidden, leave items where they are */
    }
    /* Restore everything first, then measure the true need. */
    items.forEach(function (it) { it.style.display = ""; nav.insertBefore(it, more); });
    more.style.display = "none";

    var headerStyle = getComputedStyle(header);
    var padX = parseFloat(headerStyle.paddingLeft) + parseFloat(headerStyle.paddingRight);
    var available = header.clientWidth - padX
      - (brand ? brand.offsetWidth : 0)
      - (cta ? cta.offsetWidth : 0)
      - parseFloat(getComputedStyle(nav).marginLeft || 0)
      - 24; /* breathing room so brand/CTA never touch the nav */

    var widths = items.map(function (it) { return it.offsetWidth; });
    var total = widths.reduce(function (a, b) { return a + b; }, 0)
      + gap() * (items.length - 1);
    if (total <= available) return; /* everything fits, no Mehr button */

    more.style.display = "";
    var moreWidth = more.offsetWidth;
    var used = moreWidth;
    var keep = 0;
    for (var i = 0; i < items.length; i++) {
      var add = widths[i] + gap();
      if (used + add > available) break;
      used += add;
      keep++;
    }
    /* Move the overflowing tail into the menu, keeping order. A dropdown
       item (Kategorien) contributes its links flat instead of nesting. */
    menu.innerHTML = "";
    items.slice(keep).forEach(function (it) {
      if (it.classList && it.classList.contains("nav-dropdown")) {
        Array.prototype.forEach.call(it.querySelectorAll(".nav-dropdown-menu a"), function (a) {
          menu.appendChild(a.cloneNode(true));
        });
        it.style.display = "none";
        nav.appendChild(it); /* parked hidden at the end, restored next layout */
      } else {
        it.style.display = "";
        menu.appendChild(it);
      }
    });
    items.slice(0, keep).forEach(function (it) { it.style.display = ""; });
  }

  var timer = null;
  function schedule() {
    clearTimeout(timer);
    timer = setTimeout(layout, 60);
  }
  window.addEventListener("resize", schedule);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(layout);
  layout();
})();
