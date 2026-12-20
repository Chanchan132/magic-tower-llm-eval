// The referee computes every cell and outcome during the archive build.
(() => {
  const params = new URLSearchParams(location.search);
  function activate(id, name, update) {
    const group = document.getElementById(id);
    const buttons = Array.from(group.querySelectorAll("button"));
    const key = b => b.dataset.seed || b.textContent.trim();
    function select(button) {
      for (const b of buttons) b.setAttribute("aria-pressed", String(b === button));
      update(button);
    }
    for (const b of buttons) b.addEventListener("click", () => {
      select(b);
      const url = new URL(location.href);
      if (b === buttons[0]) url.searchParams.delete(name);
      else url.searchParams.set(name, key(b));
      history.replaceState(history.state, "", url);
    });
    select(buttons.find(b => key(b) === params.get(name)) || buttons[0]);
    group.hidden = false;
  }
  activate("rc4-seeds", "seed", b => {
    const seed = b.dataset.seed;
    for (const table of document.querySelectorAll("#rc4-tables table"))
      table.hidden = table.dataset.scope !== seed;
    for (const p of document.querySelectorAll("[data-seed-note]"))
      p.hidden = seed !== "all" && p.dataset.seedNote !== seed;
  });
  activate("rc4-choices", "b2", b => {
    const {hp, damage, final, observed} = b.dataset;
    document.getElementById("r4-in").textContent = hp;
    document.getElementById("r4-dmg").textContent = damage;
    document.getElementById("r4-final").textContent = final;
    document.getElementById("rc4-out").classList.toggle("won", Number(final) > 0);
    for (const label of document.querySelectorAll("#rc4-out small"))
      label.hidden = label.dataset.sample !== observed;
  });
})();
