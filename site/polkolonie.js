"use strict";

/* Zakładka „Półkolonie”: turnusy z terminami, wiekiem i ceną. Wiek dziecka jest wspólny z zakładką „Zajęcia”.
   Korzysta z pomocników z app.js ($, el, fold) i z Shared (zajecia.js), które wywołuje dopiero po starcie strony. */
window.Polkolonie = (() => {
  const { safeUrl, isCamp } = Shared;
  const MONTH = ["sty", "lut", "mar", "kwi", "maj", "cze", "lip", "sie", "wrz", "paź", "lis", "gru"];
  const state = { weeks: new Set(), city: "all", q: "", price: "" };
  let DATA = { courses: [], sources: [] };
  let CAMPS = [];
  let built = false;

  const weekKey = (t) => `${t.start}_${t.end}`;
  const pluralCamps = (n) => Shared.plural(n, "półkolonia", "półkolonie", "półkolonii");

  /** „18–22 sty”, „28 sty – 1 lut”, a przy innym roku: „30 gru 2026 – 3 sty 2027”. */
  function range(start, end) {
    const [y1, m1, d1] = [start.slice(0, 4), Number(start.slice(5, 7)) - 1, Number(start.slice(8, 10))];
    const [y2, m2, d2] = [end.slice(0, 4), Number(end.slice(5, 7)) - 1, Number(end.slice(8, 10))];
    if (start === end) return `${d1} ${MONTH[m1]}`;
    if (y1 !== y2) return `${d1} ${MONTH[m1]} ${y1} – ${d2} ${MONTH[m2]} ${y2}`;
    if (m1 === m2) return `${d1}–${d2} ${MONTH[m1]}`;
    return `${d1} ${MONTH[m1]} – ${d2} ${MONTH[m2]}`;
  }

  /** Ferie, wakacje albo „inne terminy” z daty startu turnusu. */
  function season(start) {
    const m = Number(start.slice(5, 7));
    const y = start.slice(0, 4);
    if (m === 1 || m === 2) return `Ferie zimowe ${y}`;
    if (m >= 6 && m <= 8) return `Wakacje ${y}`;
    return `Inne terminy ${y}`;
  }

  // --- Wiek ------------------------------------------------------------------------------------

  /** Turnus może mieć własny przedział wieku (np. „Robotyka dla Juniora” 5–7 lat), a gdy nie ma, obowiązuje wiek całości. */
  const bounds = (c, t) => (t && (t.age_min != null || t.age_max != null) ? t : c);

  /** "yes" | "no" | "unknown" dla dziecka w wieku a (miesiące albo null). */
  function ageStatus(c, t, a) {
    if (a == null) return "yes";
    const b = bounds(c, t);
    if (b.age_min == null && b.age_max == null) return "unknown";
    if (b.age_min != null && a < b.age_min) return "no";
    if (b.age_max != null && a > b.age_max) return "no";
    return "yes";
  }

  /** Wiek i cena razem: "no" gdy którekolwiek nie pasuje, "unknown" gdy czegoś nie wiadomo. Cena turnusu ma pierwszeństwo przed ceną całości. */
  function turnStatus(c, t, a) {
    const age = ageStatus(c, t, a);
    const priceMin = t && t.price_min != null ? t.price_min : c.price_min;
    const price = Shared.priceStatus(priceMin, c.free, Shared.parsePrice(state.price));
    if (age === "no" || price === "no") return "no";
    return age === "unknown" || price === "unknown" ? "unknown" : "yes";
  }

  function passesBase(c) {
    if (state.city !== "all" && c.city !== state.city) return false;
    if (state.q) {
      const turns = (c.turns || []).map((t) => t.label || "").join(" ");
      const hay = fold([c.title, c.provider, c.venue, c.district, c.city, c.description, turns].join(" "));
      if (!state.q.split(/\s+/).every((w) => hay.includes(fold(w)))) return false;
    }
    return true;
  }

  /** Dzieli półkolonie na pasujące (z turnusami do pokazania), z wiekiem do sprawdzenia i bez terminu turnusów. */
  function split() {
    const a = Shared.months();
    const out = { yes: [], unknown: [], open: [] };
    for (const c of CAMPS) {
      if (!passesBase(c)) continue;
      if (!c.live.length) { // organizator nie podał jeszcze turnusów: pokazujemy ramy ferii i prosimy o sprawdzenie
        if (turnStatus(c, null, a) !== "no") out.open.push(c);
        continue;
      }
      const turns = c.live.filter((t) => turnStatus(c, t, a) !== "no" && (!state.weeks.size || state.weeks.has(weekKey(t))));
      if (!turns.length) continue;
      const sure = turns.some((t) => turnStatus(c, t, a) === "yes");
      out[sure ? "yes" : "unknown"].push({ c, turns });
    }
    const first = (x) => x.turns[0].start + x.c.title;
    out.yes.sort((x, y) => first(x).localeCompare(first(y), "pl"));
    out.unknown.sort((x, y) => first(x).localeCompare(first(y), "pl"));
    out.open.sort((x, y) => x.title.localeCompare(y.title, "pl"));
    return out;
  }

  // --- Render ----------------------------------------------------------------------------------

  const ageBadge = (c, turns) => {
    const own = [...new Set(turns.map((t) => t.age_label).filter(Boolean))];
    return c.age_label || (own.length === 1 ? own[0] : own.length ? own.join(", ") : null);
  };

  function turnLine(c, t, showAge) {
    const bits = [t.label, showAge && t.age_label ? t.age_label : null, t.price].filter(Boolean);
    return el("li", {}, el("strong", {}, range(t.start, t.end)), bits.length ? ` ${bits.join(", ")}` : "");
  }

  function campRow(c, turns, open) {
    const week = [...new Map(turns.map((t) => [weekKey(t), t])).values()];
    const tags = el("div", { class: "tags" },
      open ? el("span", { class: "tag" }, `ferie ${range(c.starts, c.ends)}, turnusy do sprawdzenia`) : week.map((t) => el("span", { class: "slot" }, range(t.start, t.end))),
      c.price ? el("span", { class: "tag strong" }, c.price.split(",")[0]) : null,
      !open && c.schedule_text ? el("span", { class: "tag" }, c.schedule_text.split(",")[0]) : null,
      c.city !== "Rybnik" ? el("span", { class: "tag" }, c.city) : null,
    );
    const label = ageBadge(c, turns);
    const place = Shared.place(c);
    const row = el("article", { class: "co", "data-open": "false" });
    const head = el("button", { type: "button", "aria-expanded": "false" },
      el("span", { class: "age" + (label ? "" : " none") }, label || "wiek nie podany"),
      el("span", {},
        el("span", { class: "title", style: "display:block" }, c.title),
        place ? el("span", { class: "meta", style: "display:block" }, place) : null,
        tags),
    );
    const more = el("div", { class: "more" });
    head.addEventListener("click", () => {
      const isOpen = row.dataset.open !== "true";
      row.dataset.open = String(isOpen);
      head.setAttribute("aria-expanded", String(isOpen));
      if (isOpen && !more.childElementCount) fillMore(more, c, c.live);
    });
    row.append(head, more);
    return row;
  }

  function fillMore(box, c, allTurns) {
    const labels = Object.fromEntries((DATA.sources || []).map((s) => [s.key, s.label]));
    const perTurnAge = allTurns.some((t) => t.age_label);
    const facts = [
      allTurns.length ? ["Turnusy", el("ul", { class: "turns" }, allTurns.map((t) => turnLine(c, t, perTurnAge)))] : null,
      c.age_label ? ["Wiek", c.age_label] : null,
      c.price ? ["Cena", c.price] : null,
      c.schedule_text ? ["Godziny", c.schedule_text] : null,
      c.provider ? ["Organizator", c.provider] : null,
      [c.venue, c.address].filter(Boolean).length ? ["Miejsce", [c.venue, c.address].filter(Boolean).join(", ")] : null,
    ].filter(Boolean);
    const signup = safeUrl(c.signup_url);
    const page = safeUrl(c.url);
    box.append(...[
      c.description ? el("p", {}, c.description) : null,
      facts.length ? el("dl", { class: "facts" }, facts.flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, v)])) : null,
      c.note ? el("p", { class: "meta" }, c.note) : null,
      el("div", { class: "actions" },
        signup && signup !== page ? el("a", { class: "btn", href: signup, target: "_blank", rel: "noopener" }, "Zapisy") : null,
        page ? el("a", { class: signup && signup !== page ? "btn alt" : "btn", href: page, target: "_blank", rel: "noopener" }, "Strona półkolonii") : null,
      ),
      c.sources ? el("p", { class: "meta" }, `Źródło: ${c.sources.map((x) => labels[x.key] || x.key).join(", ")}`) : null,
    ].filter(Boolean));
  }

  function render() {
    build();
    sync();
    const root = $("pk-list");
    root.replaceChildren();
    const res = split();
    const a = Shared.months();
    const shown = res.yes.length + res.unknown.length + res.open.length;
    $("pk-empty").hidden = shown > 0;

    const limit = Shared.parsePrice(state.price);
    const lead = [a != null ? `wieku ${Shared.ageText()}` : null, limit != null ? `ceny do ${limit} zł za turnus` : null].filter(Boolean);
    const unknown = res.unknown.length ? ` i ${res.unknown.length} ${limit != null ? "bez podanego wieku lub ceny" : "bez podanego wieku"}` : "";
    const open = res.open.length ? `. Jeszcze bez terminów turnusów: ${res.open.length}` : "";
    $("pk-count").textContent = `${lead.length ? `Dla ${lead.join(", ")}: ` : ""}${res.yes.length} ${pluralCamps(res.yes.length)}${unknown}${open}`;

    const bySeason = new Map();
    for (const item of res.yes) {
      const key = season(item.turns[0].start);
      if (!bySeason.has(key)) bySeason.set(key, []);
      bySeason.get(key).push(item);
    }
    for (const [name, list] of bySeason) {
      root.append(el("h2", { class: "day" }, name, el("small", {}, `${list.length}`)));
      list.forEach(({ c, turns }) => root.append(campRow(c, turns, false)));
    }
    if (res.unknown.length) {
      root.append(el("h2", { class: "day" }, limit != null ? "Wiek lub cena nie są podane" : "Wiek nie jest podany", el("small", {}, "sprawdź u organizatora")));
      res.unknown.forEach(({ c, turns }) => root.append(campRow(c, turns, false)));
    }
    if (res.open.length) {
      root.append(el("h2", { class: "day" }, "Turnusy do sprawdzenia", el("small", {}, "organizator nie podał terminów")));
      res.open.forEach((c) => root.append(campRow(c, [], true)));
    }
  }

  // --- Sterowanie ------------------------------------------------------------------------------

  function build() {
    if (built) return;
    built = true;
    const rerender = () => window.dispatchEvent(new Event("zajecia-change"));
    Shared.bindAge("pk-age-y", "pk-age-m", rerender);
    $("pk-price").addEventListener("input", (e) => { state.price = e.target.value.replace(/\D/g, "").slice(0, 4); rerender(); });

    const cities = [...new Set(CAMPS.map((c) => c.city))].sort((a, b) => (a === "Rybnik" ? -1 : b === "Rybnik" ? 1 : a.localeCompare(b, "pl")));
    $("pk-city").append(el("option", { value: "all" }, "Rybnik i okolice"), ...cities.map((c) => el("option", { value: c }, c === "Rybnik" ? "Tylko Rybnik" : c)));
    $("pk-city").addEventListener("change", (e) => { state.city = e.target.value; rerender(); });

    // Tygodnie turnusów jako przyciski: „który tydzień mam wolny”.
    const weeks = new Map();
    CAMPS.forEach((c) => c.live.forEach((t) => weeks.set(weekKey(t), t)));
    [...weeks.entries()].sort((a, b) => a[0].localeCompare(b[0])).forEach(([key, t]) => {
      $("pk-weeks").append(el("button", {
        type: "button", class: "chip", "data-week": key, "aria-pressed": "false",
        onclick: () => { state.weeks.has(key) ? state.weeks.delete(key) : state.weeks.add(key); rerender(); },
      }, range(t.start, t.end)));
    });
    $("pk-weeks").hidden = weeks.size < 2;

    let timer;
    $("pk-q").addEventListener("input", (e) => { clearTimeout(timer); timer = setTimeout(() => { state.q = e.target.value.trim(); rerender(); }, 150); });
    $("pk-reset").addEventListener("click", () => { reset(); Shared.clearAge(); rerender(); });
  }

  function sync() {
    Shared.syncAge();
    $("pk-price").value = state.price;
    $("pk-q").value = state.q;
    $("pk-city").value = state.city;
    document.querySelectorAll("#pk-weeks [data-week]").forEach((b) => b.setAttribute("aria-pressed", String(state.weeks.has(b.dataset.week))));
  }

  // --- Adres strony ----------------------------------------------------------------------------

  function write(p) {
    Shared.writeAge(p);
    if (state.weeks.size) p.set("tyg", [...state.weeks].join("|"));
    if (state.city !== "all") p.set("miasto", state.city);
    if (state.q) p.set("q", state.q);
    if (state.price !== "") p.set("cena", state.price);
  }

  function read(p) {
    state.price = /^\d{1,4}$/.test(p.get("cena") || "") ? p.get("cena") : "";
    state.weeks = new Set((p.get("tyg") || "").split("|").filter((w) => /^\d{4}-\d{2}-\d{2}_\d{4}-\d{2}-\d{2}$/.test(w)));
    state.city = p.get("miasto") || "all";
    state.q = p.get("q") || "";
  }

  function reset() {
    Object.assign(state, { city: "all", q: "", price: "" });
    state.weeks.clear();
  }

  function init(data) {
    DATA = data;
    const today = warsawToday();
    CAMPS = (data.courses || []).filter(isCamp).map((c) => {
      const all = c.turns || [];
      const live = all.filter((t) => t.end >= today);
      const ends = c.ends || c.starts || null;
      // bez turnusów pokazujemy tylko półkolonie z choć jedną znaną datą (np. ferie), a skończone chowamy
      return { ...c, live, ends, expired: all.length ? !live.length : !c.starts || ends < today };
    }).filter((c) => !c.expired);
    const list = $("pk-sources");
    const seen = new Set();
    CAMPS.forEach((c) => {
      const url = safeUrl(c.url);
      if (!url || seen.has(c.provider)) return;
      seen.add(c.provider);
      list.append(el("li", {}, el("a", { href: url, target: "_blank", rel: "noopener" }, c.provider), el("span", {}, c.manual ? "wpisane ręcznie" : "serwis zapisów")));
    });
    return CAMPS.length;
  }

  return { init, render, read, write, reset };
})();
