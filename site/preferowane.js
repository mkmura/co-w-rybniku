"use strict";

/* Zakładka „Preferowane”: osobisty plan tygodnia.
   Przy zajęciach (konkretny dzień i godzina, np. Aerial Kids w poniedziałek o 18:00, poziom średni) i przy wydarzeniach
   dotyka się imienia osoby (osoby wpisuje użytkownik: dzieci, partner, on sam), a zakładka układa wszystko po dniach i godzinach, osobno dla każdego.
   Można też obserwować frazę (np. „przesypywanki bazalab”): kolejne terminy pojawiają się wtedy jako propozycje
   i trafiają do planu po dotknięciu imienia. Plan pamięta przeglądarka (localStorage), bo strona nie ma kont,
   więc na innym telefonie trzeba go ustawić od nowa.
   Korzysta z $, el, fold, span, dayTitle, addDays, weekday, longDate, TODAY i EVENTS z app.js oraz z Shared i Zajecia. */
window.Preferowane = (() => {
  const KEY = "cwr-plan-v2";
  const OLD_KEY = "cwr-plan-v1"; // wersja z trzema stałymi osobami, przenosimy ją przy pierwszym wczytaniu
  const COLORS = ["#d94f8a", "#2468a8", "#1a8a8f", "#c9680f", "#c0392b", "#6a4fb0", "#8a6a1a", "#4a4a4a"];
  const MAX_PEOPLE = COLORS.length;
  const MAX_ITEMS = 300;
  const DAY_FULL = ["poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota", "niedziela"];
  const DAY_SHORT = ["pn", "wt", "śr", "cz", "pt", "sb", "nd"];

  let store = load();
  let weekOffset = 0; // 0 = tydzień, w którym jest dziś
  let mode = "week"; // "week" albo "month": podsumowanie tygodniowe albo miesięczne
  let monthOffset = 0; // 0 = miesiąc, w którym jest dziś
  let selDay = null; // dzień wybrany w widoku miesiąca
  let who = -1; // -1 = wszyscy, inaczej numer (id) osoby
  let built = false;

  /** Osoby wpisuje użytkownik: { id, name, color }. W wpisach planu osoby są po id, więc usunięcie jednej nie przestawia reszty. */
  function load() {
    const fresh = { people: [], nextId: 1, items: [], follows: [] };
    try {
      let v = JSON.parse(localStorage.getItem(KEY) || "null");
      if (!v) {
        const old = JSON.parse(localStorage.getItem(OLD_KEY) || "null");
        if (old && Array.isArray(old.names)) v = { people: old.names.slice(0, 3).map((name, id) => ({ id, name, color: COLORS[id] })), nextId: 3, items: old.items, follows: old.follows };
      }
      if (!v || typeof v !== "object") return fresh;
      const people = (Array.isArray(v.people) ? v.people : []).filter((x) => x && Number.isInteger(x.id) && typeof x.name === "string").slice(0, MAX_PEOPLE)
        .map((x) => ({ id: x.id, name: x.name.trim().slice(0, 20) || "?", color: COLORS.includes(x.color) ? x.color : COLORS[0] }));
      const ids = new Set(people.map((x) => x.id));
      const items = (Array.isArray(v.items) ? v.items : [])
        .filter((i) => i && typeof i.k === "string" && Array.isArray(i.people))
        .map((i) => ({ ...i, people: i.people.filter((id) => ids.has(id)) })).filter((i) => i.people.length).slice(0, MAX_ITEMS);
      const follows = (Array.isArray(v.follows) ? v.follows : []).filter((f) => f && typeof f.q === "string" && f.q.trim()).slice(0, 40);
      return { people, nextId: Math.max(Number(v.nextId) || 1, ...people.map((x) => x.id + 1)), items, follows };
    } catch (err) {
      return fresh;
    }
  }
  function save() {
    try { localStorage.setItem(KEY, JSON.stringify(store)); } catch (err) { /* tryb prywatny: plan działa do zamknięcia karty */ }
  }

  const personOf = (id) => store.people.find((x) => x.id === id);
  const colorOf = (id) => (personOf(id) ? personOf(id).color : "var(--rule)");
  const nameOf = (id) => (personOf(id) ? personOf(id).name : "?");

  /** Dodaje osobę i zwraca jej id (albo null, gdy imię jest puste, zajęte albo osób jest już za dużo). */
  function addPerson(rawName) {
    const name = String(rawName || "").trim().slice(0, 20);
    if (!name || store.people.length >= MAX_PEOPLE || store.people.some((x) => fold(x.name) === fold(name))) return null;
    const color = COLORS.find((c) => !store.people.some((x) => x.color === c)) || COLORS[0];
    const id = store.nextId++;
    store.people.push({ id, name, color });
    save();
    return id;
  }

  function removePerson(id) {
    store.people = store.people.filter((x) => x.id !== id);
    store.items.forEach((i) => { i.people = i.people.filter((x) => x !== id); });
    store.items = store.items.filter((i) => i.people.length);
    if (who === id) who = -1;
    save();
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

  /** Rząd przycisków z imionami. Dotknięcie dopisuje wpis do planu (make() daje jego dane) albo go zdejmuje.
      Na końcu jest „+ osoba”, żeby dopisać kogoś od razu przy zajęciach; nowa osoba trafia do tego wpisu. */
  function chips(k, make, label, onChange) {
    const box = el("div", { class: "who", role: "group", "aria-label": label });
    const done = () => { draw(); refreshMarks(); if (onChange) onChange(); };
    const draw = () => {
      box.replaceChildren(...store.people.map((person) => el("button", {
        type: "button", class: "pchip", "aria-pressed": String(!!find(k) && find(k).people.includes(person.id)), style: `--pc:${person.color}`,
        onclick: () => {
          setPerson(k, make, person.id, !(find(k) && find(k).people.includes(person.id)));
          done();
        },
      }, person.name)), store.people.length < MAX_PEOPLE ? el("button", { type: "button", class: "pchip add", onclick: () => showAdd() }, store.people.length ? "+ osoba" : "+ Dodaj osobę, np. Ja") : null);
    };
    const showAdd = () => {
      const input = el("input", { type: "text", maxlength: "20", placeholder: "Imię", autocomplete: "off", "aria-label": "Imię nowej osoby" });
      const form = el("form", { class: "addp", onsubmit: (e) => {
        e.preventDefault();
        const id = addPerson(input.value);
        if (id == null) { input.setCustomValidity("Wpisz imię, które jeszcze nie jest na liście"); input.reportValidity(); return; }
        setPerson(k, make, id, true);
        done();
      } }, input, el("button", { type: "submit", class: "pchip add" }, "Dodaj"));
      input.addEventListener("input", () => input.setCustomValidity(""));
      box.replaceChildren(form);
      input.focus();
    };
    draw();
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
    const first = p.item && p.item.people.length ? p.item.people[0] : null;
    return el("article", { class: "pl" + (sugg ? " sugg" : ""), style: `--pc:${sugg || first == null ? "var(--rule)" : colorOf(first)}` },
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

  const addMonth = (ym, n) => {
    const t = Number(ym.slice(0, 4)) * 12 + Number(ym.slice(5, 7)) - 1 + n;
    return `${Math.floor(t / 12)}-${pad((t % 12) + 1)}`;
  };
  const monthStart = () => `${addMonth(TODAY.slice(0, 7), monthOffset)}-01`;
  const lastOfMonth = (first) => addDays(`${addMonth(first.slice(0, 7), 1)}-01`, -1);
  const weekStart = () => addDays(mondayOf(TODAY), weekOffset * 7);
  const weeksBetween = (date) => Math.floor((utc(mondayOf(date)) - utc(mondayOf(TODAY))) / (7 * 864e5));
  const monthsBetween = (date) => (Number(date.slice(0, 4)) - Number(TODAY.slice(0, 4))) * 12 + Number(date.slice(5, 7)) - Number(TODAY.slice(5, 7));

  /** Daty widoku: 7 dni tygodnia albo wszystkie dni miesiąca. */
  function datesInView() {
    if (mode === "week") return Array.from({ length: 7 }, (_, i) => addDays(weekStart(), i));
    const first = monthStart();
    const n = Number(lastOfMonth(first).slice(8));
    return Array.from({ length: n }, (_, i) => addDays(first, i));
  }

  /** Podsumowanie widoku: ile terminów ma każde z dzieci. Zwraca tekst do ekranu i do skopiowania. */
  function summary(dates) {
    const entries = dates.flatMap((d) => planFor(d).map((p) => ({ date: d, p })));
    const total = entries.length;
    const per = store.people.map((x) => [x.name, entries.filter((e) => e.p.item.people.includes(x.id)).length]).filter(([, c]) => c > 0);
    const term = Shared.plural(total, "termin", "terminy", "terminów");
    const span = mode === "week" ? "w tym tygodniu" : "w tym miesiącu";
    const line = total ? `${total} ${term} ${span}${who === -1 && per.length ? ": " + per.map(([n, c]) => `${n} ${c}`).join(", ") : ""}.` : `Nic w planie ${span}.`;
    return { entries, total, line };
  }

  /** Plan jako zwykły tekst, do wysłania komuś w wiadomości. */
  function planText(dates, entries) {
    const label = mode === "week" ? `${shortDate(dates[0])} – ${shortDate(dates[6])}` : `${cap(MONTHS[Number(dates[0].slice(5, 7)) - 1])} ${dates[0].slice(0, 4)}`;
    const who2 = who === -1 ? "" : ` (${nameOf(who)})`;
    const lines = [`Plan: ${label}${who2}`];
    for (const d of dates) {
      const day = entries.filter((e) => e.date === d);
      if (!day.length) continue;
      lines.push("", `${cap(DAY_FULL[dayIdx(d)])}, ${shortDate(d)}`);
      day.forEach(({ p }) => lines.push(`${p.time ? p.time.replace("–", "-") + " " : ""}${p.title} (${p.item.people.map(nameOf).join(", ")})${p.place ? ", " + p.place : ""}`));
    }
    return lines.join("\n");
  }

  function appendLoose(root, rerender) {
    const loose = store.items.filter((it) => it.type === "course" && (who === -1 || it.people.includes(who)));
    if (!loose.length) return;
    root.append(el("h2", { class: "day" }, "Zajęcia bez ustalonego dnia", el("small", {}, "zapytaj o termin")));
    loose.forEach((it) => root.append(row({ item: it, k: it.k, time: null, title: it.title, place: it.place, url: it.url, make: () => it }, rerender)));
  }

  function dayBlock(root, date, rerender) {
    const rows = [...planFor(date).map((p) => row(p, rerender)), ...suggestionsFor(date).map((ev) => row(eventAsEntry(ev), rerender))];
    root.append(el("h2", { class: "day" + (date === TODAY ? " now" : "") + (rows.length ? "" : " free") },
      dayTitle(date), el("small", {}, date === TODAY ? "dziś" : rows.length ? "" : "wolne")));
    rows.forEach((r) => root.append(r));
    return rows.length;
  }

  function renderWeek(root, rerender) {
    const dates = datesInView();
    let any = 0;
    dates.forEach((d) => { any += dayBlock(root, d, rerender); });
    appendLoose(root, rerender);
    const sunday = dates[6];
    const next = EVENTS.filter((ev) => span(ev)[0] > sunday && isFollowed(ev) && !find(`e:${ev.id}`) && who === -1).sort((a, b) => a.start.localeCompare(b.start))[0];
    if (next) {
      const date = span(next)[0];
      root.append(el("div", { class: "nextsugg" },
        el("p", { class: "meta" }, `Najbliższa późniejsza propozycja: ${cap(DAY_FULL[dayIdx(date)])}, ${shortDate(date)}, ${next.title}.`),
        el("button", { type: "button", class: "btn alt", onclick: () => { weekOffset = Math.max(0, weeksBetween(date)); render(); window.scrollTo({ top: 0 }); } }, "Pokaż ten tydzień")));
    } else if (!any) {
      root.append(el("p", { class: "count" }, "W tym tygodniu nic nie ma w planie."));
    }
  }

  function renderMonth(root, rerender) {
    const first = monthStart();
    const last = lastOfMonth(first);
    const ym = first.slice(0, 7);
    if (!selDay || selDay.slice(0, 7) !== ym) selDay = TODAY.slice(0, 7) === ym ? TODAY : first;
    const grid = el("div", { class: "fmgrid", role: "grid", "aria-label": `Plan: ${MONTHS[Number(ym.slice(5)) - 1]} ${ym.slice(0, 4)}` });
    DAY_SHORT.forEach((d) => grid.append(el("span", { class: "fmhead" }, d)));
    for (let d = mondayOf(first); d <= addDays(mondayOf(last), 6); d = addDays(d, 1)) {
      const inMonth = d.slice(0, 7) === ym;
      const people = new Set(planFor(d).flatMap((p) => (who === -1 ? p.item.people : [who])));
      const sugg = suggestionsFor(d).length > 0;
      const dots = el("span", { class: "fmdots" }, [...people].sort((x, y) => x - y).map((id) => el("i", { style: `--pc:${colorOf(id)}` })), sugg ? el("i", { class: "hollow" }) : null);
      grid.append(el("button", {
        type: "button", class: "fmday" + (inMonth ? "" : " out") + (d === TODAY ? " today" : ""), "aria-pressed": String(d === selDay), "aria-label": `${dayTitle(d)}${people.size ? ", w planie" : ""}`,
        onclick: () => { selDay = d; render(); },
      }, String(Number(d.slice(8))), inMonth ? dots : null));
    }
    root.append(grid);
    root.append(el("p", { class: "meta fmlegend" }, "Kolorowa kropka: coś jest w planie. Pusta kropka: propozycja z obserwowanych. Dotknij dnia, żeby zobaczyć szczegóły."));
    dayBlock(root, selDay, rerender);
    appendLoose(root, rerender);
  }

  async function copyPlan(text, holder) {
    holder.replaceChildren();
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch (err) {
      // schowek bywa zablokowany (np. w podglądzie): pokazujemy tekst do ręcznego skopiowania
      const area = el("textarea", { readonly: "readonly", rows: "8", "aria-label": "Plan do skopiowania" }, text);
      holder.append(el("p", { class: "meta" }, "Nie udało się skopiować samo. Zaznacz poniższy tekst i skopiuj go."), area);
      area.focus();
      area.select();
      return false;
    }
  }

  function render() {
    build();
    syncControls();
    const root = $("fv-list");
    root.replaceChildren();
    const nothing = store.items.length === 0 && store.follows.length === 0;
    $("fv-empty").hidden = !nothing;
    $("fv-nav").hidden = nothing;
    $("fv-who").hidden = nothing;
    $("fv-mode").hidden = nothing;
    $("fv-sumrow").hidden = nothing;
    $("fv-copybox").replaceChildren();
    if (nothing) {
      $("fv-empty-1").textContent = "Tu ułożysz swój plan.";
      $("fv-empty-2").textContent = store.people.length
        ? "Otwórz zajęcia albo wydarzenie i dotknij imienia w bloku „Dodaj do planu”. Pojawi się tu we właściwym dniu i o właściwej godzinie. Możesz też dodać coś własnego poniżej."
        : "Zacznij od wpisania, dla kogo układasz plan: dzieci, partnera, siebie. Potem otwórz zajęcia albo wydarzenie i dotknij imienia w bloku „Dodaj do planu”.";
      renderExtra();
      if (!store.people.length) peopleDetails.open = true;
      return;
    }
    const dates = datesInView();
    const sum = summary(dates);
    $("fv-count").textContent = sum.line;
    const copy = $("fv-copy");
    copy.hidden = sum.total === 0;
    copy.textContent = "Kopiuj jako tekst";
    copy.onclick = async () => {
      const ok = await copyPlan(planText(dates, sum.entries), $("fv-copybox"));
      if (ok) { copy.textContent = "Skopiowano"; setTimeout(() => { copy.textContent = "Kopiuj jako tekst"; }, 2000); }
    };
    const rerender = () => render();
    if (mode === "month") renderMonth(root, rerender); else renderWeek(root, rerender);
    renderExtra();
  }

  function syncControls() {
    if (mode === "week") {
      const monday = weekStart();
      $("fv-week-label").textContent = (weekOffset === 0 ? "Ten tydzień: " : weekOffset === 1 ? "Przyszły tydzień: " : "") + `${shortDate(monday)} – ${shortDate(addDays(monday, 6))}`;
      $("fv-prev").disabled = weekOffset <= 0;
      $("fv-next").disabled = weekOffset >= 52;
    } else {
      const first = monthStart();
      $("fv-week-label").textContent = `${cap(MONTHS[Number(first.slice(5, 7)) - 1])} ${first.slice(0, 4)}`;
      $("fv-prev").disabled = monthOffset <= 0;
      $("fv-next").disabled = monthOffset >= 12;
    }
    document.querySelectorAll("[data-fvmode]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.fvmode === mode)));
    const holder = $("fv-who");
    holder.replaceChildren(...[["Wszyscy", -1], ...store.people.map((x) => [x.name, x.id, x.color])].map(([name, id, color]) => el("button", {
      type: "button", class: "chip", "aria-pressed": String(who === id), style: id >= 0 ? `--cat:${color}` : null,
      onclick: () => { who = id; render(); },
    }, id >= 0 ? el("i", { class: "dot", "aria-hidden": "true" }) : null, name)));
  }

  // --- Dodatki pod planem: obserwowane frazy, własny wpis, imiona ---------------------------------------

  let peopleBox, whoBox, peopleDetails, ownErr;
  const draft = { who: new Set() };

  function renderExtra() {
    const list = $("fv-follows");
    if (!list) return;
    list.replaceChildren(...store.follows.map((f, i) => el("button", {
      type: "button", class: "chip", "aria-pressed": "true", "aria-label": `Przestań obserwować: ${f.q}`,
      onclick: () => { store.follows.splice(i, 1); save(); refreshMarks(); render(); },
    }, `${f.q} ×`)));
    $("fv-follows-sum").textContent = `Obserwowane wydarzenia (${store.follows.length})`;

    // osoby: zmiana imienia i usuwanie (usuwanie w dwóch krokach, bo kasuje wpisy tej osoby z planu)
    peopleBox.replaceChildren(...store.people.map((x) => {
      const input = el("input", { type: "text", value: x.name, maxlength: "20", autocomplete: "off", "aria-label": `Imię: ${x.name}`, style: `border-left: 6px solid ${x.color}` });
      input.addEventListener("change", () => { x.name = input.value.trim().slice(0, 20) || x.name; save(); render(); });
      let armed = false;
      const del = el("button", { type: "button", class: "btn alt", onclick: () => {
        if (!armed) {
          armed = true;
          del.textContent = "Na pewno? Wpisy tej osoby znikną z planu";
          setTimeout(() => { armed = false; del.textContent = "Usuń"; }, 4000);
          return;
        }
        removePerson(x.id);
        refreshMarks();
        render();
      } }, "Usuń");
      return el("div", { class: "personrow" }, input, del);
    }));
    $("fv-people-sum").textContent = `Osoby w planie (${store.people.length})`;

    draft.who = new Set([...draft.who].filter((id) => personOf(id)));
    whoBox.replaceChildren(...(store.people.length
      ? store.people.map((x) => el("button", {
        type: "button", class: "pchip", "aria-pressed": String(draft.who.has(x.id)), style: `--pc:${x.color}`,
        onclick: (e) => { draft.who.has(x.id) ? draft.who.delete(x.id) : draft.who.add(x.id); e.currentTarget.setAttribute("aria-pressed", String(draft.who.has(x.id))); ownErr.textContent = ""; },
      }, x.name))
      : [el("span", { class: "meta" }, "Najpierw dodaj osobę w sekcji „Osoby w planie”.")]));
  }

  function build() {
    if (built) return;
    built = true;
    const extra = $("fv-extra");

    // osoby
    peopleBox = el("div", { class: "namesbox" });
    const nameInput = el("input", { type: "text", maxlength: "20", placeholder: "Imię, np. Ja albo imię dziecka", autocomplete: "off", "aria-label": "Imię nowej osoby" });
    nameInput.addEventListener("input", () => nameInput.setCustomValidity(""));
    const personForm = el("form", { class: "row", onsubmit: (e) => {
      e.preventDefault();
      if (addPerson(nameInput.value) == null) {
        nameInput.setCustomValidity(store.people.length >= MAX_PEOPLE ? `Można dodać najwyżej ${MAX_PEOPLE} osób` : "Wpisz imię, którego nie ma jeszcze na liście");
        nameInput.reportValidity();
        return;
      }
      nameInput.value = "";
      render();
    } },
      el("label", { class: "field grow" }, el("span", { class: "sr" }, "Dodaj osobę"), nameInput),
      el("button", { type: "submit", class: "btn" }, "Dodaj"));
    peopleDetails = el("details", { class: "fvbox" },
      el("summary", { id: "fv-people-sum" }, "Osoby w planie (0)"),
      el("p", { class: "meta" }, "Wpisz, dla kogo układasz plan: dzieci, partnera, siebie. Każdy ma swój kolor i widzisz plan osobno albo razem."),
      peopleBox, personForm);
    extra.append(peopleDetails);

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
    const title = el("input", { type: "text", placeholder: "Np. basen z babcią", maxlength: "80", autocomplete: "off", required: "required" });
    const date = el("input", { type: "date", required: "required", value: TODAY });
    const time = el("input", { type: "time" });
    const weekly = el("input", { type: "checkbox" });
    whoBox = el("div", { class: "who", role: "group", "aria-label": "Dla kogo" });
    ownErr = el("p", { class: "meta err", role: "alert" });
    const form = el("form", { class: "ownform", onsubmit: (e) => {
      e.preventDefault();
      const text = title.value.trim();
      if (!text || !/^\d{4}-\d{2}-\d{2}$/.test(date.value) || store.items.length >= MAX_ITEMS) return;
      const people = draft.who.size ? [...draft.who].sort((x, y) => x - y) : store.people.length === 1 ? [store.people[0].id] : [];
      if (!people.length) { ownErr.textContent = store.people.length ? "Wybierz, dla kogo jest ten wpis." : "Najpierw dodaj osobę w sekcji „Osoby w planie”."; return; }
      ownErr.textContent = "";
      store.items.push({ k: `x:${Date.now()}`, type: "custom", title: text.slice(0, 80), date: date.value, time: time.value || null, weekly: weekly.checked, people });
      save();
      title.value = ""; time.value = ""; weekly.checked = false;
      weekOffset = Math.max(0, weeksBetween(date.value));
      monthOffset = Math.max(0, monthsBetween(date.value));
      selDay = date.value;
      render();
      window.scrollTo({ top: 0 });
    } },
      el("label", { class: "ownfield" }, "Co", title),
      el("label", { class: "ownfield" }, "Dzień", date),
      el("label", { class: "ownfield" }, "Godzina", time),
      el("label", { class: "ownfield inline" }, weekly, " Co tydzień w ten dzień"),
      el("p", { class: "meta" }, "Dla kogo:"), whoBox, ownErr,
      el("button", { type: "submit", class: "btn" }, "Dodaj do planu"));
    extra.append(el("details", { class: "fvbox" }, el("summary", {}, "Dodaj własny wpis"),
      el("p", { class: "meta" }, "Coś, czego nie ma w kalendarzu: spotkanie, basen, zajęcia z ogłoszenia na Facebooku."), form));

    extra.append(el("p", { class: "meta fvnote" }, "Plan zapisuje się w tej przeglądarce, na tym urządzeniu. Na innym telefonie albo komputerze trzeba go ułożyć od nowa."));

    $("fv-prev").addEventListener("click", () => { if (mode === "week") weekOffset = Math.max(0, weekOffset - 1); else monthOffset = Math.max(0, monthOffset - 1); render(); });
    $("fv-next").addEventListener("click", () => { if (mode === "week") weekOffset = Math.min(52, weekOffset + 1); else monthOffset = Math.min(12, monthOffset + 1); render(); });
    document.querySelectorAll("[data-fvmode]").forEach((b) => b.addEventListener("click", () => {
      if (b.dataset.fvmode === mode) return;
      mode = b.dataset.fvmode;
      if (mode === "month") { monthOffset = Math.max(0, monthsBetween(addDays(weekStart(), 3))); selDay = null; }
      else weekOffset = Math.max(0, selDay ? weeksBetween(selDay) : 0);
      render();
    }));
  }

  return { render, mark, eventPlanner, coursePlanner, isFollowed, toggleFollow, refreshMarks };
})();
