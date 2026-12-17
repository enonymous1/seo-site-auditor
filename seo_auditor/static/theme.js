// Light/Dark/Auto theme control. Stored value is the MODE, not the
// resolved theme; Auto follows the system live.
(function () {
  "use strict";
  var KEY = "seo-auditor-theme-mode";
  var ICONS = {
    light:
      '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4.4" fill="#f59e0b"/><g stroke="#f59e0b" stroke-width="2.2" stroke-linecap="round"><line x1="12" y1="2.5" x2="12" y2="5"/><line x1="12" y1="19" x2="12" y2="21.5"/><line x1="2.5" y1="12" x2="5" y2="12"/><line x1="19" y1="12" x2="21.5" y2="12"/><line x1="5.2" y1="5.2" x2="7" y2="7"/><line x1="17" y1="17" x2="18.8" y2="18.8"/><line x1="18.8" y1="5.2" x2="17" y2="7"/><line x1="7" y1="17" x2="5.2" y2="18.8"/></g></svg>',
    dark:
      '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5z" fill="#3b82f6"/></svg>',
    auto:
      '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.6" fill="none" stroke="currentColor" stroke-width="2"/><path d="M12 3.4a8.6 8.6 0 0 1 0 17.2z" fill="#f59e0b"/></svg>',
  };
  var LABELS = { light: "Light", dark: "Dark", auto: "Auto" };

  function storedMode() {
    var mode = null;
    try {
      mode = window.localStorage.getItem(KEY);
    } catch (err) {
      mode = null;
    }
    return ICONS[mode] ? mode : "auto";
  }
  function resolved(mode) {
    if (mode !== "auto") return mode;
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }
  function apply(mode) {
    document.documentElement.setAttribute("data-theme", resolved(mode));
    document.documentElement.setAttribute("data-theme-mode", mode);
  }
  var mode = storedMode();
  apply(mode);

  window
    .matchMedia("(prefers-color-scheme: dark)")
    .addEventListener("change", function () {
      if (storedMode() === "auto") apply("auto");
    });

  document.addEventListener("DOMContentLoaded", function () {
    var button = document.getElementById("theme-button");
    var dropdown = document.getElementById("theme-dropdown");
    if (!button || !dropdown) return;
    function render() {
      var current = storedMode();
      button.innerHTML = ICONS[current];
      button.setAttribute("aria-label", "Theme: " + LABELS[current]);
      dropdown.querySelectorAll("[data-theme-mode]").forEach(function (item) {
        var itemMode = item.getAttribute("data-theme-mode");
        var active = itemMode === current;
        item.setAttribute("aria-checked", active ? "true" : "false");
        item.innerHTML =
          ICONS[itemMode] +
          "<span>" +
          LABELS[itemMode] +
          "</span>" +
          (active ? '<span class="check" aria-hidden="true">✓</span>' : "");
      });
    }
    render();
    button.addEventListener("click", function () {
      var open = dropdown.hidden;
      dropdown.hidden = !open;
      button.setAttribute("aria-expanded", open ? "true" : "false");
    });
    dropdown.querySelectorAll("[data-theme-mode]").forEach(function (item) {
      item.addEventListener("click", function () {
        var next = item.getAttribute("data-theme-mode");
        try {
          window.localStorage.setItem(KEY, next);
        } catch (err) {
          /* storage unavailable; theme still applies for this page */
        }
        apply(next);
        render();
        dropdown.hidden = true;
        button.setAttribute("aria-expanded", "false");
      });
    });
    document.addEventListener("click", function (event) {
      if (!dropdown.hidden && !event.target.closest(".theme-menu")) {
        dropdown.hidden = true;
        button.setAttribute("aria-expanded", "false");
      }
    });
  });
})();
