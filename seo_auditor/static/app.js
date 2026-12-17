// Findings filtering (works on frozen demo pages too, since it only hides
// already-rendered rows) and live crawl progress polling.
(function () {
  "use strict";
  var buttons = document.querySelectorAll(".filter-btn");
  var search = document.getElementById("finding-search");
  var rows = document.querySelectorAll("#findings-table tbody tr[data-severity]");
  var activeFilter = "all";

  function applyFilter() {
    var needle = search ? search.value.toLowerCase() : "";
    rows.forEach(function (row) {
      var severityOk =
        activeFilter === "all" || row.getAttribute("data-severity") === activeFilter;
      var textOk = !needle || row.textContent.toLowerCase().indexOf(needle) !== -1;
      row.style.display = severityOk && textOk ? "" : "none";
    });
  }
  buttons.forEach(function (button) {
    button.addEventListener("click", function () {
      buttons.forEach(function (other) {
        other.classList.remove("is-active");
      });
      button.classList.add("is-active");
      activeFilter = button.getAttribute("data-filter");
      applyFilter();
    });
  });
  if (search) search.addEventListener("input", applyFilter);

  if (window.SEO_AUDITOR_RUN_ID) {
    var statusEl = document.getElementById("run-status");
    var progressEl = document.getElementById("run-progress");
    var timer = window.setInterval(function () {
      fetch("/api/runs/" + window.SEO_AUDITOR_RUN_ID + "/status")
        .then(function (response) {
          return response.json();
        })
        .then(function (data) {
          if (statusEl) statusEl.textContent = data.status;
          if (progressEl) {
            progressEl.textContent =
              data.progress + " (" + data.pages_crawled + " pages)";
          }
          if (data.status !== "running") {
            window.clearInterval(timer);
            window.location.reload();
          }
        })
        .catch(function () {
          /* keep polling; a transient failure is not a finished crawl */
        });
    }, 1500);
  }

  // Research section pills: highlight the section in view.
  var pills = document.querySelectorAll(".section-pills a[href^='#']");
  if (pills.length && "IntersectionObserver" in window) {
    var byId = {};
    pills.forEach(function (pill) {
      byId[pill.getAttribute("href").slice(1)] = pill;
    });
    var spy = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting && byId[entry.target.id]) {
            pills.forEach(function (pill) {
              pill.classList.remove("is-active");
            });
            byId[entry.target.id].classList.add("is-active");
          }
        });
      },
      { rootMargin: "-15% 0px -70% 0px" }
    );
    Object.keys(byId).forEach(function (id) {
      var section = document.getElementById(id);
      if (section) spy.observe(section);
    });
  }
})();
