/* Costalot web-app. Geen framework, geen build-stap. Geen ?. of ?? gebruiken: oude iPads kennen dat niet. */
(() => {
  "use strict";
  const $ = (s) => document.querySelector(s);
  const ICONS = {
    help: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M9.5 9.5a2.5 2.5 0 1 1 3.6 2.2c-.8.4-1.1.9-1.1 1.8M12 16.8h.01",
    calc: "M5 3h14v18H5zM8 7h8M8 12h.01M12 12h.01M16 12h.01M8 16h.01M12 16h.01M16 16h.01",
    theme: "M12 3v18M4.2 7.5l15.6 9M19.8 7.5l-15.6 9M9.5 4.5L12 7l2.5-2.5M9.5 19.5L12 17l2.5 2.5",
    pen: "M4 20l1-4L16 5l3 3L8 19zM14 7l3 3", lock: "M6 11h12v9H6zM8.5 11V8a3.5 3.5 0 0 1 7 0v3", chev: "M9 5l7 7-7 7", down: "M6 9l6 6 6-6",
    list: "M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01", set: "M4 7h10M18 7h2M4 17h4M12 17h8M16 5v4M10 15v4",
    bon: "M6 3v18l2-1.5L10 21l2-1.5 2 1.5 2-1.5 2 1.5V3zM9 8h6M9 12h6",
    cam: "M4 8h3l2-3h6l2 3h3v11H4zM12 10a3.2 3.2 0 1 0 0 6.4 3.2 3.2 0 0 0 0-6.4",
    scan: "M3 6V4h3M18 4h3v2M21 18v2h-3M6 20H3v-2M7 8v8M10.5 8v8M14 8v8M17 8v8",
    trash: "M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5", arr: "M5 12h14M13 6l6 6-6 6", ok: "M5 12.5l4.5 4.5L19 7.5",
    send: "M4 12l16-8-6 16-3-7z", back: "M15 5l-7 7 7 7", plus: "M12 5v14M5 12h14", copy: "M9 9h11v11H9zM5 15H4V4h11v1",
    people: "M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7M2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 6.5M18 14.5a6.5 6.5 0 0 1 3.5 5.5",
  };
  const ic = (n) => `<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="${ICONS[n]}"/></svg>`;
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const num = (c) => { const a = Math.abs(c); return String(Math.floor(a / 100)).replace(/\B(?=(\d{3})+$)/g, ".") + "," + String(a % 100).padStart(2, "0"); };
  const eu = (c) => "€\u00a0" + num(c);
  const DAYS = ["zo", "ma", "di", "wo", "do", "vr", "za"];
  const MONTHS = ["januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober", "november", "december"];
  const day = (iso) => { const p = iso.split("-").map(Number); return new Date(p[0], p[1] - 1, p[2]); };
  const shortDay = (iso) => { const d = day(iso); return DAYS[d.getDay()] + " " + d.getDate(); };
  const longDay = (iso, year) => { const d = day(iso); return d.getDate() + " " + MONTHS[d.getMonth()] + (year ? " " + d.getFullYear() : ""); };
  const range = (a, b) => (a.slice(0, 7) === b.slice(0, 7) ? day(a).getDate() : longDay(a, a.slice(0, 4) !== b.slice(0, 4))) + " t/m " + longDay(b, true);
  const today = () => { const d = new Date(); return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0"); };
  const many = (n, one, more) => n + " " + (n === 1 ? one : more);

  // "47,40", "€ 47" en "1.234,50" naar centen; null als het geen bedrag is
  function toCents(s) {
    s = String(s || "").replace(/[€\s\u00a0]/g, "");
    if (/^\d{1,3}([.,]\d{3})+$/.test(s)) s = s.replace(/[.,]/g, "");
    const m = /^(\d+|\d{1,3}(?:[.,]\d{3})+)(?:[.,](\d{1,2}))?$/.exec(s);
    if (!m) return null;
    const c = Number(m[1].replace(/[.,]/g, "")) * 100 + Number((m[2] || "0").padEnd(2, "0"));
    return c > 0 && c < 10000000 ? c : null;
  }

  // ---------- toestand ----------
  let S = null, H = null;                       // stand van de server, en de gekozen vakantie
  let view = "list", arg = null;                // scherm
  let openExpense = null, draft = null, edit = null, form = null;
  let events = null, link = null, problem = "";
  // Thema per vakantie: [naam, zin erbij, kleur van de balk, tekening onderin]
  const THEMES = {
    standaard: ["Standaard", "Blauw met golven", "#1a66d6", `<circle cx="318" cy="40" r="15" fill="#ffe9a8"/><path fill="#c7ddff" d="M0 52 C60 32 110 68 180 48 S300 26 390 46 V130 H0Z"/><path fill="#7fb0f3" d="M0 74 C70 58 130 90 200 72 S320 54 390 72 V130 H0Z"/><path fill="#1a66d6" d="M0 98 C80 84 150 110 230 94 S340 82 390 94 V130 H0Z"/>`],
    sneeuw: ["Sneeuw", "Voor de wintersport of een huisje in de kou", "#23507a", `<path fill="#b9d0e2" d="M0 72L52 34l30 22 44-32 52 40 40-24 46 30 38-26 88 50V130H0z"/><path fill="#fff" d="M52 34l-13 9.5 8-1 6 5 5-5 7 2zM126 24l-15 11 8-1 7 6 6-5 9 1zM218 40l-11 6.6 7 0 5 4 4-4 6 0z"/><path fill="#d9e8f2" d="M0 66C60 50 120 74 190 64S320 50 390 64V130H0z"/><path fill="#6b5344" d="M298.68 63.8h2.64v4.4h-2.64z"/><path fill="#2f6b5a" d="M300 39.6l6.6 9.9h-3.3l5.5 7.7h-3.3l4.4 6.6h-19.8l4.4 -6.6h-3.3l5.5 -7.7h-3.3z"/><path fill="#fff" d="M300 39.6l3.74 5.72q-3.74 2.2 -7.48 0z"/><path fill="#6b5344" d="M320.26 65.1h3.48v5.8h-3.48z"/><path fill="#24594b" d="M322 33.2l8.7 13.05h-4.35l7.25 10.15h-4.35l5.8 8.7h-26.1l5.8 -8.7h-4.35l7.25 -10.15h-4.35z"/><path fill="#fff" d="M322 33.2l4.93 7.54q-4.93 2.9 -9.86 0z"/><path fill="#6b5344" d="M342.8 63h2.4v4h-2.4z"/><path fill="#2f6b5a" d="M344 41l6 9h-3l5 7h-3l4 6h-18l4 -6h-3l5 -7h-3z"/><path fill="#fff" d="M344 41l3.4 5.2q-3.4 2 -6.8 0z"/><path fill="#6b5344" d="M148.8 67h2.4v4h-2.4z"/><path fill="#2f6b5a" d="M150 45l6 9h-3l5 7h-3l4 6h-18l4 -6h-3l5 -7h-3z"/><path fill="#fff" d="M150 45l3.4 5.2q-3.4 2 -6.8 0z"/><path fill="#6b5344" d="M166.44 67.4h3.12v5.2h-3.12z"/><path fill="#24594b" d="M168 38.8l7.8 11.7h-3.9l6.5 9.1h-3.9l5.2 7.8h-23.4l5.2 -7.8h-3.9l6.5 -9.1h-3.9z"/><path fill="#fff" d="M168 38.8l4.42 6.76q-4.42 2.6 -8.84 0z"/><g><circle cx="62" cy="62" r="9" fill="#fff" stroke="#9db8cc"/><circle cx="62" cy="48" r="6.5" fill="#fff" stroke="#9db8cc"/><path fill="#c0392b" d="M56 53h12v3H56zM65 55h3v7h-3z"/><path fill="#e67e22" d="M62 47l7 1.5-7 1z"/><circle cx="60" cy="46" r=".9" fill="#11283d"/><circle cx="64" cy="46" r=".9" fill="#11283d"/><path fill="#11283d" d="M55 42h14v1.8H55zM58 34h8v8h-8z"/></g><path fill="#8fb3cd" d="M0 80C80 66 150 86 230 76S340 68 390 78V130H0z"/><path fill="#23507a" d="M0 102C80 88 150 112 230 98S340 88 390 98V130H0z"/>`],
    zomer: ["Zomer", "Zon, zee en strand", "#b84309", `<circle cx="250" cy="56" r="22" fill="#ffc53d"/><circle cx="250" cy="56" r="29" fill="#ffc53d" opacity=".25"/><path fill="#2aa5b5" d="M0 58C30 54 60 61 95 57S160 54 195 58 260 61 300 57 360 54 390 58V130H0z"/><path fill="#7fd0d6" d="M222 62h56v2h-56zM232 67h36v2h-36z"/><path fill="#e8543f" d="M118 40v15h-13zM121 36v19h14z"/><path fill="#fff" d="M103 57h34l-5 6h-24z"/><path fill="#f3d29b" d="M0 66C70 62 130 84 210 78S330 64 390 66V130H0z"/><path fill="#7a5230" d="M334 72C336 56 341 46 349 38l3 2C345 49 341 58 340 72z"/><g fill="#2f8f4e"><path d="M350 39C340 28 328 30 322 39 332 35 341 36 350 39z"/><path d="M350 39C346 27 334 22 326 25 337 28 344 32 350 39z"/><path d="M350 39C352 27 364 23 373 27 362 29 355 32 350 39z"/><path d="M350 39C361 30 373 33 378 43 368 37 359 37 350 39z"/><path d="M350 39C358 42 363 49 362 57 358 49 354 44 350 39z"/></g><path fill="#7a5230" d="M57 40l2-.6 7 36-2 .4z"/><path fill="#e8543f" d="M30 52C32 38 44 30 57 33 70 31 82 40 86 41 80 33 70 27 57 28 40 28 29 40 30 52z"/><path fill="#e8543f" d="M28 54C28 36 42 27 56 28S82 36 87 44C78 42 68 43 58 46S38 50 28 54z"/><path fill="#fff1d6" d="M46 49.5C46 40 50 32 56 28 62 31 68 37 69 43.3 65 44 61 45 58 46 54 47 50 48.5 46 49.5z"/><path fill="#b84309" d="M0 104C80 92 150 114 230 102S340 92 390 102V130H0z"/>`],
  };
  const scene = (t) => `<svg viewBox="0 22 390 108" preserveAspectRatio="xMidYMin slice" aria-hidden="true">${THEMES[t][3]}</svg>`;
  // Dwarrelende vlokjes bij het thema Sneeuw. Ieder zet ze zelf aan of uit, dat blijft op dit apparaat.
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const snowOn = () => { const x = localStorage.getItem("snow"); return x ? x === "aan" : !calm; };
  function snow() {
    const box = $("#flakes"), root = document.documentElement, on = snowOn();
    root.classList.toggle("snow-off", !on);
    box.hidden = !on || root.dataset.theme !== "sneeuw";
    if (box.hidden || box.firstChild) return;
    const r = (a, b) => a + Math.random() * (b - a);
    let out = "";
    for (let i = 0; i < 24; i++) {
      const size = r(4, 8).toFixed(1), fall = r(11, 22);
      out += `<i style="left:${((i + Math.random()) / 24 * 100).toFixed(1)}%;animation-duration:${fall.toFixed(1)}s;animation-delay:-${r(0, fall).toFixed(1)}s"><b style="width:${size}px;height:${size}px;opacity:${r(.55, .95).toFixed(2)};animation-duration:${r(2.5, 5).toFixed(1)}s;animation-delay:-${r(0, 5).toFixed(1)}s"></b></i>`;
    }
    box.innerHTML = out;
  }
  function applyTheme() {
    const t = H && THEMES[H.theme] ? H.theme : "standaard", root = document.documentElement;
    if (root.dataset.theme === t) return;
    root.dataset.theme = t;
    $("#waves").innerHTML = scene(t);
    document.querySelector('meta[name="theme-color"]').content = THEMES[t][2];
    snow();
  }

  const store = {
    get v() { return Number(localStorage.getItem("v") || 0); },
    set v(x) { localStorage.setItem("v", String(x || 0)); },
  };

  async function api(path, method, body, raw) {
    let res;
    try {
      res = await fetch("/api" + path, { method: method || "GET", credentials: "same-origin",
        headers: Object.assign({ "X-Costalot": "1" }, raw ? { "Content-Type": "application/octet-stream" } : { "Content-Type": "application/json" }),
        body: raw || (body ? JSON.stringify(body) : undefined) });
    } catch (e) { throw new Error("Geen verbinding. Probeer het zo nog eens."); }
    let data = null;
    try { data = await res.json(); } catch (e) { /* geen json */ }
    if (!res.ok) {
      const d = data && data.detail;
      const err = new Error(typeof d === "string" ? d : d ? "Niet alles is goed ingevuld" : "Er ging iets mis. Probeer het nog eens.");
      err.status = res.status; throw err;
    }
    return data;
  }
  let toastTimer;
  function toast(msg) { const t = $("#toast"); t.textContent = msg; t.hidden = false; clearTimeout(toastTimer); toastTimer = setTimeout(() => { t.hidden = true; }, 3200); }

  async function load() {
    S = await api("/state?v=" + store.v);
    H = S.holiday;
    if (H) store.v = H.id;
  }
  const mem = (id) => (H.members.filter((m) => m.id === id)[0] || { id, name: "?" });
  const isMe = (id) => id === S.me.id;
  const COLORS = ["#1a66d6", "#b4470a", "#7a3fb5", "#0b7285", "#b0246a", "#4d6b12", "#8a5a00", "#3f4fa8", "#a3271b", "#0f7a43"];
  const av = (id) => { const ids = H.members.map((m) => m.id).sort((a, b) => a - b); return `<span class="av" aria-hidden="true" style="background:${COLORS[Math.max(0, ids.indexOf(id)) % COLORS.length]}">${esc(mem(id).name.slice(0, 1).toUpperCase())}</span>`; };
  const sum = (l) => l.reduce((a, x) => a + x.cents, 0);
  const myPays = () => H.payments.filter((p) => p.from === S.me.id);
  const myGets = () => H.payments.filter((p) => p.to === S.me.id);

  // ---------- appjes ----------
  const wa = (phone, text) => "https://wa.me/" + (phone || "") + "?text=" + encodeURIComponent(text);
  const ownLink = (m, to) => location.origin + "/#k=" + m.key + (to ? "&ga=" + to : "");
  function inviteText(m) {
    return `Hoi ${m.name}! Je bent uitgenodigd voor *${H.name}*.\n\nMet deze app houden we samen de boodschappenlijst bij. Ook regelen we er onze gezamenlijke uitgaven mee: je maakt een foto van je bonnetje en de app rekent uit wie wat betaalt. Je hoeft niets te installeren.\n\nJouw eigen link:\n${ownLink(m)}\n\n*Zet dit bericht vast, dan vind je de app snel terug.*\nHoud het bericht ingedrukt en kies Vastzetten. Op een iPhone: tik op Meer en dan op Zet vast. Kies 30 dagen.`;
  }
  function billText(id, pay) {
    const b = H.balances[id], m = mem(id);
    // De beheerder kent ieders eigen link; een ander stuurt de gewone link van de app.
    const url = m.key ? ownLink(m, "eind") : location.origin + "/#ga=eind";
    let t = `Hoi ${m.name}! De eindafrekening van *${H.name}* is klaar.\n\nSamen uitgegeven: ${eu(H.total)}\nJij betaalde: ${eu(b.paid)}\nJouw deel: ${eu(b.share)}\n`;
    if (pay) {
      t += `*Jij betaalt nog: ${eu(pay.cents)} aan ${mem(pay.to).name}*\n`;
      const other = H.payments.filter((p) => p.from === id && p.to !== pay.to);
      if (other.length) t += `(En ${other.map((p) => eu(p.cents) + " aan " + mem(p.to).name).join(", ")}. Daarvoor krijg je een apart appje.)\n`;
      t += `\nBetalen:\n${pay.link}\n`;
    } else t += `*Jij krijgt nog: ${eu(b.balance)}*\n\nOpen de app om je Tikkies te maken en te versturen.\n`;
    return t + `\nAlles bekijken:\n${url}`;
  }

  // ---------- bouwstenen ----------
  const btn = (label, act, cls, icon, data) => `<button type="button" class="btn ${cls || ""}" data-do="${act}" ${data || ""}>${icon ? ic(icon) : ""}<span>${label}</span></button>`;
  function hero(title, sub, o) {
    o = o || {};
    const h = o.back ? "small" : "";
    const t = o.switch ? `<button type="button" class="switch" data-do="holidays"><h1>${esc(title)}</h1>${ic("down")}</button>` : `<h1 class="${h}">${esc(title)}</h1>`;
    $("#hero").innerHTML = `<div class="top">${o.back ? `<button type="button" class="back" data-do="back" aria-label="Terug">${ic("back")}</button>` : ""}<div class="grow">${t}<p class="sub">${esc(sub || "")}</p></div>${o.right || ""}</div>${o.extra || ""}`;
  }
  const chips = (sel, act) => `<div class="chips">${H.members.map((m) => { const on = sel.indexOf(m.id) >= 0; return `<button type="button" class="chip ${on ? "" : "out"}" aria-pressed="${on}" data-do="${act}" data-id="${m.id}">${ic("ok")}<span class="t">${esc(m.name)}</span></button>`; }).join("")}</div>`;
  const per = (c, n) => !n ? "Kies wie er meededen" : n === 1 ? "Eén persoon betaalt alles" : c ? `Samen ${n}, dus ${c % n ? "ongeveer " : ""}${eu(Math.round(c / n))} per persoon` : `Samen ${n}`;
  // ---------- anders verdelen: in breuken of in euro's ----------
  // d: { amount, shares, mode, values }. In euro's zijn values de getypte teksten; leeg = deelt de rest.
  const gcd = (a, b) => (b ? gcd(b, a % b) : a);
  const frac = (a, b) => { const g = gcd(a, b); return a === b ? "alles" : a / g + "/" + b / g; };
  const euroVal = (t) => { t = String(t == null ? "" : t).trim(); return t === "" ? null : /^[€\s]*0+([.,]0{1,2})?$/.test(t) ? 0 : toCents(t) === null ? NaN : toCents(t); };
  function splitState(d) {
    const c = toCents(d.amount) || 0, n = d.shares.length;
    if (d.mode === "parts") { const total = d.shares.reduce((a, i) => a + (d.values[i] || 1), 0); return { c, total, ok: n > 0 }; }
    const v = d.shares.map((i) => euroVal(d.values[i])), bad = v.some((x) => x !== x), open = v.filter((x) => x === null).length, left = c - v.reduce((a, x) => a + (x || 0), 0);
    return { c, open, left, bad, each: open ? left / open : 0, ok: n > 0 && !bad && left >= 0 && (open > 0 || left === 0) };
  }
  function splitMsg(d) {
    const s = splitState(d);
    if (!d.shares.length) return "Kies wie er meededen";
    if (d.mode === "parts") return `Samen ${many(s.total, "deel", "delen")}`;
    if (!s.c) return "Vul eerst het eindbedrag in";
    if (s.bad) return "Vul bedragen in zoals 12,50";
    if (s.left < 0) return `Dit is ${eu(s.left)} te veel`;
    if (s.open) return s.left ? `De rest, ${eu(s.left)}, ${s.open === 1 ? "is voor wie leeg is" : `delen de ${s.open} lege vakjes gelijk`}` : "Alles is verdeeld, wie leeg is betaalt niets";
    return s.left ? `Er is nog ${eu(s.left)} over` : "Klopt, alles is verdeeld";
  }
  function splitInner(d) {
    if (d.mode === "equal") return `<p class="per">${per(toCents(d.amount), d.shares.length)}</p><button type="button" class="text-btn other" data-do="split-mode" data-to="parts">Anders verdelen</button>`;
    const s = splitState(d), ms = [["equal", "Gelijk"], ["parts", "Breuken"], ["euro", "Euro's"]];
    return `<h2>Hoe verdelen?</h2><div class="seg" role="group" aria-label="Hoe verdelen?">${ms.map((m) => `<button type="button" class="${m[0] === d.mode ? "active" : ""}" aria-pressed="${m[0] === d.mode}" data-do="split-mode" data-to="${m[0]}">${m[1]}</button>`).join("")}</div>`
      + H.members.filter((m) => d.shares.indexOf(m.id) >= 0).map((m) => {
        const v = d.values[m.id] || 1, nm = esc(m.name);
        return d.mode === "parts"
          ? `<div class="split-row">${av(m.id)}<span class="nm"><b>${nm}</b><small>${frac(v, s.total)}${s.c ? ` is ${eu(Math.round(s.c * v / s.total))}` : ""}</small></span><button type="button" class="step" data-do="part" data-id="${m.id}" data-by="-1" aria-label="${nm} een deel minder" ${v <= 1 ? "disabled" : ""}>−</button><b class="cnt">${v}</b><button type="button" class="step" data-do="part" data-id="${m.id}" data-by="1" aria-label="${nm} een deel meer" ${v >= 20 ? "disabled" : ""}>+</button></div>`
          : `<label class="split-row">${av(m.id)}<span class="nm"><b>${nm}</b></span><span class="eur">€</span><input type="text" inputmode="decimal" autocomplete="off" data-euro="${m.id}" aria-label="Bedrag voor ${nm}" value="${esc(d.values[m.id])}"></label>`;
      }).join("") + `<p class="split-msg" id="split-msg" role="status"></p>${d.mode === "euro" ? `<p class="hint">Vul alleen in wat afwijkt. Wie leeg blijft, deelt de rest gelijk.</p>` : `<p class="hint">Geef meer delen aan wie meer betaalt. Met 2, 1 en 1 betaalt de eerste de helft.</p>`}`;
  }
  const splitBox = (d) => `<div id="split">${splitInner(d)}</div>`;
  function splitLive(d) {
    const p = $("#split-msg"); if (!p) return;
    const s = splitState(d); p.textContent = splitMsg(d); p.classList.toggle("bad", !s.ok);
    document.querySelectorAll("[data-euro]").forEach((i) => { i.placeholder = s.c && !s.bad && s.left >= 0 ? num(Math.round(s.each)) : "0,00"; });
  }
  function paintSplit(d) { const b = $("#split"); if (b) { b.innerHTML = splitInner(d); splitLive(d); } }
  const curSplit = () => (view === "bon" ? draft : edit);
  function setMode(d, mode) {
    if (mode === d.mode) return;
    d.values = {}; d.mode = mode;
    if (mode === "parts") d.shares.forEach((i) => { d.values[i] = 1; });
  }
  // Wat er naar de server gaat; null (met melding) als het nog niet klopt
  function splitBody(d) {
    if (!d.shares.length) { toast("Kies minstens één persoon die meedeed"); return null; }
    if (d.mode === "euro" && !splitState(d).ok) { toast(splitMsg(d)); return null; }
    const values = {};
    if (d.mode !== "equal") d.shares.forEach((i) => { values[i] = d.mode === "parts" ? d.values[i] || 1 : euroVal(d.values[i]); });
    return { shares: d.shares, mode: d.mode, values };
  }
  const editOf = (e) => { const values = {}; e.shares.forEach((i) => { const v = e.values[i]; values[i] = e.mode === "euro" ? (v == null ? "" : num(v)) : v; }); return { id: e.id, amount: num(e.cents), date: e.date, shop: e.shop, shares: e.shares.slice(), was: e.cents, mode: e.mode, values }; };
  const pay = (p) => `<div class="card pay">${av(p.from)}<b class="n">${esc(isMe(p.from) ? "Jij" : mem(p.from).name)}</b>${ic("arr")}${av(p.to)}<b class="n grow">${esc(isMe(p.to) ? "Jij" : mem(p.to).name)}</b><b class="num">${eu(p.cents)}</b></div>`;
  function setSheet(html) { $("#sheet").innerHTML = html; }

  // ---------- schermen ----------
  const V = {};
  V.list = () => {
    const open = H.items.filter((i) => !i.checked).length, all = H.items.length, others = H.members.length;
    // De invoerbalk blijft staan bij live wijzigingen, zodat je tekst niet verdwijnt
    const old = $("#add-input"), text = old ? old.value : "", focus = old && document.activeElement === old;
    const sub = (all ? (open ? `Nog ${open} te halen` : "Alles is gehaald") : "De lijst is nog leeg") + `, samen met ${many(others, "persoon", "mensen")}`;
    const ring = all ? `<div class="ring" role="img" aria-label="${all - open} van de ${all} gehaald" style="--p:${Math.round((all - open) / all * 100)}%"><span>${all - open}/${all}</span></div>` : "";
    if (old && focus) {
      $("#hero .sub").textContent = sub; const r = $("#hero .ring"); if (r) r.outerHTML = ring; else $("#hero .top").insertAdjacentHTML("beforeend", ring);
    } else {
      hero(H.name, sub, { switch: S.holidays.length > 1, right: ring, extra: `<form class="add-bar" data-form="add" autocomplete="off"><input id="add-input" type="text" maxlength="500" placeholder="Wat moet er op de lijst?" enterkeyhint="done" aria-label="Nieuw item"><button type="button" class="icon-btn" data-do="scan" aria-label="Barcode scannen">${ic("scan")}</button><button type="submit" class="icon-btn" aria-label="Toevoegen">${ic("plus")}</button></form>` });
      $("#add-input").value = text;
    }
    setSheet(all ? `<ul>${H.items.map((i) => {
      const who = i.checked ? (i.checked_by ? "Afgestreept door " + (isMe(i.checked_by) ? "jou" : mem(i.checked_by).name) : "Afgestreept") : [i.note, i.added_by ? mem(i.added_by).name : ""].filter(Boolean).join(", ");
      return `<li class="card item ${i.checked ? "done" : ""}"><button type="button" class="check" data-do="check" data-id="${i.id}" aria-label="${esc(i.name)} ${i.checked ? "terugzetten" : "afstrepen"}" aria-pressed="${i.checked}"><span>${i.checked ? ic("ok") : ""}</span></button><button type="button" class="row-tap" data-do="${i.checked ? "check" : "edit-item"}" data-id="${i.id}"><span class="name">${i.qty ? `<span class="qty">${esc(i.qty)}</span>` : ""}${esc(i.name)}</span><span class="meta">${esc(who)}</span></button>${!i.checked || S.me.is_admin ? `<button type="button" class="trash" data-do="del-item" data-id="${i.id}" aria-label="${esc(i.name)} verwijderen">${ic("trash")}</button>` : ""}</li>`;
    }).join("")}</ul>` : `<p class="empty">Typ hierboven wat er op de lijst moet, of scan een barcode. Iedereen in de groep ziet het meteen.</p>`);
  };

  const payerSelect = (id) => `<label class="field">Betaald door<select id="f-payer">${H.members.map((m) => `<option value="${m.id}" ${m.id === id ? "selected" : ""}>${esc(m.name)}${isMe(m.id) ? " (jij)" : ""}</option>`).join("")}</select></label>`;
  const expenseFields = (d) => `<label class="field">Eindbedrag<input id="f-amount" type="text" inputmode="decimal" autocomplete="off" placeholder="0,00" value="${esc(d.amount)}"></label><label class="field">Datum<input id="f-date" type="date" value="${esc(d.date)}" max="${today()}"></label>`;
  const shopField = (d) => `<label class="field" style="margin-top:12px">Winkel of omschrijving<input id="f-shop" type="text" maxlength="60" placeholder="Bijvoorbeeld bakker" value="${esc(d.shop)}"></label>`;
  V.bon = () => {
    hero("Bon toevoegen", H.name);
    if (H.closed) return setSheet(`<div class="lock">${ic("lock")}<p>De rekening is gesloten. Er kunnen geen bonnetjes meer bij.</p></div>`);
    if (!draft) draft = { shares: H.members.map((m) => m.id), payer: S.me.id, amount: "", date: today(), shop: "", mode: "equal", values: {} };
    draft.shares = draft.shares.filter((id) => H.members.some((m) => m.id === id));
    const d = draft, who = `<h2>Wie deden er mee?</h2>${chips(d.shares, "draft-chip")}`;
    if (!d.preview && !d.without) {
      return setSheet(`<button type="button" class="camera" data-do="camera"><span>${ic("cam")}</span>Maak een foto van het bonnetje</button>${who}<p class="hint">Iedereen staat aan. Tik iemand uit die niet meedeed.</p><div class="stack">${btn("Een foto kiezen die ik al heb", "library")}${btn("Ik heb geen bonnetje", "without")}</div>`);
    }
    const note = d.reading ? "De app leest het bonnetje. Je kunt het bedrag ook zelf invullen." : d.failed ? esc(d.failed) : d.read === "yes" ? "De app las dit van de foto. Klopt het bedrag?" : d.read === "no" ? "De app kon het bedrag niet lezen. Vul het zelf in." : "";
    const blocked = d.uploading || (d.preview && !d.photo);
    setSheet((d.without ? `${expenseFields(d)}${payerSelect(d.payer)}` : `<div class="bon-top"><div class="shot"><button type="button" class="img" data-do="photo" data-src="${d.preview}" aria-label="Foto groot bekijken"><img src="${d.preview}" alt="Jouw foto van het bonnetje"></button><button type="button" class="text-btn" data-do="camera">Opnieuw maken</button></div><div class="fields">${expenseFields(d)}${payerSelect(d.payer)}</div></div>`)
      + (note ? `<p class="note" role="status">${note}</p>` : "") + shopField(d) + who + `${splitBox(d)}${btn(blocked && !d.failed ? "Foto wordt verstuurd…" : "Opslaan", "save-bon", "primary wide", null, blocked ? "disabled" : "")}${d.without ? btn("Toch een foto maken", "camera", "wide") : btn("Annuleren", "cancel-bon", "wide")}`);
    splitLive(d);
  };

  const divided = (e) => { const total = e.shares.reduce((a, i) => a + (e.values[i] || 0), 0); return H.members.filter((m) => e.shares.indexOf(m.id) >= 0).map((m) => `<div class="stand">${av(m.id)}<b class="nm">${esc(m.name)}</b>${e.mode === "parts" ? `<span class="pill">${frac(e.values[m.id], total)}</span>` : ""}<b class="num amt">${eu(e.amounts[m.id])}</b></div>`).join(""); };
  V.expenses = () => {
    hero("Uitgaven", H.name, { right: `<div class="right"><b class="num">${eu(H.total)}</b><span>samen uitgegeven</span></div>`, extra: H.expenses.length ? `<button type="button" class="hero-link" data-do="go" data-to="totals"><span class="grow">Wie betaalt aan wie?</span>${ic("chev")}</button>` : "" });
    if (!H.expenses.length) return setSheet(`<p class="empty">Nog geen uitgaven. Tik onderin op Bon toevoegen als je iets voor de groep hebt betaald.</p>`);
    const all = H.members.length;
    setSheet(`<div class="grid thead"><span>Datum</span><span>Wie betaalde</span><span class="center">Met</span><span class="amt" style="font-weight:800">Bedrag</span><span class="center">Bon</span></div>` + H.expenses.map((e) => {
      const o = openExpense === e.id && !H.closed, n = e.shares.length;
      return `<div class="exp ${o ? "open" : ""}"><div class="grid"><span class="when">${shortDay(e.date)}</span><button type="button" class="row-tap" style="padding-left:0" data-do="open-exp" data-id="${e.id}" aria-expanded="${o}"><b style="display:block;line-height:1.15;overflow-wrap:anywhere">${esc(mem(e.payer).name)}</b><span class="shop">${esc(e.shop || "Zonder winkel")}${e.mode === "equal" ? "" : `<br>Eigen verdeling`}</span></button><button type="button" class="with ${n === all ? "" : "part"}" data-do="open-exp" data-id="${e.id}" aria-label="${n} van de ${all} doen mee">${n}/${all}</button><b class="num amt">${num(e.cents)}</b>${e.photo ? `<button type="button" class="photo-btn" data-do="photo" data-src="/api/photos/${e.photo}" aria-label="Foto van het bonnetje bekijken">${ic("bon")}</button>` : `<span class="center" aria-label="geen foto" style="color:var(--muted)">–</span>`}</div>${o ? `<div class="detail">${e.mode === "equal" ? `<p>Wie doet mee? ${per(e.cents, n)}.</p>${chips(e.shares, "share")}<div style="margin-top:10px">${btn("Anders verdelen", "split-exp", "white wide", null, `data-id="${e.id}"`)}</div>` : `<p>Eigen verdeling, ${e.mode === "parts" ? "in breuken" : "in euro's"}:</p>${divided(e)}<div style="margin-top:10px">${btn("Verdeling aanpassen", "split-exp", "white wide", null, `data-id="${e.id}"`)}</div>`}${e.mine ? `<div style="margin-top:10px">${btn("Bedrag aanpassen", "edit-exp", "white wide", "pen", `data-id="${e.id}"`)}</div>` : ""}</div>` : ""}</div>`;
    }).join("") + `<p class="hint">${H.closed ? "De rekening is gesloten, er kan niets meer veranderen." : "Tik op een regel om te kiezen wie er meebetaalt."}</p>`);
  };

  V.totals = () => {
    hero(H.closed ? "Eindbeeld" : "Tussenstand", `Samen ${eu(H.total)}, ${many(H.expenses.length, "bonnetje", "bonnetjes")}`, { back: true });
    const l = H.members.slice().sort((a, b) => H.balances[b.id].paid - H.balances[a.id].paid), mx = Math.max(1, H.balances[l[0].id].paid);
    setSheet(`<h2>Wat heeft iedereen uitgegeven?</h2>${l.map((m) => `<div class="bar-row">${av(m.id)}<b class="nm">${esc(m.name)}</b><span class="bar"><span style="width:${H.balances[m.id].paid / mx * 100}%"></span></span><b class="num amt">${eu(H.balances[m.id].paid)}</b></div>`).join("")}<h2>Wie betaalt aan wie?</h2>${H.payments.length ? H.payments.map(pay).join("") : `<p class="hint">Iedereen staat gelijk, niemand hoeft iets te betalen.</p>`}<h2>Wat is ieders deel?</h2>${H.members.map((m) => `<div class="stand">${av(m.id)}<b class="nm">${esc(m.name)}</b><b class="num">${eu(H.balances[m.id].share)}</b></div>`).join("")}<p class="hint">${H.closed ? "Dit is de eindstand, er verandert niets meer." : "Dit verandert mee met elk nieuw bonnetje."}</p>`);
    if (H.closed && !H.seen_final) { H.seen_final = true; api(`/holidays/${H.id}/seen`, "POST").catch(() => {}); }
  };

  const mine = () => {
    const b = H.balances[S.me.id], n = b.balance;
    return `<div class="mine"><b>${n > 0 ? "Jij krijgt nog" : n < 0 ? "Jij betaalt nog" : "Jij staat precies gelijk"}</b><b class="big num">${eu(n)}</b><span class="sub">Jij betaalde ${eu(b.paid)}, jouw deel is ${eu(b.share)}</span></div>`;
  };
  function step(n, label, right, st, act) {
    const inner = `<span class="s">${st === "ok" ? ic("ok") : n}</span><b>${label}</b><span class="r">${right}</span>`;
    return `<li class="${st}">${act ? `<button type="button" ${act}>${inner}</button>` : `<div>${inner}</div>`}</li>`;
  }
  V.bill = () => {
    if (!H.closed) {
      hero("Eindafrekening", "De rekening is nog open");
      const own = H.payments.filter((p) => isMe(p.from) || isMe(p.to));
      if (S.me.is_admin) {
        return setSheet(mine() + (H.payments.length ? `<h2>Alle betalingen, zoals het nu staat</h2>${H.payments.map(pay).join("")}` : `<p class="hint">${H.expenses.length ? "Iedereen staat gelijk." : "Er zijn nog geen bonnetjes."}</p>`)
          + btn("Rekening sluiten", "close-bill", "primary wide", "lock", H.expenses.length ? "" : "disabled") + `<p class="hint">Alleen jij ziet deze knop. Daarna kan niemand nog iets aan de bonnetjes wijzigen. Een maand later wordt alles gewist.</p>`);
      }
      return setSheet(mine() + (own.length ? `<h2>${H.balances[S.me.id].balance > 0 ? "Van wie jij geld krijgt" : "Jouw betaling"}, zoals het nu staat</h2>${own.map(pay).join("")}` : "") + `<div class="lock">${ic("lock")}<p>${esc(H.admin)} is de beheerder en sluit de rekening aan het eind. Daarna krijg je een appje als er iets te betalen is.</p></div>`);
    }
    hero("Eindafrekening", `Gesloten op ${longDay(H.closed_on)}, samen ${eu(H.total)}`);
    const out = myPays(), inn = myGets(), linked = inn.filter((p) => p.has_link || p.paid).length, sent = inn.filter((p) => p.opened || p.paid).length;
    let kop = "";
    if (inn.length) {
      const rest = sum(inn.filter((p) => !p.paid));
      kop = `<div class="kop"><div class="line"><span>${rest ? "Jij krijgt nog" : "Alles is binnen"}</span><b class="num">${eu(rest || sum(inn))}</b></div>${rest ? btn("Tikkies maken en versturen", "go", "primary wide", "arr", 'data-to="tikkies" style="margin:0"') : ""}</div>`;
    } else if (out.length) {
      kop = out.map((p) => `<div class="kop"><div class="line"><span>${p.paid ? "Betaald aan" : "Jij betaalt aan"} ${esc(mem(p.to).name)}</span><b class="num">${eu(p.cents)}</b></div>${p.paid ? btn("Toch nog niet betaald", "unpaid", "white wide", null, `data-id="${p.id}" style="margin:0"`) : `<div class="stack" style="margin:0">${p.link ? `<a class="btn primary" href="${esc(p.link)}" target="_blank" rel="noopener noreferrer">${ic("arr")}<span>${/^https:\/\/(www\.)?tikkie\.me\//i.test(p.link) ? "Betaal met Tikkie" : "Open de betaallink"}</span></a>` : `<p class="note" style="margin:0">Je krijgt een appje zodra ${esc(mem(p.to).name)} de betaallink heeft gemaakt.</p>`}${btn("Ik heb betaald", "paid", "white", "ok", `data-id="${p.id}"`)}</div>`}</div>`).join("");
    } else kop = `<div class="mine"><b>Jij staat precies gelijk</b><span class="sub" style="display:block">Je hoeft niets te betalen en krijgt niets terug.</span></div>`;
    const doneOut = out.length && out.every((p) => p.paid);
    const steps = `<ol class="steps">${step(1, "Eindbeeld bekijken", H.seen_final ? "gedaan" : "bekijk", H.seen_final ? "ok" : "now", 'data-do="go" data-to="totals"')}${inn.length ? step(2, "Tikkies maken", `${linked} van ${inn.length}`, linked === inn.length ? "ok" : "now", 'data-do="go" data-to="tikkies"') + step(3, "Appjes sturen", `${sent} van ${inn.length}`, sent === inn.length ? "ok" : "now", 'data-do="go" data-to="tikkies"') : step(2, "Tikkies maken", "niet nodig", "no") + step(3, "Appjes sturen", "niet nodig", "no")}${out.length ? step(4, "Zelf betalen", doneOut ? "gedaan" : "nu aan de beurt", doneOut ? "ok" : "now") : step(4, "Zelf betalen", "niet nodig", "no")}</ol>`;
    const got = sum(H.payments.filter((p) => p.paid)), all = sum(H.payments);
    const stand = H.payments.length ? `<h2>Wie heeft al betaald?</h2><div class="progress"><span class="bar"><span style="width:${got / all * 100}%"></span></span><span class="num">${eu(got)} van ${eu(all)}</span></div>${H.payments.map((p) => {
      const s = p.paid ? ["Betaald", "good"] : p.opened ? ["Wacht op betaling", "wait"] : p.has_link ? ["Tikkie klaar", "warn"] : ["Nog geen Tikkie", ""];
      const row = `${av(p.from)}<b class="nm">${esc(mem(p.from).name)}<small>aan ${esc(mem(p.to).name)}</small></b><b class="num">${eu(p.cents)}</b><span class="pill ${s[1]}">${s[0]}</span>`;
      return isMe(p.to) ? `<button type="button" class="stand" data-do="got" data-id="${p.id}">${row}</button>` : `<div class="stand">${row}</div>`;
    }).join("")}${inn.length ? `<p class="hint">Geld binnen? Tik op de naam om dat aan te geven.</p>` : ""}` : "";
    let adm = "";
    if (S.me.is_admin) {
      const rec = H.members.filter((m) => !isMe(m.id) && H.payments.some((p) => p.to === m.id));
      if (rec.length) adm += `<h2>Laat het ook weten aan wie geld krijgt</h2>${rec.map((m) => `<div class="card">${av(m.id)}<span class="grow"><span class="name">${esc(m.name)}</span><span class="meta">${m.notified ? "Appje geopend" : "Moet zelf Tikkies maken"}</span></span><a class="btn ${m.notified ? "white" : "green"} compact" target="_blank" rel="noopener" data-do="notified" data-id="${m.id}" href="${esc(wa(m.phone, billText(m.id)))}">${m.notified ? "" : ic("send")}<span>${m.notified ? "Opnieuw" : "App"}</span></a></div>`).join("")}`;
      adm += got ? "" : btn("Rekening weer openen", "reopen", "wide");
    }
    setSheet(kop + steps + stand + adm + `<p class="hint">Op ${longDay(H.wipe_on, true)} wordt alles van deze vakantie gewist, ook de foto's.</p>`);
  };

  V.tikkies = () => {
    const l = myGets();
    if (!H.closed || !l.length) return back();
    hero("Tikkies maken en versturen", `Jij krijgt nog ${eu(sum(l.filter((p) => !p.paid)))}`, { back: true });
    setSheet(`<p class="hint" style="margin-top:0">Maak per persoon een Tikkie of betaalverzoek van je bank, plak de link en tik op App.</p>` + l.map((p) => {
      const n = `${av(p.from)}<b class="nm">${esc(mem(p.from).name)}</b><b class="num">${eu(p.cents)}</b>`;
      if (p.paid) return `<section class="plak"><div class="l">${n}<span class="copy pill good">Betaald</span></div></section>`;
      return `<section class="plak"><div class="l">${n}<button type="button" class="text-btn copy" data-do="copy" data-text="${num(p.cents).replace(".", "")}">${ic("copy")}Kopieer bedrag</button></div><div class="p"><input type="text" inputmode="url" autocapitalize="off" autocomplete="off" spellcheck="false" aria-label="Link voor ${esc(mem(p.from).name)}" placeholder="Plak hier de link" value="${esc(p.link)}" data-link="${p.id}">${p.link ? `<a class="btn green compact" target="_blank" rel="noopener" data-do="sent" data-id="${p.id}" href="${esc(wa(p.phone, billText(p.from, p)))}">${ic("send")}<span>${p.opened ? "Opnieuw" : "App"}</span></a>` : `<button type="button" class="btn off compact" data-do="nolink">App</button>`}</div>${p.opened ? `<p class="geopend">${ic("ok")}Appje geopend</p>` : ""}</section>`;
    }).join("") + `<p class="hint">WhatsApp opent op deze telefoon bij de juiste persoon, met de link al in het bericht. Jij drukt daar op verzenden.</p>`);
  };

  const rowBtn = (icon, title, sub, to) => `<button type="button" class="card" style="min-height:58px;gap:12px" data-do="go" data-to="${to}">${ic(icon)}<span class="grow"><span class="name">${title}</span><span class="meta" style="font-size:14px">${esc(sub)}</span></span>${ic("chev")}</button>`;
  V.settings = () => {
    hero("Instellingen", H ? H.name : "");
    const inn = H ? H.members.filter((m) => m.joined).length : 0;
    setSheet((S.me.is_admin ? `<h2>Beheer</h2>${H ? rowBtn("people", "De groep", `${inn} van de ${H.members.length} zitten erin`, "group") + rowBtn("theme", "Thema", `${(THEMES[H.theme] || THEMES.standaard)[0]}, voor ${H.name}`, "theme") : ""}${rowBtn("list", "Mijn vakanties", `${S.holidays.length} van de ${S.max_holidays} in gebruik`, "holidays")}` : S.holidays.length > 1 ? rowBtn("list", "Mijn vakanties", `Je doet mee met ${S.holidays.length} vakanties`, "holidays") : "")
      + `<h2>Jij</h2><form data-form="me"><label class="field">Jouw naam, zo zien anderen je<input id="me-name" type="text" maxlength="40" autocomplete="off" value="${esc(S.me.name)}"></label>${S.me.is_admin ? `<label class="field">Jouw 06-nummer, zodat anderen jou kunnen appen<input id="me-phone" type="tel" maxlength="20" autocomplete="off" placeholder="Mag leeg blijven" value="${esc(S.me.phone)}"></label>` : ""}<button type="submit" class="btn wide" id="me-save" hidden>Opslaan</button></form>${H && H.theme === "sneeuw" ? `<button type="button" class="card toggle" role="switch" aria-checked="${snowOn()}" data-do="snow">${ic("theme")}<span class="grow"><span class="name">Dwarrelende sneeuw</span><span class="meta">Alleen op dit apparaat</span></span><span class="knob"></span></button>` : ""}<h2>Hulp</h2>${rowBtn("help", "Handleiding", "Zo werkt de app", "guide")}<div style="margin-top:18px">${btn("Uitloggen op dit apparaat", "logout", "wide")}</div>`);
  };

  V.theme = () => {
    if (!S.me.is_admin) return back();
    hero("Thema", H.name, { back: true });
    setSheet(`<p class="hint" style="margin-top:0">Iedereen in deze vakantie ziet het thema dat jij kiest.</p>${Object.keys(THEMES).map((t) => { const on = t === H.theme; return `<button type="button" class="theme ${on ? "on" : ""}" data-theme="${t}" data-do="theme" aria-pressed="${on}"><span class="pic">${scene(t)}</span><span class="l"><span class="grow"><b>${THEMES[t][0]}</b><small>${THEMES[t][1]}</small></span>${on ? ic("ok") : ""}</span></button>`; }).join("")}`);
  };

  V.holidays = () => {
    hero("Mijn vakanties", S.me.is_admin ? `${S.holidays.length} van de ${S.max_holidays} in gebruik` : "Kies een vakantie", { back: S.holidays.length > 0 });
    setSheet(S.holidays.map((x) => `<div class="${S.me.is_admin ? "vak-row" : ""}"><button type="button" class="vak ${H && x.id === H.id ? "current" : ""}" data-do="pick-holiday" data-id="${x.id}"><span class="l"><b>${esc(x.name)}</b><span class="pill ${x.closed ? "warn" : "good"}">${x.closed ? "Gesloten" : x.start > today() ? "Komt eraan" : "Loopt"}</span></span><span class="meta">${range(x.start, x.end)}<br>${many(x.people, "persoon", "mensen")}, ${x.closed ? "wordt gewist op " + longDay(x.wipe_on, true) : x.receipts ? many(x.receipts, "bonnetje", "bonnetjes") + ", " + eu(x.cents) : "nog geen bonnetjes"}</span></button>${S.me.is_admin ? `<button type="button" class="edit" data-do="edit-holiday" data-id="${x.id}" aria-label="${esc(x.name)} wijzigen">${ic("pen")}</button>` : ""}</div>`).join("")
      + (S.me.is_admin ? (S.holidays.length ? "" : `<p class="wel">Maak je eerste vakantie en nodig daarna de groep uit.</p>`) + btn("Nieuwe vakantie", "new-holiday", "primary wide", "plus", S.holidays.length >= S.max_holidays ? "disabled" : "") + `<p class="hint">Je kunt er ${S.max_holidays} tegelijk hebben. Is er een gewist, dan komt er weer plek vrij.</p><p class="hint">Deelnemers zien alleen de vakanties waar ze zelf bij horen.</p>` : ""));
  };

  const foundHtml = () => { const f = form.found; if (!f) return ""; return (f.people.length ? `<p class="found">${ic("ok")}${many(f.people.length, "persoon", "mensen")} gevonden.${view === "new" ? " Jij hoort er zelf ook bij." : ""}</p>` : "") + f.errors.map((e) => `<p class="note">Deze regel klopt niet: “${esc(e.line)}”. Reden: ${esc(e.why)}.</p>`).join(""); };
  const holidayFields = () => `<label class="field">Naam van de vakantie<input id="h-name" type="text" maxlength="60" autocomplete="off" placeholder="Weekje Texel" value="${esc(form.name)}"></label><div class="two"><label class="field">Van<input id="h-start" type="date" value="${esc(form.start)}"></label><label class="field">Tot en met<input id="h-end" type="date" value="${esc(form.end)}"></label></div>`;
  const peopleField = () => `<label class="lab">Wie gaan er mee?<small>Plak hier je lijstje: per regel een naam en een 06-nummer.</small><textarea id="h-people" rows="6" maxlength="5000" autocomplete="off" autocapitalize="words" spellcheck="false" placeholder="Fatima 06 1234 5678">${esc(form.people)}</textarea></label><div id="found" role="status">${foundHtml()}</div>`;
  V.new = () => {
    if (!form) form = { name: "", start: "", end: "", people: "" };
    hero("Nieuwe vakantie", "Stap 1: de groep maken", { back: true });
    setSheet(`${holidayFields()}${peopleField()}${btn("Groep maken", "make-group", "primary wide", "people")}<p class="hint">Je kunt later altijd nog mensen toevoegen.</p>`);
  };
  V.more = () => {
    if (!form) form = { people: "" };
    hero("Meer mensen toevoegen", H.name, { back: true });
    setSheet(`${peopleField()}${btn("Toevoegen", "add-people", "primary wide", "plus")}<p class="hint">Nieuwe mensen betalen niet mee aan bonnetjes die er al staan. Dat zet je bij Uitgaven zelf aan.</p>`);
  };
  V.holiday = () => {
    hero("Vakantie wijzigen", form.name, { back: true });
    setSheet(`${holidayFields()}${btn("Opslaan", "save-holiday", "primary wide")}${btn("Vakantie verwijderen", "del-holiday", "danger wide", "trash")}`);
  };
  V.group = () => {
    hero("De groep", H.name, { back: true });
    const inn = H.members.filter((m) => m.joined), out = H.members.filter((m) => !m.joined).sort((a, b) => a.invited - b.invited);
    const row = (m, right) => `<div class="card" style="padding:2px 8px 2px 10px">${av(m.id)}<button type="button" class="row-tap" data-do="member" data-id="${m.id}"><span class="name">${esc(m.name)}</span><span class="meta">${m.is_admin ? "Dat ben jij, de beheerder" : m.joined ? esc(m.phone_text) : m.invited ? "Uitnodiging geopend, nog niet binnen" : esc(m.phone_text)}</span></button>${right}</div>`;
    setSheet(`<div class="progress"><span class="bar"><span style="width:${inn.length / H.members.length * 100}%"></span></span><span>${inn.length} van de ${H.members.length} zitten erin</span></div>`
      + (out.length ? `<h2>Nog uitnodigen</h2>${out.map((m) => row(m, `<a class="btn ${m.invited ? "white" : "green"} compact" target="_blank" rel="noopener" data-do="invited" data-id="${m.id}" href="${esc(wa(m.phone, inviteText(m)))}">${m.invited ? "" : ic("send")}<span>${m.invited ? "Opnieuw" : "App"}</span></a>`)).join("")}<p class="hint">Tik op App: WhatsApp opent met de uitnodiging en de eigen link van die persoon. Jij drukt op verzenden.</p>` : "")
      + `<h2>Doen al mee</h2>${inn.map((m) => row(m, `<span class="pill good">Zit erin</span>`)).join("")}${H.closed ? "" : btn("Meer mensen toevoegen", "more-people", "wide", "plus")}<p class="hint">Tik op een naam om iemand te wijzigen of te verwijderen.</p>`);
  };
  V.editExp = () => {
    const e = H.expenses.filter((x) => x.id === arg)[0];
    if (!e || !e.mine || H.closed) return back();
    if (!edit || edit.id !== e.id) edit = editOf(e);
    hero("Bonnetje aanpassen", `${e.shop || mem(e.payer).name}, ${shortDay(e.date)} ${MONTHS[day(e.date).getMonth()]}`, { back: true });
    const fields = `<label class="field">Bedrag<input id="f-amount" class="big-amount" type="text" inputmode="decimal" autocomplete="off" value="${esc(edit.amount)}"></label><p class="hint">Was ${eu(edit.was)}</p><label class="field">Datum<input id="f-date" type="date" value="${esc(edit.date)}" max="${today()}"></label>`;
    setSheet((e.photo ? `<div class="bon-top"><div class="shot"><button type="button" class="img" data-do="photo" data-src="/api/photos/${e.photo}" aria-label="Foto groot bekijken"><img src="/api/photos/${e.photo}" alt="Foto van het bonnetje"></button></div><div class="fields">${fields}</div></div>` : fields)
      + shopField(edit) + `<h2>Wie deden er mee?</h2>${chips(edit.shares, "edit-chip")}${splitBox(edit)}${btn("Opslaan", "save-exp", "primary wide")}${btn("Bonnetje verwijderen", "del-exp", "danger wide", "trash")}<p class="hint">Alleen wie het bonnetje toevoegde of betaalde en de beheerder kunnen dit aanpassen, tot de rekening is gesloten.</p>`);
    splitLive(edit);
  };
  V.splitExp = () => {
    const e = H.expenses.filter((x) => x.id === arg)[0];
    if (!e || H.closed) return back();
    if (!edit || edit.id !== e.id) { edit = editOf(e); if (edit.mode === "equal") setMode(edit, "parts"); }
    hero("Verdeling", `${e.shop || mem(e.payer).name}, ${eu(e.cents)}`, { back: true });
    setSheet(`<h2>Wie deden er mee?</h2>${chips(edit.shares, "edit-chip")}${splitBox(edit)}${btn("Opslaan", "save-split", "primary wide")}`);
    splitLive(edit);
  };
  V.guide = () => {
    hero("Handleiding", "Zo werkt Costalot", { back: true });
    setSheet(`<div class="guide"><h2>De lijst</h2><ol><li>Typ wat er op de lijst moet en tik op het plusje. Meer dingen tegelijk mag ook, met een komma ertussen.</li><li>Of tik op het streepjesteken en richt de camera op een barcode.</li><li>Heb je iets gepakt? Tik op het rondje. Het gaat naar beneden, met jouw naam erbij.</li></ol><p>Iedereen ziet de lijst meteen veranderen. Tik op een product om het aantal te veranderen of er iets bij te schrijven.</p>
<h2>Een bonnetje toevoegen</h2><ol><li>Tik onderin op Bon toevoegen en maak een foto van het bonnetje.</li><li>Kijk of het bedrag en de datum kloppen.</li><li>Tik iedereen uit die niet meedeed, en tik op Opslaan.</li></ol><p>Geen bonnetje? Kies dan Ik heb geen bonnetje en vul het bedrag zelf in.</p><p>Betaalt niet iedereen evenveel? Tik onder de namen op Anders verdelen. Bij Breuken geef je iemand meer of minder delen. Bij Euro's vul je in wat iemand betaalt, en delen de anderen de rest. Bij Uitgaven kan dit ook achteraf.</p>
<h2>Uitgaven</h2><p>Hier staat wie wat heeft betaald. Tik op een regel om te kiezen wie er meebetaalt. Bij je eigen bonnetje kun je ook het bedrag aanpassen. Tik bovenin op Wie betaalt aan wie? voor de tussenstand.</p>
<h2>De eindafrekening</h2><ol><li>De beheerder sluit aan het eind de rekening.</li><li>Wie geld krijgt, maakt per persoon een Tikkie, plakt de link in de app en stuurt hem met één tik via WhatsApp.</li><li>Wie moet betalen, krijgt een appje met de link. Tik daarna in de app op Ik heb betaald.</li></ol><p>Onder Eindafrekening zie je steeds wie er al betaald heeft.</p>
${S.me.is_admin ? `<h2>Voor jou als beheerder</h2><p>Bij Instellingen maak je een nieuwe vakantie en nodig je de groep uit. Iedereen krijgt een eigen link. Iemand die link kwijt? Stuur hem opnieuw bij De groep. Is een link bij de verkeerde terechtgekomen, tik dan op de naam en kies Nieuwe link maken.</p><p>Bij Thema geef je de vakantie een eigen uiterlijk, met sneeuw of met zomerzon.</p>` : ""}${H && H.theme === "sneeuw" ? `<h2>Dwarrelende sneeuw</h2><p>Liever geen vlokjes in beeld? Zet ze uit bij Instellingen. Dat geldt alleen voor jouw telefoon.</p>` : ""}
<h2>De app terugvinden</h2><p>Zet het appje met jouw link vast in WhatsApp, of zet Costalot op je beginscherm. Op een iPhone: tik in Safari op het deelteken (vierkantje met pijl omhoog) en kies Zet op beginscherm. Stuur jouw link niet door: wie hem heeft, kan als jou in de app.</p>
<h2>Je gegevens</h2><p>Een maand nadat de rekening is gesloten, wist de app alles: de lijst, de bonnetjes, de foto's, de namen en de nummers. In de reservekopieën staat het nog ongeveer tien dagen langer.</p></div>`);
  };

  // Schermen zonder vakantie
  V.login = () => {
    hero("Costalot", "Samen op vakantie, eerlijk delen");
    setSheet(`${problem ? `<p class="note" style="margin:4px 0 14px">${esc(problem)}</p>` : ""}<p class="wel">Kreeg je een uitnodiging? Open dan je eigen link uit dat appje.</p><form data-form="login"><label class="field">Beheerderscode, of plak hier je eigen link<input id="login-code" type="text" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" maxlength="300"></label><button type="submit" class="btn primary wide">Verder</button><p class="error" id="form-error" role="alert" hidden></p></form>`);
  };
  V.welcome = () => {
    hero(`Hoi ${S.me.name}!`, `Je bent uitgenodigd voor ${H.name}`);
    setSheet(`<p class="wel">Samen de boodschappenlijst bijhouden en de kosten eerlijk delen. Je hoeft niets te installeren.</p><form data-form="join"><label class="field">Jouw naam<input id="join-name" type="text" maxlength="40" autocomplete="off" value="${esc(S.me.name)}"></label><button type="submit" class="btn primary wide">Meedoen</button><p class="error" id="form-error" role="alert" hidden></p></form><p class="hint center">Een maand na de eindafrekening wissen we alles, ook je naam en nummer.</p>`);
  };
  V.first = () => {
    hero("Welkom bij Costalot", "Jij bent de beheerder");
    setSheet(`<form data-form="first"><label class="field">Jouw naam, zo zien anderen je<input id="me-name" type="text" maxlength="40" autocomplete="off"></label><label class="field">Jouw 06-nummer, zodat anderen jou kunnen appen<input id="me-phone" type="tel" maxlength="20" autocomplete="off" placeholder="Mag leeg blijven"></label><button type="submit" class="btn primary wide">Verder</button><p class="error" id="form-error" role="alert" hidden></p></form>`);
  };
  V.none = () => {
    hero("Costalot", "");
    setSheet(`<p class="wel">Je doet nu niet mee met een vakantie. Na afloop wordt alles gewist. Vraag de beheerder om een nieuwe uitnodiging als dit niet klopt.</p>${btn("Uitloggen op dit apparaat", "logout", "wide")}`);
  };

  // ---------- tonen en navigeren ----------
  const TABS = [["list", "Lijst", "list"], ["bon", "Bon toevoegen", "cam"], ["expenses", "Uitgaven", "bon"], ["bill", "Eindafrekening", "calc"], ["settings", "Instellingen", "set"]];
  const PARENT = { totals: "expenses", editExp: "expenses", splitExp: "expenses", tikkies: "bill", group: "settings", theme: "settings", holidays: "settings", new: "settings", more: "settings", holiday: "settings", guide: "settings" };
  const parent = (v) => (v === "totals" && H && H.closed ? "bill" : PARENT[v]);
  const FORMS = { bon: 1, editExp: 1, splitExp: 1, new: 1, more: 1, holiday: 1, settings: 1, login: 1, welcome: 1, first: 1 };
  const NOHOL = { holidays: 1, new: 1, guide: 1, settings: 1, holiday: 1 };
  function actual() {
    if (!S) return "login";
    if (S.me.is_admin && !S.me.name) return "first";
    if (!H) return S.me.is_admin ? (NOHOL[view] ? view : "holidays") : "none";
    if (!H.joined) return "welcome";
    return V[view] ? view : "list";
  }
  function render() {
    const v = actual();
    if (v === "holiday" && !form) { view = "holidays"; return render(); }
    const full = v === "login" || v === "welcome" || v === "first" || v === "none" || !H;
    const cur = parent(v) || v;
    $("#tabs").hidden = full;
    if (!full) $("#tabs").innerHTML = TABS.map((t) => `<button type="button" class="${t[0] === cur ? "active" : ""} ${t[0]}" data-do="tab" data-to="${t[0]}" ${t[0] === cur ? 'aria-current="page"' : ""}><span>${ic(t[2])}</span>${t[1]}</button>`).join("");
    applyTheme();
    V[v]();
    document.title = H && v !== "login" ? H.name + " · Costalot" : "Costalot";
  }
  // Wijziging van iemand anders: niet onder je vingers een formulier verversen
  async function live() {
    if (!S) return;
    await load();
    const a = document.activeElement, typing = a && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) && a.id !== "add-input";
    const v = actual();
    if (typing || (FORMS[v] && !(v === "bon" && H && H.closed))) return;
    const y = window.scrollY; render(); window.scrollTo(0, y);
  }
  async function refresh() { await load(); const y = window.scrollY; render(); window.scrollTo(0, y); }
  function go(v, a, replace) {
    view = v; arg = a === undefined ? null : a;
    history[replace ? "replaceState" : "pushState"]({ v, a: arg }, "", "/");
    render(); window.scrollTo(0, 0);
  }
  function back() { go(parent(view) || "list", null, true); }
  window.addEventListener("popstate", (e) => {
    if (e.state && e.state.v) { view = e.state.v; arg = e.state.a; if (S) { render(); window.scrollTo(0, 0); } }
  });

  // ---------- vraagje tussendoor ----------
  function ask(title, text, buttons) {
    return new Promise((done) => {
      const d = $("#dialog");
      d.innerHTML = `<h2 id="dialog-title">${esc(title)}</h2>${text ? `<p>${esc(text)}</p>` : ""}<div class="stack">${buttons.map((b) => `<button type="button" class="btn ${b[2] || ""}" data-answer="${b[0]}">${esc(b[1])}</button>`).join("")}</div>`;
      let answer = "";
      d.onclick = (e) => { const b = e.target.closest("[data-answer]"); if (b) { answer = b.dataset.answer; d.close(); } else if (e.target === d) d.close(); };
      d.onclose = () => { d.onclick = d.onclose = null; done(answer); };
      d.showModal();
    });
  }
  function formDialog(html, onsubmit) {
    const d = $("#dialog");
    d.innerHTML = `<form method="dialog">${html}<p class="error" role="alert" hidden></p></form>`;
    d.onclick = (e) => { if (e.target === d || e.target.closest("[data-close]")) d.close(); };
    d.onclose = () => { d.onclick = d.onclose = null; };
    d.querySelector("form").onsubmit = async (e) => {
      e.preventDefault();
      try { await onsubmit(d); d.close(); await refresh(); }
      catch (err) { const p = d.querySelector(".error"); p.textContent = err.message; p.hidden = false; }
    };
    d.showModal();
    if (document.activeElement) document.activeElement.blur();
  }

  // ---------- foto ----------
  // Verkleinen op de telefoon: sneller versturen, en de locatie blijft achter
  function shrink(file) {
    return new Promise((ok, no) => {
      const url = URL.createObjectURL(file), img = new Image();
      img.onerror = () => { URL.revokeObjectURL(url); no(new Error("Deze foto kan ik niet openen. Probeer het nog eens.")); };
      img.onload = () => {
        const f = Math.min(1, 2000 / Math.max(img.naturalWidth, img.naturalHeight)), c = document.createElement("canvas");
        c.width = Math.round(img.naturalWidth * f); c.height = Math.round(img.naturalHeight * f);
        c.getContext("2d").drawImage(img, 0, 0, c.width, c.height); URL.revokeObjectURL(url);
        c.toBlob((b) => (b ? ok(b) : no(new Error("Deze foto kan ik niet openen. Probeer het nog eens."))), "image/jpeg", 0.85);
      };
      img.src = url;
    });
  }
  async function takePhoto(input) {
    const file = input.files && input.files[0]; input.value = "";
    if (!file || !draft) return;
    const d = draft;
    try {
      const blob = await shrink(file);
      if (d !== draft) return;
      if (d.preview) URL.revokeObjectURL(d.preview);
      const mark = d.mark = {};
      Object.assign(d, { preview: URL.createObjectURL(blob), without: false, photo: null, uploading: true, reading: true, failed: "", read: "", touched: {} });
      if (view === "bon") { render(); window.scrollTo(0, 0); }
      try {
        const r = await api(`/holidays/${H.id}/photos`, "POST", null, blob);
        if (d !== draft || d.mark !== mark) return;
        d.photo = r.id;
        // Wat je zelf al intikte, blijft staan
        if (r.cents && !d.touched.amount) d.amount = num(r.cents);
        if (r.date && !d.touched.date) d.date = r.date;
        if (r.shop && !d.touched.shop) d.shop = r.shop;
        d.read = r.cents && !d.touched.amount ? "yes" : d.touched.amount ? "" : "no";
      } catch (err) {
        if (d !== draft || d.mark !== mark) return;
        d.failed = err.message + " Maak de foto opnieuw, of kies hieronder Annuleren.";
      }
      d.uploading = d.reading = false;
      if (view === "bon") {
        const id = document.activeElement && document.activeElement.id, y = window.scrollY;
        render(); window.scrollTo(0, y);
        if (id && /^f-/.test(id) && $("#" + id)) $("#" + id).focus();
      }
    } catch (err) { toast(err.message); }
  }
  $("#photo-camera").addEventListener("change", (e) => takePhoto(e.target));
  $("#photo-library").addEventListener("change", (e) => takePhoto(e.target));
  $("#photo-close").addEventListener("click", () => { $("#photo").hidden = true; $("#photo-img").removeAttribute("src"); });

  // ---------- barcode ----------
  let reader = null, lastCode = "", lastAt = 0, busy = false;
  const scanSay = (t) => { $("#scanner-status").textContent = t; };
  async function openScanner() {
    if (!window.ZXing) return toast("De scanner is nog aan het laden, probeer het zo opnieuw");
    $("#scanner").hidden = false; scanSay("Richt de camera op de barcode");
    const F = ZXing.BarcodeFormat, hints = new Map();
    hints.set(ZXing.DecodeHintType.POSSIBLE_FORMATS, [F.EAN_13, F.EAN_8, F.UPC_A, F.UPC_E]);
    const r = reader = new ZXing.BrowserMultiFormatReader(hints, 300);
    try {
      await r.decodeFromConstraints({ video: { facingMode: "environment", width: { ideal: 1280 }, height: { ideal: 720 } } }, $("#scanner-video"),
        (res) => { if (res && reader === r) onCode(res.getText()); });
      if (reader !== r) r.reset();
    } catch (e) { scanSay("De camera doet het niet. Sta de camera toe, of typ het nummer onder de barcode."); }
  }
  function closeScanner() { if (reader) { try { reader.reset(); } catch (e) { /* al dicht */ } reader = null; } $("#scanner").hidden = true; }
  async function onCode(code) {
    const now = Date.now();
    if (busy || (code === lastCode && now - lastAt < 4000)) return;
    lastCode = code; lastAt = now; busy = true; scanSay("Even opzoeken…");
    try {
      const p = await api("/barcode/" + code);
      await api(`/holidays/${H.id}/items`, "POST", { name: p.name, category: p.category });
      scanSay(`${p.name} staat op de lijst. Scan gerust de volgende.`); await refresh();
    } catch (e) {
      scanSay(e.status === 404 ? "Dit product ken ik niet. Tik op Klaar en typ het zelf op de lijst." : e.message);
    } finally { busy = false; }
  }
  $("#scanner-close").addEventListener("click", closeScanner);
  $("#scanner-manual").addEventListener("click", () => {
    closeScanner();
    formDialog(`<h2 id="dialog-title">Nummer onder de barcode</h2><input id="code" type="text" inputmode="numeric" maxlength="20" aria-labelledby="dialog-title"><div class="stack"><button type="submit" class="btn primary">Opzoeken</button><button type="button" class="btn" data-close>Annuleren</button></div>`, async (d) => {
      const p = await api("/barcode/" + (d.querySelector("#code").value.replace(/\D/g, "") || "0"));
      await api(`/holidays/${H.id}/items`, "POST", { name: p.name, category: p.category }); toast(p.name + " staat op de lijst");
    });
  });

  // ---------- knoppen ----------
  const find = (l, id) => l.filter((x) => x.id === id)[0];
  const toggleIn = (l, id) => { const i = l.indexOf(id); if (i >= 0) l.splice(i, 1); else l.push(id); };
  function repaintChips(sel) {
    document.querySelectorAll("#sheet .chip").forEach((c) => { const on = sel.indexOf(Number(c.dataset.id)) >= 0; c.classList.toggle("out", !on); c.setAttribute("aria-pressed", on); });
  }
  const A = {
    tab(el) { const t = el.dataset.to; if (t === "settings") form = null; if (t === "expenses") openExpense = null; go(t); },
    go(el) { form = null; go(el.dataset.to); },
    back() { edit = null; form = null; back(); },
    holidays() { go("holidays"); },
    scan: openScanner,
    async check(el, id) {
      const i = find(H.items, id); if (!i) return;
      i.checked = !i.checked; i.checked_by = i.checked ? S.me.id : null;
      H.items = H.items.filter((x) => x !== i);
      if (i.checked) H.items.splice(H.items.filter((x) => !x.checked).length, 0, i); else H.items.unshift(i);
      render();
      await api("/items/" + id, "PATCH", { checked: i.checked }); await refresh();
    },
    async "del-item"(el, id) { const i = find(H.items, id); await api("/items/" + id, "DELETE"); toast(i.name + " verwijderd"); await refresh(); },
    "edit-item"(el, id) {
      const i = find(H.items, id); if (!i) return;
      formDialog(`<h2 id="dialog-title">Aanpassen</h2><label class="field">Wat<input id="i-name" type="text" maxlength="120" value="${esc(i.name)}"></label><label class="field">Hoeveel<input id="i-qty" type="text" maxlength="40" placeholder="Bijvoorbeeld 2 pakken" value="${esc(i.qty)}"></label><label class="field">Erbij schrijven<input id="i-note" type="text" maxlength="200" placeholder="Bijvoorbeeld voor de barbecue" value="${esc(i.note)}"></label><div class="stack"><button type="submit" class="btn primary">Opslaan</button><button type="button" class="btn" data-close>Annuleren</button></div>`,
        (d) => api("/items/" + id, "PATCH", { name: d.querySelector("#i-name").value, qty: d.querySelector("#i-qty").value, note: d.querySelector("#i-note").value }));
    },
    camera() { $("#photo-camera").click(); }, library() { $("#photo-library").click(); },
    without() { draft.without = true; draft.read = ""; render(); window.scrollTo(0, 0); },
    "cancel-bon"() { draft = null; render(); window.scrollTo(0, 0); },
    "draft-chip"(el, id) { toggleIn(draft.shares, id); repaintChips(draft.shares); paintSplit(draft); },
    "edit-chip"(el, id) { toggleIn(edit.shares, id); repaintChips(edit.shares); paintSplit(edit); },
    async "save-bon"() {
      const d = draft, c = toCents(d.amount);
      if (!c) return toast("Vul het eindbedrag in, bijvoorbeeld 12,50");
      const sp = splitBody(d); if (!sp) return;
      await api(`/holidays/${H.id}/expenses`, "POST", Object.assign({ payer: d.payer, cents: c, date: d.date, shop: d.shop, photo: d.without ? null : d.photo }, sp));
      if (d.preview) URL.revokeObjectURL(d.preview);
      draft = null; openExpense = null; await load(); go("expenses"); toast("Bonnetje opgeslagen");
    },
    "open-exp"(el, id) { if (H.closed) return toast("De rekening is gesloten"); openExpense = openExpense === id ? null : id; const y = window.scrollY; render(); window.scrollTo(0, y); },
    async share(el, id) { const e = find(H.expenses, openExpense), on = e.shares.indexOf(id) < 0; await api(`/expenses/${e.id}/share`, "POST", { person: id, on }); await refresh(); },
    "edit-exp"(el, id) { edit = null; go("editExp", id); },
    "split-exp"(el, id) { edit = null; go("splitExp", id); },
    "split-mode"(el) { const d = curSplit(); setMode(d, el.dataset.to); paintSplit(d); },
    part(el, id) { const d = curSplit(); d.values[id] = Math.max(1, Math.min(20, (d.values[id] || 1) + Number(el.dataset.by))); paintSplit(d); },
    async "save-split"() {
      const sp = splitBody(edit); if (!sp) return;
      await api("/expenses/" + edit.id + "/split", "PUT", Object.assign({ cents: edit.was }, sp));
      edit = null; await load(); back(); toast("Verdeling opgeslagen");
    },
    async "save-exp"() {
      const c = toCents(edit.amount);
      if (!c) return toast("Vul het bedrag in, bijvoorbeeld 12,50");
      const sp = splitBody(edit); if (!sp) return;
      await api("/expenses/" + edit.id, "PATCH", Object.assign({ cents: c, date: edit.date, shop: edit.shop }, sp));
      edit = null; await load(); back(); toast("Opgeslagen");
    },
    async "del-exp"() {
      if (await ask("Bonnetje verwijderen?", "De foto en het bedrag zijn dan weg.", [["ja", "Verwijderen", "danger"], ["", "Annuleren"]]) !== "ja") return;
      await api("/expenses/" + edit.id, "DELETE"); edit = null; openExpense = null; await load(); back(); toast("Bonnetje verwijderd");
    },
    photo(el) { $("#photo-img").src = el.dataset.src; $("#photo").hidden = false; },
    async "close-bill"() {
      if (await ask("Rekening sluiten?", "Kloppen alle bonnetjes? Daarna kan niemand er nog iets aan wijzigen. Je kunt de rekening weer openen zolang er nog niemand betaald heeft.", [["ja", "Rekening sluiten", "primary"], ["", "Nog niet"]]) !== "ja") return;
      await api(`/holidays/${H.id}/close`, "POST"); await refresh(); window.scrollTo(0, 0);
    },
    async reopen() {
      const sent = H.payments.some((p) => p.has_link || p.opened);
      if (await ask("Rekening weer openen?", (sent ? "Let op: er zijn al Tikkies gemaakt. Die links verdwijnen uit de app en de bedragen kunnen veranderen. " : "") + "Daarna kan iedereen weer bonnetjes toevoegen en wijzigen.", [["ja", "Weer openen", "primary"], ["", "Annuleren"]]) !== "ja") return;
      await api(`/holidays/${H.id}/reopen`, "POST"); await refresh(); window.scrollTo(0, 0);
    },
    async paid(el, id) { await api("/payments/" + id, "PATCH", { paid: true }); await refresh(); toast("Top, dat staat genoteerd"); },
    async unpaid(el, id) { await api("/payments/" + id, "PATCH", { paid: false }); await refresh(); },
    async got(el, id) {
      const p = find(H.payments, id), n = mem(p.from).name;
      const a = p.paid ? await ask(`${n} heeft betaald`, `${eu(p.cents)} staat als betaald.`, [["nee", "Toch nog niet betaald"], ["", "Sluiten", "primary"]]) : await ask(`Heeft ${n} betaald?`, `Het gaat om ${eu(p.cents)}. Kijk in je bankapp of het binnen is.`, [["ja", "Ja, het is binnen", "primary"], ["", "Nog niet"]]);
      if (!a) return;
      await api("/payments/" + id, "PATCH", { paid: a === "ja" }); await refresh();
    },
    async copy(el) {
      try { await navigator.clipboard.writeText(el.dataset.text); toast("€ " + el.dataset.text + " gekopieerd"); } catch (e) { toast("Kopiëren lukt hier niet, neem het bedrag over"); }
    },
    nolink() { toast("Plak eerst de link van je Tikkie"); },
    // De link opent WhatsApp vanzelf; wij onthouden alleen dat je hem opende
    sent(el, id) { api("/payments/" + id, "PATCH", { opened: true }).then(refresh).catch(() => {}); },
    invited(el, id) { api(`/holidays/${H.id}/members/${id}`, "PATCH", { invited: true }).then(refresh).catch(() => {}); },
    notified(el, id) { api(`/holidays/${H.id}/members/${id}`, "PATCH", { notified: true }).then(refresh).catch(() => {}); },
    snow(el) { const on = !snowOn(); localStorage.setItem("snow", on ? "aan" : "uit"); el.setAttribute("aria-checked", on); snow(); },
    async theme(el) { const t = el.dataset.theme; if (t === H.theme) return; await api(`/holidays/${H.id}/theme`, "PUT", { theme: t }); await refresh(); toast("Iedereen ziet nu dit thema"); },
    async "pick-holiday"(el, id) { store.v = id; draft = edit = null; openExpense = null; await load(); go("list"); },
    "new-holiday"() { form = null; go("new"); }, "more-people"() { form = null; go("more"); },
    "edit-holiday"(el, id) { const x = find(S.holidays, id); form = { id, name: x.name, start: x.start, end: x.end }; go("holiday"); },
    async "make-group"() {
      const r = await api("/holidays", "POST", { name: form.name, start: form.start, end: form.end, people: form.people });
      store.v = r.id; form = null; draft = edit = null; await load(); go("group");
    },
    async "add-people"() { await api(`/holidays/${H.id}/members`, "POST", { text: form.people }); form = null; await load(); go("group", null, true); },
    async "save-holiday"() { await api("/holidays/" + form.id, "PATCH", { name: form.name, start: form.start, end: form.end }); form = null; await load(); go("holidays", null, true); toast("Opgeslagen"); },
    async "del-holiday"() {
      const x = find(S.holidays, form.id);
      if (await ask(`${x.name} verwijderen?`, "De lijst, alle bonnetjes, foto's, namen en nummers zijn dan meteen weg. Dit kan niet terug.", [["ja", "Alles verwijderen", "danger"], ["", "Annuleren"]]) !== "ja") return;
      await api("/holidays/" + form.id, "DELETE"); form = null; await load(); go("holidays", null, true); toast("Vakantie verwijderd");
    },
    member(el, id) {
      const m = mem(id);
      if (m.is_admin) return go("settings");
      formDialog(`<h2 id="dialog-title">${esc(m.name)}</h2><label class="field">Naam<input id="m-name" type="text" maxlength="40" value="${esc(m.name)}"></label><label class="field">06-nummer<input id="m-phone" type="tel" maxlength="20" value="${esc(m.phone_text)}"></label><div class="stack"><button type="submit" class="btn primary">Opslaan</button><a class="btn" target="_blank" rel="noopener" data-do="invited" data-id="${id}" href="${esc(wa(m.phone, inviteText(m)))}">${ic("send")}<span>Uitnodiging opnieuw appen</span></a><button type="button" class="btn" data-do="new-link" data-id="${id}">Nieuwe link maken</button>${H.closed ? "" : `<button type="button" class="btn danger" data-do="del-member" data-id="${id}">Uit de groep halen</button>`}<button type="button" class="btn" data-close>Annuleren</button></div>`,
        (d) => api(`/holidays/${H.id}/members/${id}`, "PATCH", { name: d.querySelector("#m-name").value, phone: d.querySelector("#m-phone").value }));
    },
    async "new-link"(el, id) {
      $("#dialog").close(); const n = mem(id).name;
      if (await ask(`Nieuwe link voor ${n}?`, `De oude link werkt dan niet meer en ${n} wordt overal uitgelogd. Stuur daarna de uitnodiging opnieuw.`, [["ja", "Nieuwe link maken", "primary"], ["", "Annuleren"]]) !== "ja") return;
      await api(`/holidays/${H.id}/members/${id}/new-link`, "POST"); await refresh(); toast("Klaar. Tik op App om hem te sturen.");
    },
    async "del-member"(el, id) {
      $("#dialog").close(); const n = mem(id).name;
      if (await ask(`${n} uit de groep halen?`, `${n} kan er dan niet meer in en betaalt nergens meer aan mee.`, [["ja", "Uit de groep halen", "danger"], ["", "Annuleren"]]) !== "ja") return;
      await api(`/holidays/${H.id}/members/${id}`, "DELETE"); await refresh();
    },
    async logout() {
      if (await ask("Uitloggen?", S.me.is_admin ? "Je hebt daarna je beheerderscode weer nodig." : "Met je eigen link uit het appje kom je er weer in.", [["ja", "Uitloggen", "primary"], ["", "Annuleren"]]) !== "ja") return;
      await api("/logout", "POST"); out("");
    },
  };
  function fail(err) { if (err.status === 401) out("Je bent uitgelogd."); else { toast(err.message); if (S) load().then(() => { if (!FORMS[actual()]) render(); }).catch(() => {}); } }
  function out(msg) { S = H = draft = edit = form = null; view = "list"; problem = msg; if (events) events.close(); events = null; if ($("#dialog").open) $("#dialog").close(); render(); }
  const running = new Set();
  document.addEventListener("click", async (e) => {
    const el = e.target.closest("[data-do]"); if (!el || el.disabled) return;
    const act = A[el.dataset.do], key = el.dataset.do + (el.dataset.id || ""); if (!act || running.has(key)) return;
    running.add(key);  // dubbel tikken doet het maar één keer
    try { await act(el, Number(el.dataset.id)); } catch (err) { fail(err); } finally { running.delete(key); }
  });

  // ---------- velden ----------
  let checkTimer;
  document.addEventListener("input", (e) => {
    const t = e.target, d = view === "editExp" ? edit : draft;
    const f = { "f-amount": "amount", "f-date": "date", "f-shop": "shop" }[t.id];
    if (f && d) { d[f] = t.value; if (d.touched) d.touched[f] = true; if (f === "amount") paintSplit(d); }
    const eur = t.dataset && t.dataset.euro; if (eur) { const s = curSplit(); s.values[eur] = t.value; splitLive(s); }
    if (t.id === "f-payer" && draft) draft.payer = Number(t.value);
    const g = { "h-name": "name", "h-start": "start", "h-end": "end", "h-people": "people" }[t.id];
    if (g && form) {
      form[g] = t.value;
      if (g === "start" && (!form.end || form.end < form.start)) { form.end = form.start; $("#h-end").value = form.end; }
      if (g === "people") {
        clearTimeout(checkTimer); const mark = form;
        checkTimer = setTimeout(async () => { try { const r = await api("/people/check", "POST", { text: mark.people }); if (mark === form && $("#found")) { form.found = r; $("#found").innerHTML = foundHtml(); } } catch (err) { /* bij opslaan nog een keer */ } }, 350);
      }
    }
    if (t.id === "me-name" || t.id === "me-phone") { const b = $("#me-save"); if (b) b.hidden = false; }
  });
  document.addEventListener("change", async (e) => {
    const id = e.target.dataset && Number(e.target.dataset.link); if (!id) return;
    const p = find(H.payments, id); if (!p || e.target.value.trim() === p.link) return;
    try { await api("/payments/" + id, "PATCH", { link: e.target.value }); await refresh(); } catch (err) { toast(err.message); }
  });
  // Na plakken meteen opslaan, zodat de App-knop direct groen wordt
  document.addEventListener("paste", (e) => { const t = e.target; if (t.dataset && t.dataset.link) setTimeout(() => t.blur(), 50); });

  document.addEventListener("submit", async (e) => {
    const f = e.target.dataset.form; if (!f) return;
    e.preventDefault();
    const err = $("#form-error"); if (err) err.hidden = true;
    try {
      if (f === "add") {
        const i = $("#add-input"), text = i.value.trim(); if (!text) return;
        i.value = "";
        try { const r = await api(`/holidays/${H.id}/items`, "POST", { text }); if (!r.added.length) toast(r.already.join(", ") + (r.already.length > 1 ? " staan" : " staat") + " er al op"); } catch (x) { if ($("#add-input")) $("#add-input").value = text; throw x; }
        await refresh();
      } else if (f === "login") {
        const c = $("#login-code").value.trim(), m = /[#&]k=([\w-]+)/.exec(c);
        if (m) { link = { k: m[1], ga: "" }; return await enter(); }
        await api("/login", "POST", { code: c }); problem = ""; await start();
      } else if (f === "join") { await api(`/holidays/${H.id}/join`, "POST", { name: $("#join-name").value }); await load(); go(view, null, true); }
      else if (f === "first") { await api("/me", "PATCH", { name: $("#me-name").value, phone: $("#me-phone").value }); await load(); go("holidays", null, true); }
      else if (f === "me") {
        const body = { name: $("#me-name").value }; if ($("#me-phone")) body.phone = $("#me-phone").value;
        await api("/me", "PATCH", body); if (document.activeElement) document.activeElement.blur(); await refresh(); toast("Opgeslagen");
      }
    } catch (x) { if (err) { err.textContent = x.message; err.hidden = false; } else fail(x); }
  });

  // ---------- live verbinding ----------
  let retry = 1000;
  function connect() {
    if (events) events.close();
    const es = events = new EventSource("/api/events");
    es.onmessage = (e) => { retry = 1000; if (S && JSON.parse(e.data).version !== S.version) live().catch((x) => { if (x.status === 401) out("Je bent uitgelogd."); }); };
    es.onerror = () => { es.close(); if (events !== es) return; events = null; setTimeout(() => { if (S && !events && document.visibilityState === "visible") connect(); }, retry); retry = Math.min(retry * 2, 30000); };
  }
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible" && S) { live().catch((x) => { if (x.status === 401) out("Je bent uitgelogd."); }); connect(); } });

  // ---------- start ----------
  // Eigen link: /#k=sleutel. Wat achter het hekje staat, komt nooit in een logboek van de server.
  function readHash() {
    const p = new URLSearchParams(location.hash.slice(1));
    if (!p.get("k") && !p.get("ga")) return false;
    link = { k: p.get("k") || "", ga: p.get("ga") || "" };
    history.replaceState(null, "", "/");
    return true;
  }
  async function enter() {
    const l = link; link = null;
    if (l.ga === "eind") view = "bill";
    if (l.k) {
      let r = await api("/enter", "POST", { key: l.k });
      if (r.conflict !== undefined) {
        const n = r.conflict || "beheerder";
        if (await ask(`Dit is de link van ${r.name}`, `Je bent op dit apparaat ingelogd als ${n}. Wil je hier verder als ${r.name}?`, [["", `Nee, ik ben ${n}`, "primary"], ["ja", `Verder als ${r.name}`]]) !== "ja") return start();
        r = await api("/enter", "POST", { key: l.k, switch: true });
      }
      store.v = r.holiday_id; draft = edit = form = null;
    }
    problem = ""; return start();
  }
  async function start() {
    try { await load(); }
    catch (e) { if (e.status === 401) { S = H = null; if (!problem && view === "bill") problem = "Open de eindafrekening met je eigen link uit de uitnodiging."; } else { hero("Costalot", ""); setSheet(`<p class="empty">${esc(e.message)}</p>${btn("Opnieuw proberen", "retry", "primary wide")}`); return; } }
    go(view, arg, true);
    if (S) connect();
  }
  A.retry = () => start();
  async function boot() {
    if (!readHash()) return start();
    try { await enter(); } catch (e) { problem = e.message; await start(); if (S) toast(problem); problem = ""; }
  }
  window.addEventListener("hashchange", () => { if (location.hash) boot(); });
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
  boot();
})();
