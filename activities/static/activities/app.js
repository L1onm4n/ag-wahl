/* Ergänzungen im Browser. Alle Seiten funktionieren auch ohne JavaScript. */
document.addEventListener("DOMContentLoaded", () => {
  /* Meldungen nach einer Aktion: mit Sprungmarke unten einblenden. */
  const messages = document.querySelector(".messages");
  if (messages && location.hash) {
    messages.classList.add("floating");
    messages.querySelectorAll(".alert").forEach((alert) => {
      const close = document.createElement("button");
      close.type = "button";
      close.className = "dismiss";
      close.textContent = "×";
      close.setAttribute("aria-label", "Meldung schließen");
      close.addEventListener("click", () => alert.remove());
      alert.appendChild(close);
    });
  }

  /* Hell/Dunkel umschalten; die Wahl merkt sich der Browser. */
  document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
    const label = button.querySelector("[data-theme-label]");
    const show = () => {
      const dark = document.documentElement.dataset.theme === "dark";
      button.setAttribute("aria-pressed", String(dark));
      label.textContent = dark ? "Hell" : "Dunkel";
      button.title = dark ? "Zur hellen Ansicht wechseln" : "Zur dunklen Ansicht wechseln";
    };
    button.hidden = false;
    show();
    button.addEventListener("click", () => {
      const dark = document.documentElement.dataset.theme !== "dark";
      if (dark) document.documentElement.dataset.theme = "dark";
      else delete document.documentElement.dataset.theme;
      try { localStorage.setItem("ag-theme", dark ? "dark" : "light"); } catch (e) {}
      show();
    });
  });

  /* Doppeltes Absenden verhindern. */
  document.querySelectorAll('form[method="post"]').forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (form.dataset.sent) event.preventDefault();
      form.dataset.sent = "1";
    });
  });
  window.addEventListener("pageshow", () => {
    document.querySelectorAll("form[data-sent]").forEach((form) => delete form.dataset.sent);
  });

  /* Foto per Ziehen und Ablegen (wie die Upload-Fläche in Agora). */
  document.querySelectorAll(".upload").forEach((zone) => {
    ["dragenter", "dragover"].forEach((type) =>
      zone.addEventListener(type, () => zone.classList.add("drag-over")));
    ["dragleave", "drop"].forEach((type) =>
      zone.addEventListener(type, () => zone.classList.remove("drag-over")));
  });

  document.querySelectorAll("[data-print]").forEach((button) => {
    button.hidden = false;
    button.addEventListener("click", () => window.print());
  });

  /* Suche und Filter auf der Wahlseite. */
  const filters = document.querySelector("[data-filters]");
  if (!filters) return;
  filters.hidden = false;
  const search = filters.querySelector("[data-search]");
  const day = filters.querySelector("[data-day]");
  const onlyOpen = filters.querySelector("[data-only-open]");
  const none = document.querySelector("[data-no-results]");
  const status = document.querySelector("[data-result-count]");

  const apply = () => {
    const term = search.value.trim().toLocaleLowerCase("de");
    let shown = 0;
    document.querySelectorAll(".category").forEach((group) => {
      let inGroup = 0;
      group.querySelectorAll(".ag-card").forEach((card) => {
        const match =
          (!term || card.dataset.text.toLocaleLowerCase("de").includes(term)) &&
          (!day.value || card.dataset.weekday === day.value) &&
          (!onlyOpen || !onlyOpen.checked || card.dataset.open === "1");
        card.hidden = !match;
        if (match) inGroup += 1;
      });
      group.hidden = inGroup === 0;
      shown += inGroup;
    });
    none.hidden = shown !== 0;
    status.textContent = `${shown} AGs angezeigt`;
  };
  filters.addEventListener("input", apply);
  filters.addEventListener("submit", (event) => event.preventDefault());
  apply();
});
