// C7 · Ümumi skript — Lumora Sidebar Drawer, Account Menu, "/" shortcut & double-submit guard.

document.addEventListener("submit", function (e) {
  var forma = e.target;
  if (forma.dataset.gonderilib) {
    e.preventDefault();
    return;
  }
  forma.dataset.gonderilib = "1";
  forma.querySelectorAll('button[type="submit"], button:not([type])').forEach(function (duyme) {
    duyme.setAttribute("aria-disabled", "true");
  });
});

(function () {
  "use strict";

  var side = document.getElementById("app-side");
  var scrim = document.getElementById("app-side-scrim");
  var openBtn = document.getElementById("app-side-open");
  var closeBtn = document.getElementById("app-side-close");

  function setDrawer(open) {
    if (!side) return;
    side.classList.toggle("open", open);
    if (scrim) scrim.hidden = !open;
    if (openBtn) openBtn.setAttribute("aria-expanded", String(open));
  }

  if (openBtn) {
    openBtn.addEventListener("click", function () {
      setDrawer(true);
    });
  }
  if (closeBtn) {
    closeBtn.addEventListener("click", function () {
      setDrawer(false);
    });
  }
  if (scrim) {
    scrim.addEventListener("click", function () {
      setDrawer(false);
    });
  }

  // Hesab açılan menyusu (sidebar footer)
  var accBtn = document.getElementById("app-account-btn");
  var accMenu = document.getElementById("app-account-menu");

  function setAccountMenu(open) {
    if (!accBtn || !accMenu) return;
    accMenu.hidden = !open;
    accBtn.setAttribute("aria-expanded", String(open));
  }

  if (accBtn && accMenu) {
    accBtn.addEventListener("click", function (e) {
      e.stopPropagation();
      setAccountMenu(accMenu.hidden);
    });

    document.addEventListener("click", function (e) {
      if (!e.target.closest("#app-account")) {
        setAccountMenu(false);
      }
    });
  }

  // Klaviatur qısayolları: Escape bağlayır, "/" struktur axtarışına keçir
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") {
      setDrawer(false);
      setAccountMenu(false);
    }
    if (
      e.key === "/" &&
      !e.ctrlKey &&
      !e.metaKey &&
      !e.altKey &&
      !/INPUT|TEXTAREA|SELECT/.test((document.activeElement || {}).tagName || "")
    ) {
      var searchLink = document.querySelector(".topbar-search");
      if (searchLink) {
        e.preventDefault();
        window.location.href = searchLink.getAttribute("href");
      }
    }
  });
})();
