// The public site's only script: the theme switch, the section highlight in the bar, "Copy link" and "Print"
// buttons, and sending the contact form without leaving the page. Everything works without it; the buttons
// that need it stay hidden until it runs.
(function () {
  "use strict";
  var root = document.documentElement;

  function currentTheme() {
    if (root.dataset.theme === "light" || root.dataset.theme === "dark") return root.dataset.theme;
    return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }

  function label(button) {
    var next = currentTheme() === "dark" ? "light" : "dark";
    button.setAttribute("aria-label", "Switch to " + next + " theme");
    button.setAttribute("title", "Switch to " + next + " theme");
  }

  document.querySelectorAll("[data-theme-toggle]").forEach(function (button) {
    button.hidden = false;
    label(button);
    button.addEventListener("click", function () {
      var next = currentTheme() === "dark" ? "light" : "dark";
      root.dataset.theme = next;
      try { localStorage.setItem("theme", next); } catch (e) { /* private mode */ }
      label(button);
    });
  });

  // Paper is always light: switch for the print, then put the reader's choice back.
  var themeBeforePrint = null;
  window.addEventListener("beforeprint", function () {
    themeBeforePrint = root.dataset.theme || "";
    root.dataset.theme = "light";
  });
  window.addEventListener("afterprint", function () {
    if (themeBeforePrint === null) return;
    if (themeBeforePrint) root.dataset.theme = themeBeforePrint; else delete root.dataset.theme;
    themeBeforePrint = null;
  });
  document.querySelectorAll("[data-print]").forEach(function (button) {
    button.hidden = false;
    button.addEventListener("click", function () { window.print(); });
  });

  // "Copy link" next to the share links.
  document.querySelectorAll("[data-copy]").forEach(function (button) {
    if (!navigator.clipboard) return;
    button.hidden = false;
    var text = button.querySelector("[data-copy-label]");
    button.addEventListener("click", function () {
      navigator.clipboard.writeText(button.getAttribute("data-copy")).then(function () {
        if (text) text.textContent = "Copied";
        setTimeout(function () { if (text) text.textContent = "Copy link"; }, 2000);
      });
    });
  });

  // Mark the section in view in the bar.
  var links = Array.prototype.slice.call(document.querySelectorAll(".nav a[href^='/#']"));
  if ("IntersectionObserver" in window && links.length && location.pathname === "/") {
    var byId = {};
    links.forEach(function (link) { byId[link.getAttribute("href").slice(2)] = link; });
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        links.forEach(function (link) { link.removeAttribute("aria-current"); });
        var link = byId[entry.target.id];
        if (link) link.setAttribute("aria-current", "true");
      });
    }, { rootMargin: "-40% 0px -55% 0px" });
    Object.keys(byId).forEach(function (id) {
      var section = document.getElementById(id);
      if (section) observer.observe(section);
    });
  }

  // Send the contact form as JSON and show the answer in place.
  var form = document.querySelector("[data-contact]");
  if (form && window.fetch) {
    var status = form.querySelector("[data-status]");
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      if (!form.reportValidity()) return;
      var button = form.querySelector("button[type=submit]");
      var data = {};
      new FormData(form).forEach(function (value, key) { data[key] = String(value); });
      button.disabled = true;
      status.className = "status";
      status.textContent = "Sending…";
      fetch("/api/contact", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data)
      }).then(function (response) {
        return response.json().catch(function () { return {}; }).then(function (body) {
          if (!response.ok) throw new Error(body.detail || "That didn't send. Please try again.");
          status.textContent = body.message || "Thanks, your message is on its way.";
          form.reset();
        });
      }).catch(function (error) {
        status.className = "status error";
        status.textContent = error.message || "That didn't send. Please try again.";
      }).then(function () { button.disabled = false; });
    });
  }
})();
