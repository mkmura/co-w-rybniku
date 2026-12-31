"use strict";

/* Zakładka „Preferowane”: wydarzenia, które użytkownik obserwuje.
   Obserwuje się frazę (np. „przesypywanki bazalab”), więc kolejne terminy tego samego wydarzenia trafiają tu same,
   gdy tylko pojawią się w kalendarzu. Lista jest zapamiętana w przeglądarce (localStorage), bo strona nie ma kont,
   więc na innym telefonie albo w innej przeglądarce trzeba ją ustawić od nowa.
   Korzysta z $, el, fold, span, dayTitle i EVENTS z app.js, które wywołuje dopiero po starcie strony. */
window.Preferowane = (() => {
  const KEY = "cwr-obserwowane-v1";
  const MAX = 40;
  let follows = load();

  function load() {
    try {
      const v = JSON.parse(localStorage.getItem(KEY) || "[]");
      return Array.isArray(v) ? v.filter((f) => f && typeof f.q === "string" && f.q.trim()).slice(0, MAX) : [];
    } catch (err) {
      return [];
    }
  }
  function save() {
    try { localStorage.setItem(KEY, JSON.stringify(follows)); } catch (err) { /* tryb prywatny: działa do zamknięcia karty */ }
  }

  const words = (q) => fold(q).split(/[^a-z0-9]+/).filter(Boolean);
  const keyOf = (q) => words(q).join(" ");
  const hay = (ev) => fold(`${ev.title} ${ev.venue || ""}`);
  const matches = (ev, f) => {
    const w = words(f.q);
    const h = hay(ev);
    return w.length > 0 && w.every((x) => h.includes(x));
  };
  const isFollowed = (ev) => follows.some((f) => matches(ev, f));

  /** Dotknięcie gwiazdki: kończy obserwowanie, jeśli wydarzenie już pasuje do czegoś, a w przeciwnym razie dodaje jego tytuł. */
  function toggle(ev) {
    if (isFollowed(ev)) follows = follows.filter((f) => !matches(ev, f));
    else add(ev.title);
    save();
    return isFollowed(ev);
  }

  function add(phrase) {
    const q = String(phrase || "").trim().slice(0, 80);
    if (words(q).length === 0 || follows.some((f) => keyOf(f.q) === keyOf(q))) return false;
    if (follows.length >= MAX) follows.shift();
    follows.push({ q, label: q });
    save();
    return true;
  }

  function remove(i) {
    follows.splice(i, 1);
    save();
  }

  const upcoming = () => EVENTS.filter(isFollowed).sort((a, b) => a.start.localeCompare(b.start));

  function updateBadge() {
    const n = follows.length ? upcoming().length : 0;
    const badge = $("fav-count");
    badge.hidden = n === 0;
    badge.textContent = String(n);
  }

  function render() {
    build();
    $("fv-chips").replaceChildren(...follows.map((f, i) => el("button", {
      type: "button", class: "chip", "aria-pressed": "true", "aria-label": `Przestań obserwować: ${f.label}`,
      onclick: () => { remove(i); window.dispatchEvent(new Event("zajecia-change")); },
    }, `${f.label} ×`)));
    $("fv-chips").hidden = follows.length === 0;

    const root = $("fv-list");
    root.replaceChildren();
    const list = upcoming();
    $("fv-empty").hidden = list.length > 0;
    if (!list.length) {
      $("fv-empty-1").textContent = follows.length ? "Na razie nic nie pasuje do tego, co obserwujesz." : "Nic jeszcze nie obserwujesz.";
      $("fv-empty-2").textContent = follows.length
        ? "Nowe terminy pojawią się tu same, gdy tylko trafią do kalendarza."
        : "Wpisz wyżej słowa, np. „przesypywanki bazalab”, albo otwórz dowolne wydarzenie i dotknij „Obserwuj takie wydarzenia”.";
    }
    const [from] = [TODAY];
    const ongoing = list.filter((ev) => span(ev)[0] < from);
    const groups = new Map();
    for (const ev of list) {
      const s = span(ev)[0];
      if (s < from) continue;
      if (!groups.has(s)) groups.set(s, []);
      groups.get(s).push(ev);
    }
    if (ongoing.length) {
      root.append(el("h2", { class: "day" }, "Trwa teraz", el("small", {}, String(ongoing.length))));
      ongoing.forEach((ev) => root.append(eventRow(ev)));
    }
    for (const key of [...groups.keys()].sort()) {
      root.append(el("h2", { class: "day" + (key === TODAY ? " now" : "") }, dayTitle(key), el("small", {}, key === TODAY ? "Dziś" : "")));
      groups.get(key).forEach((ev) => root.append(eventRow(ev)));
    }
    const n = list.length;
    $("fv-count").textContent = follows.length
      ? `${n} ${Shared.plural(n, "nadchodzące wydarzenie", "nadchodzące wydarzenia", "nadchodzących wydarzeń")}. Lista jest zapamiętana w tej przeglądarce.`
      : "";
  }

  let built = false;
  function build() {
    if (built) return;
    built = true;
    $("fv-form").addEventListener("submit", (e) => {
      e.preventDefault();
      const input = $("fv-q");
      if (add(input.value)) input.value = "";
      window.dispatchEvent(new Event("zajecia-change"));
    });
  }

  return { render, isFollowed, toggle, add, updateBadge, count: () => follows.length };
})();
