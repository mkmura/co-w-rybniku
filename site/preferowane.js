"use strict";

/* Zakładka „Preferowane”: osobisty plan tygodnia.
   Przy zajęciach (konkretny dzień i godzina, np. Aerial Kids w poniedziałek o 18:00, poziom średni) i przy wydarzeniach
   dotyka się imienia dziecka (albo „Ja”), a zakładka układa wszystko po dniach i godzinach, osobno dla każdego.
   Można też obserwować frazę (np. „przesypywanki bazalab”): kolejne terminy pojawiają się wtedy jako propozycje
   i trafiają do planu po dotknięciu imienia. Plan pamięta przeglądarka (localStorage), bo strona nie ma kont,
   więc na innym telefonie trzeba go ustawić od nowa.
   Korzysta z $, el, fold, span, dayTitle, addDays, weekday, longDate, TODAY i EVENTS z app.js oraz z Shared i Zajecia. */
window.Preferowane = (() => {
  const KEY = "cwr-plan-v1";
  const COLORS = ["#d94f8a", "#2468a8", "#1a8a8f"];
  const DEFAULT_NAMES = ["Córka", "Syn", "Ja"];
  const MAX_ITEMS = 300;
  const DAY_FULL = ["poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota", "niedziela"];
  const DAY_SHORT = ["pn", "wt", "śr", "cz", "pt", "sb", "nd"];

  let store = load();
  let weekOffset = 0; // 0 = tydzień, w którym jest dziś
  let who = -1; // -1 = wszyscy, inaczej numer osoby
  let built = false;

  function load() {
    const fresh = { names: [...DEFAULT_NAMES], items: [], follows: [] };
    try {
      const v = JSON.parse(localStorage.getItem(KEY) || "null");
      if (!v || typeof v !== "object") return fresh;
      const names = Array.isArray(v.names) && v.names.length === 3 ? v.names.map((n, i) => String(n || DEFAULT_NAMES[i]).slice(0, 20)) : fresh.names;
      const items = Array.isArray(v.items) ? v.items.filter((i) => i && typeof i.k === "string" && Array.isArray(i.people) && i.people.length).slice(0, MAX_ITEMS) : [];
      const follows = Array.isArray(v.follows) ? v.follows.filter((f) => f && typeof f.q === "string" && f.q.trim()).slice(0, 40) : [];
      return { names, items, follows };
    } catch (err) {
      return fresh;
    }
  }
  function save() {
    try { localStorage.setItem(KEY, JSON.stringify(store)); } catch (err) { /* tryb prywatny: plan działa do zamknięcia karty */ }
  }

  const find = (k) => store.items.find((i) => i.k === k);
  const dayIdx = (key) => (weekday(key) + 6) % 7; // 0 = poniedziałek, tak jak w danych zajęć
  const mondayOf = (key) => addDays(key, -dayIdx(key));
  const shortDate = (key) => `${Number(key.slice(8))} ${MONTHS_GEN[Number(key.slice(5, 7)) - 1]}`;

  // --- Obserwowane frazy -------------------------------------------------------------------------

  const words = (q) => fold(q).split(/[^a-z0-9]+/).filter(Boolean);
  const hay = (ev) => fold(`${ev.title} ${ev.venue || ""}`);
  const matches = (ev, f) => {
    const w = words(f.q);
    const h = hay(ev);
    return w.length > 0 && w.every((x) => h.includes(x));
  };
  const isFollowed = (ev) => store.follows.some((f) => matches(ev, f));

  /** Dotknięcie „Obserwuj”: kończy obserwowanie, jeśli wydarzenie już pasuje do jakiejś frazy, a inaczej dodaje jego tytuł. */
  function toggleFollow(ev) {
    if (isFollowed(ev)) store.follows = store.follows.filter((f) => !matches(ev, f));
    else addFollow(ev.title);
    save();
    refreshMarks();
    return isFollowed(ev);
  }

  function addFollow(phrase) {
    const q = String(phrase || "").trim().slice(0, 80);
    const key = words(q).join(" ");
    if (!key || store.follows.some((f) => words(f.q).join(" ") === key)) return false;
    if (store.follows.length >= 40) store.follows.shift();
    store.follows.push({ q });
    save();
    return true;
  }

  // --- Plan: osoby przy zajęciach i wydarzeniach ---------------------------------------------------

  function setPerson(k, make, person, on) {
    let item = find(k);
    if (!item) {
      if (!on || store.items.length >= MAX_ITEMS) return;
      item = { ...make(), k, people: [] };
      store.items.push(item);
    }
    const set = new Set(item.people);
    if (on) set.add(person); else set.delete(person);
    item.people = [...set].sort();
    if (!item.people.length) store.items = store.items.filter((x) => x !== item);
    save();
  }

  /** Rząd przycisków z imionami. Dotknięcie dopisuje wpis do planu (make() daje jego dane) albo go zdejmuje. */
  function chips(k, make, label, onChange) {
    const box = el("div", { class: "who", role: "group", "aria-label": label });
    const paint = () => box.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(!!find(k) && find(k).people.includes(Number(b.dataset.p)))));
    store.names.forEach((name, i) => box.append(el("button", {
      type: "button", class: "pchip", "data-p": String(i), "aria-pressed": "false", style: `--pc:${COLORS[i]}`,
      onclick: () => {
        const on = !(find(k) && find(k).people.includes(i));
        setPerson(k, make, i, on);
        paint();
        refreshMarks();
        if (onChange) onChange();
      },
    }, name)));
    paint();
    return box;
  }

  /** Blok „Dodaj do planu” w rozwiniętym wydarzeniu. */
  function eventPlanner(ev) {
    return el("div", { class: "planbox" },
      el("p", { class: "meta" }, "Dodaj do planu:"),
      chips(`e:${ev.id}`, () => ({
        type: "event", eid: ev.id, title: ev.title, date: span(ev)[0], time: ev.has_time ? ev.start.slice(11, 16) : null,
        place: [ev.venue, ev.district && !(ev.venue || "").includes(ev.district) ? ev.district : null].filter(Boolean).join(", "), url: ev.url || null,
      }), `Dodaj do planu: ${ev.title}`));
  }

  /** Blok „Dodaj do planu” w rozwiniętych zajęciach: osobna linia dla każdego terminu, żeby wybrać np. tylko poniedziałek 18:00. */
  function coursePlanner(c) {
    const base = { cid: c.id, title: c.title, place: [c.provider, c.venue].filter(Boolean).filter((x, i, a) => a.indexOf(x) === i).join(", "), url: c.url || null };
    const slots = (c.schedule || []).filter((s) => Number.isInteger(s.day));
    const box = el("div", { class: "planbox" }, el("p", { class: "meta" }, slots.length > 1 ? "Dodaj do planu wybrany termin:" : "Dodaj do planu:"));
    if (!slots.length) {
      box.append(chips(`c:${c.id}`, () => ({ type: "course", ...base }), `Dodaj do planu: ${c.title}`));
      return box;
    }
    const seen = new Set();
    slots.forEach((s) => {
      const k = `s:${c.id}|${s.day}|${s.start || ""}`;
      if (seen.has(k)) return;
      seen.add(k);
      const when = `${DAY_FULL[s.day]}${s.start ? " " + s.start : ""}${s.start && s.end ? "–" + s.end : ""}`;
      box.append(el("div", { class: "slotline" },
        el("p", { class: "slotname" }, cap(when), s.note ? el("span", { class: "meta" }, ` ${s.note}`) : null),
        chips(k, () => ({ type: "slot", day: s.day, start: s.start || null, end: s.end || null, note: s.note || null, ...base }), `Dodaj do planu: ${c.title}, ${when}`)));
    });
    return box;
  }

  // --- Gwiazdki przy wierszach list ----------------------------------------------------------------

  let eventById = null;
  function isMarked(node) {
    const { kind, id } = node.dataset;
    if (kind === "e") {
      if (find(`e:${id}`)) return true;
      eventById = eventById || new Map(EVENTS.map((e) => [e.id, e]));
      return !!eventById.get(id) && isFollowed(eventById.get(id));
    }
    return store.items.some((i) => i.cid === id);
  }
  function refreshMarks() {
    document.querySelectorAll(".fav[data-id]").forEach((n) => { n.hidden = !isMarked(n); });
  }
  /** Gwiazdka w wierszu wydarzenia (kind "e") albo zajęć (kind "c"); pokazuje się, gdy pozycja jest w planie albo obserwowana. */
  function mark(kind, id) {
    const node = el("span", { class: "fav", title: "W Twoich preferowanych", "data-kind": kind, "data-id": id }, "★");
    node.hidden = !isMarked(node);
    return node;
  }

  // --- Widok tygodnia -------------------------------------------------------------------------------

  const courseOf = (item) => (item.cid && window.Zajecia ? Zajecia.byId(item.cid) : null);

  /** Wpisy z planu na jeden dzień: zajęcia z tego dnia tygodnia, wydarzenia z tą datą i własne wpisy. */
  function planFor(date) {
    const out = [];
    for (const it of store.items) {
      if (who !== -1 && !it.people.includes(who)) continue;
      if (it.type === "slot") {
        if (it.day !== dayIdx(date)) continue;
        const live = courseOf(it);
        if (live && ((live.starts && live.starts > date) || (live.ends && live.ends < date))) continue;
        const time = it.start ? (it.end ? `${it.start}–${it.end}` : it.start) : null;
        out.push({ item: it, k: it.k, time, sort: it.start || "99:99", title: it.title, place: it.place, note: it.note, url: it.url, make: () => it });
      } else if (it.type === "event" && it.date === date) {
        out.push({ item: it, k: it.k, time: it.time, sort: it.time || "99:99", title: it.title, place: it.place, url: it.url, make: () => it });
      } else if (it.type === "custom" && (it.date === date || (it.weekly && it.date <= date && dayIdx(it.date) === dayIdx(date)))) {
        out.push({ item: it, k: it.k, time: it.time, sort: it.time || "99:99", title: it.title, note: it.weekly ? "co tydzień" : null, make: () => it });
      }
    }
    return out.sort((a, b) => a.sort.localeCompare(b.sort) || a.title.localeCompare(b.title, "pl"));
  }

  /** Wydarzenia z obserwowanych fraz, których jeszcze nie ma w planie. */
  const suggestionsFor = (date) => (who !== -1 ? [] : EVENTS.filter((ev) => span(ev)[0] === date && isFollowed(ev) && !find(`e:${ev.id}`))
    .sort((a, b) => a.start.localeCompare(b.start)));

  function row(p, rerender) {
    const url = p.url && Shared.safeUrl(p.url);
    const sugg = !!p.suggested;
    const first = p.item && p.item.people.length ? p.item.people[0] : 0;
    return el("article", { class: "pl" + (sugg ? " sugg" : ""), style: `--pc:${sugg ? "var(--rule)" : COLORS[first]}` },
      el("span", { class: "time" + (p.time ? "" : " none") }, p.time ? p.time.split("–")[0] : "bez godziny",
        p.time && p.time.includes("–") ? el("small", { class: "end" }, `do ${p.time.split("–")[1]}`) : null),
      el("span", {},
        url ? el("a", { class: "title", href: url, target: "_blank", rel: "noopener", style: "display:block" }, p.title) : el("span", { class: "title", style: "display:block" }, p.title),
        p.place ? el("span", { class: "meta", style: "display:block" }, p.place) : null,
        p.note ? el("span", { class: "meta", style: "display:block" }, sugg ? p.note : cap(p.note)) : null,
        sugg ? el("span", { class: "tag", style: "display:block" }, "Propozycja z obserwowanych. Dotknij imienia, żeby dodać do planu.") : null,
        chips(p.k, p.make, `Plan: ${p.title}`, rerender)));
  }

  function eventAsEntry(ev) {
    return {
      suggested: true, k: `e:${ev.id}`, time: ev.has_time ? ev.start.slice(11, 16) : null, title: ev.title, url: ev.url,
      place: [ev.venue, ev.district && !(ev.venue || "").includes(ev.district) ? ev.district : null].filter(Boolean).join(", "),
      make: () => ({ type: "event", eid: ev.id, title: ev.title, date: span(ev)[0], time: ev.has_time ? ev.start.slice(11, 16) : null, place: [ev.venue].filter(Boolean).join(", "), url: ev.url || null }),
    };
  }

  function render() {
    build();
    syncControls();
    const root = $("fv-list");
    root.replaceChildren();
    const nothing = store.items.length === 0 && store.follows.length === 0;
    $("fv-empty").hidden = !nothing;
    $("fv-count").textContent = "";
    $("fv-nav").hidden = nothing;
    $("fv-who").hidden = nothing;
    if (nothing) {
      $("fv-empty-1").textContent = "Tu ułożysz tydzień dzieci.";
      $("fv-empty-2").textContent = "Otwórz zajęcia albo wydarzenie i dotknij imienia dziecka w bloku „Dodaj do planu”. Pojawi się tu we właściwym dniu i o właściwej godzinie. Możesz też dodać coś własnego poniżej.";
      renderExtra();
      return;
    }
    const rerender = () => render();
    const monday = addDays(mondayOf(TODAY), weekOffset * 7);
    let any = false;
    for (let i = 0; i < 7; i++) {
      const date = addDays(monday, i);
      const rows = [...planFor(date).map((p) => row(p, rerender)), ...suggestionsFor(date).map((ev) => row(eventAsEntry(ev), rerender))];
      any = any || rows.length > 0;
      root.append(el("h2", { class: "day" + (date === TODAY ? " now" : "") + (rows.length ? "" : " free") },
        dayTitle(date), el("small", {}, date === TODAY ? "dziś" : rows.length ? "" : "wolne")));
      rows.forEach((r) => root.append(r));
    }

    const loose = store.items.filter((it) => it.type === "course" && (who === -1 || it.people.includes(who)));
    if (loose.length) {
      root.append(el("h2", { class: "day" }, "Zajęcia bez ustalonego dnia", el("small", {}, "zapytaj o termin")));
      loose.forEach((it) => root.append(row({ item: it, k: it.k, time: null, title: it.title, place: it.place, url: it.url, make: () => it }, rerender)));
    }

    const sunday = addDays(monday, 6);
    const next = EVENTS.filter((ev) => span(ev)[0] > sunday && isFollowed(ev) && !find(`e:${ev.id}`) && who === -1).sort((a, b) => a.start.localeCompare(b.start))[0];
    if (next) {
      const date = span(next)[0];
      root.append(el("div", { class: "nextsugg" },
        el("p", { class: "meta" }, `Najbliższa późniejsza propozycja: ${cap(DAY_FULL[dayIdx(date)])}, ${shortDate(date)}, ${next.title}.`),
        el("button", { type: "button", class: "btn alt", onclick: () => { weekOffset = Math.floor((utc(mondayOf(date)) - utc(mondayOf(TODAY))) / (7 * 864e5)); render(); window.scrollTo({ top: 0 }); } }, "Pokaż ten tydzień")));
    } else if (!any && (store.items.length || store.follows.length)) {
      root.append(el("p", { class: "count" }, "W tym tygodniu nic nie ma w planie."));
    }
    renderExtra();
  }

  function syncControls() {
    const monday = addDays(mondayOf(TODAY), weekOffset * 7);
    $("fv-week-label").textContent = (weekOffset === 0 ? "Ten tydzień: " : weekOffset === 1 ? "Przyszły tydzień: " : "") + `${shortDate(monday)} – ${shortDate(addDays(monday, 6))}`;
    $("fv-prev").disabled = weekOffset <= 0;
    $("fv-next").disabled = weekOffset >= 52;
    const holder = $("fv-who");
    holder.replaceChildren(...[["Wszyscy", -1], ...store.names.map((n, i) => [n, i])].map(([name, i]) => el("button", {
      type: "button", class: "chip", "aria-pressed": String(who === i), style: i >= 0 ? `--cat:${COLORS[i]}` : null,
      onclick: () => { who = i; render(); },
    }, i >= 0 ? el("i", { class: "dot", "aria-hidden": "true" }) : null, name)));
  }

  // --- Dodatki pod planem: obserwowane frazy, własny wpis, imiona ---------------------------------------

  function renderExtra() {
    const list = $("fv-follows");
    if (!list) return;
    list.replaceChildren(...store.follows.map((f, i) => el("button", {
      type: "button", class: "chip", "aria-pressed": "true", "aria-label": `Przestań obserwować: ${f.q}`,
      onclick: () => { store.follows.splice(i, 1); save(); refreshMarks(); render(); },
    }, `${f.q} ×`)));
    $("fv-follows-sum").textContent = `Obserwowane wydarzenia (${store.follows.length})`;
  }

  function build() {
    if (built) return;
    built = true;
    const extra = $("fv-extra");

    // obserwowane frazy
    const followInput = el("input", { id: "fv-q", type: "text", placeholder: "Np. przesypywanki bazalab", autocomplete: "off", maxlength: "80" });
    const followForm = el("form", { class: "row", onsubmit: (e) => { e.preventDefault(); if (addFollow(followInput.value)) followInput.value = ""; refreshMarks(); render(); } },
      el("label", { class: "field grow" }, el("span", { class: "sr" }, "Obserwuj frazę"), followInput),
      el("button", { type: "submit", class: "btn" }, "Obserwuj"));
    extra.append(el("details", { class: "fvbox" },
      el("summary", { id: "fv-follows-sum" }, "Obserwowane wydarzenia (0)"),
      el("p", { class: "meta" }, "Gdy w kalendarzu pojawi się wydarzenie z tymi słowami w nazwie albo miejscu, zobaczysz je w planie jako propozycję. Obserwować możesz też z poziomu wydarzenia."),
      followForm,
      el("div", { class: "chips wrapchips", id: "fv-follows", role: "group", "aria-label": "Obserwowane" })));

    // własny wpis
    const draft = { who: new Set() };
    const title = el("input", { type: "text", placeholder: "Np. basen z babcią", maxlength: "80", autocomplete: "off", required: "required" });
    const date = el("input", { type: "date", required: "required", value: TODAY });
    const time = el("input", { type: "time" });
    const weekly = el("input", { type: "checkbox" });
    const whoBox = el("div", { class: "who", role: "group", "aria-label": "Dla kogo" });
    store.names.forEach((n, i) => whoBox.append(el("button", {
      type: "button", class: "pchip", "aria-pressed": "false", style: `--pc:${COLORS[i]}`,
      onclick: (e) => { draft.who.has(i) ? draft.who.delete(i) : draft.who.add(i); e.currentTarget.setAttribute("aria-pressed", String(draft.who.has(i))); },
    }, n)));
    const form = el("form", { class: "ownform", onsubmit: (e) => {
      e.preventDefault();
      const text = title.value.trim();
      if (!text || !/^\d{4}-\d{2}-\d{2}$/.test(date.value) || store.items.length >= MAX_ITEMS) return;
      const people = draft.who.size ? [...draft.who].sort() : [0];
      store.items.push({ k: `x:${Date.now()}`, type: "custom", title: text.slice(0, 80), date: date.value, time: time.value || null, weekly: weekly.checked, people });
      save();
      title.value = ""; time.value = ""; weekly.checked = false;
      weekOffset = Math.max(0, Math.floor((utc(mondayOf(date.value)) - utc(mondayOf(TODAY))) / (7 * 864e5)));
      render();
      window.scrollTo({ top: 0 });
    } },
      el("label", { class: "ownfield" }, "Co", title),
      el("label", { class: "ownfield" }, "Dzień", date),
      el("label", { class: "ownfield" }, "Godzina", time),
      el("label", { class: "ownfield inline" }, weekly, " Co tydzień w ten dzień"),
      el("p", { class: "meta" }, "Dla kogo:"), whoBox,
      el("button", { type: "submit", class: "btn" }, "Dodaj do planu"));
    extra.append(el("details", { class: "fvbox" }, el("summary", {}, "Dodaj własny wpis"),
      el("p", { class: "meta" }, "Coś, czego nie ma w kalendarzu: spotkanie, basen, zajęcia z ogłoszenia na Facebooku."), form));

    // imiona
    const names = el("div", { class: "namesbox" });
    store.names.forEach((n, i) => {
      const input = el("input", { type: "text", value: n, maxlength: "20", autocomplete: "off", "aria-label": `Imię ${i + 1}`, style: `border-left: 6px solid ${COLORS[i]}` });
      input.addEventListener("change", () => { store.names[i] = input.value.trim().slice(0, 20) || DEFAULT_NAMES[i]; input.value = store.names[i]; save(); render(); });
      names.append(input);
    });
    extra.append(el("details", { class: "fvbox" }, el("summary", {}, "Zmień imiona"),
      el("p", { class: "meta" }, "Wpisz imiona dzieci zamiast „Córka” i „Syn”. Imiona zobaczysz od razu w planie, a przy zajęciach po ponownym otwarciu."), names));

    extra.append(el("p", { class: "meta fvnote" }, "Plan zapisuje się w tej przeglądarce, na tym urządzeniu. Na innym telefonie albo komputerze trzeba go ułożyć od nowa."));

    $("fv-prev").addEventListener("click", () => { weekOffset = Math.max(0, weekOffset - 1); render(); });
    $("fv-next").addEventListener("click", () => { weekOffset = Math.min(52, weekOffset + 1); render(); });
  }

  return { render, mark, eventPlanner, coursePlanner, isFollowed, toggleFollow, refreshMarks };
})();
