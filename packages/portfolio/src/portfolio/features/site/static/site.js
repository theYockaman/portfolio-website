// The public site's only script: the theme switch, the section highlight in the side navigation, and sending
// the contact form without leaving the page. Everything works without it.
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
    var text = button.querySelector("[data-theme-label]");
    if (text) text.textContent = currentTheme() === "dark" ? "Dark" : "Light";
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

  // Mark the section in view in the side navigation.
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
