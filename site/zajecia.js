"use strict";

/* Pomocniki wspólne dla zakładek „Zajęcia” i „Półkolonie”: wiek dziecka (jeden na obie zakładki),
   rozpoznanie półkolonii, adres z bezpieczną kontrolą i skrócony zapis miejsca. */
window.Shared = (() => {
  const age = { y: "", m: "" };
  const pairs = [];
  const plural = (n, one, few, many) => (n === 1 ? one : n % 10 >= 2 && n % 10 <= 4 && !(n % 100 >= 12 && n % 100 <= 14) ? few : many);

  const api = {
    isCamp: (c) => c.kind === "półkolonie" || c.kind === "kolonie", // półkolonie mają własną zakładkę
    safeUrl: (u) => (/^https?:\/\//i.test(u || "") ? u : null),
    dmy: (iso) => (iso ? `${iso.slice(8, 10)}.${iso.slice(5, 7)}.${iso.slice(0, 4)}` : ""),
    plural,

    months() {
      if (age.y === "" && age.m === "") return null;
      return (parseInt(age.y, 10) || 0) * 12 + (parseInt(age.m, 10) || 0);
    },
    ageText() {
      const y = parseInt(age.y, 10) || 0;
      const m = parseInt(age.m, 10) || 0;
      const years = y ? `${y} ${plural(y, "rok", "lata", "lat")}` : "";
      const months = m ? `${m} mies.` : "";
      return [years, months].filter(Boolean).join(" ") || "0 mies.";
    },
    clearAge() { age.y = ""; age.m = ""; },

    /** Podłącza parę pól (lata, miesiące) w jednej zakładce. Wartość jest wspólna dla wszystkich par. */
    bindAge(yId, mId, onChange) {
      pairs.push([yId, mId]);
      const digits = (e, max) => e.target.value.replace(/\D/g, "").slice(0, max);
      document.getElementById(yId).addEventListener("input", (e) => { age.y = digits(e, 2); onChange(); });
      document.getElementById(mId).addEventListener("input", (e) => { age.m = digits(e, 2); onChange(); });
    },
    syncAge() {
      pairs.forEach(([yId, mId]) => {
        document.getElementById(yId).value = age.y;
        document.getElementById(mId).value = age.m;
      });
    },
    writeAge(p) {
      if (age.y !== "") p.set("lata", age.y);
      if (age.m !== "") p.set("mies", age.m);
    },
    readAge(p) {
      const num = (v, max) => (/^\d{1,2}$/.test(v || "") && Number(v) <= max ? String(Number(v)) : "");
      age.y = num(p.get("lata"), 17);
      age.m = num(p.get("mies"), 11);
    },

    /** Limit ceny w zł z pola (pusty = bez limitu). Zakładki mają osobne limity, bo jednostki są inne (turnus, miesiąc). */
    parsePrice: (v) => (/^\d{1,4}$/.test(v || "") ? Number(v) : null),
    /** "yes" | "no" | "unknown": czy cena (liczba albo null) mieści się w limicie; bezpłatne zajęcia mają cenę 0. */
    priceStatus(min, free, limit) {
      if (limit == null) return "yes";
      const price = min != null ? min : free === true ? 0 : null;
      if (price == null) return "unknown";
      return price <= limit ? "yes" : "no";
    },

    /** Organizator, miejsce i dzielnica bez powtórzeń („Boguszowicach” i „Boguszowice” to to samo). */
    place(c) {
      const stems = (t) => new Set(fold(t || "").split(/[^a-z0-9]+/).filter((w) => w.length >= 6 && !w.startsWith("rybnik")).map((w) => w.slice(0, 6)));
      const same = (a, b) => !!a && !!b && (fold(a).includes(fold(b)) || fold(b).includes(fold(a)) || [...stems(a)].some((w) => stems(b).has(w)));
      return [
        c.provider,
        c.venue && !same(c.venue, c.provider) ? c.venue : null,
        c.district && !same(c.venue, c.district) && !same(c.provider, c.district) ? c.district : null,
      ].filter(Boolean).join(", ");
    },
  };
  return api;
})();

/* Zakładka „Zajęcia”: zajęcia stałe z filtrem wieku dziecka (lata i miesiące).
   Korzysta z pomocników z app.js ($, el, fold), które wywołuje dopiero po starcie strony. */
window.Zajecia = (() => {
  const DAY_SHORT = ["pn", "wt", "śr", "cz", "pt", "sb", "nd"]; // 0 = poniedziałek, tak jak w danych
  const DAY_FULL = ["poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota", "niedziela"];
  const ADULT_FROM = 216; // miesięcy
  // Kolory kategorii leżą w style.css (--k-*), bo motyw strony decyduje, których barw unikać.
  const CAT_COLOR = {
    "Ruch i sport": "var(--k-sport)", "Taniec": "var(--k-taniec)", "Edukacja": "var(--k-edu)",
    "Sztuka i rękodzieło": "var(--k-sztuka)", "Muzyka": "var(--k-muzyka)", "Teatr": "var(--k-teatr)",
  };
  const CAT_OTHER = "var(--k-inne)";
  const CAT_PARENT = { "Pływanie": "Ruch i sport", "Piłka nożna": "Ruch i sport" }; // podkategorie mają kolor rodzica
  const catColor = (name) => CAT_COLOR[CAT_PARENT[name] || name] || CAT_OTHER;
  /** Kategoria pokazana przy zajęciach: najbardziej szczegółowa (Pływanie zamiast Ruch i sport). */
  const mainCat = (c) => c.categories.find((k) => CAT_PARENT[k]) || c.categories[0] || "Inne";
  const todayIdx = () => (new Date(new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Warsaw" }).format(new Date()) + "T12:00:00Z").getUTCDay() + 6) % 7;
  const state = { adults: false, ms: false, spots: false, days: new Set(), cats: new Set(), city: "all", q: "", price: "" };
  let DATA = { courses: [], sources: [] };
  let COURSES = [];
  let built = false;
  let flipped = new Set(); // dni, które użytkownik przełączył względem ustawienia domyślnego
  let unkOpen = false;
  let unconfOpen = false;
  let lastSig = "";

  const { safeUrl, dmy, isCamp } = Shared;
  const pluralCourses = (n) => Shared.plural(n, "zajęcie", "zajęcia", "zajęć");
  const childMonths = Shared.months;
  const ageText = Shared.ageText;

  /** "yes" | "no" | "unknown": czy zajęcia pasują do wieku dziecka (a = miesiące albo null). */
  function ageStatus(c, a) {
    const adultsOnly = c.age_min != null && c.age_min >= ADULT_FROM;
    if (a == null) return adultsOnly && !state.adults ? "no" : "yes";
    if (c.age_min == null && c.age_max == null) return "unknown";
    if (c.age_min != null && a < c.age_min) return "no";
    if (c.age_max != null && a > c.age_max) return "no";
    return "yes";
  }

  // Rdzenie nazw dni, żeby „piątek”, „piątki” i „w piątkach” znajdowały zajęcia z terminem w piątek (kolejność jak w danych: 0 = poniedziałek).
  const DAY_STEMS = ["poniedzial", "wtor", "srod", "czwart", "piat", "sobot", "niedziel"];
  const dayOfWord = (w) => (w.length >= 4 ? DAY_STEMS.findIndex((stem) => w.startsWith(stem)) : -1);

  function passesBase(c) {
    if (state.city !== "all" && c.city !== state.city) return false;
    if (state.cats.size && !c.categories.some((x) => state.cats.has(x))) return false;
    if (state.ms && c.multisport !== true) return false;
    if (state.q) {
      const hay = fold([c.title, c.provider, c.venue, c.district, c.city, c.description, c.instructor, c.categories.join(" ")].join(" "));
      const ok = (w) => {
        const f = fold(w);
        const d = dayOfWord(f);
        return hay.includes(f) || (d >= 0 && c.schedule.some((x) => x.day === d));
      };
      if (!state.q.split(/\s+/).every(ok)) return false;
    }
    return true;
  }

  function split() {
    const a = childMonths();
    const out = { yes: [], unknown: [], unconfirmed: [], noDay: 0, total: 0, ageHidden: 0, full: 0 };
    for (const c of COURSES) {
      if (!passesBase(c)) continue;
      if (state.spots && c.spots_left === 0) { out.full++; continue; } // organizator podaje, że grupa jest pełna
      let status = ageStatus(c, a);
      const price = Shared.priceStatus(c.price_min, c.free, Shared.parsePrice(state.price));
      if (status === "no") { if (a != null) out.ageHidden++; continue; } // bez wpisanego wieku „no” znaczy tylko: zajęcia dla dorosłych
      if (price === "no") continue;
      if (c.unconfirmed) { out.unconfirmed.push(c); continue; } // możliwe, że teraz nie działają: osobna grupa na dole
      if (price === "unknown") status = "unknown"; // bez ceny nie wiadomo, czy mieści się w limicie
      out.total++;
      if (state.days.size && !c.schedule.some((s) => state.days.has(s.day))) {
        out.noDay++;
        continue;
      }
      out[status].push(c);
    }
    return out;
  }

  // --- Render ----------------------------------------------------------------------------------

  const timeOf = (x) => (x.start ? (x.end ? `${x.start}–${x.end}` : x.start) : null);

  /** Terminy z jednego dnia tygodnia, po godzinach; bez godziny na końcu. */
  function daySlots(c, day) {
    const seen = new Set();
    return c.schedule
      .filter((x) => x.day === day)
      .filter((x) => { const k = `${x.start}|${x.end}|${x.note}`; return seen.has(k) ? false : (seen.add(k), true); })
      .sort((a, b) => (a.start || "99:99").localeCompare(b.start || "99:99"));
  }

  function whenLines(list) {
    return el("div", { class: "when" }, list.map((x) => el("div", {},
      timeOf(x) ? el("span", { class: "slot" }, timeOf(x)) : el("span", { class: "tag" }, "godzina nie podana"),
      x.note ? el("span", { class: "slotnote" }, x.note) : null)));
  }

  /** day = indeks dnia, pod którym wiersz stoi (0 = poniedziałek), albo null dla zajęć bez podanego dnia. */
  function courseRow(c, day) {
    const place = Shared.place(c);
    const today = new Date().toISOString().slice(0, 10);
    const others = day == null ? [] : [...new Set(c.schedule.map((x) => x.day))].filter((d) => d !== day && (!state.days.size || state.days.has(d))).sort();
    const cat = mainCat(c);
    const tags = el("div", { class: "tags" },
      Preferowane.mark("c", c.id),
      el("span", { class: "cat" }, el("i", { class: "dot", "aria-hidden": "true" }), cat),
      day == null && c.schedule_text ? el("span", { class: "tag" }, c.schedule_text) : null,
      others.length ? el("span", { class: "tag" }, `też: ${others.map((d) => DAY_SHORT[d]).join(", ")}`) : null,
      c.price ? el("span", { class: "tag strong" }, c.price.split(",")[0]) : null,
      c.multisport === true ? el("span", { class: "tag ms" }, "Multisport") : null,
      c.free === true ? el("span", { class: "plate" }, "za darmo") : null,
      c.kind === "warsztaty" ? el("span", { class: "tag" }, "warsztaty") : null,
      c.starts && c.starts > today && !c.ends ? el("span", { class: "until" }, `od ${dmy(c.starts)}`) : null,
      c.spots_left === 0 ? el("span", { class: "tag warn" }, "brak wolnych miejsc") : null,
      state.spots && c.spots_left > 0 ? el("span", { class: "tag" }, `wolnych miejsc: ${c.spots_left}`) : null,
      c.city !== "Rybnik" ? el("span", { class: "tag" }, c.city) : null,
    );
    const row = el("article", { class: "co", "data-open": "false", style: `--cat:${catColor(cat)}` });
    const head = el("button", { type: "button", "aria-expanded": "false" },
      el("span", { class: "age" + (c.age_label ? "" : " none") }, c.age_label || "brak wieku"),
      el("span", {},
        el("span", { class: "title", style: "display:block" }, c.title),
        place ? el("span", { class: "meta", style: "display:block" }, place) : null,
        day == null ? null : whenLines(daySlots(c, day)),
        tags),
    );
    const more = el("div", { class: "more" });
    head.addEventListener("click", () => {
      const open = row.dataset.open !== "true";
      row.dataset.open = String(open);
      head.setAttribute("aria-expanded", String(open));
      if (open && !more.childElementCount) fillMore(more, c);
    });
    row.append(head, more);
    return row;
  }

  function fillMore(box, c) {
    const labels = Object.fromEntries((DATA.sources || []).map((s) => [s.key, s.label]));
    const when = c.schedule.length
      ? c.schedule.map((s) => `${DAY_FULL[s.day]}${s.start ? " " + s.start : ""}${s.start && s.end ? "–" + s.end : ""}${s.note ? " (" + s.note + ")" : ""}`).join("; ")
      : c.schedule_text || "";
    const facts = [
      when ? ["Kiedy", when] : null,
      c.age_label ? ["Wiek", c.age_label] : null,
      c.price ? ["Cena", c.price] : null,
      c.instructor ? ["Prowadzi", c.instructor] : null,
      c.provider ? ["Organizator", c.provider] : null,
      [c.venue, c.address].filter(Boolean).length ? ["Miejsce", [c.venue, c.address].filter(Boolean).join(", ")] : null,
      c.spots_left != null && c.spots_left > 0 ? ["Wolne miejsca", String(c.spots_left)] : null,
      c.starts ? ["Start", dmy(c.starts) + (c.ends ? ` – ${dmy(c.ends)}` : "")] : null,
    ].filter(Boolean);
    const signup = safeUrl(c.signup_url);
    const page = safeUrl(c.url);
    box.append(...[
      c.description ? el("p", {}, c.description) : null,
      facts.length ? el("dl", { class: "facts" }, facts.flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, v)])) : null,
      c.note ? el("p", { class: "meta" }, c.note) : null,
      Preferowane.coursePlanner(c),
      el("div", { class: "actions" },
        signup && signup !== page ? el("a", { class: "btn", href: signup, target: "_blank", rel: "noopener" }, "Zapisy") : null,
        page ? el("a", { class: signup && signup !== page ? "btn alt" : "btn", href: page, target: "_blank", rel: "noopener" }, "Strona zajęć") : null,
      ),
      el("p", { class: "meta" }, `Źródło: ${c.sources.map((x) => labels[x.key] || x.key).join(", ")}`),
    ].filter(Boolean));
  }

  /** Zajęcia z kilku dni trafiają pod każdy z nich; przy włączonym filtrze dni tylko pod wybrane. */
  function byDay(list) {
    const days = Array.from({ length: 7 }, () => []);
    const none = [];
    for (const c of list) {
      const used = [...new Set(c.schedule.map((x) => x.day))].filter((d) => !state.days.size || state.days.has(d));
      if (!used.length) none.push(c);
      else used.forEach((d) => days[d].push(c));
    }
    const first = (c, d) => daySlots(c, d)[0]?.start || "99:99";
    days.forEach((rows, d) => rows.sort((a, b) => first(a, d).localeCompare(first(b, d)) || a.title.localeCompare(b.title, "pl")));
    none.sort((a, b) => a.title.localeCompare(b.title, "pl"));
    return { days, none };
  }

  function render() {
    build();
    sync();
    const root = $("co-list");
    root.replaceChildren();
    const res = split();
    const a = childMonths();
    const shown = res.yes.length + res.unknown.length + res.unconfirmed.length;
    $("co-empty").hidden = shown > 0;

    const limit = Shared.parsePrice(state.price);
    const lead = [a != null ? `wieku ${ageText()}` : null, limit != null ? `ceny do ${limit} zł` : null].filter(Boolean);
    const unknownWhy = limit != null ? "bez podanego wieku lub ceny" : "bez podanego wieku";
    const unknown = res.unknown.length ? ` i ${res.unknown.length} ${unknownWhy}` : "";
    const skipped = res.noDay ? `. Pominięto ${res.noDay} bez zajęć w wybrane dni albo bez podanego dnia.` : "";
    const base = `${lead.length ? `Dla ${lead.join(", ")}: ` : ""}${res.yes.length} ${pluralCourses(res.yes.length)}${unknown}${skipped}`;
    const multi = [...res.yes, ...res.unknown].some((c) => new Set(c.schedule.map((x) => x.day).filter((d) => !state.days.size || state.days.has(d))).size > 1);
    let text = base + (base.endsWith(".") ? "" : ".");
    if (res.ageHidden) text += ` Ukryto ${res.ageHidden} ${pluralCourses(res.ageHidden)} spoza tego wieku.`;
    if (state.spots) {
      const noInfo = [...res.yes, ...res.unknown].filter((c) => c.spots_left == null).length;
      text += ` Ukryto ${res.full} bez wolnych miejsc.${noInfo ? ` Przy ${noInfo} organizator nie podaje liczby miejsc, więc zapytaj, zanim się zapiszesz.` : ""}`;
    }
    if (state.ms) text += " Tylko zajęcia, przy których organizator albo oficjalna wyszukiwarka Multisport podaje, że karta jest przyjmowana.";
    if (limit != null) text += " Ceny bywają za miesiąc albo za jedno zajęcie, więc sprawdź jednostkę przy cenie.";
    if (multi) text += " Zajęcia na kilka dni stoją pod każdym z nich.";
    $("co-count").textContent = text;

    // Bez filtrów lista ma kilkaset zajęć, więc dni są zwinięte; po wybraniu dni, rodzaju albo szukania rozwijamy je same.
    const sig = JSON.stringify([state.days && [...state.days], state.cats && [...state.cats], state.q, state.ms, state.city, state.price, state.adults, a]);
    if (sig !== lastSig) { lastSig = sig; flipped = new Set(); }
    const narrowed = state.days.size > 0 || state.cats.size > 0 || !!state.q || state.ms || a != null || limit != null;
    const isOpen = (key) => narrowed !== flipped.has(key);
    const toggle = (key) => { flipped.has(key) ? flipped.delete(key) : flipped.add(key); render(); };
    const now = todayIdx();

    // Gdy podano wiek dziecka, zajęcia bez podanego wieku idą do osobnej, zwiniętej grupy na końcu.
    const separate = a != null && res.unknown.length > 0;
    const main = byDay(separate ? res.yes : [...res.yes, ...res.unknown]);
    main.days.forEach((rows, d) => {
      if (!rows.length) return;
      const open = isOpen(d);
      root.append(foldHeader(DAY_FULL[d].charAt(0).toUpperCase() + DAY_FULL[d].slice(1), `${d === now ? "dziś, " : ""}${rows.length} ${pluralCourses(rows.length)}`, open, () => toggle(d), d === now ? " now" : ""));
      if (open) rows.forEach((c) => root.append(courseRow(c, d)));
    });
    if (main.none.length) {
      const open = isOpen("none");
      root.append(foldHeader("Termin u organizatora", `${main.none.length} ${pluralCourses(main.none.length)}`, open, () => toggle("none")));
      if (open) {
        root.append(el("p", { class: "meta nodays" }, "Te zajęcia trwają, ale organizator nie podaje dni i godzin na stronie. Sprawdź je u niego albo zapytaj o termin."));
        main.none.forEach((c) => root.append(courseRow(c, null)));
      }
    }
    if (separate) {
      const rest = byDay(res.unknown);
      const box = el("details", { class: "unk" }, el("summary", {}, `Bez podanego wieku lub ceny (${res.unknown.length})`),
        el("p", { class: "meta" }, "Organizator nie podał, dla kogo są te zajęcia. Zapytaj go, zanim się zapiszesz."));
      if (unkOpen) box.open = true;
      box.addEventListener("toggle", () => { unkOpen = box.open; });
      rest.days.forEach((rows, d) => {
        if (!rows.length) return;
        box.append(el("h3", { class: "sub" }, DAY_FULL[d].charAt(0).toUpperCase() + DAY_FULL[d].slice(1)));
        rows.forEach((c) => box.append(courseRow(c, d)));
      });
      if (rest.none.length) {
        box.append(el("h3", { class: "sub" }, "Termin u organizatora"));
        rest.none.forEach((c) => box.append(courseRow(c, null)));
      }
      root.append(box);
    }
    if (res.unconfirmed.length) {
      const box = el("details", { class: "unk" }, el("summary", {}, `Możliwe, że teraz nie są prowadzone (${res.unconfirmed.length})`),
        el("p", { class: "meta" }, "Na stronie organizatora nie ma ich w aktualnym grafiku albo wpis jest stary. Zapytaj, czy ruszą."));
      if (unconfOpen) box.open = true;
      box.addEventListener("toggle", () => { unconfOpen = box.open; });
      res.unconfirmed.sort((x, y) => x.title.localeCompare(y.title, "pl")).forEach((c) => box.append(courseRow(c, null)));
      root.append(box);
    }
  }

  // --- Sterowanie --------------------------------------------------------------------------------

  function build() {
    if (built) return;
    built = true;
    const rerender = () => window.dispatchEvent(new Event("zajecia-change"));

    Shared.bindAge("age-y", "age-m", rerender);
    $("co-price").addEventListener("input", (e) => { state.price = e.target.value.replace(/\D/g, "").slice(0, 4); rerender(); });

    DAY_SHORT.forEach((d, i) => {
      $("co-days").append(el("button", {
        type: "button", class: "chip", "data-day": String(i), "aria-pressed": "false", "aria-label": DAY_FULL[i],
        onclick: () => { state.days.has(i) ? state.days.delete(i) : state.days.add(i); rerender(); },
      }, d));
    });

    const cities = [...new Set(COURSES.map((c) => c.city))].sort((a, b) => (a === "Rybnik" ? -1 : b === "Rybnik" ? 1 : a.localeCompare(b, "pl")));
    $("co-city").append(el("option", { value: "all" }, "Rybnik i okolice"), ...cities.map((c) => el("option", { value: c }, c === "Rybnik" ? "Tylko Rybnik" : c)));
    $("co-city").addEventListener("change", (e) => { state.city = e.target.value; rerender(); });

    const counts = {};
    COURSES.forEach((c) => c.categories.forEach((k) => (counts[k] = (counts[k] || 0) + 1)));
    const byCount = Object.keys(counts).sort((a, b) => counts[b] - counts[a] || a.localeCompare(b, "pl"));
    const tops = byCount.filter((k) => !CAT_PARENT[k] || !counts[CAT_PARENT[k]]);
    const order = tops.flatMap((k) => [k, ...byCount.filter((x) => CAT_PARENT[x] === k)]); // podkategorie tuż za rodzicem
    order.forEach((k) => {
      $("co-cats").append(el("button", {
        type: "button", class: "chip", "data-cat": k, "aria-pressed": "false", style: `--cat:${catColor(k)}`,
        onclick: () => { state.cats.has(k) ? state.cats.delete(k) : state.cats.add(k); rerender(); },
      }, el("i", { class: "dot", "aria-hidden": "true" }), k));
    });

    let t;
    $("co-q").addEventListener("input", (e) => { clearTimeout(t); t = setTimeout(() => { state.q = e.target.value.trim(); rerender(); }, 150); });
    $("co-adults").addEventListener("click", () => { state.adults = !state.adults; rerender(); });
    $("co-ms").addEventListener("click", () => { state.ms = !state.ms; rerender(); });
    $("co-spots").addEventListener("click", () => { state.spots = !state.spots; rerender(); });
    $("co-reset").addEventListener("click", () => {
      Object.assign(state, { adults: false, ms: false, spots: false, city: "all", q: "", price: "" });
      Shared.clearAge();
      state.days.clear();
      state.cats.clear();
      rerender();
    });
  }

  function sync() {
    Shared.syncAge();
    $("co-price").value = state.price;
    $("co-q").value = state.q;
    $("co-city").value = state.city;
    $("co-adults").setAttribute("aria-pressed", String(state.adults));
    $("co-ms").setAttribute("aria-pressed", String(state.ms));
    $("co-spots").setAttribute("aria-pressed", String(state.spots));
    document.querySelectorAll("[data-day]").forEach((b) => b.setAttribute("aria-pressed", String(state.days.has(Number(b.dataset.day)))));
    document.querySelectorAll("#co-cats [data-cat]").forEach((b) => b.setAttribute("aria-pressed", String(state.cats.has(b.dataset.cat))));
  }

  // --- Adres strony (zakładka z wiekiem dziecka da się zapisać w zakładkach przeglądarki) --------------

  function write(p) {
    Shared.writeAge(p);
    if (state.adults) p.set("dorosli", "1");
    if (state.ms) p.set("ms", "1");
    if (state.spots) p.set("miejsca", "1");
    if (state.days.size) p.set("dni", [...state.days].sort().join("|"));
    if (state.cats.size) p.set("kat", [...state.cats].join("|"));
    if (state.city !== "all") p.set("miasto", state.city);
    if (state.q) p.set("q", state.q);
    if (state.price !== "") p.set("cena", state.price);
  }

  function read(p) {
    state.price = /^\d{1,4}$/.test(p.get("cena") || "") ? p.get("cena") : "";
    state.adults = p.get("dorosli") === "1";
    state.ms = p.get("ms") === "1";
    state.spots = p.get("miejsca") === "1";
    state.days = new Set((p.get("dni") || "").split("|").filter((d) => /^[0-6]$/.test(d)).map(Number));
    state.cats = new Set((p.get("kat") || "").split("|").filter(Boolean));
    state.city = p.get("miasto") || "all";
    state.q = p.get("q") || "";
  }

  /** Lista miejsc z kartą Multisport Kids (pole multisport_places w courses.json), zwinięta nad listą zajęć. */
  function renderMsPlaces(ms) {
    const box = $("co-ms-box");
    const places = ms && Array.isArray(ms.places) ? ms.places : [];
    box.hidden = !places.length;
    if (!places.length) return;
    const root = $("co-ms-list");
    root.replaceChildren();
    (ms.kinds || []).forEach((kind) => {
      const rows = places.filter((p) => p.kind === kind);
      if (!rows.length) return;
      root.append(el("h3", {}, kind), el("ul", { class: "mslist" }, rows.map((p) => {
        const url = safeUrl(p.url);
        const where = [p.address, p.city !== "Rybnik" ? p.city : null].filter(Boolean).join(", ");
        return el("li", {},
          url ? el("a", { href: url, target: "_blank", rel: "noopener" }, p.name) : el("span", { class: "name" }, p.name),
          el("span", { class: "meta" }, where),
          p.cards && p.cards !== "Kids" ? el("span", { class: "meta" }, `Karty: ${p.cards}.`) : null,
          p.note ? el("span", { class: "meta" }, p.note) : null);
      })));
    });
    const src = ms.source || {};
    root.append(el("p", { class: "meta" }, ms.note || "", " ",
      safeUrl(src.url) ? el("a", { href: src.url, target: "_blank", rel: "noopener" }, "Źródło: oficjalna wyszukiwarka Multisport") : null,
      ms.checked ? `, sprawdzone ${dmy(ms.checked)}.` : "."));
  }

  function init(data) {
    DATA = data;
    renderMsPlaces(data.multisport_places);
    COURSES = (data.courses || []).filter((c) => !isCamp(c) && (!c.ends || c.ends >= new Date().toISOString().slice(0, 10)));
    const list = $("co-sources");
    (data.sources || []).forEach((s) => list.append(el("li", {},
      s.url ? el("a", { href: s.url, target: "_blank", rel: "noopener" }, s.label) : el("span", {}, s.label),
      el("span", { class: s.ok ? "" : "bad" }, s.ok ? `${s.count} zajęć` : "chwilowo bez aktualizacji"))));
    return COURSES.length;
  }

  function reset() {
    Object.assign(state, { adults: false, ms: false, spots: false, city: "all", q: "", price: "" });
    Shared.clearAge();
    state.days.clear();
    state.cats.clear();
  }

  return { init, render, read, write, reset, byId: (id) => COURSES.find((c) => c.id === id) || null };
})();
