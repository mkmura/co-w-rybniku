"use strict";

/* Zakładka „Urodzinki”: miejsca na urodziny dla dzieci z cennikiem.
   Wiek dziecka jest wspólny z zakładkami „Zajęcia” i „Półkolonie”. Cenę liczymy dla podanej liczby dzieci
   (razem z solenizantem), a gdy pole jest puste, dla 10. Korzysta z $, el, fold z app.js i z Shared (zajecia.js). */
window.Urodziny = (() => {
  const { safeUrl, dmy, plural } = Shared;
  const DEFAULT_KIDS = 10;
  const SOFT_MARGIN = 24; // miesiące: o tyle poniżej zalecanego wieku mówimy „zapytaj”, a nie „nie pasuje”
  const state = { kinds: new Set(), q: "", kids: "", budget: "" };
  let DATA = { venues: [] };
  let VENUES = [];
  let built = false;

  const num = (v, max) => (/^\d{1,4}$/.test(v || "") && Number(v) >= 1 && Number(v) <= max ? Number(v) : null);
  const kidsCount = () => num(state.kids, 99);
  const budgetLimit = () => num(state.budget, 9999);
  const zl = (n) => `${String(Math.round(n * 100) / 100).replace(".", ",")} zł`;
  const kidsText = (n) => `${n} ${n === 1 ? "dziecka" : "dzieci"}`;
  const pluralPlaces = (n) => plural(n, "miejsce", "miejsca", "miejsc");
  const pluralPackages = (n) => plural(n, "pakiet", "pakiety", "pakietów");

  // --- Cena i wiek -----------------------------------------------------------------------------

  /** Koszt pakietu dla n dzieci (z solenizantem) albo null, gdy pakiet nie przyjmie tylu dzieci. */
  function estimate(v, p, n) {
    const max = p.max_kids ?? v.max_kids ?? null;
    if (max != null && n > max) return null;
    const kids = Math.max(n, v.min_kids ?? 0);
    const cost = (price, extra) => {
      if (p.unit === "dziecko") return { amount: price * kids, how: `${kids} × ${zl(price)}` };
      const more = Math.max(0, kids - p.covers);
      return { amount: price + more * (extra ?? 0), how: more ? `${zl(price)} + ${more} × ${zl(extra ?? 0)}` : zl(price) };
    };
    const base = cost(p.price, p.extra);
    const alt = p.price_alt != null ? cost(p.price_alt, p.extra_alt) : null;
    return { kids, base, alt, cheapest: alt ? Math.min(base.amount, alt.amount) : base.amount };
  }

  /** "yes" | "no" | "unknown" dla dziecka w wieku a (miesiące albo null). Zalecany wiek („od 7 lat”) jest miękką granicą. */
  function ageStatus(v, a) {
    if (a == null) return "yes";
    if (v.age_min == null && v.age_max == null) return "unknown";
    if (v.age_min != null && a < v.age_min) return v.age_soft && a >= v.age_min - SOFT_MARGIN ? "unknown" : "no";
    if (v.age_max != null && a > v.age_max) return "no";
    return "yes";
  }

  function passesBase(v) {
    if (state.kinds.size && !state.kinds.has(v.kind)) return false;
    if (state.q) {
      const pk = v.packages.map((p) => `${p.name} ${p.includes || ""}`).join(" ");
      const hay = fold([v.name, v.kind, v.blurb, v.address, v.note, pk].join(" "));
      if (!state.q.split(/\s+/).every((w) => hay.includes(fold(w)))) return false;
    }
    return true;
  }

  function split() {
    const a = Shared.months();
    const n = kidsCount() ?? DEFAULT_KIDS;
    const limit = budgetLimit();
    const out = { priced: [], ask: [], tooMany: 0, n };
    for (const v of VENUES) {
      if (!passesBase(v)) continue;
      const age = ageStatus(v, a);
      if (age === "no") continue;
      const noAge = v.age_min == null && v.age_max == null;
      const ageNote = age === "unknown" ? (noAge ? "wiek nie podany" : "poniżej zalecanego wieku") : null;
      if (!v.packages.length) {
        out.ask.push({ v, ageNote });
        continue;
      }
      const ests = v.packages.map((p) => ({ p, e: estimate(v, p, n) }));
      const fits = ests.filter((x) => x.e);
      if (!fits.length) { out.tooMany++; continue; }
      const cheapest = Math.min(...fits.map((x) => x.e.cheapest));
      if (limit != null && cheapest > limit) continue;
      out.priced.push({ v, ests, cheapest, ageNote, soft: age === "unknown" && !noAge });
    }
    out.priced.sort((x, y) => x.cheapest - y.cheapest || x.v.name.localeCompare(y.v.name, "pl"));
    out.ask.sort((x, y) => x.v.name.localeCompare(y.v.name, "pl"));
    return out;
  }

  // --- Render ----------------------------------------------------------------------------------

  const telHref = (p) => (/^\+?[\d ]{9,16}$/.test(p || "") ? `tel:${p.replace(/ /g, "")}` : null);
  const mailHref = (m) => (/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(m || "") ? `mailto:${m}` : null);
  const where = (v) => (v.city && v.city !== "Rybnik" ? `${v.address}, ${v.city}` : v.address);

  function venueRow(item, n, priced) {
    const { v, cheapest, ageNote, soft } = item;
    const tags = el("div", { class: "tags" },
      priced ? el("span", { class: "tag strong" }, `od ${zl(cheapest)} dla ${kidsText(n)}`) : el("span", { class: "tag" }, "cennik: zapytaj"),
      priced ? el("span", { class: "tag" }, `${v.packages.length} ${pluralPackages(v.packages.length)}`) : null,
      ageNote ? el("span", { class: soft ? "tag warn" : "tag" }, ageNote) : null,
    );
    const row = el("article", { class: "co", "data-open": "false" });
    const head = el("button", { type: "button", "aria-expanded": "false" },
      el("span", { class: "age" + (v.age_label ? "" : " none") }, v.age_label || "wiek nie podany"),
      el("span", {},
        el("span", { class: "title", style: "display:block" }, v.name),
        el("span", { class: "meta", style: "display:block" }, `${v.kind}, ${where(v)}`),
        tags),
    );
    const more = el("div", { class: "more" });
    head.addEventListener("click", () => {
      const open = row.dataset.open !== "true";
      row.dataset.open = String(open);
      head.setAttribute("aria-expanded", String(open));
      if (open) { more.replaceChildren(); fillMore(more, item, n); } // ceny zależą od liczby dzieci, więc budujemy od nowa
    });
    row.append(head, more);
    return row;
  }

  function packageLine(v, { p, e }, n) {
    let cost;
    if (!e) {
      cost = el("span", { class: "meta pk-inc" }, `Nie przyjmie ${kidsText(n)} (najwyżej ${p.max_kids ?? v.max_kids}).`);
    } else {
      const kids = e.kids !== n ? ` (minimum ${e.kids})` : "";
      const alt = e.alt ? `, ${zl(e.alt.amount)} (${p.alt_label})` : "";
      const first = e.alt ? `${zl(e.base.amount)} (${p.base_label})` : zl(e.base.amount);
      cost = el("span", { class: "cost" }, `Dla ${kidsText(e.kids)}${kids}: `, el("strong", {}, `${first}${alt}`.replace(/ zł/g, "\u00a0zł")), " ", el("span", { class: "meta" }, `(${e.base.how.replace(/ zł/g, "\u00a0zł")})`));
    }
    const nb = (t) => t.replace(/ zł/g, "\u00a0zł"); // „zł” nie zostaje sam w nowej linii
    return el("li", {},
      el("strong", {}, p.name), p.duration ? ` (${p.duration})` : "",
      cost,
      el("span", { class: "meta pk-inc" }, nb(p.price_text)),
      p.includes ? el("span", { class: "meta pk-inc" }, p.includes) : null,
      p.note ? el("span", { class: "meta pk-inc" }, p.note) : null,
    );
  }

  function fillMore(box, item, n) {
    const { v } = item;
    const phone = telHref(v.phone);
    const mail = mailHref(v.email);
    const page = safeUrl(v.url);
    const form = safeUrl(v.contact_url);
    const ageLine = v.age_label ? (v.age_soft ? `${v.age_label} (to zalecenie, nie zakaz)` : v.age_label) : null;
    const facts = [
      ["Adres", where(v)],
      ageLine ? ["Wiek", ageLine] : null,
      v.min_kids || v.max_kids ? ["Liczba dzieci", [v.min_kids ? `od ${v.min_kids}` : null, v.max_kids ? `do ${v.max_kids}` : null].filter(Boolean).join(" ")] : null,
      v.hours ? ["Godziny", v.hours] : null,
      phone ? ["Telefon", el("a", { href: phone }, v.phone)] : null,
      mail ? ["E-mail", el("a", { href: mail }, v.email)] : null,
    ].filter(Boolean);
    box.append(...[
      v.blurb ? el("p", {}, v.blurb) : null,
      v.packages.length ? el("ul", { class: "turns pkgs" }, item.ests.map((x) => packageLine(v, x, n))) : null,
      el("dl", { class: "facts" }, facts.flatMap(([k, val]) => [el("dt", {}, k), el("dd", {}, val)])),
      v.extras.length ? el("div", {}, el("p", { class: "meta" }, "Dodatkowo płatne"), el("ul", { class: "plain" }, v.extras.map((x) => el("li", {}, x)))) : null,
      v.rules.length ? el("div", {}, el("p", { class: "meta" }, "Zasady"), el("ul", { class: "plain" }, v.rules.map((x) => el("li", {}, x)))) : null,
      v.note ? el("p", { class: "meta" }, v.note) : null,
      el("div", { class: "actions" },
        page ? el("a", { class: "btn", href: page, target: "_blank", rel: "noopener" }, "Oferta urodzinowa") : null,
        phone ? el("a", { class: page ? "btn alt" : "btn", href: phone }, "Zadzwoń") : null,
        form ? el("a", { class: page || phone ? "btn alt" : "btn", href: form, target: "_blank", rel: "noopener" }, "Kontakt") : null,
      ),
      el("p", { class: "meta" }, `Sprawdzone ${dmy(v.checked)}. Źródło: `, v.sources.flatMap((s, i) => {
        const url = safeUrl(s.url);
        return [i ? ", " : "", url ? el("a", { href: url, target: "_blank", rel: "noopener" }, s.label) : s.label];
      })),
    ].filter(Boolean));
  }

  function render() {
    build();
    sync();
    const root = $("ur-list");
    root.replaceChildren();
    const res = split();
    const a = Shared.months();
    const limit = budgetLimit();
    const typed = kidsCount();
    const shown = res.priced.length + res.ask.length;
    $("ur-empty").hidden = shown > 0;

    const lead = [a != null ? `wieku ${Shared.ageText()}` : null, typed != null ? kidsText(typed) : null, limit != null ? `budżetu do ${limit} zł` : null].filter(Boolean);
    const parts = [
      `${lead.length ? `Dla ${lead.join(", ")}: ` : ""}${res.priced.length} ${pluralPlaces(res.priced.length)} z cennikiem${res.ask.length ? ` i ${res.ask.length} bez cennika` : ""}.`,
      res.priced.length && typed == null ? `Ceny liczone dla ${kidsText(DEFAULT_KIDS)} razem z solenizantem. Wpisz swoją liczbę.` : null,
      res.tooMany ? `Pominięto ${res.tooMany}: nie przyjmą ${kidsText(res.n)}.` : null,
    ].filter(Boolean);
    $("ur-count").textContent = parts.join(" ");

    if (res.priced.length) {
      root.append(el("h2", { class: "day" }, "Z cennikiem", el("small", {}, `od najtańszego dla ${kidsText(res.n)}`)));
      res.priced.forEach((item) => root.append(venueRow(item, res.n, true)));
    }
    if (res.ask.length) {
      root.append(el("h2", { class: "day" }, limit != null ? "Bez ceny" : "Bez cennika w sieci", el("small", {}, limit != null ? "nie wiadomo, czy mieszczą się w budżecie" : "zapytaj o cenę")));
      res.ask.forEach((item) => root.append(venueRow(item, res.n, false)));
    }
  }

  // --- Sterowanie ------------------------------------------------------------------------------

  function build() {
    if (built) return;
    built = true;
    const rerender = () => window.dispatchEvent(new Event("zajecia-change"));
    Shared.bindAge("ur-age-y", "ur-age-m", rerender);
    $("ur-kids").addEventListener("input", (e) => { state.kids = e.target.value.replace(/\D/g, "").slice(0, 2); rerender(); });
    $("ur-budget").addEventListener("input", (e) => { state.budget = e.target.value.replace(/\D/g, "").slice(0, 4); rerender(); });

    const counts = {};
    VENUES.forEach((v) => (counts[v.kind] = (counts[v.kind] || 0) + 1));
    const kinds = Object.entries(counts).sort((x, y) => y[1] - x[1]).map(([k]) => k);
    kinds.forEach((k) => $("ur-kinds").append(el("button", {
      type: "button", class: "chip", "data-kind": k, "aria-pressed": "false",
      onclick: () => { state.kinds.has(k) ? state.kinds.delete(k) : state.kinds.add(k); rerender(); },
    }, k)));
    $("ur-kinds").hidden = kinds.length < 2;

    let timer;
    $("ur-q").addEventListener("input", (e) => { clearTimeout(timer); timer = setTimeout(() => { state.q = e.target.value.trim(); rerender(); }, 150); });
    $("ur-reset").addEventListener("click", () => { reset(); Shared.clearAge(); rerender(); });
  }

  function sync() {
    Shared.syncAge();
    $("ur-kids").value = state.kids;
    $("ur-budget").value = state.budget;
    $("ur-q").value = state.q;
    document.querySelectorAll("#ur-kinds [data-kind]").forEach((b) => b.setAttribute("aria-pressed", String(state.kinds.has(b.dataset.kind))));
  }

  // --- Adres strony ----------------------------------------------------------------------------

  function write(p) {
    Shared.writeAge(p);
    if (state.kids !== "") p.set("dzieci", state.kids);
    if (state.budget !== "") p.set("budzet", state.budget);
    if (state.kinds.size) p.set("rodzaj", [...state.kinds].join("|"));
    if (state.q) p.set("q", state.q);
  }

  function read(p) {
    state.kids = /^\d{1,2}$/.test(p.get("dzieci") || "") && Number(p.get("dzieci")) >= 1 ? p.get("dzieci") : "";
    state.budget = /^\d{1,4}$/.test(p.get("budzet") || "") && Number(p.get("budzet")) >= 1 ? p.get("budzet") : "";
    state.kinds = new Set((p.get("rodzaj") || "").split("|").filter(Boolean));
    state.q = p.get("q") || "";
  }

  function reset() {
    Object.assign(state, { q: "", kids: "", budget: "" });
    state.kinds.clear();
  }

  function init(data) {
    DATA = data;
    VENUES = (data.venues || []).map((v) => ({ ...v, packages: v.packages || [], extras: v.extras || [], rules: v.rules || [], sources: v.sources || [] }));
    const list = $("ur-sources");
    VENUES.forEach((v) => {
      const url = safeUrl(v.url) || safeUrl((v.sources[0] || {}).url);
      if (!url) return;
      list.append(el("li", {}, el("a", { href: url, target: "_blank", rel: "noopener" }, v.name), el("span", {}, v.packages.length ? "cennik ze strony miejsca" : "trop bez cennika")));
    });
    return VENUES.length;
  }

  return { init, render, read, write, reset };
})();
