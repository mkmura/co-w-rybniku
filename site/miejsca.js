"use strict";

/* Zakładka „Miejsca”: wybrane atrakcje na wycieczki z dziećmi na mapie i na liście.
   Lista jest ręcznie dobrana (data/places.json), z odległością od Rybnika w linii prostej.
   Przy każdym miejscu są linki do Map Google, a całość (albo tylko to, co zostawiły filtry) można pobrać
   jako plik KML albo CSV i zaimportować do własnej mapy w Mapach Google (mymaps.google.com).
   Mapa to Leaflet z kafelkami OpenStreetMap, ładowany dopiero po wejściu w zakładkę. Gdy się nie wczyta,
   lista i pobieranie plików działają dalej. Korzysta z $, el, fold z app.js i z Shared (zajecia.js). */
window.Miejsca = (() => {
  const { safeUrl, dmy, plural } = Shared;
  const KM_OPTIONS = [15, 30, 50, 75, 100];
  // kolory pinezek i pasków; te same, co zmienne --k-* w style.css (mapa rysuje je w SVG/HTML, więc tu są wartości)
  const COLORS = {
    "Park linowy": "#1d4ed8", "Zoo i zwierzęta": "#b0174f", "Basen i kąpielisko": "#0e7490", "Nauka i technika": "#7b2fc4",
    "Muzea i zabytki": "#b85c00", "Szlak i przyroda": "#0a7d52", "Zabawa i rozrywka": "#d42b1e",
  };
  const INDOOR_TEXT = { in: "Pod dachem", both: "Część pod dachem", out: "Na dworze" };
  const state = { kinds: new Set(), q: "", rain: false, free: false, paid: false, km: "" };
  let DATA = { places: [], kinds: [], origin: { lat: 50.0971, lon: 18.5463, name: "Rybnik" } };
  let PLACES = [];
  let built = false;
  let map = null;
  let pins = new Map();       // id -> marker Leaflet
  let pinLayer = null;
  let mapStatus = "idle";     // idle | loading | ready | failed
  let shown = [];

  const placesWord = (n) => plural(n, "miejsce", "miejsca", "miejsc");
  const color = (p) => COLORS[p.kind] || "#66666c";
  // Z identyfikatorem miejsca (place_id) Mapy otwierają wizytówkę: nazwę, zdjęcia, godziny i opinie.
  // Gdyby identyfikator się zestarzał, Mapy wyszukają miejsce po nazwie. Bez identyfikatora jest goła pinezka.
  const openLink = (p) => p.place_id
    ? `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(p.name)}&query_place_id=${encodeURIComponent(p.place_id)}`
    : `https://www.google.com/maps/search/?api=1&query=${p.lat},${p.lon}`;
  const routeLink = (p) => p.place_id
    ? `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(p.name)}&destination_place_id=${encodeURIComponent(p.place_id)}`
    : `https://www.google.com/maps/dir/?api=1&destination=${p.lat},${p.lon}`;
  /** Podpis przycisku ze stroną: wiadomo, czy to strona obiektu, Facebook czy tylko opis. */
  const pageLabel = (p) => {
    if (p.url_label) return p.url_label;
    try { if (/(^|\.)facebook\.com$/i.test(new URL(p.url).hostname)) return "Strona na Facebooku"; } catch (e) { /* zły adres pokaże się jako zwykła strona */ }
    return "Strona internetowa";
  };

  // --- Filtry ----------------------------------------------------------------------------------

  const kmLimit = () => (KM_OPTIONS.includes(Number(state.km)) ? Number(state.km) : null);

  /** Czy miejsce pasuje do wieku dziecka: brak podanego wieku przy miejscu nie wyklucza go. */
  function ageFits(p, a) {
    if (a == null) return true;
    if (p.age_min != null && a < p.age_min) return false;
    if (p.age_max != null && a > p.age_max) return false;
    return true;
  }

  function visible() {
    const a = Shared.months();
    const limit = kmLimit();
    return PLACES.filter((p) => {
      if (state.kinds.size && !state.kinds.has(p.kind)) return false;
      if (state.rain && p.indoor === "out") return false;
      if (state.free && p.free !== true) return false;
      if (state.paid && p.free !== false) return false;
      if (limit != null && p.km > limit) return false;
      if (!ageFits(p, a)) return false;
      if (state.q) {
        const hay = fold([p.name, p.kind, p.town, p.address, p.blurb].join(" "));
        if (!state.q.split(/\s+/).every((w) => hay.includes(fold(w)))) return false;
      }
      return true;
    });
  }

  // --- Eksport do Map Google -------------------------------------------------------------------

  const xml = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

  /** Linie opisu miejsca do pliku. Adres strony idzie osobno, bo w KML jest linkiem, a w CSV zwykłym tekstem. */
  function describe(p) {
    return [
      p.blurb,
      p.age_label ? `Wiek: ${p.age_label}` : null,
      p.hours ? `Godziny: ${p.hours}` : null,
      p.season ? `Sezon: ${p.season}` : null,
      `${p.town}, ${p.km} km od Rybnika w linii prostej`,
      `Sprawdzone ${dmy(p.checked)}. Ceny i godziny potwierdź na stronie obiektu.`,
    ].filter(Boolean);
  }

  /** Opis w KML jest małym kawałkiem HTML (Mapy Google go pokazują), więc linie łączymy znacznikiem <br>. */
  function kmlDescription(p) {
    const page = safeUrl(p.url);
    const lines = describe(p).map(xml);
    if (page) lines.splice(lines.length - 1, 0, `Strona: <a href="${xml(page)}">${xml(page)}</a>`);
    return `<![CDATA[${lines.join("<br>")}]]>`;
  }

  /** KML z jedną warstwą (folderem) na rodzaj miejsca. Współrzędne w KML to długość, szerokość. */
  function toKml(list) {
    const kinds = [...(DATA.kinds || []), ...list.map((p) => p.kind)].filter((k, i, all) => all.indexOf(k) === i);
    const folders = kinds.map((k) => {
      const items = list.filter((p) => p.kind === k);
      if (!items.length) return "";
      const marks = items.map((p) => `    <Placemark>
      <name>${xml(p.name)}</name>
      <description>${kmlDescription(p)}</description>
      <Point><coordinates>${p.lon},${p.lat},0</coordinates></Point>
    </Placemark>`).join("\n");
      return `  <Folder>\n    <name>${xml(k)}</name>\n${marks}\n  </Folder>`;
    }).filter(Boolean).join("\n");
    return `<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
<Document>
  <name>Co w Rybniku: miejsca na wycieczki</name>
${folders}
</Document>
</kml>
`;
  }

  function toCsv(list) {
    const cell = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
    const head = ["Nazwa", "Rodzaj", "Miejscowość", "Szerokość", "Długość", "Opis", "Strona", "Mapy Google"];
    const rows = list.map((p) => [p.name, p.kind, p.town, p.lat, p.lon, describe(p).join(" "), safeUrl(p.url) || "", openLink(p)]);
    return [head, ...rows].map((r) => r.map(cell).join(",")).join("\r\n") + "\r\n";
  }

  function download(name, mime, text) {
    const url = URL.createObjectURL(new Blob([text], { type: mime }));
    const a = el("a", { href: url, download: name });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  }

  // --- Mapa ------------------------------------------------------------------------------------

  function loadLeaflet() {
    if (window.L) return Promise.resolve();
    return new Promise((resolve, reject) => {
      const css = el("link", { rel: "stylesheet", href: "vendor/leaflet/leaflet.css" });
      const js = el("script", { src: "vendor/leaflet/leaflet.js" });
      js.addEventListener("load", () => (window.L ? resolve() : reject(new Error("no L"))));
      js.addEventListener("error", () => reject(new Error("leaflet")));
      document.head.append(css, js);
    });
  }

  function mapNote(text) {
    const box = $("mi-map");
    box.replaceChildren(el("p", { class: "muted mi-note" }, text));
    box.classList.add("off");
  }

  function ensureMap() {
    if (mapStatus === "ready") { map.invalidateSize(); return; }
    if (mapStatus !== "idle") return;
    mapStatus = "loading";
    loadLeaflet().then(() => {
      const box = $("mi-map");
      box.replaceChildren();
      box.classList.remove("off");
      map = L.map(box, { scrollWheelZoom: false, tap: false }).setView([DATA.origin.lat, DATA.origin.lon], 10);
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 18, attribution: "© autorzy OpenStreetMap" }).addTo(map);
      L.circleMarker([DATA.origin.lat, DATA.origin.lon], { radius: 7, color: "#141414", weight: 2, fillColor: "#ffc933", fillOpacity: 1 })
        .bindTooltip(DATA.origin.name, { permanent: true, direction: "right", offset: [8, 0], className: "mi-home" }).addTo(map);
      pinLayer = L.layerGroup().addTo(map);
      mapStatus = "ready";
      drawPins();
    }).catch(() => {
      mapStatus = "failed";
      mapNote("Mapa się nie wczytała. Lista poniżej i pobieranie plików działają, a przy każdym miejscu jest link do Map Google.");
    });
  }

  function popup(p) {
    return el("div", { class: "mi-pop" },
      el("strong", {}, p.name),
      el("span", { class: "meta", style: "display:block" }, `${p.kind}, ${p.town}, ${p.km} km`),
      el("div", { class: "actions" },
        el("button", { type: "button", class: "btn", onclick: () => focusRow(p.id) }, "Szczegóły"),
        el("a", { class: "btn alt", href: openLink(p), target: "_blank", rel: "noopener" }, "Otwórz w Google Maps")));
  }

  function drawPins() {
    if (mapStatus !== "ready") return;
    pinLayer.clearLayers();
    pins = new Map();
    shown.forEach((p) => {
      const icon = L.divIcon({ className: "mi-pin", html: `<span style="background:${color(p)}"></span>`, iconSize: [24, 24], iconAnchor: [12, 12] });
      const pin = L.marker([p.lat, p.lon], { icon, title: p.name, alt: p.name, riseOnHover: true }).bindPopup(() => popup(p));
      pin.addTo(pinLayer);
      pins.set(p.id, pin);
    });
    const pts = shown.map((p) => [p.lat, p.lon]);
    if (!pts.length) map.setView([DATA.origin.lat, DATA.origin.lon], 10);
    else map.fitBounds(L.latLngBounds([...pts, [DATA.origin.lat, DATA.origin.lon]]), { padding: [24, 24], maxZoom: 13 });
  }

  function showOnMap(p) {
    if (mapStatus !== "ready") return;
    $("mi-map").scrollIntoView({ block: "center", behavior: "smooth" });
    map.setView([p.lat, p.lon], 13);
    const pin = pins.get(p.id);
    if (pin) pin.openPopup();
  }

  function focusRow(id) {
    const row = document.querySelector(`#mi-list [data-id="${id}"]`);
    if (!row) return;
    if (row.dataset.open !== "true") row.querySelector("button").click();
    row.scrollIntoView({ block: "start", behavior: "smooth" });
    row.querySelector("button").focus({ preventScroll: true });
  }

  // --- Lista -----------------------------------------------------------------------------------

  function row(p) {
    const tags = el("div", { class: "tags" },
      p.free === true ? el("span", { class: "plate" }, "Za darmo") : null,
      p.free === false ? el("span", { class: "tag" }, "Płatne") : null,
      el("span", { class: "tag" }, INDOOR_TEXT[p.indoor]),
      p.age_label ? el("span", { class: "tag" }, p.age_label) : null);
    const art = el("article", { class: "co mi", "data-open": "false", "data-id": p.id, style: `--cat:${color(p)}` });
    const head = el("button", { type: "button", "aria-expanded": "false" },
      el("span", { class: "age" }, `${p.km}\u00a0km`),
      el("span", {},
        el("span", { class: "title", style: "display:block" }, p.name),
        el("span", { class: "meta", style: "display:block" }, `${p.kind}, ${p.town}`),
        tags));
    const more = el("div", { class: "more" });
    head.addEventListener("click", () => {
      const open = art.dataset.open !== "true";
      art.dataset.open = String(open);
      head.setAttribute("aria-expanded", String(open));
      if (open) { more.replaceChildren(); fillMore(more, p); }
    });
    art.append(head, more);
    return art;
  }

  function fillMore(box, p) {
    const page = safeUrl(p.url);
    const src = safeUrl(p.source && p.source.url);
    const facts = [
      ["Adres", p.address || p.town],
      p.age_label ? ["Wiek", p.age_label] : null,
      p.hours ? ["Godziny", p.hours] : null,
      p.season ? ["Sezon", p.season] : null,
      p.free != null ? ["Wstęp", p.free ? "bezpłatny" : "płatny, cennik jest na stronie obiektu"] : null,
      ["Od Rybnika", `${p.km} km w linii prostej (dojazd jest dłuższy)`],
    ].filter(Boolean);
    box.append(
      el("p", {}, p.blurb),
      el("dl", { class: "facts" }, facts.flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, v)])),
      el("div", { class: "actions" },
        el("a", { class: "btn", href: openLink(p), target: "_blank", rel: "noopener" }, "Otwórz w Google Maps"),
        el("a", { class: "btn alt", href: routeLink(p), target: "_blank", rel: "noopener" }, "Dojazd w Google Maps"),
        page ? el("a", { class: "btn alt", href: page, target: "_blank", rel: "noopener" }, pageLabel(p)) : null,
        mapStatus === "ready" ? el("button", { type: "button", class: "btn alt", onclick: () => showOnMap(p) }, "Pokaż na mapie wyżej") : null),
      el("p", { class: "meta" }, `Sprawdzone ${dmy(p.checked)}. Opis i położenie na podstawie: `,
        src ? el("a", { href: src, target: "_blank", rel: "noopener" }, p.source.label) : p.source.label,
        ". Ceny i godziny sprawdź na stronie obiektu albo zadzwoń, bo potrafią się zmieniać."));
  }

  function render() {
    build();
    sync();
    shown = visible();
    const a = Shared.months();
    const root = $("mi-list");
    root.replaceChildren();
    $("mi-empty").hidden = shown.length > 0;
    $("mi-count").textContent = `${shown.length} z ${PLACES.length} ${placesWord(PLACES.length)}${a != null ? `, dla wieku ${Shared.ageText()}` : ""}. Odległość w linii prostej od Rybnika.`;
    $("mi-export-sum").textContent = `Zapisz w Google Maps (${shown.length})`;
    $("mi-export").hidden = shown.length === 0;
    if (shown.length) {
      root.append(el("h2", { class: "day" }, "Od najbliższych", el("small", {}, `${shown.length} ${placesWord(shown.length)}`)));
      shown.forEach((p) => root.append(row(p)));
    }
    ensureMap();
    drawPins();
  }

  // --- Sterowanie ------------------------------------------------------------------------------

  function build() {
    if (built) return;
    built = true;
    const rerender = () => window.dispatchEvent(new Event("zajecia-change"));
    Shared.bindAge("mi-age-y", "mi-age-m", rerender);
    const counts = {};
    PLACES.forEach((p) => (counts[p.kind] = (counts[p.kind] || 0) + 1));
    (DATA.kinds || []).filter((k) => counts[k]).forEach((k) => $("mi-kinds").append(el("button", {
      type: "button", class: "chip", "data-kind": k, "aria-pressed": "false", style: `--cat:${COLORS[k] || "#66666c"}`,
      onclick: () => { state.kinds.has(k) ? state.kinds.delete(k) : state.kinds.add(k); rerender(); },
    }, el("span", { class: "dot", "aria-hidden": "true" }), k)));
    const sel = $("mi-km");
    sel.append(el("option", { value: "" }, "Każda odległość"), ...KM_OPTIONS.map((n) => el("option", { value: String(n) }, `do ${n} km`)));
    sel.addEventListener("change", () => { state.km = sel.value; rerender(); });
    $("mi-rain").addEventListener("click", () => { state.rain = !state.rain; rerender(); });
    $("mi-free").addEventListener("click", () => { state.free = !state.free; if (state.free) state.paid = false; rerender(); });
    $("mi-paid").addEventListener("click", () => { state.paid = !state.paid; if (state.paid) state.free = false; rerender(); });
    let timer;
    $("mi-q").addEventListener("input", (e) => { clearTimeout(timer); timer = setTimeout(() => { state.q = e.target.value.trim(); rerender(); }, 150); });
    $("mi-reset").addEventListener("click", () => { reset(); Shared.clearAge(); rerender(); });
    $("mi-kml").addEventListener("click", () => download("co-w-rybniku-miejsca.kml", "application/vnd.google-earth.kml+xml", toKml(shown)));
    $("mi-csv").addEventListener("click", () => download("co-w-rybniku-miejsca.csv", "text/csv;charset=utf-8", toCsv(shown)));
  }

  function sync() {
    Shared.syncAge();
    $("mi-q").value = state.q;
    $("mi-km").value = state.km;
    $("mi-rain").setAttribute("aria-pressed", String(state.rain));
    $("mi-free").setAttribute("aria-pressed", String(state.free));
    $("mi-paid").setAttribute("aria-pressed", String(state.paid));
    document.querySelectorAll("#mi-kinds [data-kind]").forEach((b) => b.setAttribute("aria-pressed", String(state.kinds.has(b.dataset.kind))));
  }

  // --- Adres strony ----------------------------------------------------------------------------

  function write(p) {
    Shared.writeAge(p);
    if (state.kinds.size) p.set("rodzaj", [...state.kinds].join("|"));
    if (state.q) p.set("q", state.q);
    if (state.rain) p.set("deszcz", "1");
    if (state.free) p.set("darmo", "1");
    if (state.paid) p.set("platne", "1");
    if (kmLimit() != null) p.set("km", String(kmLimit()));
  }

  function read(p) {
    state.kinds = new Set((p.get("rodzaj") || "").split("|").filter(Boolean));
    state.q = p.get("q") || "";
    state.rain = p.get("deszcz") === "1";
    state.free = p.get("darmo") === "1";
    state.paid = !state.free && p.get("platne") === "1";
    state.km = KM_OPTIONS.includes(Number(p.get("km"))) ? String(Number(p.get("km"))) : "";
  }

  function reset() {
    Object.assign(state, { q: "", rain: false, free: false, paid: false, km: "" });
    state.kinds.clear();
  }

  function init(data) {
    DATA = { ...DATA, ...data };
    PLACES = (data.places || []).filter((p) => Number.isFinite(p.lat) && Number.isFinite(p.lon));
    const bySource = new Map();
    PLACES.forEach((p) => {
      const s = p.source || {};
      const key = s.label || "źródło";
      const cur = bySource.get(key) || { url: safeUrl(s.url), n: 0 };
      cur.n += 1;
      bySource.set(key, cur);
    });
    const list = $("mi-sources");
    const roots = { "slaskie.travel": "https://slaskie.travel/", "mapa-turystyczna.pl": "https://mapa-turystyczna.pl/" };
    bySource.forEach((v, label) => list.append(el("li", {},
      roots[label] ? el("a", { href: roots[label], target: "_blank", rel: "noopener" }, label) : el("span", {}, label),
      el("span", {}, `${v.n} ${placesWord(v.n)}`))));
    return PLACES.length;
  }

  return { init, render, read, write, reset };
})();
