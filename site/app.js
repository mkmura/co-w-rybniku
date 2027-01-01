"use strict";

const DAYS = ["niedziela", "poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota"];
const DAYS_SHORT = ["pn", "wt", "śr", "cz", "pt", "sb", "nd"];
const MONTHS = ["styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec", "lipiec", "sierpień", "wrzesień", "październik", "listopad", "grudzień"];
const MONTHS_GEN = ["stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca", "lipca", "sierpnia", "września", "października", "listopada", "grudnia"];
const RANGES = [["today", "Dziś"], ["weekend", "Weekend"], ["week", "7 dni"], ["all", "Wszystko"]];

const $ = (id) => document.getElementById(id);
const state = { tab: "events", range: "all", free: false, q: "", city: "all", district: "all", cats: new Set(), view: "list", day: null, month: null, pages: 1, ongoingOpen: false };
const DAY_PAGE = 7; // tyle dni z wydarzeniami pokazujemy naraz, resztę na życzenie
let lastSig = "";
let DATA = { events: [], sources: [] };
let EVENTS = [];
let TODAY = warsawToday();
let HAS_COURSES = false;
let HAS_CAMPS = false;
let HAS_BDAYS = false;
let HAS_PLACES = false;
const labels = {};

// --- Daty (wszystko liczymy na tekstowych kluczach YYYY-MM-DD, bez stref czasowych) -------------

function warsawToday() {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Warsaw" }).format(new Date());
}
const utc = (key) => new Date(key + "T12:00:00Z");
const keyOf = (d) => d.toISOString().slice(0, 10);
const addDays = (key, n) => keyOf(new Date(utc(key).getTime() + n * 864e5));
const weekday = (key) => utc(key).getUTCDay(); // 0 = niedziela
const pad = (n) => String(n).padStart(2, "0");
const longDate = (key) => `${Number(key.slice(8))} ${MONTHS_GEN[Number(key.slice(5, 7)) - 1]}`;
const dayTitle = (key) => `${cap(DAYS[weekday(key)])}, ${longDate(key)}`;
const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);

function span(ev) {
  const from = ev.start.slice(0, 10);
  let to = ev.end ? ev.end.slice(0, 10) : from;
  if (ev.end && ev.end.slice(11, 16) === "00:00" && to > from) to = addDays(to, -1); // koniec o północy = poprzedni dzień
  return [from, to < from ? from : to];
}

function rangeBounds() {
  if (state.day) return [state.day, state.day];
  switch (state.range) {
    case "today": return [TODAY, TODAY];
    case "week": return [TODAY, addDays(TODAY, 6)];
    case "weekend": {
      const wd = weekday(TODAY);
      if (wd === 6) return [TODAY, addDays(TODAY, 1)];
      if (wd === 0) return [TODAY, TODAY];
      return [addDays(TODAY, 6 - wd), addDays(TODAY, 7 - wd)];
    }
    default: return [TODAY, "9999-12-31"];
  }
}

// --- Filtry ------------------------------------------------------------------------------------

const fold = (s) => (s || "").toLowerCase().replace(/ł/g, "l").normalize("NFD").replace(/[\u0300-\u036f]/g, "");

function passesBase(ev) {
  if (state.free && ev.free !== true) return false;
  if (state.city !== "all" && ev.city !== state.city) return false;
  if (state.district !== "all" && ev.district !== state.district) return false;
  if (state.cats.size && !ev.categories.some((c) => state.cats.has(c))) return false;
  if (state.q) {
    const hay = fold([ev.title, ev.venue, ev.district, ev.description, ev.categories.join(" ")].join(" "));
    if (!state.q.split(/\s+/).every((w) => hay.includes(fold(w)))) return false;
  }
  return true;
}

function visible() {
  const [from, to] = rangeBounds();
  return EVENTS.filter((ev) => {
    const [s, e] = span(ev);
    return passesBase(ev) && e >= from && s <= to;
  });
}

// --- Render: lista -----------------------------------------------------------------------------

function el(tag, attrs = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === false || v == null) continue;
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat(Infinity)) if (kid != null && kid !== false) node.append(kid);
  return node;
}

function renderList() {
  const root = $("list");
  root.replaceChildren();
  const events = visible();
  $("empty").hidden = events.length > 0;
  const [from] = rangeBounds();

  const sig = JSON.stringify([state.range, state.free, state.q, state.city, state.district, [...state.cats], state.day]);
  if (sig !== lastSig) { lastSig = sig; state.pages = 1; } // nowy filtr zaczyna od pierwszych dni

  const ongoing = events.filter((ev) => span(ev)[0] < from);
  const groups = new Map();
  for (const ev of events) {
    const s = span(ev)[0];
    if (s < from) continue;
    if (!groups.has(s)) groups.set(s, []);
    groups.get(s).push(ev);
  }
  if (ongoing.length) {
    // wystawy i inne długie wydarzenia: zwinięte, bo inaczej zajmują pierwszy ekran
    root.append(foldHeader("Trwa w tym czasie", String(ongoing.length), state.ongoingOpen, () => { state.ongoingOpen = !state.ongoingOpen; renderList(); }));
    if (state.ongoingOpen) ongoing.forEach((ev) => root.append(eventRow(ev)));
  }
  const keys = [...groups.keys()].sort();
  const shown = state.day ? keys : keys.slice(0, state.pages * DAY_PAGE);
  for (const key of shown) {
    const rel = key === TODAY ? "Dziś" : key === addDays(TODAY, 1) ? "Jutro" : "";
    root.append(el("h2", { class: "day" + (key === TODAY ? " now" : "") }, dayTitle(key), el("small", {}, rel)));
    groups.get(key).forEach((ev) => root.append(eventRow(ev)));
  }
  if (shown.length < keys.length) {
    const rest = keys.slice(shown.length).reduce((n, k) => n + groups.get(k).length, 0);
    root.append(el("div", { class: "more-days" },
      el("button", { type: "button", class: "btn", onclick: () => { state.pages++; renderList(); } },
        `Pokaż kolejne dni (jeszcze ${rest} ${Shared.plural(rest, "wydarzenie", "wydarzenia", "wydarzeń")})`)));
  }
}

/** Nagłówek dnia, który zwija i rozwija listę pod sobą (klawiatura: Enter i spacja). */
function foldHeader(title, label, open, onToggle, extra = "") {
  return el("h2", {
    class: "day fold" + extra, role: "button", tabindex: "0", "aria-expanded": String(open),
    onclick: onToggle,
    onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onToggle(); } },
  }, title, el("small", {}, `${label} ${open ? "▾" : "▸"}`));
}

function eventRow(ev) {
  const [s, e] = span(ev);
  const time = ev.has_time ? ev.start.slice(11, 16) : "";
  const place = [ev.venue, ev.district && !(ev.venue || "").includes(ev.district) ? ev.district : null].filter(Boolean).join(", ");
  const favMark = Preferowane.mark("e", ev.id);
  const tags = el("div", { class: "tags" },
    favMark,
    ev.free === true ? el("span", { class: "plate" }, "za darmo") : null,
    e > s ? el("span", { class: "until" }, `do ${longDate(e)}`) : null,
    ev.city !== "Rybnik" ? el("span", { class: "tag" }, ev.city) : null,
    ev.categories.filter((c) => c !== "Inne").slice(0, 2).map((c) => el("span", { class: "tag" }, c)),
  );
  const row = el("article", { class: "ev", "data-open": "false" });
  const head = el("button", { type: "button", "aria-expanded": "false" },
    el("span", { class: "time" + (time ? "" : " none") }, time || (e > s ? "kilka dni" : "bez godziny")),
    el("span", {},
      el("span", { class: "title", style: "display:block" }, ev.title),
      place ? el("span", { class: "meta", style: "display:block" }, place) : null,
      tags),
  );
  const more = el("div", { class: "more" });
  head.addEventListener("click", () => {
    const open = row.dataset.open !== "true";
    row.dataset.open = String(open);
    head.setAttribute("aria-expanded", String(open));
    if (open && !more.childElementCount) fillMore(more, ev);
  });
  row.append(head, more);
  return row;
}

function fillMore(box, ev) {
  const src = ev.sources.map((x) => labels[x.key] || x.key);
  const price = ev.free === false && ev.price ? `Cena: ${ev.price}. ` : "";
  const parts = [
    ev.description ? el("p", {}, ev.description + (ev.description.length >= 400 ? "…" : "")) : null,
    ev.address || ev.venue || price ? el("p", { class: "meta" }, price + [ev.venue, ev.address].filter(Boolean).join(", ")) : null,
    Preferowane.eventPlanner(ev),
    el("div", { class: "actions" },
      ev.url ? el("a", { class: "btn alt", href: ev.url, target: "_blank", rel: "noopener" }, "Strona wydarzenia") : null,
      ev.ticket_url ? el("a", { class: "btn", href: ev.ticket_url, target: "_blank", rel: "noopener" }, "Bilety") : null,
      calendarMenu(ev),
      followButton(ev),
    ),
    el("p", { class: "meta" }, `Źródło: ${src.join(", ")}`),
  ];
  box.append(...parts.filter(Boolean));  // append(null) dopisałoby tekst „null”
}

/** „Obserwuj takie wydarzenia”: zapamiętuje tytuł, więc kolejne terminy trafią do planu w zakładce „Preferowane” jako propozycje. */
function followButton(ev) {
  const label = (on) => (on ? "★ Obserwujesz takie wydarzenia" : "☆ Obserwuj takie wydarzenia");
  const btn = el("button", { type: "button", class: "btn alt", "aria-pressed": String(Preferowane.isFollowed(ev)) }, label(Preferowane.isFollowed(ev)));
  btn.addEventListener("click", () => {
    const on = Preferowane.toggleFollow(ev);
    btn.setAttribute("aria-pressed", String(on));
    btn.textContent = label(on);
  });
  return btn;
}

// --- Kalendarz: Google i .ics ------------------------------------------------------------------

function calRange(ev) {
  const [s, e] = span(ev);
  if (!ev.has_time) return { allDay: true, from: s, to: addDays(e, 1) };
  const start = ev.start.slice(0, 16);
  let end = ev.end ? ev.end.slice(0, 16) : null;
  if (!end || end <= start) end = new Date(utc(s).getTime() - 12 * 36e5 + (Number(start.slice(11, 13)) + 2) * 36e5 + Number(start.slice(14, 16)) * 6e4).toISOString().slice(0, 16);
  return { allDay: false, from: start, to: end };
}

function googleLink(ev) {
  const r = calRange(ev);
  const f = (x) => (r.allDay ? x.replaceAll("-", "") : x.replace(/[-:]/g, "") + "00");
  const p = new URLSearchParams({ action: "TEMPLATE", text: ev.title, dates: `${f(r.from)}/${f(r.to)}`, ctz: "Europe/Warsaw", details: `${ev.description || ""}\n${ev.url || ""}`.trim(), location: [ev.venue, ev.address].filter(Boolean).join(", ") });
  return "https://calendar.google.com/calendar/render?" + p;
}

function downloadIcs(ev) {
  const r = calRange(ev);
  const esc = (t) => String(t || "").replace(/[\\;,]/g, (m) => "\\" + m).replace(/\n/g, "\\n");
  const utcStamp = (local) => new Date(local + ":00" + ev.start.slice(19)).toISOString().replace(/[-:]|\.\d{3}/g, "");
  const dt = r.allDay
    ? [`DTSTART;VALUE=DATE:${r.from.replaceAll("-", "")}`, `DTEND;VALUE=DATE:${r.to.replaceAll("-", "")}`]
    : [`DTSTART:${utcStamp(r.from)}`, `DTEND:${utcStamp(r.to)}`];
  const lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Co w Rybniku//PL", "BEGIN:VEVENT", `UID:${ev.id}@rybnik-wydarzenia`, `DTSTAMP:${new Date().toISOString().replace(/[-:]|\.\d{3}/g, "")}`, ...dt, `SUMMARY:${esc(ev.title)}`, `LOCATION:${esc([ev.venue, ev.address].filter(Boolean).join(", "))}`, `URL:${ev.url || ""}`, `DESCRIPTION:${esc(ev.description)}`, "END:VEVENT", "END:VCALENDAR"];
  const blob = new Blob([lines.join("\r\n") + "\r\n"], { type: "text/calendar;charset=utf-8" });
  const a = el("a", { href: URL.createObjectURL(blob), download: `${fold(ev.title).replace(/[^a-z0-9]+/g, "-").slice(0, 40) || "wydarzenie"}.ics` });
  document.body.append(a);
  a.click();
  a.remove();
}

function calendarMenu(ev) {
  const wrap = el("div", { class: "cal", "data-open": "false" });
  const btn = el("button", { type: "button", class: "btn alt", "aria-haspopup": "true", "aria-expanded": "false" }, "Dodaj do kalendarza");
  const menu = el("div", { class: "cal-menu" },
    el("a", { href: googleLink(ev), target: "_blank", rel: "noopener" }, "Google Kalendarz"),
    el("button", { type: "button", onclick: () => downloadIcs(ev) }, "Plik .ics (iPhone, Outlook)"),
  );
  btn.addEventListener("click", (e) => {
    e.stopPropagation();
    const open = wrap.dataset.open !== "true";
    document.querySelectorAll(".cal[data-open=true]").forEach((c) => (c.dataset.open = "false"));
    wrap.dataset.open = String(open);
    btn.setAttribute("aria-expanded", String(open));
  });
  wrap.append(btn, menu);
  return wrap;
}
document.addEventListener("click", () => document.querySelectorAll(".cal[data-open=true]").forEach((c) => (c.dataset.open = "false")));

// --- Render: miesiąc ---------------------------------------------------------------------------

function renderMonth() {
  const root = $("month");
  root.replaceChildren();
  const [y, m] = state.month.split("-").map(Number);
  const first = `${y}-${pad(m)}-01`;
  const offset = (weekday(first) + 6) % 7; // poniedziałek = 0
  const daysIn = new Date(Date.UTC(y, m, 0)).getUTCDate();
  const base = EVENTS.filter(passesBase);
  const byDay = new Map();
  for (const ev of base) {
    const [s, e] = span(ev);
    for (let k = s, i = 0; k <= e && i < 62; k = addDays(k, 1), i++) {
      if (!byDay.has(k)) byDay.set(k, []);
      byDay.get(k).push(ev);
    }
  }
  const shift = (n) => {
    const d = new Date(Date.UTC(y, m - 1 + n, 1));
    state.month = `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}`;
    render();
  };
  root.append(el("div", { class: "mhead" },
    el("button", { type: "button", "aria-label": "Poprzedni miesiąc", onclick: () => shift(-1) }, "Wstecz"),
    el("h2", {}, `${MONTHS[m - 1]} ${y}`),
    el("button", { type: "button", "aria-label": "Następny miesiąc", onclick: () => shift(1) }, "Dalej"),
  ));
  const grid = el("div", { class: "grid" }, DAYS_SHORT.map((d) => el("div", { class: "dow" }, d)));
  for (let i = 0; i < offset; i++) grid.append(el("div", { class: "cell out", "aria-hidden": "true" }));
  for (let d = 1; d <= daysIn; d++) {
    const key = `${y}-${pad(m)}-${pad(d)}`;
    const list = byDay.get(key) || [];
    const past = key < TODAY;
    grid.append(el("button", {
      type: "button",
      class: `cell${key === TODAY ? " today" : ""}${list.length ? " has" : ""}${past ? " out" : ""}`,
      "aria-label": `${dayTitle(key)}: ${list.length} wydarzeń`,
      onclick: () => { state.day = key; state.view = "list"; render(); window.scrollTo({ top: 0 }); },
    },
      el("span", { class: "n" }, String(d)),
      list.length ? el("span", { class: "c" }, `${list.length}`) : null,
      list.some((e) => e.free === true) ? el("span", { class: "free", title: "Są wydarzenia za darmo" }) : null,
    ));
  }
  root.append(grid);
}

// --- Sterowanie --------------------------------------------------------------------------------

function buildControls() {
  const range = $("range");
  RANGES.forEach(([key, label]) => {
    range.append(el("button", { type: "button", role: "tab", "data-range": key, onclick: () => { state.range = key; state.day = null; render(); } }, label));
  });

  const cities = [...new Set(EVENTS.map((e) => e.city))].sort();
  const citySel = $("city");
  citySel.append(el("option", { value: "all" }, "Rybnik i okolice"), ...cities.map((c) => el("option", { value: c }, c === "Rybnik" ? "Tylko Rybnik" : c)));
  citySel.addEventListener("change", () => { state.city = citySel.value; render(); });

  const districts = [...new Set(EVENTS.map((e) => e.district).filter(Boolean))].sort((a, b) => a.localeCompare(b, "pl"));
  const dSel = $("district");
  dSel.append(el("option", { value: "all" }, "Wszystkie dzielnice"), ...districts.map((d) => el("option", { value: d }, d)));
  dSel.addEventListener("change", () => { state.district = dSel.value; render(); });

  const counts = {};
  EVENTS.forEach((e) => e.categories.forEach((c) => (counts[c] = (counts[c] || 0) + 1)));
  Object.entries(counts).filter(([c]) => c !== "Inne").sort((a, b) => b[1] - a[1]).forEach(([c]) => {
    $("cats").append(el("button", { type: "button", class: "chip", "data-cat": c, "aria-pressed": "false", onclick: () => { state.cats.has(c) ? state.cats.delete(c) : state.cats.add(c); render(); } }, c));
  });

  document.querySelectorAll("[data-tab]").forEach((b) => b.addEventListener("click", () => {
    state.tab = b.dataset.tab;
    window.scrollTo({ top: 0 });
    render();
  }));
  $("free").addEventListener("click", () => { state.free = !state.free; render(); });
  let t;
  $("q").addEventListener("input", (e) => { clearTimeout(t); t = setTimeout(() => { state.q = e.target.value.trim(); render(); }, 150); });
  document.querySelectorAll("[data-view]").forEach((b) => b.addEventListener("click", () => {
    state.view = b.dataset.view;
    if (state.view === "month" && !state.month) state.month = (state.day || TODAY).slice(0, 7);
    state.day = state.view === "month" ? null : state.day;
    render();
  }));
  $("reset").addEventListener("click", () => {
    Object.assign(state, { range: "all", free: false, q: "", city: "all", district: "all", day: null });
    state.cats.clear();
    $("q").value = "";
    render();
  });
}

function syncControls() {
  document.querySelectorAll("[data-range]").forEach((b) => b.setAttribute("aria-selected", String(!state.day && b.dataset.range === state.range)));
  $("free").setAttribute("aria-pressed", String(state.free));
  $("city").value = state.city;
  $("district").value = state.district;
  document.querySelectorAll("[data-cat]").forEach((b) => b.setAttribute("aria-pressed", String(state.cats.has(b.dataset.cat))));
  document.querySelectorAll("[data-view]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.view === state.view)));
  const active = $("active");
  active.replaceChildren();
  active.hidden = !state.day || state.view === "month";
  if (state.day) active.append(el("button", { type: "button", class: "pill", onclick: () => { state.day = null; render(); } }, `Dzień: ${longDate(state.day)}`));
}

function writeHash() {
  const p = new URLSearchParams();
  if (state.tab === "courses") {
    p.set("tab", "zajecia");
    Zajecia.write(p);
    history.replaceState(null, "", "#" + p);
    return;
  }
  if (state.tab === "camps") {
    p.set("tab", "polkolonie");
    Polkolonie.write(p);
    history.replaceState(null, "", "#" + p);
    return;
  }
  if (state.tab === "birthdays") {
    p.set("tab", "urodzinki");
    Urodziny.write(p);
    history.replaceState(null, "", "#" + p);
    return;
  }
  if (state.tab === "places") {
    p.set("tab", "miejsca");
    Miejsca.write(p);
    history.replaceState(null, "", "#" + p);
    return;
  }
  if (state.tab === "favs") {
    history.replaceState(null, "", "#tab=preferowane");
    return;
  }
  if (state.range !== "all") p.set("zakres", state.range);
  if (state.free) p.set("darmo", "1");
  if (state.q) p.set("q", state.q);
  if (state.city !== "all") p.set("miasto", state.city);
  if (state.district !== "all") p.set("dzielnica", state.district);
  if (state.cats.size) p.set("kat", [...state.cats].join("|"));
  if (state.view !== "list") p.set("widok", state.view);
  if (state.day) p.set("dzien", state.day);
  history.replaceState(null, "", p.toString() ? "#" + p : location.pathname + location.search);
}

function readHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  const tab = p.get("tab");
  state.tab = tab === "zajecia" && HAS_COURSES ? "courses" : tab === "polkolonie" && HAS_CAMPS ? "camps" : tab === "urodzinki" && HAS_BDAYS ? "birthdays" : tab === "miejsca" && HAS_PLACES ? "places" : tab === "preferowane" ? "favs" : "events";
  Shared.readAge(p); // wiek dziecka jest wspólny, resztę filtrów czyta tylko aktywna zakładka
  if (state.tab === "courses") Zajecia.read(p);
  if (state.tab === "camps") Polkolonie.read(p);
  if (state.tab === "birthdays") Urodziny.read(p);
  if (state.tab === "places") Miejsca.read(p);
  state.range = RANGES.some(([k]) => k === p.get("zakres")) ? p.get("zakres") : "all";
  state.free = p.get("darmo") === "1";
  state.q = p.get("q") || "";
  state.city = p.get("miasto") || "all";
  state.district = p.get("dzielnica") || "all";
  state.cats = new Set((p.get("kat") || "").split("|").filter(Boolean));
  state.view = p.get("widok") === "month" ? "month" : "list";
  state.day = /^\d{4}-\d{2}-\d{2}$/.test(p.get("dzien") || "") ? p.get("dzien") : null;
  state.month = (state.day || TODAY).slice(0, 7);
}

function syncTabs() {
  // każda zakładka ma swój pasek filtrów i swój obszar listy
  const panels = { events: ["ev-controls", "lista"], courses: ["co-controls", "zajecia"], camps: ["pk-controls", "polkolonie"], birthdays: ["ur-controls", "urodziny"], places: ["mi-controls", "miejsca"], favs: ["fv-controls", "preferowane"] };
  Object.entries(panels).forEach(([tab, ids]) => ids.forEach((id) => { $(id).hidden = tab !== state.tab; }));
  document.querySelectorAll("[data-tab]").forEach((b) => b.dataset.tab === state.tab ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current"));
  // na wąskim ekranie pasek zakładek się przewija: aktywna zakładka ma być widoczna w całości
  const active = document.querySelector("#tabs [aria-current]");
  if (active && active.scrollIntoView) active.scrollIntoView({ block: "nearest", inline: "nearest" });
}

function render() {
  syncTabs();
  if (state.tab === "favs") {
    Preferowane.render();
    writeHash();
    return;
  }
  const tabModule = { courses: Zajecia, camps: Polkolonie, birthdays: Urodziny, places: Miejsca }[state.tab];
  if (tabModule) {
    tabModule.render();
    writeHash();
    return;
  }
  syncControls();
  writeHash();
  $("month").hidden = state.view !== "month";
  $("list").hidden = state.view === "month";
  if (state.view === "month") { $("empty").hidden = true; renderMonth(); } else renderList();
}

// --- Zajęcia i półkolonie (osobny plik courses.json; gdy go brak, zakładek nie pokazujemy) ----------

async function loadCourses() {
  try {
    const inline = document.getElementById("courses-data");
    let data;
    if (inline) data = JSON.parse(inline.textContent);
    else {
      const res = await fetch("courses.json", { cache: "no-cache" });
      if (!res.ok) throw new Error(res.status);
      data = await res.json();
    }
    HAS_COURSES = Zajecia.init(data) > 0;
    HAS_CAMPS = Polkolonie.init(data) > 0;
  } catch (err) {
    HAS_COURSES = false;
    HAS_CAMPS = false;
  }
  $("tab-courses").hidden = !HAS_COURSES;
  $("co-foot").hidden = !HAS_COURSES;
  $("tab-camps").hidden = !HAS_CAMPS;
  $("pk-foot").hidden = !HAS_CAMPS;
}

// --- Urodzinki (osobny plik birthdays.json, wpisywany ręcznie; gdy go brak, zakładki nie pokazujemy) ----------

async function loadBirthdays() {
  try {
    const inline = document.getElementById("birthdays-data");
    let data;
    if (inline) data = JSON.parse(inline.textContent);
    else {
      const res = await fetch("birthdays.json", { cache: "no-cache" });
      if (!res.ok) throw new Error(res.status);
      data = await res.json();
    }
    HAS_BDAYS = Urodziny.init(data) > 0;
  } catch (err) {
    HAS_BDAYS = false;
  }
  $("tab-birthdays").hidden = !HAS_BDAYS;
  $("ur-foot").hidden = !HAS_BDAYS;
}

// --- Miejsca na wycieczki (osobny plik places.json, wybierany ręcznie; gdy go brak, zakładki nie pokazujemy) ----------

async function loadPlaces() {
  try {
    const inline = document.getElementById("places-data");
    let data;
    if (inline) data = JSON.parse(inline.textContent);
    else {
      const res = await fetch("places.json", { cache: "no-cache" });
      if (!res.ok) throw new Error(res.status);
      data = await res.json();
    }
    HAS_PLACES = Miejsca.init(data) > 0;
  } catch (err) {
    HAS_PLACES = false;
  }
  $("tab-places").hidden = !HAS_PLACES;
  $("mi-foot").hidden = !HAS_PLACES;
}

// --- Start -------------------------------------------------------------------------------------

async function main() {
  try {
    const inline = document.getElementById("events-data"); // podgląd w jednym pliku HTML
    if (inline) DATA = JSON.parse(inline.textContent);
    else {
      const res = await fetch("events.json", { cache: "no-cache" });
      if (!res.ok) throw new Error(res.status);
      DATA = await res.json();
    }
  } catch (err) {
    $("list").append(el("div", { class: "empty" }, el("p", {}, "Nie udało się wczytać wydarzeń."), el("p", { class: "muted" }, "Odśwież stronę za chwilę.")));
    return;
  }
  TODAY = warsawToday();
  EVENTS = DATA.events.filter((ev) => span(ev)[1] >= TODAY);
  DATA.sources.forEach((s) => (labels[s.key] = s.label));
  $("sample-banner").hidden = !DATA.sample;
  $("stamp").textContent = "Aktualizacja: " + new Date(DATA.generated_at).toLocaleString("pl-PL", { timeZone: "Europe/Warsaw", day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });
  $("sources").append(...DATA.sources.map((s) => el("li", {},
    s.url ? el("a", { href: s.url, target: "_blank", rel: "noopener" }, s.label) : el("span", {}, s.label),
    el("span", { class: s.ok ? "" : "bad" }, s.ok ? `${s.count} wydarzeń` : "chwilowo bez aktualizacji"))));
  await loadCourses();
  await loadBirthdays();
  await loadPlaces();
  buildControls();
  readHash();
  $("q").value = state.q;
  render();
  window.addEventListener("hashchange", () => { readHash(); $("q").value = state.q; render(); });
  window.addEventListener("zajecia-change", render);
}
main();
