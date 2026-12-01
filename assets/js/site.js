/* JYInvesting Securities Report — web edition.
   Progressive enhancement only: the handout renders without JS. */
(function () {
  "use strict";

  var root = document.documentElement;
  var body = document.body;
  var params = new URLSearchParams(location.search);
  var pages = Array.prototype.slice.call(document.querySelectorAll(".page"));
  var chips = Array.prototype.slice.call(document.querySelectorAll(".chip"));
  var toggle = document.getElementById("zoom-toggle");
  var STORE_KEY = "jy-zoom";

  /* ---- verification / single-page mode: ?page=3&u=2 ---------------------- */
  if (params.has("u")) {
    root.style.setProperty("--u", params.get("u") + "px");
  }
  if (params.has("page")) {
    var wanted = parseInt(params.get("page"), 10);
    body.classList.add("single");
    pages.forEach(function (page) {
      if (parseInt(page.dataset.page, 10) !== wanted) {
        page.remove();
      }
    });
    pages = pages.filter(function (page) {
      return parseInt(page.dataset.page, 10) === wanted;
    });
  }

  /* ---- zoom: fit-to-width (default) or true 1:1 physical size ------------ */
  function setZoom(actual) {
    body.classList.toggle("actual", actual);
    if (toggle) {
      toggle.textContent = actual ? "Fit width" : "1:1 size";
      toggle.setAttribute("aria-pressed", actual ? "true" : "false");
    }
    try {
      localStorage.setItem(STORE_KEY, actual ? "actual" : "fit");
    } catch (err) {
      /* storage can be blocked; the toggle still works for this visit */
    }
  }

  if (toggle) {
    toggle.addEventListener("click", function () {
      setZoom(!body.classList.contains("actual"));
    });
    var saved = null;
    try {
      saved = localStorage.getItem(STORE_KEY);
    } catch (err) {
      saved = null;
    }
    if (saved === "actual") {
      setZoom(true);
    }
  }

  /* ---- current-page highlighting ---------------------------------------- */
  function markActive(number) {
    chips.forEach(function (chip) {
      var isActive = chip.getAttribute("href") === "#page-" + number;
      if (isActive) {
        chip.setAttribute("aria-current", "true");
        var strip = chip.parentNode;
        if (strip && strip.scrollWidth > strip.clientWidth) {
          strip.scrollTo({
            left: chip.offsetLeft - strip.clientWidth / 2 + chip.offsetWidth / 2,
            behavior: "smooth"
          });
        }
      } else {
        chip.removeAttribute("aria-current");
      }
    });
  }

  if ("IntersectionObserver" in window && pages.length) {
    var visible = new Map();
    var observer = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          visible.set(entry.target, entry.isIntersecting ? entry.intersectionRatio : 0);
        });
        var best = null;
        visible.forEach(function (ratio, page) {
          if (ratio > 0 && (!best || ratio > visible.get(best))) {
            best = page;
          }
        });
        if (best) {
          markActive(best.dataset.page);
        }
      },
      { threshold: [0, 0.15, 0.4, 0.75, 1], rootMargin: "-72px 0px -40% 0px" }
    );
    pages.forEach(function (page) {
      observer.observe(page);
    });
  }

  /* ---- keyboard navigation between pages -------------------------------- */
  function scrollToPage(index) {
    var page = pages[Math.max(0, Math.min(pages.length - 1, index))];
    if (!page) {
      return;
    }
    var top = page.getBoundingClientRect().top + window.scrollY - 76;
    window.scrollTo({ top: top, behavior: "smooth" });
  }

  function currentIndex() {
    var closest = 0;
    var bestDistance = Infinity;
    pages.forEach(function (page, index) {
      var distance = Math.abs(page.getBoundingClientRect().top - 76);
      if (distance < bestDistance) {
        bestDistance = distance;
        closest = index;
      }
    });
    return closest;
  }

  document.addEventListener("keydown", function (event) {
    if (event.defaultPrevented || event.metaKey || event.ctrlKey || event.altKey) {
      return;
    }
    var tag = (event.target.tagName || "").toLowerCase();
    if (tag === "input" || tag === "textarea" || tag === "select") {
      return;
    }
    var index = currentIndex();
    if (event.key === "ArrowRight" || event.key === "PageDown") {
      scrollToPage(index + 1);
      event.preventDefault();
    } else if (event.key === "ArrowLeft" || event.key === "PageUp") {
      scrollToPage(index - 1);
      event.preventDefault();
    } else if (event.key === "Home") {
      scrollToPage(0);
      event.preventDefault();
    } else if (event.key === "End") {
      scrollToPage(pages.length - 1);
      event.preventDefault();
    }
  });

  /* ---- deep links: keep the target clear of the fixed bar ----------------- */
  function offsetTo(target) {
    var rect = target.getBoundingClientRect();
    var top = rect.top + window.scrollY - 76;
    window.scrollTo({ top: Math.max(0, top), behavior: "smooth" });
  }

  function revealHash() {
    if (!location.hash) {
      return;
    }
    var target = document.getElementById(location.hash.slice(1));
    if (!target) {
      return;
    }
    var rect = target.getBoundingClientRect();
    if (rect.top < 76 || rect.top > window.innerHeight * 0.6) {
      offsetTo(target);
    }
  }

  window.addEventListener("hashchange", revealHash);
  window.addEventListener("load", function () {
    window.setTimeout(revealHash, 60);
  });
})();
