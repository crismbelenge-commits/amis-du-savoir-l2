document.addEventListener("DOMContentLoaded", function () {
  const menuButton = document.querySelector(".menu-toggle");
  const nav = document.querySelector(".nav");
  if (menuButton && nav) {
    menuButton.addEventListener("click", function () {
      const opened = document.body.classList.toggle("nav-open");
      menuButton.setAttribute("aria-expanded", String(opened));
      menuButton.setAttribute("aria-label", opened ? "Fermer le menu" : "Ouvrir le menu");
    });
    nav.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", function () {
        document.body.classList.remove("nav-open");
        menuButton.setAttribute("aria-expanded", "false");
      });
    });
  }
  const chatHistory = document.querySelector(".chat-history");
  if (chatHistory) chatHistory.scrollTop = chatHistory.scrollHeight;

  if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    const items = document.querySelectorAll(".reveal");
    if ("IntersectionObserver" in window) {
      const observer = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            observer.unobserve(entry.target);
          }
        });
      }, { threshold: 0.12 });
      items.forEach(function (item) { observer.observe(item); });
    } else {
      items.forEach(function (item) { item.classList.add("is-visible"); });
    }
  } else {
    document.querySelectorAll(".reveal").forEach(function (item) { item.classList.add("is-visible"); });
  }
    // Afficher / masquer le mot de passe sur la page de connexion
  const passwordInput = document.querySelector(
    '.auth-card input[name="password"]'
  );

  if (passwordInput) {
    const toggleButton = document.createElement("button");
    toggleButton.type = "button";
    toggleButton.textContent = "Afficher";
    toggleButton.className = "password-toggle";
    toggleButton.setAttribute("aria-pressed", "false");
    toggleButton.setAttribute("aria-label", "Afficher le mot de passe");

    passwordInput.insertAdjacentElement("afterend", toggleButton);

    toggleButton.addEventListener("click", function () {
      const isHidden = passwordInput.type === "password";

      passwordInput.type = isHidden ? "text" : "password";
      toggleButton.textContent = isHidden ? "Masquer" : "Afficher";
      toggleButton.setAttribute("aria-pressed", String(isHidden));
      toggleButton.setAttribute(
        "aria-label",
        isHidden ? "Masquer le mot de passe" : "Afficher le mot de passe"
      );
    });
  }
});

/* =====================================================================
   MODE SOMBRE (PERSISTANCE LOCALSTORAGE)
   ===================================================================== */
(function () {
  const storageKey = "amis_du_savoir_dark_mode";
  const btn = document.getElementById("theme-toggle");

  function applyTheme(isDark) {
    document.body.classList.toggle("dark-mode", isDark);
    if (btn) {
      btn.textContent = isDark ? "☀️ Clair" : "🌙 Sombre";
      btn.setAttribute("aria-pressed", isDark ? "true" : "false");
    }
  }

  const saved = localStorage.getItem(storageKey) === "1";
  applyTheme(saved);

  if (btn) {
    btn.addEventListener("click", function () {
      const nextDark = !document.body.classList.contains("dark-mode");
      localStorage.setItem(storageKey, nextDark ? "1" : "0");
      applyTheme(nextDark);
    });
  }
})();