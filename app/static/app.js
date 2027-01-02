/* KOCH Spool – filamentlager. KOCH Engineering, Henrik J. Koch, Denmark */
"use strict";
try { const sp = localStorage.getItem("space"); if (sp) document.documentElement.style.setProperty("--space", sp); } catch {}
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const app = $("#app");
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const gr = (g) => g == null ? "–" : Math.abs(g) >= 1000 ? (g / 1000).toLocaleString(LOCALE, { maximumFractionDigits: 2 }) + " kg" : Math.round(g).toLocaleString(LOCALE) + " g";
const sw = (c, cls = "") => `<span class="sw ${cls}${!c ? " nocol" : String(c).toLowerCase() === "#e8eef0" ? " see" : ""}"${c && String(c).toLowerCase() !== "#e8eef0" ? ` style="background:${esc(c)}"` : ""} data-hex="${esc(c || "")}" role="button" tabindex="0" aria-label="${esc(L("Vis farven"))}"></span>`;
const dt = (ts) => ts ? new Date(ts * 1000).toLocaleString(LOCALE, { dateStyle: "short", timeStyle: "short" }) : "";
const range = (a, b, u = " °C") => a || b ? (a && b && a !== b ? `${a}–${b}${u}` : `${a || b}${u}`) : "–";
const TAGS = { abrasive: L("slibende"), contains_carbon_fiber: L("kulfiber"), contains_glass_fiber: L("glasfiber"), silk: L("silke"), matte: L("mat"),
  translucent: L("gennemskinnelig"), transparent: "transparent", high_speed: "high speed", filtration_recommended: L("filter anbefales"),
  glitter: L("glimmer"), recycled: L("genbrug"), bio_based: L("biobaseret"), high_temperature: L("højtemperatur"), glow_in_the_dark: L("selvlysende"),
  without_pigments: L("uden pigment"), esd_safe: L("ESD-sikker"), industrially_compostable: L("industrielt komposterbar"), coextruded: L("co-ekstruderet"),
  gradual_color_change: L("farveskift"), self_extinguishing: L("selvslukkende"), uv_resistant: L("UV-bestandig"), contains_wood: L("træ"), neon: "neon" };
const tagName = (t) => TAGS[t] || t.replace(/_/g, " ");
// "contains carbon" says nothing more than "carbon fibre" – show only the more precise tag
const shownTags = (tags) => (tags || []).filter((t) => !(t === "contains_carbon" && tags.includes("contains_carbon_fiber")));
const LINK = { product: L("Produktside"), buy: L("Køb"), datasheet: L("Datablad"), other: L("Andet") };
const KIND = { create: L("Oprettet"), weigh: L("Vejet"), use: L("Brugt"), print: "Print", adjust: L("Rettet"), move: L("Flyttet"), dry: L("Tørret"), lend: L("Udlån"), renumber: L("Nyt nummer"), tag: L("NFC-tag") };
const money = (v, cur) => v == null ? "" : `${Number(v).toLocaleString(LOCALE, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${cur || "DKK"}`;
// a material name with its explanation on hover (PLA, PETG, PC Blend, PA12-CF …)
const mt = (type, fallback = "") => {
  const t = String(type || ""); if (!t) return esc(fallback);
  const i = window.materialInfo && materialInfo(t);
  if (!i) return esc(t);
  const tip = [i.main && `${i.main.k} – ${i.main.n}: ${i.main.t}`, i.fibre && `${i.fibre.n}: ${i.fibre.t}`].filter(Boolean).join("\n\n");
  return `<span class="mt" title="${esc(tip)}">${esc(t)}</span>`;
};
// K-number with the logo's own K (rounded, no notch) and B612 Mono digits
const LOGO_K = `<svg class="logok" viewBox="2.3 23.6 61 80" aria-hidden="true"><path d="M18.1 67.3 50.2 99.3C52.6 101.4 56.4 101.5 58.6 99.5C60.7 97.4 61 93.2 58.8 91.1L30.4 61.3L55.8 37.1C58.2 35 58.1 31 55.9 28.6C53.6 26.2 49.8 26.4 47.4 28.5L18.1 56.6V33.2C18.1 28.5 15.1 25.9 11.4 25.9C7.7 25.9 4.6 28.5 4.6 33.2V93.7C4.6 98.6 7.7 101 11.4 101C15.1 101 18.1 98.6 18.1 93.7Z" fill="currentColor" stroke="currentColor" stroke-width="4.5" stroke-linejoin="round"/></svg>`;
// ------------------------------------------------------------------ icons: one set – Tabler Icons (MIT, see static/icons/LICENSE-tabler.txt);
// the K001 label and the 3D printer are drawn in the same style. Emoji written in texts are swapped for these as pages are drawn.
const IC = {
  id: `<svg class="ico" viewBox="0 0 24 24" width="1.1em" height="1.1em" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"> <path stroke="none" d="M0 0h24v24H0z" fill="none" /> <path d="M3 7a3 3 0 0 1 3 -3h12a3 3 0 0 1 3 3v10a3 3 0 0 1 -3 3h-12a3 3 0 0 1 -3 -3l0 -10" /> <path d="M7 10a2 2 0 1 0 4 0a2 2 0 1 0 -4 0" /> <path d="M15 8l2 0" /> <path d="M15 12l2 0" /> <path d="M7 16l10 0" /> </svg>`,
  palette: `<svg class="ico" viewBox="0 0 24 24" width="1.1em" height="1.1em" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"> <path stroke="none" d="M0 0h24v24H0z" fill="none" /> <path d="M12 21a9 9 0 0 1 0 -18c4.97 0 9 3.582 9 8c0 1.06 -.474 2.078 -1.318 2.828c-.844 .75 -1.989 1.172 -3.182 1.172h-2.5a2 2 0 0 0 -1 3.75a1.3 1.3 0 0 1 -1 2.25" /> <path d="M7.5 10.5a1 1 0 1 0 2 0a1 1 0 1 0 -2 0" /> <path d="M11.5 7.5a1 1 0 1 0 2 0a1 1 0 1 0 -2 0" /> <path d="M15.5 10.5a1 1 0 1 0 2 0a1 1 0 1 0 -2 0" /> </svg>`,
  temp: `<svg class="ico" viewBox="0 0 24 24" width="1.1em" height="1.1em" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"> <path stroke="none" d="M0 0h24v24H0z" fill="none" /> <path d="M10 13.5a4 4 0 1 0 4 0v-8.5a2 2 0 0 0 -4 0v8.5" /> <path d="M10 9l4 0" /> </svg>`,
  clock: `<svg class="ico" viewBox="0 0 24 24" width="1.1em" height="1.1em" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"> <path stroke="none" d="M0 0h24v24H0z" fill="none" /> <path d="M3 12a9 9 0 1 0 18 0a9 9 0 0 0 -18 0" /> <path d="M12 7v5l3 3" /> </svg>`,
  ok: `<svg class="ico" viewBox="0 0 24 24" width="1.05em" height="1.05em" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"> <path stroke="none" d="M0 0h24v24H0z" fill="none" /> <path d="M3 12a9 9 0 1 0 18 0a9 9 0 1 0 -18 0" /> <path d="M9 12l2 2l4 -4" /></svg>`,
  bad: `<svg class="ico" viewBox="0 0 24 24" width="1.05em" height="1.05em" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"> <path stroke="none" d="M0 0h24v24H0z" fill="none" /> <path d="M3 12a9 9 0 1 0 18 0a9 9 0 1 0 -18 0" /> <path d="M10 10l4 4m0 -4l-4 4" /></svg>`,
  scan: `<svg class="ico" viewBox="0 0 24 24" width="1.1em" height="1.1em" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"> <path stroke="none" d="M0 0h24v24H0z" fill="none" /> <path d="M5 7h1a2 2 0 0 0 2 -2a1 1 0 0 1 1 -1h6a1 1 0 0 1 1 1a2 2 0 0 0 2 2h1a2 2 0 0 1 2 2v9a2 2 0 0 1 -2 2h-14a2 2 0 0 1 -2 -2v-9a2 2 0 0 1 2 -2" /> <path d="M9 13a3 3 0 1 0 6 0a3 3 0 0 0 -6 0" /></svg>`,
  printer: `<svg class="ico" viewBox="0 0 24 24" width="1.1em" height="1.1em" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"> <path stroke="none" d="M0 0h24v24H0z" fill="none" /> <path d="M17 17h2a2 2 0 0 0 2 -2v-4a2 2 0 0 0 -2 -2h-14a2 2 0 0 0 -2 2v4a2 2 0 0 0 2 2h2" /> <path d="M17 9v-4a2 2 0 0 0 -2 -2h-6a2 2 0 0 0 -2 2v4" /> <path d="M7 15a2 2 0 0 1 2 -2h6a2 2 0 0 1 2 2v4a2 2 0 0 1 -2 2h-6a2 2 0 0 1 -2 -2l0 -4" /></svg>`,
  nfc: `<svg class="ico" viewBox="0 0 24 24" width="1.1em" height="1.1em" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"> <path stroke="none" d="M0 0h24v24H0z" fill="none" /> <path d="M11 20a3 3 0 0 1 -3 -3v-11l5 5" /> <path d="M13 4a3 3 0 0 1 3 3v11l-5 -5" /> <path d="M4 7a3 3 0 0 1 3 -3h10a3 3 0 0 1 3 3v10a3 3 0 0 1 -3 3h-10a3 3 0 0 1 -3 -3l0 -10" /></svg>`,
  scale: `<svg class="ico" viewBox="0 0 24 24" width="1.1em" height="1.1em" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"> <path stroke="none" d="M0 0h24v24H0z" fill="none" /> <path d="M3 7a4 4 0 0 1 4 -4h10a4 4 0 0 1 4 4v10a4 4 0 0 1 -4 4h-10a4 4 0 0 1 -4 -4v-10" /> <path d="M12 7c1.956 0 3.724 .802 5 2.095l-2.956 2.904a3 3 0 0 0 -2.038 -.799a3 3 0 0 0 -2.038 .798l-2.956 -2.903a6.979 6.979 0 0 1 5 -2.095" /></svg>`,
  pen: `<svg class="ico" viewBox="0 0 24 24" width="1.1em" height="1.1em" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"> <path stroke="none" d="M0 0h24v24H0z" fill="none" /> <path d="M4 20h4l10.5 -10.5a2.828 2.828 0 1 0 -4 -4l-10.5 10.5v4" /> <path d="M13.5 6.5l4 4" /></svg>`,
  printer3d: `<svg class="ico" viewBox="0 0 24 24" width="1.1em" height="1.1em" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 7.5h18"/><path d="M10 7.5h4v2.5l-1 1.2h-2l-1-1.2z"/><path d="M6.5 17.5h11"/><path d="M10 17.5v-3h4v3"/></svg>`,
  phone: `<svg class="ico" viewBox="0 0 24 24" width="1.1em" height="1.1em" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"> <path stroke="none" d="M0 0h24v24H0z" fill="none" /> <path d="M6 5a2 2 0 0 1 2 -2h8a2 2 0 0 1 2 2v14a2 2 0 0 1 -2 2h-8a2 2 0 0 1 -2 -2v-14" /> <path d="M11 4h2" /> <path d="M12 17v.01" /></svg>`,
  laptop: `<svg class="ico" viewBox="0 0 24 24" width="1.1em" height="1.1em" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"> <path stroke="none" d="M0 0h24v24H0z" fill="none" /> <path d="M3 19l18 0" /> <path d="M5 7a1 1 0 0 1 1 -1h12a1 1 0 0 1 1 1v8a1 1 0 0 1 -1 1h-12a1 1 0 0 1 -1 -1l0 -8" /></svg>`,
  pin: `<svg class="ico" viewBox="0 0 24 24" width="1.05em" height="1.05em" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 11a3 3 0 1 0 6 0a3 3 0 0 0 -6 0"/><path d="M17.657 16.657l-4.243 4.243a2 2 0 0 1 -2.827 0l-4.244 -4.243a8 8 0 1 1 11.314 0z"/></svg>`,
  help: `<svg class="ico" viewBox="0 0 24 24" width="1.25em" height="1.25em" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 12a9 9 0 1 0 18 0a9 9 0 0 0 -18 0"/><path d="M12 17v.01"/><path d="M12 13.5a1.5 1.5 0 0 1 1 -1.5a2.6 2.6 0 1 0 -3 -4"/></svg>`,
  label: `<svg class="ico icok" viewBox="0 0 40 24" width="1.85em" height="1.1em" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="1.5" y="4" width="37" height="16" rx="3"/><text x="20" y="16.3" text-anchor="middle" font-family="Varela Round, VAG Rounded, sans-serif" font-size="11.4" fill="currentColor" stroke="currentColor" stroke-width=".55" paint-order="stroke" letter-spacing=".2">K001</text></svg>`,
};
const IC_EMOJI = [["📷", "scan"], ["🖨️", "printer"], ["🖨", "printer"], ["📶", "nfc"], ["⚖️", "scale"], ["✍️", "pen"], ["🔖", "label"], ["📍", "pin"]];
function iconize(root) {
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, { acceptNode: (n) =>
    n.parentElement && !n.parentElement.closest("input,textarea,script,style,svg,option") && IC_EMOJI.some(([e]) => n.nodeValue.includes(e)) ? 1 : 3 });
  const hits = []; while (w.nextNode()) hits.push(w.currentNode);
  for (const n of hits) {
    let h = esc(n.nodeValue);
    for (const [e, k] of IC_EMOJI) h = h.split(e + "\uFE0F").join(IC[k]).split(e).join(IC[k]);
    const t = document.createElement("template"); t.innerHTML = h; n.replaceWith(t.content);
  }
}
new MutationObserver((ms) => { for (const m of ms) for (const n of m.addedNodes) if (n.nodeType === 1) iconize(n); else if (n.nodeType === 3 && n.parentElement) iconize(n.parentElement); })
  .observe(document.documentElement, { childList: true, subtree: true });
document.addEventListener("DOMContentLoaded", () => iconize(document.body));

// a K-number is a brand: always the framed K001 look (same face, frame and margin as on the label) – sizes sm / lg / xl
const kcode = (code, size = "") => { const c = String(code || ""); return /^K/.test(c) ? `<span class="kbox${size ? " " + size : ""}">${esc(c)}</span>` : esc(c); };
let VERSION = {}, SYS = null, STN = null;
// the version of the code this browser is running – baked into the page at build time (the server may already run a newer one)
const CODE_SHA = (document.querySelector('meta[name="app-sha"]') || {}).content || "";   // STN: the KOCH Spool station, shown in the footer as a device of its own

function toast(msg, err = false) {
  const t = $("#toast"); t.textContent = msg; t.className = "on" + (err ? " err" : "");
  // an open dialog lies in the browser's top layer, above everything else: put the message inside it, or an error
  // from "Save" would be hidden behind the dialog (and it looks as if nothing happened)
  const open = document.querySelector("dialog[open]"); const home = open || document.body;
  if (t.parentElement !== home) home.appendChild(t);
  clearTimeout(toast.h); toast.h = setTimeout(() => (t.className = ""), err ? 5000 : 2500);
}

let downTries = 0;
// the last few errors, for "Report a problem" – paths only (no query: it may hold a key or an invitation code)
const REP_ERRS = [];
function repErr(t) { REP_ERRS.push(`${new Date().toLocaleTimeString(LOCALE)} ${String(t).slice(0, 200)}`); if (REP_ERRS.length > 8) REP_ERRS.shift(); }
addEventListener("error", (e) => repErr(`JS: ${e.message} (${(e.filename || "").split("/").pop()}:${e.lineno})`));
addEventListener("unhandledrejection", (e) => repErr(`JS: ${e.reason && e.reason.message || e.reason}`));
async function api(path, opt = {}) {
  const o = { headers: {}, ...opt };
  if (o.body && !(o.body instanceof FormData)) { o.headers["Content-Type"] = "application/json"; o.body = JSON.stringify(o.body); }
  let r;
  try { r = await fetch(path, o); }
  catch (e) { throw Object.assign(new Error(L("Serveren svarer ikke lige nu – den genstarter måske efter en opdatering.")), { down: true }); }
  if ([502, 503, 504].includes(r.status)) {
    // our own server answers 502 with {"detail": …} when a device or service behind it fails – show that; anything else means the app itself is down
    const j = (r.headers.get("content-type") || "").includes("json") ? await r.json().catch(() => null) : null;
    if (j && j.detail) throw new Error(LS(typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail)));
    throw Object.assign(new Error(L("Serveren svarer ikke lige nu – den genstarter måske efter en opdatering.")), { down: true });
  }
  if (r.status === 401 && !path.startsWith("/api/login")) { await login(); return api(path, opt); }
  const ct = r.headers.get("content-type") || "";
  const data = ct.includes("json") ? await r.json() : await r.text();
  if (!r.ok) { const m = data && data.detail ? (typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail)) : (r.statusText || `HTTP ${r.status}`); repErr(`${r.status} ${path.split("?")[0]}: ${m}`); throw new Error(LS(m)); }
  return typeof data === "object" ? trData(data) : data;
}
const post = (p, b) => api(p, { method: "POST", body: b || {} });
const put = (p, b) => api(p, { method: "PUT", body: b });
const del = (p) => api(p, { method: "DELETE" });
const triedImg = new Set();
async function run(fn, ok) { try { const r = await fn(); if (ok) toast(ok); return r; } catch (e) { toast(LS(e.message), true); throw e; } }

function login() {
  return new Promise((res) => {
    dialog(L`<h2>Adgangskode</h2><p class="muted">Skriv adgangskoden til KOCH Spool Tracker.</p>
      <input name="code" type="password" autofocus style="width:100%"><div class="row" style="margin-top:var(--sp-3)"><button class="pri">Log ind</button></div>`,
    async (f) => { try { await api("/api/login", { method: "POST", body: { code: f.code.value } }); res(); return true; } catch (e) { toast(e.message, true); return false; } }, true);
  });
}

function dialog(html, onSubmit, noCancel = false) {
  const d = $("#dlg"), f = $("#dlgForm");
  f.innerHTML = html + (noCancel ? "" : `<button type="button" class="sm" style="position:absolute;top:.7rem;right:.7rem" data-close>✕</button>`);
  f.style.position = "relative";
  f.onsubmit = async (e) => { e.preventDefault(); if (!onSubmit || (await onSubmit(f, e.submitter)) !== false) d.close(); };
  $$("[data-close]", f).forEach((b) => (b.onclick = () => d.close()));
  d.oncancel = (e) => { if (noCancel) e.preventDefault(); };
  d.showModal();
  return f;
}

function confirmDlg(text, yes = L("Ja, slet")) {
  return new Promise((res) => {
    dialog(L`<p>${text}</p><div class="row"><button class="pri del" value="y">${esc(yes)}</button><button type="button" data-close>Fortryd</button></div>`,
      () => { res(true); });
    // a dialog closed just before (e.g. "Delete" inside an edit dialog) reports its close a moment later –
    // that late event must not count as "Cancel" on this question, so only a close of THIS question answers no
    const dlg = $("#dlg"), onClose = () => { if (dlg.open) return; dlg.removeEventListener("close", onClose); res(false); };
    dlg.addEventListener("close", onClose);
  });
}

// ------------------------------------------------------------------ router
const routes = {};
function route(name, fn) { routes[name] = fn; }
async function render() {
  const h = location.hash.replace(/^#\/?/, "") || "";
  const [pathPart, qs] = h.split("?");
  const parts = pathPart.split("/").filter(Boolean);
  const name = parts[0] || "overview";
  const q = Object.fromEntries(new URLSearchParams(qs || ""));
  $$("nav a").forEach((a) => a.classList.toggle("on", (a.getAttribute("href").replace("#/", "") || "overview") === name.replace(/^(filament|spool|location|job)$/, "$1s")));
  document.body.className = "r-" + name;
  const on = $("nav a.on"); if (on && on.scrollIntoView) on.scrollIntoView({ block: "nearest", inline: "nearest" });
  const fn = routes[name] || routes.overview;
  try { if (name !== "scan" && camStream) stopScanner(); } catch {}
  if (VERSION.demo && ["log", "ocr", "join"].includes(name)) {   // private pages: a friendly note instead of an error
    app.innerHTML = `<div class="card"><h2 style="margin-top:0">${L("Ikke med i demoen")}</h2><p class="small muted" style="margin:0">${L("Denne side viser private oplysninger (log, andres lager eller håndskrift) og er derfor kun med i den rigtige app.")}</p><div class="row" style="margin-top:var(--sp-2)"><a class="btn pri" href="#/overview">${L("Til forsiden")}</a></div></div>`;
    window.scrollTo(0, 0); return;
  }
  try { await fn(parts.slice(1), q); downTries = 0; } catch (e) {
    if (e.down && downTries < 24) {   // the Pi is swapping to a new version: wait and try again by itself (up to 2 min)
      downTries++; app.innerHTML = `<div class="card">⏳ ${esc(e.message)} ${L("Prøver igen om lidt…")}</div>`;
      const h = location.hash; setTimeout(() => { if (location.hash === h) render(); }, 5000);
    } else { repErr(e.message); app.innerHTML = L`<div class="card"><b>Fejl:</b> ${esc(e.message || L("ukendt fejl"))} · <a href="#" class="replink">✎ Rapportér</a></div>`; }
  }
  window.scrollTo(0, 0);
}
// where "← Back" on the log page goes: the last page that was not the log itself
let BACK_TO = "";
window.addEventListener("hashchange", (ev) => {
  const was = (ev.oldURL || "").split("#")[1] || "";
  if (was && !was.startsWith("/log")) BACK_TO = "#" + was;
  // moving to another page (also with the phone's back button) closes an open dialog, so it does not stay on top of the new page
  const dl = document.getElementById("dlg"); if (dl && dl.open && !dl.dataset.keep) dl.close();
  render();
});
const go = (h) => { if (location.hash === h) render(); else location.hash = h; };

// ------------------------------------------------------------------ scan / lookup
// a spool label from another KOCH Spool app (a friend's K029 is not our K029): say so, and don't open our spool with that number
const foreignMsg = (r) => L`<div class="card"><div class="issue warn">Denne rulle er ikke din – labelen er lavet i en anden KOCH Spool-app (<b>${esc(r.host)}</b>). Din egen rulle med samme K-nummer er ikke åbnet.</div><div class="small" style="margin-top:var(--sp-2)"><a href="${esc(r.url)}" target="_blank" rel="noopener">Åbn i ejerens app ↗</a></div></div>`;
$("#scan").onsubmit = async (e) => {
  e.preventDefault();
  const code = $("#scanIn").value.trim(); if (!code) return;
  try {
    const r = await api("/api/lookup?code=" + encodeURIComponent(code));
    $("#scanIn").value = "";
    if (r.kind === "foreign") dialog(foreignMsg(r));
    else if (r.kind === "spool") go(`#/spool/${r.id}`);
    else if (r.kind === "filament") go(`#/filament/${r.id}`);
    else if (r.kind === "catalog") go(`#/catalog?slug=${encodeURIComponent(r.slug)}&package=${r.package}`);
  } catch { go(/^\d{8,14}$/.test(code.replace(/[\s-]/g, "")) ? `#/scan?code=${encodeURIComponent(code.replace(/[\s-]/g, ""))}` : `#/search?q=${encodeURIComponent(code)}`); $("#scanIn").value = ""; }
};

// ------------------------------------------------------------------ shared bits
let LOCS = null, PRINTERS = null;
async function locs(force) { if (!LOCS || force) LOCS = await api("/api/locations"); return LOCS; }
async function printers(force) { if (!PRINTERS || force) PRINTERS = await api("/api/printers"); return PRINTERS; }
const locOptions = (sel) => L`<option value="">(ingen placering)</option>` + LOCS.map((l) => `<option value="${l.id}" ${+sel === l.id ? "selected" : ""}>${esc(l.label || l.name)}</option>`).join("");

function thumb(f) {
  return f.image ? `<img class="thumb" src="${esc(f.image)}" loading="lazy" alt="">` : `<span class="thumb">${sw(f.color, "lg")}</span>`;
}
function bar(pct, low) { return pct == null ? "" : `<div class="bar ${low ? "low" : ""}"><i style="width:${Math.max(0, Math.min(100, pct))}%"></i></div>`; }
function spoolItem(s) {   // one line: dot · K-number · name · material · place … short bar · grams
  const f = s.filament || {};
  const extra = `${s.status !== "active" ? ` <span class="pill">${s.status === "empty" ? L("tom") : L("arkiveret")}</span>` : ""}${s.loan_to ? L` <span class="pill warn">udlånt til ${esc(s.loan_to)}</span>` : ""}`;
  const tag = s.nfc_state === "factory" || s.nfc_state === "app" ? `<span class="nfcmark" title="${esc(s.nfc_state === "factory" ? L("Har NFC-tag fra fabrikken") : L("Har NFC-tag skrevet af appen"))}">${IC.nfc}</span>` : "";
  return `<a class="item srow1" href="#/spool/${s.id}">${sw(f.color)}<span class="kbox sm">${esc(s.code)}</span>
    <span class="tline"><span class="t">${esc(f.brand)} ${esc(f.name)}</span><span class="smat">${mt(f.type)}</span>${tag}</span>
    <span class="sloc muted small">${esc([s.location, s.slot].filter(Boolean).join(" · "))}${extra}</span>
    <span class="sbar1">${bar(s.pct, s.pct != null && s.pct < 15)}</span><b class="sg">${gr(s.remaining_g)}</b><span class="spct muted small">${s.pct != null ? s.pct + "%" : ""}</span></a>`;
}
// a friend's spool in the spool list: the same row, the K-box with the guest background (DESIGN.md), their blue name tag after the name; not a link (it's theirs)
function friendItem(s) {
  const f = s.filament || {};
  return `<div class="item srow1 friend">${sw(f.color)}<span class="kbox sm guest">${esc(s.code)}</span>
    <span class="tline"><span class="t">${esc(f.brand)} ${esc(f.name)}</span><span class="pill who">${esc(s.who)}</span><span class="smat">${mt(f.type)}</span></span>
    <span class="sloc muted small"></span><span class="sbar1"></span><b class="sg">${gr(s.remaining_g)}</b><span class="spct muted small"></span></div>`;
}
function issues(list) { return (list || []).map((i) => `<div class="issue ${i.level}">${esc(i.text)}</div>`).join(""); }

// ------------------------------------------------------------------ sharing with friends
// Settings → Sharing: share with friends – type a name and an e-mail, they click the link in the mail and say yes, and both see each
// other's stock (one invitation, both ways). The stock itself is on Stock.
function poolMail(inv, me, myEmail) {
  const who = me || "KOCH Spool";
  const subject = `${who} vil dele filamentlager med dig · would like to share filament stock with you`;
  const body = `Hej ${inv.name}

${who} vil gerne dele filamentlager med dig i KOCH Spool Tracker – så ser vi begge, hvad den anden har (filament og mængde, aldrig priser).

Klik her, og tryk "Ja, del" i din egen app:
${inv.link}

Linket virker én gang, i 7 dage. Har du ikke KOCH Spool Tracker endnu? Den er gratis og kører på din egen Raspberry Pi eller NAS:
https://koch-engineering.github.io/koch-spool/docs/install/

Venlig hilsen
${who}

— English —

Hi ${inv.name}

${who} would like to share filament stock with you in KOCH Spool Tracker – then we both see what the other has (filament and amount, never prices).

Click the link above and press "Yes, share" in your own app. It works once, for 7 days.

Best regards
${who}`;
  return `mailto:${encodeURIComponent(inv.email || "")}?${myEmail ? `cc=${encodeURIComponent(myEmail)}&` : ""}subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
}
// the same invitation as a ready mail in Gmail or Outlook on the web – no mail program, no set-up: you only press Send
function inviteText(inv, me) { const m = poolMail(inv, me, ""); const q = new URLSearchParams(m.split("?")[1]); return { to: inv.email || "", subject: q.get("subject") || "", body: q.get("body") || "" }; }
function webMail(via, inv, me) {
  const t = inviteText(inv, me);
  if (via === "outlook") return `https://outlook.live.com/mail/0/deeplink/compose?${new URLSearchParams({ to: t.to, subject: t.subject, body: t.body })}`;
  return `https://mail.google.com/mail/?${new URLSearchParams({ view: "cm", fs: "1", to: t.to, su: t.subject, body: t.body })}`;
}
const mailVia = () => lsGet("mailVia") || "gmail";
async function sharingSetup(root) {
  if (!root) return;
  const paint = () => sharingSetup(root);
  const [me, pool, sm] = await Promise.all([api("/api/me"), api("/api/pool").catch(() => null), api("/api/smtp").catch(() => ({}))]);
  const d = { me: me.name, me_email: me.email, me_label: me.label_name || "" };
  const recent = (t) => t && Date.now() / 1000 - t < 3 * 3600;   // members send every 15 minutes – 3 hours of silence means something is wrong
  const member = pool && pool.member;
  const people = pool && pool.host ? pool.members : [];
  root.innerHTML = L`<h2>Del med andre</h2>
    <p class="small muted" style="margin-top:0">Skriv navn og e-mail på en, der også har KOCH Spool Tracker. Personen klikker på linket i mailen og trykker »Ja, del« – så ser I begge hinandens lager under Lagerstatus. Delt: filament (brand, navn, materiale, farve) og gram – og hvis du vælger det, antal ruller og placering. Aldrig priser. Den anden behøver hverken åbne porte eller Cloudflare.</p>
    <div class="card"><div class="row" style="gap:.8rem;align-items:flex-start">
      <div style="flex:2;min-width:14rem"><label class="f" style="margin:0">Mit navn, som de andre ser<input id="tMe" value="${esc(d.me)}" autocomplete="off" data-lpignore="true" data-1p-ignore data-bwignore></label><div class="small muted" style="margin-top:var(--sp-1)">Ses af dem, du deler med</div></div>
      <div style="flex:1;min-width:9rem"><label class="f" style="margin:0">Navn på labels<input id="tMeLbl" value="${esc(d.me_label)}" maxlength="24" autocomplete="off" data-lpignore="true" data-1p-ignore data-bwignore></label><div class="small muted" style="margin-top:var(--sp-1)">Kort · tomt = ingen strimmel</div></div></div>
      <label class="f" style="margin:var(--sp-2) 0 0">Min e-mail (får en kopi af hver invitation)<input id="tMeMail" type="email" value="${esc(d.me_email)}" autocomplete="off" data-lpignore="true" data-1p-ignore data-bwignore></label>
      <div class="row small" style="gap:1rem;margin-top:var(--sp-2)"><label class="row" style="gap:.3rem"><input type="checkbox" id="pCnt" ${!pool || pool.counts ? "checked" : ""}>Del antal ruller</label><label class="row" style="gap:.3rem"><input type="checkbox" id="pLoc" ${pool && pool.locations ? "checked" : ""}>Del placering</label><label class="row" style="gap:.3rem"><input type="checkbox" id="pRolls" ${!pool || pool.rolls ? "checked" : ""}>Del K-numre (hver rulle og dens gram)</label></div></div>
    ${member ? L`<div class="card"><div class="row sp"><div><b>${esc(pool.joined_title || L("Delingen"))}</b> ${pool.last_ok && !pool.last_err ? stPill(true, L`I deler · opdateret ${dt(pool.last_ok)}`) : stPill(false, L("deler ikke lige nu"))} <a class="small" href="#/stock?who=all">${L("Se lageret →")}</a></div><button class="sm" id="pLeave">Stop delingen</button></div>
      ${pool.last_err ? `<div class="small" style="color:var(--err);margin-top:var(--sp-1)">${esc(LS(pool.last_err))}</div>` : ""}</div>`
    : L`<div class="card"><form id="pInvF" class="row" style="gap:.8rem;align-items:flex-end"><label class="f" style="flex:1;min-width:9rem;margin:0">Navn<input name="name" required placeholder="${esc(L("fx Kim"))}" autocomplete="off" data-lpignore="true" data-1p-ignore data-bwignore></label>
      <label class="f" style="flex:2;min-width:14rem;margin:0">E-mail<input name="email" type="email" placeholder="${esc(L("navn@eksempel.dk"))}" autocomplete="off" data-lpignore="true" data-1p-ignore data-bwignore></label>
      <button class="pri">✉️ Send invitation</button></form><div id="pNew"></div></div>
    ${people.map((m) => `<div class="card row sp"><div style="min-width:0"><div class="row" style="gap:.4rem;align-items:center;flex-wrap:wrap"><b>${esc(m.name)}</b> ${recent(m.seen) ? stPill(true, L`I deler · opdateret ${dt(m.seen)}`) : stPill(false, m.seen ? L`ikke hørt fra siden ${dt(m.seen)}` : L("har ikke delt endnu"))} ${m.seen ? `<a class="small" href="#/stock?who=m${m.id}">${L`Se ${esc(m.name)}s lager →`}</a>` : ""}</div>${m.email ? `<div class="small muted pmail">${esc(m.email)}</div>` : ""}</div><div class="row" style="gap:.3rem;flex-wrap:nowrap"><button class="sm" data-pedit="${m.id}">${L("✎ Ret")}</button><button class="sm" data-pdel="${m.id}" title="${esc(L("Stop delingen med personen"))}">✕</button></div></div>`).join("")}
    ${(pool?.invites || []).map((i) => `<div class="card row sp"><div><b>${esc(i.name || "–")}</b> ${i.sent ? stPill(true, L`mail sendt ${dt(i.sent)}`) : ""} <span class="small muted">${L`inviteret ${dt(i.created)}${i.email ? " · " + esc(i.email) : ""} · venter på ja`}</span></div><div class="row" style="gap:.3rem">${i.email && sm.ready ? `<button class="sm" data-psend="${esc(i.code)}">${i.sent ? L("✉️ Send igen") : L("✉️ Send mail")}</button>` : i.email ? `<a class="btn sm pri" target="_blank" rel="noopener" data-via="${mailVia()}" href="${esc(webMail(mailVia(), i, d.me))}">${mailVia() === "outlook" ? L("✉️ Send med Outlook") : L("✉️ Send med Gmail")}</a><a href="#" class="small" data-swvia="1" title="${esc(L("Skift mellem Gmail og Outlook"))}">${mailVia() === "outlook" ? "Gmail?" : "Outlook?"}</a>` : ""}<button class="sm" data-ptext="${esc(i.code)}" title="${esc(L("Kopierer hele invitationen som tekst – sæt den ind i en mail, sms eller Messenger"))}">${L("📋 Kopiér invitation")}</button>${navigator.share ? `<button class="sm" data-pshare="${esc(i.code)}">${L("Del…")}</button>` : ""}<button class="sm" data-pidel="${esc(i.code)}" title="${esc(L("Slet invitationen"))}">✕</button></div></div>`).join("")}`}
    <div class="card" id="smCard"><div class="row sp"><div><b>${L("Afsendermail")}</b> ${sm.ready ? stPill(true, L`sender fra ${sm.from}`) : sm.broken ? stPill(false, L("sat forkert op – bruges ikke")) + ` <button type="button" class="sm" id="smDrop">${L("Fjern afsendermail")}</button>` : `<span class="small muted">${L("valgfri – uden den åbner invitationen færdigskrevet i Gmail eller Outlook")}</span>`}</div>${sm.ready ? `<div class="row" style="gap:.3rem;flex-wrap:nowrap"><button type="button" class="sm" id="smTest">${L("Send testmail til mig")}</button><button type="button" class="sm" id="smEdit">${L("Ret")}</button></div>` : ""}</div>${sm.ready ? `<div class="small" id="smMsg2"></div>` : ""}
      ${sm.ready ? "" : `<button type="button" class="sm" id="smOpen" style="margin-top:var(--sp-1)">${sm.broken ? L("Ret …") : L("Sæt op, så appen sender selv …")}</button>`}<form id="smF" class="form" style="margin-top:var(--sp-2)" hidden><p class="small muted full" style="margin:0">${L("Så sender appen selv invitationerne fra din egen mail – uden mailprogram. Adgangskoden bliver på serveren og vises aldrig igen.")}</p>
        <div class="row small full" style="gap:.4rem">${L("Din mail:")} <div class="tabs seg" id="smPre">${[["gmail", "Gmail", "smtp.gmail.com", 587], ["outlook", "Outlook / Hotmail", "smtp-mail.outlook.com", 587], ["simply", "Simply.com", "smtp.simply.com", 587], ["icloud", "iCloud", "smtp.mail.me.com", 587], ["other", L("Anden"), "", 587]].map(([k, n, h, pt]) => `<a href="#" data-smpre="${k}|${h}|${pt}" class="${(sm.host || "smtp.gmail.com") === h || (k === "other" && sm.host && !/gmail|outlook|simply|mail\.me/.test(sm.host)) ? "on" : ""}">${n}</a>`).join("")}</div></div>
        <div class="row full" id="smSrv" style="gap:.8rem" ${sm.host && !/gmail|outlook|simply|mail\.me/.test(sm.host) ? "" : "hidden"}><label class="f" style="flex:1;margin:0">${L("Mailserver (SMTP)")}<input name="smtp_server" type="search" value="${esc(sm.broken && /@/.test(sm.host || "") ? "" : sm.host || "smtp.gmail.com")}" autocomplete="off" autocapitalize="off" spellcheck="false" data-lpignore="true" data-1p-ignore data-bwignore data-form-type="other"></label>
          <label class="f" style="max-width:7rem;margin:0">${L("Port")}<input name="port" value="${esc(sm.port || 587)}" inputmode="numeric" autocomplete="off" data-lpignore="true" data-1p-ignore data-bwignore></label></div>
        <label class="f">${L("Din e-mail")}<input name="user" type="email" value="${esc(sm.user || d.me_email || "")}" autocomplete="username"></label>
        <label class="f">${L("Mailens adgangskode")}<input name="pass" type="password" autocomplete="new-password" placeholder="${esc(sm.pass_set ? L("gemt – skriv en ny for at skifte") : "")}"></label>
        <div class="small muted full" id="smHint"></div>
        <div class="row full"><button class="pri">${L("Gem og send testmail")}</button>${sm.pass_set ? `<button type="button" class="del" id="smClr">${L("Fjern adgangskoden")}</button>` : ""}</div>
        <div class="small full" id="smMsg"></div></form>
</div>
    `;
  $("#tMe").onchange = (e) => run(() => put("/api/me", { name: e.target.value }), L("Gemt"));
  $("#tMeLbl").onchange = (e) => run(() => put("/api/me", { label_name: e.target.value }), L("Gemt"));
  $("#tMeMail").onchange = async (e) => { await run(() => put("/api/me", { email: e.target.value }), L("Gemt")); paint(); };
  $("#pCnt").onchange = (e) => run(() => put("/api/pool", { counts: e.target.checked }), L("Gemt"));
  $("#pLoc").onchange = (e) => run(() => put("/api/pool", { locations: e.target.checked }), L("Gemt"));
  $("#pRolls").onchange = (e) => run(() => put("/api/pool", { rolls: e.target.checked }), L("Gemt"));
  const f = $("#pInvF");
  if (f) f.onsubmit = async (e) => {
    e.preventDefault();
    if (!$("#tMe").value.trim()) { toast(L("Skriv først dit eget navn – det er det, den anden ser"), true); $("#tMe").focus(); return; }
    const tab = !sm.ready && f.email.value.trim() ? window.open("about:blank", "_blank") : null;   // opened now, filled when the invitation exists
    let r; try { r = await run(() => post("/api/pool/invite", { name: f.name.value, email: f.email.value })); } catch { if (tab) tab.close(); return; }
    if (tab) { tab.location.href = webMail(mailVia(), r, $("#tMe").value.trim()); }
    // the mail program opens with everything filled in; the app can't see it being sent
    await paint();
    if (r.sent) toast(L`Invitationen er sendt til ${r.email}`);
    else if (r.send_error) toast(L`Kunne ikke sende mailen: ${LS(r.send_error)}`, true);
    else toast(tab ? (mailVia() === "outlook" ? L("Mailen er klar i Outlook i en ny fane – tryk Send") : L("Mailen er klar i Gmail i en ny fane – tryk Send")) : L("Invitationen er lavet – tryk »Kopiér invitation«, og send den"));
  };
  const lv = $("#pLeave");
  if (lv) lv.onclick = async () => { if (await confirmDlg(L("Stop delingen? I ser ikke længere hinandens lager – en ny invitation sætter det op igen."), L("Ja, stop"))) { await run(() => del("/api/pool/connect"), L("Gemt")); paint(); } };
  // how you see a person: the name in your lists and the e-mail the invitation went to (only in your own app)
  $$("[data-pedit]", root).forEach((b) => (b.onclick = () => { const m = people.find((x) => x.id === +b.dataset.pedit); if (!m) return;
    dialog(L`<h2>Ret ${esc(m.name)}</h2><label class="f">Navn, som du ser personen<input name="name" value="${esc(m.name)}" maxlength="60" autocomplete="off" data-lpignore="true" data-1p-ignore data-bwignore></label>
      <label class="f">E-mail<input name="email" type="email" value="${esc(m.email || "")}" maxlength="120" autocomplete="off" data-lpignore="true" data-1p-ignore data-bwignore></label>
      <div class="small muted" style="margin-top:var(--sp-1)">Navnet står i dine lister og på Lager. ${esc(m.name)} ser det ikke.</div>
      <div class="row" style="margin-top:var(--sp-3)"><button class="pri">Gem</button></div>`, async (f) => {
        try { await put(`/api/pool/member/${m.id}`, { name: f.name.value, email: f.email.value }); } catch (e) { toast(LS(e.message), true); return false; }
        toast(L("Gemt")); paint(); }); }));
  $$("[data-pdel]", root).forEach((b) => (b.onclick = async () => { if (await confirmDlg(L("Stop delingen med personen? I ser ikke længere hinandens lager."), L("Ja, stop"))) { await run(() => del(`/api/pool/member/${b.dataset.pdel}`), L("Gemt")); paint(); } }));
  $$("[data-pidel]", root).forEach((b) => (b.onclick = async () => { await run(() => del(`/api/pool/invite/${b.dataset.pidel}`), L("Slettet")); paint(); }));
  $$("[data-pcopy]", root).forEach((b) => (b.onclick = () => copyText(b.dataset.pcopy)));
  $$("[data-swvia]", root).forEach((a) => (a.onclick = (e) => { e.preventDefault(); lsSet("mailVia", mailVia() === "outlook" ? "gmail" : "outlook"); paint(); }));
  $$("[data-ptext]", root).forEach((b) => (b.onclick = () => { const i = pool.invites.find((x) => x.code === b.dataset.ptext), t = inviteText(i, d.me); copyText(`${t.subject}\n\n${t.body}`); }));
  $$("[data-psend]", root).forEach((b) => (b.onclick = async () => { b.disabled = true; try { await run(() => post(`/api/pool/invite/${b.dataset.psend}/send`), L("Mailen er sendt")); } catch {} paint(); }));
  $$("[data-pshare]", root).forEach((b) => (b.onclick = async () => {
    const i = pool.invites.find((x) => x.code === b.dataset.pshare);
    try { await navigator.share({ title: L("KOCH Spool – del filamentlager"), text: L`${d.me || "KOCH Spool"} vil dele filamentlager med dig – klik på linket, og tryk »Ja, del« i din egen app:`, url: i.link }); } catch {}
  }));
  // sender mail: saved, then a test mail to yourself at once – so you know it works before an invitation depends on it
  const smF = $("#smF");
  if ($("#smEdit")) $("#smEdit").onclick = () => { smF.hidden = false; $("#smEdit").hidden = true; smF.smtp_server.focus(); };
  const smHint = (k) => { const el = $("#smHint"); if (el) el.innerHTML = k === "gmail" ? esc(L("Gmail: brug en app-adgangskode (16 bogstaver, mellemrummene er ligegyldige) – lav den her:")) + ' <a href="https://myaccount.google.com/apppasswords" target="_blank" rel="noopener">myaccount.google.com/apppasswords</a>' : k === "outlook" ? esc(L("Outlook / Hotmail: med totrinsbekræftelse skal du bruge en app-adgangskode – lav den her:")) + ' <a href="https://account.live.com/proofs/AppPassword" target="_blank" rel="noopener">account.live.com/proofs/AppPassword</a>'
      : k === "icloud" ? esc(L("iCloud: brug en app-specifik adgangskode – lav den under Log ind og sikkerhed her:")) + ' <a href="https://account.apple.com" target="_blank" rel="noopener">account.apple.com</a>'
      : k === "simply" ? esc(L("Simply.com: brug mailkontoens egen adgangskode – den kan nulstilles i mailadministrationen:")) + ' <a href="https://www.simply.com/dk/controlpanel/" target="_blank" rel="noopener">simply.com/controlpanel</a>' : k === "other" ? L("Skriv din udbyders SMTP-server og port (søg efter »SMTP« hos udbyderen).") : ""; };
  $$("[data-smpre]", root).forEach((b) => (b.onclick = (e) => { e.preventDefault(); const [k, h, pt] = b.dataset.smpre.split("|"); $$("[data-smpre]", root).forEach((x) => x.classList.toggle("on", x === b));
    $("#smSrv").hidden = k !== "other"; if (k !== "other") { smF.smtp_server.value = h; smF.port.value = pt; } else { smF.smtp_server.value = ""; smF.smtp_server.focus(); } smHint(k); }));
  smHint((($("#smPre .on") || {}).dataset?.smpre || "gmail").split("|")[0]);
  if ($("#smDrop")) $("#smDrop").onclick = async () => { await run(() => put("/api/smtp", { clear_all: true }), L("Fjernet")); paint(); };
  if ($("#smOpen")) $("#smOpen").onclick = () => { smF.hidden = false; $("#smOpen").hidden = true; smF.smtp_server.focus(); };
  if (smF) smF.onsubmit = async (e) => {
    e.preventDefault();
    const msg = $("#smMsg"); msg.innerHTML = L("Gemmer og sender testmail …");
    try { await put("/api/smtp", { host: smF.smtp_server.value, port: smF.port.value, user: smF.user.value, from: "", ...(smF.pass.value ? { pass: smF.pass.value } : {}) }); }
    catch (er) { msg.innerHTML = stPill(false, L("ikke gemt")) + ` <span style="color:var(--err)">${esc(LS(er.message))}</span>`; return; }
    smF.pass.value = ""; smF.pass.placeholder = L("gemt – skriv en ny for at skifte");
    try {
      const t = await post("/api/smtp/test");
      msg.innerHTML = stPill(true, L`testmail sendt til ${t.to}`) + " " + L("– tjek din indbakke");
      setTimeout(paint, 2500);
    } catch (er) { msg.innerHTML = stPill(true, L("gemt")) + " " + stPill(false, L("testmailen virker ikke")) + ` <span style="color:var(--err)">${esc(LS(er.message))}</span>`; }
  };
  if ($("#smClr")) $("#smClr").onclick = async () => { await run(() => put("/api/smtp", { clear_pass: true }), L("Fjernet")); paint(); };
  if ($("#smTest")) $("#smTest").onclick = async () => {
    const m2 = $("#smMsg2"); m2.textContent = L("Sender …");
    try { const t = await post("/api/smtp/test"); m2.innerHTML = stPill(true, L`testmail sendt til ${t.to}`); } catch (er) { m2.innerHTML = stPill(false, L("virker ikke")) + ` <span style="color:var(--err)">${esc(LS(er.message))}</span>`; }
  };
}

// the receiver clicked "Open my app and share" on the invitation page: say who is inviting, and share with one tap
route("join", async (_, q) => {
  const link = q.i || "";
  app.innerHTML = `<div class="card" style="max-width:34rem;margin:var(--sp-4) auto"><div class="small muted">…</div></div>`;
  const box = $("#app .card");
  let p; try { p = await post("/api/pool/peek", { link }); } catch (e) { box.innerHTML = `${stPill(false, L("invitationen kan ikke læses"))}<p class="small">${esc(LS(e.message))}</p>`; return; }
  if (!p.ok) { box.innerHTML = L`<h2 style="margin-top:0">Invitationen virker ikke længere</h2><p class="small muted">Den er brugt, slettet eller over 7 dage gammel. Bed om en ny.</p><a class="btn" href="#/stock?who=all">Se lageret →</a>`; return; }
  box.innerHTML = L`<h2 style="margin-top:0">Del filamentlager med ${esc(p.from)}?</h2>
    <p class="small muted">I kommer begge til at se hinandens lager under Lagerstatus – filament og mængde, aldrig priser. Din app ringer selv ud til ${esc(p.from)}s app; du behøver ingen åbne porte.</p>
    ${p.busy ? L`<p class="small" style="color:var(--err)">Din app deler allerede via en anden – ja her stopper den deling.</p>` : ""}
    <label class="f" style="margin:var(--sp-2) 0">Dit navn, som ${esc(p.from)} ser<input id="jMe" value="${esc(p.me)}" autocomplete="off" data-lpignore="true" data-1p-ignore data-bwignore></label>
    <div class="row"><button class="pri" id="jYes">Ja, del</button><a class="btn" href="#/">Nej tak</a></div>`;
  $("#jYes").onclick = async () => {
    const me = $("#jMe").value.trim(); if (!me) { $("#jMe").focus(); return; }
    try {
      if (p.busy) await del("/api/pool/connect");
      await run(() => post("/api/pool/connect", { link, name: me }), L`Du deler nu med ${p.from}`);
      go("#/stock?who=all");
    } catch {}
  };
});

// ------------------------------------------------------------------ material combinations: one page – look up what goes with what,
// and (folded away below) the rules themselves, for those who want to adjust them
const PAIR_FAM = (t) => (String(t || "").toUpperCase().match(/^(PLA|PETG|PCTG|ABS|ASA|PC|PA|TPU|TPE|PVA|BVOH|HIPS|PP|PVB|PEEK|PEI|PEKK)/) || [String(t || "").toUpperCase()])[0];
route("pairs", async (_, q) => {
  const REL = { bonds: L("Hæfter godt"), weak: L("Hæfter dårligt / slip-lag"), soluble: L("Opløselig støtte"), avoid: L("Bør ikke kombineres") };
  const [pairs, st] = await Promise.all([api("/api/pairs"), api("/api/stock").catch(() => ({ items: [] }))]);
  const mats = [...new Set([...pairs.flatMap((p) => [PAIR_FAM(p.type_a), PAIR_FAM(p.type_b)]), ...(st.items || []).filter((i) => i.spools).map((i) => PAIR_FAM(i.type))])].filter(Boolean).sort();
  const pick = PAIR_FAM(q.type || lsGet("pairType") || (st.items || []).find((i) => i.spools)?.type || mats[0] || "PLA");
  app.innerHTML = L`<div class="row sp"><h1>🧩 Materialekombinationer</h1></div>
    <div class="card"><label class="f" style="max-width:20rem;margin:0">Det, du printer i<select id="pfT">${mats.map((m) => `<option ${m === pick ? "selected" : ""}>${esc(m)}</option>`).join("")}</select></label>
      <div id="pfRes" style="margin-top:var(--sp-2)"></div></div>
    <details class="card" id="prRules"${q.edit ? " open" : ""}><summary><b>Ret reglerne</b> <span class="small muted">${L`${pairs.length} materialepar – generelle tommelfingerregler, ret dem efter din erfaring`}</span></summary>
      <div class="pairs" style="margin-top:var(--sp-2)"><table><tr><th class="sortable" data-psort="mat">Materialer</th><th class="sortable" data-psort="rel">Forhold</th><th>Note</th><th></th></tr>${pairs.map((p) => L`<tr data-mat="${esc(p.type_a + " " + p.type_b)}" data-rel="${esc(p.relation)}"><td class="pm"><b>${esc(p.type_a)}</b> + <b>${esc(p.type_b)}</b></td><td><span class="rel rel-${esc(p.relation)}">${esc(REL[p.relation])}</span></td><td class="pn">${esc(p.note)}</td><td class="pb"><button class="sm" data-epr="${p.id}">Ret</button><button class="sm del" data-dpr="${p.id}">✕</button></td></tr>`).join("")}</table></div>
      <div class="row" style="margin-top:var(--sp-2)"><button id="addPr">+ Materialepar</button></div></details>`;
  const show = async () => {
    const t = $("#pfT").value; lsSet("pairType", t);
    const r = await api(`/api/pairs/for?type=${encodeURIComponent(t)}`);
    const have = (x) => x.stock ? stPill(true, L`du har ${gr(x.stock.grams)} · ${x.stock.spools} ruller`) : `<span class="small muted">${L("ikke på lager")}</span>`;
    const block = (title, list, empty) => `<h3 style="margin:.6rem 0 .3rem">${title}</h3>` + (list.length ? `<div class="list">${list.map((x) => `<div class="item row sp" style="padding:.35rem .6rem"><div><b>${mt(x.type)}</b> <span class="small muted">${esc(REL[x.relation] || "")}</span><div class="small">${esc(x.note || "")}</div></div>${have(x)}</div>`).join("")}</div>` : `<div class="small muted">${empty}</div>`);
    $("#pfRes").innerHTML = block(L("Støtte og slip-lag (hæfter ikke / opløses)"), r.support, L("Ingen kendte – tilføj et materialepar under »Ret reglerne«."))
      + block(L("Hæfter godt (til dele, der skal sidde sammen)"), r.bonds, L("Ingen kendte."))
      + (r.avoid.length ? block(L("Bør ikke kombineres"), r.avoid, "") : "");
  };
  $("#pfT").onchange = show;
  show();
  // the rules: sort by materials or by relation (most useful first); click again to reverse; remembered
  const RELORD = { bonds: 0, soluble: 1, weak: 2, avoid: 3 };
  const sortPairs = (key, dir) => {
    const tb = $(".pairs tbody") || $(".pairs table"); if (!tb) return;
    const rows = [...tb.querySelectorAll("tr[data-mat]")];
    rows.sort((a, b) => dir * (key === "rel" ? (RELORD[a.dataset.rel] ?? 9) - (RELORD[b.dataset.rel] ?? 9) || a.dataset.mat.localeCompare(b.dataset.mat) : a.dataset.mat.localeCompare(b.dataset.mat)));
    rows.forEach((r) => tb.appendChild(r));
    $$("[data-psort]").forEach((th) => { th.dataset.dir = th.dataset.psort === key ? (dir > 0 ? "asc" : "desc") : ""; });
    lsSet("pairSort", key + ":" + dir);
  };
  $$("[data-psort]").forEach((th) => (th.onclick = () => sortPairs(th.dataset.psort, th.dataset.dir === "asc" ? -1 : 1)));
  { const [k, d] = (lsGet("pairSort") || "mat:1").split(":"); sortPairs(k, +d || 1); }
  const again = () => go("#/pairs?edit=1");
  const editPr = (p) => {
    p = p || { relation: "bonds" };
    dialog(L`<h2>Materialepar</h2><div class="form"><label class="f">Materiale A<input name="a" required value="${esc(p.type_a || "")}" placeholder="fx PLA"></label><label class="f">Materiale B<input name="b" required value="${esc(p.type_b || "")}" placeholder="fx PETG"></label>
      <label class="f full">Forhold<select name="rel">${Object.entries(REL).map(([k, v]) => `<option value="${k}" ${p.relation === k ? "selected" : ""}>${v}</option>`).join("")}</select></label>
      <label class="f full">Note<input name="note" value="${esc(p.note || "")}"></label></div><div class="row" style="margin-top:var(--sp-3)"><button class="pri">Gem</button></div>`,
    async (f) => { const b = { type_a: f.a.value, type_b: f.b.value, relation: f.rel.value, note: f.note.value }; await run(() => (p.id ? put(`/api/pairs/${p.id}`, b) : post("/api/pairs", b)), L("Gemt")); again(); });
  };
  $$("[data-epr]").forEach((b) => (b.onclick = () => editPr(pairs.find((p) => p.id === +b.dataset.epr))));
  $$("[data-dpr]").forEach((b) => (b.onclick = async () => { await run(() => del(`/api/pairs/${b.dataset.dpr}`)); again(); }));
  $("#addPr").onclick = () => editPr(null);
});
document.addEventListener("click", (e) => { const b = e.target.closest("[data-pfind]"); if (b) { e.preventDefault(); go("#/pairs" + (b.dataset.pfind ? "?type=" + encodeURIComponent(b.dataset.pfind) : "")); } });

// ------------------------------------------------------------------ print results: learn from your own prints
const ISSUE_NAMES = { stringing: L("Tråde (stringing)"), warping: L("Slår sig / løfter sig"), adhesion: L("Dårlig hæftning til pladen"), layer_shift: L("Lagforskydning"),
  under_extrusion: L("For lidt materiale"), over_extrusion: L("For meget materiale"), rough_surface: L("Ru overflade"), supports: L("Støtte svær at fjerne"),
  blobs: L("Klatter / bumser"), weak_layers: L("Svage lag (knækker)"), failed: L("Fejlede helt") };
function settingsLine(st) {
  st = st || {};
  return [st.nozzle_temp != null && L`Dyse ${st.nozzle_temp} °C`, st.bed_temp != null && L`Plade ${st.bed_temp} °C`, st.layer_height != null && L`Lag ${st.layer_height} mm`,
    st.nozzle_d != null && L`${st.nozzle_d} mm dyse`, st.infill_pct != null && L`Fyld ${st.infill_pct} %`, st.supports && L("med støtte"), st.brim_mm ? L`brim ${st.brim_mm} mm` : ""]
    .filter(Boolean).join(" · ") || L("Ingen indstillinger i filen");
}
function runCard(r) {
  const fil = (r.spools || []).map((x) => `${x.tool > 1 || (r.spools || []).length > 1 ? "T" + x.tool + " " : ""}${x.code ? `<a href="#/spool/${x.spool_id}">${kcode(x.code, "sm")}</a> ` : ""}<a href="#/filament/${x.filament_id}">${esc(x.brand)} ${esc(x.name)}</a>`).join(", ");
  return L`<div class="card run ${r.rating === 1 ? "good" : r.rating === -1 ? "bad" : ""}"><div class="row sp" style="align-items:flex-start">
    <div class="grow"><b>${esc(r.file || "Print")}</b> <span class="muted small">${esc(r.printer || "")} · ${dt(r.ts)}${r.state === "stopped" ? L` · stoppet ved ${Math.round(r.progress || 0)} %` : ""}</span>
      <div class="small">${fil || L`<span class="muted">Ingen rulle var sat i printeren</span>`}</div>
      <div class="small muted">${settingsLine(r.settings)}</div>
      ${(r.issues || []).length ? `<div class="small" style="margin-top:var(--sp-1)">${r.issues.map((i) => `<span class="pill warn">${esc(ISSUE_NAMES[i] || i)}</span>`).join(" ")}</div>` : ""}
      ${r.note ? `<div class="small" style="margin-top:var(--sp-1)">${esc(r.note)}</div>` : ""}</div>
    ${r.photo_src ? `<a href="${esc(r.photo_src)}" target="_blank"><img class="thumb" src="${esc(r.photo_src)}" alt=""></a>` : ""}
    <div class="row" style="flex:none">${r.rating ? `<span style="font-size:1.4rem">${r.rating > 0 ? "👍" : "👎"}</span>` : L`<button class="sm" data-rq="${r.id}" data-v="1">👍</button><button class="sm" data-rq="${r.id}" data-v="-1">👎</button>`}
      <button class="sm" data-redit="${r.id}">Ret</button>${r.rating ? (r.shared ? L`<button class="sm" data-share="${r.id}" title="Allerede delt – del igen">✓ Delt</button>` : L`<button class="sm" data-share="${r.id}" title="Del indstillinger og resultat anonymt med andre (åbent data på GitHub)">🌍 Del</button>`) : ""}</div></div></div>`;
}
function hookRuns(list, done) {
  $$("[data-rq]").forEach((b) => (b.onclick = () => quickRate(+b.dataset.rq, +b.dataset.v, done)));
  $$("[data-redit]").forEach((b) => (b.onclick = () => rateDialog(list.find((r) => r.id === +b.dataset.redit), done)));
  $$("[data-share]").forEach((b) => (b.onclick = () => shareRun(+b.dataset.share, done)));
}
async function quickRate(id, v, done) {
  const r = await run(() => put(`/api/runs/${id}`, { rating: v }), v > 0 ? L("Tak – gemt som godt print") : null);
  if (v < 0) rateDialog(r, done); else if (done) done();
}
function rateDialog(r, done) {
  const st = r.settings || {};
  const num = (k, label) => `<label class="f">${label}<input name="${k}" inputmode="decimal" value="${st[k] ?? ""}"></label>`;
  dialog(L`<h2>Hvordan blev printet?</h2><p class="small muted">${esc(r.file || "")}</p>
    <div class="row"><label class="row small"><input type="radio" name="rating" value="1" ${r.rating === 1 ? "checked" : ""}> 👍 Godt</label>
      <label class="row small"><input type="radio" name="rating" value="-1" ${r.rating === -1 ? "checked" : ""}> 👎 Dårligt</label>
      <label class="row small"><input type="radio" name="rating" value="0" ${!r.rating ? "checked" : ""}> Ikke bedømt</label></div>
    <h3>Hvad gik galt?</h3><div class="row" style="flex-wrap:wrap;gap:.3rem">${Object.entries(ISSUE_NAMES).map(([k, n]) => `<label class="chip"><input type="checkbox" name="iss" value="${k}" ${(r.issues || []).includes(k) ? "checked" : ""}> ${esc(n)}</label>`).join("")}</div>
    <h3>Indstillinger</h3><p class="small muted">Læst fra print-filen. Ret dem, hvis du ændrede noget på printeren undervejs.</p>
    <div class="form">${num("nozzle_temp", L("Dyse °C"))}${num("bed_temp", L("Plade °C"))}${num("layer_height", L("Lagtykkelse (mm)"))}${num("nozzle_d", L("Dyse (mm)"))}${num("infill_pct", L("Fyld (%)"))}${num("speed_pct", L("Hastighed (%)"))}${num("fan_pct", L("Køling (%)"))}</div>
    <label class="f full">Note<input name="note" value="${esc(r.note || "")}" placeholder="fx tørret 4 t før print"></label>
    <label class="f full">Foto af printet<input name="photo" type="file" accept="image/*" capture="environment"></label>
    <div class="row" style="margin-top:var(--sp-3)"><button class="pri">Gem</button><button type="button" class="del" id="rDel">Slet</button></div>`,
  async (f) => {
    const b = { rating: +([...f.querySelectorAll("[name=rating]")].find((x) => x.checked) || {}).value || 0, issues: $$("[name=iss]", f).filter((x) => x.checked).map((x) => x.value), note: f.note.value,
      settings: Object.fromEntries(["nozzle_temp", "bed_temp", "layer_height", "nozzle_d", "infill_pct", "speed_pct", "fan_pct"].map((k) => [k, f[k].value])) };
    await run(() => put(`/api/runs/${r.id}`, b), L("Gemt"));
    if (f.photo.files[0]) { const fd = new FormData(); fd.append("file", f.photo.files[0]); await run(() => api(`/api/runs/${r.id}/photo`, { method: "POST", body: fd })); }
    if (done) done();
  });
  $("#rDel").onclick = async () => { if (await confirmDlg(L("Slet dette print-resultat? Forbruget på rullerne ændres ikke."))) { await run(() => del(`/api/runs/${r.id}`), L("Slettet")); $("#dlg").close(); if (done) done(); } };
}
async function shareRun(id, done) {
  const w = window.open("about:blank", "_blank");     // open now, so the browser doesn't block it as a pop-up
  try {
    const s = await api(`/api/runs/${id}/share`);
    const rec = s.record, st = rec.settings;
    if (w) w.close();
    dialog(L`<h2>Del printet med andre</h2>
      <p class="small">Indstillingerne og resultatet deles anonymt som åbent data (CC0) i <a href="https://github.com/KOCH-Engineering/koch-spool-profiles" target="_blank" rel="noopener">koch-spool-profiles</a> på GitHub, så andre med samme filament og printer kan lære af det.</p>
      <div class="card small"><b>${esc(rec.filament.brand)} ${esc(rec.filament.name)}</b> (${mt(rec.filament.type)}) · ${esc(rec.printer.model)} · ${rec.printer.nozzle_d} mm<br>${settingsLine(st)}<br>${rec.result.rating > 0 ? L("👍 Godt") : L("👎 Dårligt")}${rec.result.issues.length ? " · " + rec.result.issues.map((i) => esc(ISSUE_NAMES[i] || i)).join(", ") : ""}</div>
      <p class="small muted">Deles ikke: filnavn, foto, note, dine K-numre og serverens adresse. Det kræver en GitHub-konto: GitHub åbner en udfyldt formular – tryk <b>Submit</b> dér.</p>
      <div class="row" style="margin-top:var(--sp-3)"><a class="btn pri" href="${esc(s.url)}" target="_blank" rel="noopener" id="shGo">Åbn på GitHub</a><button type="button" data-close>Fortryd</button></div>`, null);
    $("#shGo").onclick = () => setTimeout(() => { $("#dlg").close(); if (done) done(); }, 300);
  } catch (e) { if (w) w.close(); toast(e.message, true); }
}
function communityBlock(c) {
  if (!c || c.off) return "";
  const gs = c.groups || [];
  const sure = gs.filter((g) => g.worked && Object.keys(g.worked).length);
  return L`<div class="card" style="margin-bottom:.5rem;border-style:dashed"><b>🌍 Fællesskabet</b>
    ${sure.length ? sure.map((g) => L`<div style="margin-top:var(--sp-1)"><b>${esc(g.printer_model)} · ${g.nozzle_d} mm</b> <span class="muted small">${g.contributors} personer · ${g.good} gode · ${g.bad} dårlige</span><div>Det virkede: ${settingsLine(g.worked)}${g.range.nozzle_temp && g.range.nozzle_temp[0] !== g.range.nozzle_temp[1] ? L` <span class="muted small">(dyse ${g.range.nozzle_temp[0]}–${g.range.nozzle_temp[1]} °C)</span>` : ""}</div>${Object.keys(g.issues).length ? L`<div class="small">Problemer: ${Object.entries(g.issues).map(([k, n]) => `${esc(ISSUE_NAMES[k] || k)} ×${n}`).join(", ")}</div>` : ""}</div>`).join("")
      : gs.length ? L`<div class="small muted">${gs.reduce((a, g) => a + g.runs, 0)} delte print – et forslag vises, når mindst ${c.min} forskellige personer har haft gode print.</div>`
      : c.error ? L`<div class="small muted">Kunne ikke hente fællesskabets data lige nu.</div>` : L`<div class="small muted">Ingen har delt print med dette filament endnu – del dine med 🌍 Del.</div>`}</div>`;
}
async function filamentRuns(fid) {
  const el = $("#fRuns");
  if (!el) return;
  const [sum, list, com] = await Promise.all([api(`/api/runs/summary?filament_id=${fid}`), api(`/api/runs?filament_id=${fid}&limit=5`), api(`/api/community?filament_id=${fid}`).catch(() => null)]);
  if (!list.length) { el.innerHTML = com && (com.groups || []).length ? L`<h2>Print med dette filament</h2>${communityBlock(com)}` : ""; return; }
  el.innerHTML = L`<h2>Dine print med dette filament</h2>${communityBlock(com)}
    ${sum.map((g) => L`<div class="card upd" style="margin-bottom:.5rem"><b>${esc(g.printer || L("Ukendt printer"))}${g.nozzle_d ? ` · ${g.nozzle_d} mm` : ""}</b>
      <span class="muted small">${g.good} gode · ${g.bad} dårlige · ${g.runs} i alt</span>
      ${g.good ? L`<div>Det virkede: ${settingsLine(g.worked)}${g.range.nozzle_temp && g.range.nozzle_temp[0] !== g.range.nozzle_temp[1] ? L` <span class="muted small">(dyse ${g.range.nozzle_temp[0]}–${g.range.nozzle_temp[1]} °C)</span>` : ""}</div>`
        : L`<div class="muted small">Ingen print bedømt som gode endnu.</div>`}
      ${Object.keys(g.issues).length ? L`<div class="small">Problemer: ${Object.entries(g.issues).map(([k, n]) => `${esc(ISSUE_NAMES[k] || k)} ×${n}`).join(", ")}</div>` : ""}</div>`).join("")}
    ${list.map(runCard).join("")}<p class="small"><a href="#/runs?filament=${fid}">Alle print med dette filament →</a></p>`;
  hookRuns(list, () => filamentRuns(fid));
}
// what a print is found by (same as the server's _run_hay): file, note, printer and the spools in it
const runHay = (r) => normN(`${r.file || ""} ${r.note || ""} ${r.printer || ""} ${(r.spools || []).map((x) => `${x.code || ""} ${x.brand || ""} ${x.name || ""} ${x.type || ""}`).join(" ")}`);
route("runs", async (_, q) => {
  const list = await api(`/api/runs?limit=500${q.filament ? "&filament_id=" + q.filament : ""}`);
  const open = list.filter((r) => !r.rating).length;
  let rf = ["open", "good", "bad"].includes(q.r) ? q.r : "";
  app.innerHTML = L`<p class="small"><a href="#/jobs">← Print</a></p><div class="row sp"><h1>Print-resultater</h1><span class="muted small">${open ? L`${open} venter på bedømmelse` : ""}</span></div>
    <p class="small muted">Hvert print gemmes med indstillingerne fra print-filen og rullen, der sad i. Giv det 👍 eller 👎 – så viser filamentets side, hvad der virkede.</p>
    <div class="card runsearch"><input id="runQ" aria-label="${L("Søg i print")}" value="${esc(q.q || "")}" autocomplete="off">
      <div class="small muted" style="margin-top:.2rem">${L("Filnavn, note, printer, filament eller K-nummer")}</div>
      <div class="tabs" style="margin-top:var(--sp-2)">${[["", L("Alle")], ["open", L("Venter på bedømmelse")], ["good", "👍"], ["bad", "👎"]].map(([k, v]) => `<a href="#" data-rf="${k}" class="${rf === k ? "on" : ""}">${v}</a>`).join("")}</div></div>
    <div id="runList"></div>`;
  const draw = () => {
    const words = normN($("#runQ").value).split(" ").filter(Boolean);
    const sel = list.filter((r) => (!rf || (rf === "open" ? !r.rating : rf === "good" ? r.rating === 1 : r.rating === -1)) && words.every((w) => runHay(r).includes(w)));
    $("#runList").innerHTML = sel.map(runCard).join("") || (list.length ? `<div class="card muted">${L("Ingen print passer på søgningen.")}</div>`
      : L`<div class="card muted">Ingen print endnu. Når en printer med PrusaLink er færdig med et print, kommer det her af sig selv.</div>`);
    hookRuns(sel, render);
  };
  $("#runQ").oninput = () => { history.replaceState(null, "", "#/runs?" + new URLSearchParams({ ...(q.filament ? { filament: q.filament } : {}), ...($("#runQ").value ? { q: $("#runQ").value } : {}), ...(rf ? { r: rf } : {}) })); draw(); };
  $$("[data-rf]").forEach((a) => (a.onclick = (e) => { e.preventDefault(); rf = a.dataset.rf; $$("[data-rf]").forEach((b) => b.classList.toggle("on", b === a)); $("#runQ").oninput(); }));
  draw();
});

// ------------------------------------------------------------------ overview
function fmtDur(sec) { if (sec == null) return ""; const h = Math.floor(sec / 3600), m = Math.round((sec % 3600) / 60); return h ? L`${h} t ${m} min` : `${m} min`; }
const GB = (b) => (b / 1073741824).toLocaleString(LOCALE, { maximumFractionDigits: 1 }) + " GB";
const upTxt = (sec) => { if (sec == null) return "–"; const d = Math.floor(sec / 86400), h = Math.floor((sec % 86400) / 3600), m = Math.floor((sec % 3600) / 60); return d ? L`${d} d ${h} t` : h ? L`${h} t ${m} min` : `${m} min`; };
// one short line on the front page; the details are on the system page
function serverLine(x) {
  const pct = (u, t) => (t ? Math.round((u / t) * 100) + " %" : "–");
  const warn = x.warnings.length;
  return L`<span class="mark ${warn ? "bad" : "ok"}" title="${warn ? esc(L("Serveren har en advarsel – klik for detaljer")) : esc(L("Serveren kører fint – klik for detaljer"))}">${warn ? IC.bad : IC.ok}</span>${esc((x.model || "Server").replace(/ Rev [\d.]+$/, "").replace(/ Model B$/, "").trim())} · ${x.temp_c != null ? x.temp_c.toLocaleString(LOCALE) + " °C" : "–"} · CPU ${x.cpu_pct ?? "–"} % · RAM ${pct(x.mem_used, x.mem_total)} · disk ${pct(x.disk_used, x.disk_total)}${x.disk_kind ? ` (${esc(x.disk_kind === "SD" ? L("SD-kort") : x.disk_kind)}${x.disk_total ? " " + Math.round(x.disk_total / 1e9) + " GB" : ""})` : ""}${warn ? ` · <b>${esc(x.warnings[0])}</b>` : ""}`;
}
route("system", async () => { location.replace("#/settings?tab=system"); });   // the old system page lives under Settings → System now
function serverCard(x) {
  if (!x) return "";
  const pct = (u, t) => (t ? Math.round((u / t) * 100) : null);
  const hot = x.temp_c != null && x.temp_c >= 70;
  return L`<div class="card"><div class="row sp"><b>${esc((x.model || "Server").replace(/ Rev [\d.]+$/, "").replace(/ Model B$/, ""))}</b><span class="pill ${x.warnings.length ? "err" : "ok"}">${x.warnings.length ? L("Se her") : "OK"}</span></div>
    <div class="small muted" style="margin:.15rem 0 .5rem">Serveren, der kører KOCH Spool</div>
    <dl class="kv"><dt>CPU-temp.</dt><dd ${hot ? 'style="color:var(--err);font-weight:600"' : ""}>${x.temp_c != null ? x.temp_c.toLocaleString(LOCALE) + " °C" : "–"}${x.fan_rpm != null ? L` · blæser ${x.fan_rpm} o/min` : ""}</dd>
      <dt>CPU</dt><dd>${x.cpu_pct != null ? x.cpu_pct + " %" : "–"}${x.load ? L` <span class="muted">(belastning ${x.load[0].toLocaleString(LOCALE)})</span>` : ""}</dd>
      <dt>RAM</dt><dd>${x.mem_total ? L`${GB(x.mem_used)} af ${GB(x.mem_total)} (${pct(x.mem_used, x.mem_total)} %)` : "–"}</dd>
      <dt>Disk</dt><dd>${x.disk_total ? L`${GB(x.disk_used)} af ${GB(x.disk_total)} (${pct(x.disk_used, x.disk_total)} %)` : "–"}</dd>
      <dt>Oppe</dt><dd>${upTxt(x.uptime_s)} <span class="muted">· appen ${upTxt(x.app_uptime_s)}</span></dd></dl>
    ${x.warnings.map((w) => `<div class="issue warn" style="margin-top:var(--sp-2)">${esc(w)}</div>`).join("")}</div>`;
}
// the running print: how much it takes from each mounted spool (from the slicer's numbers in the file), so far and in all –
// it is taken off those spools by itself when the print ends
function jobUse(p) {
  const g = p.grams || [], m = p.mounted || [], pr = Math.max(0, Math.min(100, p.progress || 0)) / 100;
  const rows = g.map((x, i) => ({ tool: i + 1, g: x, sp: m.find((y) => +y.tool === i + 1) || (!(p.tools > 1) && i === 0 ? m[0] : null) })).filter((r) => r.g > 0);
  if (!rows.length) return "";
  return `<div class="jobuse">${rows.map((r) => `<div class="small">${p.tools > 1 ? `<b>T${r.tool}</b> ` : ""}${r.sp ? `<a href="#/spool/${r.sp.id}"><span class="kbox sm">${esc(r.sp.code)}</span></a> ` : `<span class="pill warn">${L("ingen rulle valgt")}</span> `}`
    + L`${gr(r.g * pr)} brugt af ${gr(r.g)}` + (r.sp ? ` <span class="muted">· ${L`tilbage efter printet: ${gr(Math.max(0, (r.sp.remaining_g || 0) - r.g))}`}</span>` : "") + `</div>`).join("")}
    <div class="small muted">${rows.some((r) => !r.sp) ? L("Vælg rullen i værktøjet, så trækkes forbruget fra, når printet slutter.") : L("Trækkes fra rullerne af sig selv, når printet slutter.")}</div></div>`;
}
// which spool sits in the printer (per tool on INDX): used to take filament off automatically when a print ends
// what the printer read from a spool's NFC tag (Prusa Connect), against the spool mounted here: a box when they don't
// fit, with the spool(s) that do; a small "✓ NFC tag" under a spool the printer has confirmed
function nfcNotes(p) {
  const ld = (LOADED || []).find((x) => x.printer_id === p.id); if (!ld) return { warn: "", ok: {} };
  const multi = (p.tools || 1) > 1, m = p.mounted || [], ok = {};
  const warn = ld.tools.filter((t) => t.nfc).map((t) => {
    const here = m.find((x) => +x.tool === t.tool + 1);
    if (t.confirmed && here && here.id === t.confirmed.id) { ok[t.tool + 1] = true; return ""; }
    const what = `${sw(t.color)} <b>${esc(t.name)}</b>`;
    const msg = here ? L`Printeren har læst ${what} fra NFC-tagget${multi ? ` (T${t.tool + 1})` : ""} – ikke ${here.code}.` : L`Printeren har læst ${what} fra NFC-tagget${multi ? ` (T${t.tool + 1})` : ""} – ingen rulle er sat i.`;
    const btns = (t.confirmed ? [t.confirmed] : t.candidates).map((x) => `<button type="button" class="sm pri" data-nset="${p.id}" data-tool="${t.tool}" data-sid="${x.id}" data-inst="${esc(t.instance || "")}">${L("Det er")} ${kcode(x.code, "sm")}${x.remaining_g != null ? " · " + Math.round(x.remaining_g) + " g" : ""}</button>`).join("");
    return `<div class="nfcw small">${here ? `<div class="nfcw-h">${stPill(false, L("Forkert rulle"))}</div>` : ""}${msg}
      <div class="row">${btns}<button type="button" class="sm" data-nchg="${p.id}" data-tool="${t.tool}" data-inst="${esc(t.instance || "")}">${btns ? L("Vælg en anden") : L("Vælg rullen")}</button></div></div>`;
  }).join("");
  return { warn, ok };
}
function mountedBlock(p) {
  const m = p.mounted || [], multi = (p.tools || 1) > 1, nn = nfcNotes(p);
  const line = (x) => L`<div class="item" style="padding:.3rem .4rem">${sw(x.color)}<div class="grow small" style="min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis" title="${esc(x.code + " " + x.name)}">${multi ? `<b>T${x.tool}</b> · ` : ""}<a href="#/spool/${x.id}"><span class="kbox sm">${esc(x.code)}</span></a> ${esc(x.name)}</div><span class="small muted" style="white-space:nowrap">${gr(x.remaining_g)}</span><button class="sm" data-mnt="${p.id}" data-tool="${x.tool}">Skift</button></div>`;
  if (multi) {
    // INDX (4 or 8 tools): one small tile per tool, chosen from the stock – until the printer can read the spools itself. Tap a tile to change it.
    const slot = (t) => { const x = m.find((y) => +y.tool === t);
      return x ? `<button type="button" class="slot" data-mnt="${p.id}" data-tool="${t}" title="${esc(x.code + " " + x.name)}"><b>T${t}</b>${sw(x.color)}${kcode(x.code, "sm")}<span class="nm">${esc(x.name)}</span><span class="muted">${gr(x.remaining_g)}</span></button>`
        : L`<button type="button" class="slot empty" data-mnt="${p.id}" data-tool="${t}"><b>T${t}</b><span class="muted">+ vælg rulle</span></button>`; };
    return L`<div style="margin-top:var(--sp-2)"><div class="small muted">Ruller i værktøjerne (${m.length} af ${p.tools}) – tryk for at skifte:</div><div class="slots">${Array.from({ length: p.tools }, (_, i) => slot(i + 1)).join("")}</div>${nn.warn}</div>`;
  }
  return `<div style="margin-top:var(--sp-2)">${m.length ? L`<div class="small muted">I printeren:</div><div class="list">${m.map(line).join("")}</div>` : nn.warn ? "" : L`<div class="small muted">Ingen rulle sat i – forbruget kan ikke trækkes fra automatisk.</div>`}
    ${m.length && nn.ok[m[0].tool] ? `<div class="small" style="margin-top:var(--sp-1)">${stPill(true, L("NFC-tag"))} <span class="muted">${L("læst af printeren")}</span></div>` : ""}${nn.warn}
    ${(!m.length && !nn.warn) || multi ? L`<button class="sm" style="margin-top:var(--sp-2)" data-mnt="${p.id}" data-tool="">+ Sæt rulle i</button>` : ""}</div>`;
}
async function mountDialog(pid, tool, tools, inst = "") {
  const all = (await api("/api/spools")).filter((x) => x.status === "active");
  dialog(L`<h2>Rulle i printeren</h2>
    ${tools > 1 ? L`<label class="f">Værktøj<select name="tool">${Array.from({ length: tools }, (_, i) => `<option ${String(i + 1) === String(tool || 1) ? "selected" : ""}>${i + 1}</option>`).join("")}</select></label>` : ""}
    <label class="f">Søg: K-nummer eller navn<input name="q" placeholder="fx K12 eller galaxy" autofocus></label>
    <div id="mHits" class="list" style="margin-top:var(--sp-2);max-height:50vh;overflow:auto"></div>
    <div class="row" style="margin-top:var(--sp-3)">${tool ? L`<button type="button" class="del" id="mOut">Tag rullen ud</button>` : ""}</div>`, null);
  const f = $("#dlgForm");
  const show = () => {
    const q = f.q.value.trim().toLowerCase(), k = q.match(/^k-?\s*0*(\d+)$/);
    const hits = all.filter((x) => (k ? x.id === +k[1] : !q || `${x.code} ${x.filament.brand} ${x.filament.name} ${x.filament.type}`.toLowerCase().includes(q))).slice(0, 30);
    $("#mHits").innerHTML = hits.map((x) => `<button type="button" class="item" data-pick="${x.id}" style="width:100%;text-align:left">${sw(x.filament.color)}<div class="grow">${kcode(x.code, "sm")} ${esc(x.filament.brand)} ${esc(x.filament.name)}<div class="small muted">${gr(x.remaining_g)} · ${esc(x.location || L("ingen placering"))}</div></div></button>`).join("") || L`<div class="muted small">Ingen ruller fundet.</div>`;
    $$("[data-pick]").forEach((b) => (b.onclick = async () => {
      const t = f.tool ? +f.tool.value : +(tool || 1);      // with an NFC tag: the tag's id is kept on the spool, so next time the app knows it
      await run(() => inst ? post(`/api/printers/${pid}/tool`, { tool: t - 1, spool_id: +b.dataset.pick, instance: inst }) : put(`/api/printers/${pid}/mounted`, { tool: t, spool_id: +b.dataset.pick }), L("Rullen er sat i")); $("#dlg").close(); render(); }));
  };
  f.q.oninput = show; show();
  if ($("#mOut")) $("#mOut").onclick = async () => { await run(() => put(`/api/printers/${pid}/mounted`, { tool: +tool, spool_id: null }), L("Taget ud")); $("#dlg").close(); render(); };
}
function printerCard(p) {
  const pill = !p.linked ? L`<span class="pill">ikke forbundet</span>` : !p.ok ? (/nøgle|adgangskode|401|403/i.test(p.error || "") ? `<span class="pill down">${IC.bad} ${esc(LS(p.error))}</span>` : L`<span class="pill down" title="PrusaLink svarer ikke – printeren er sandsynligvis slukket eller uden netværk">Slukket eller offline</span>`)
    : `<span class="pill ${p.state === "PRINTING" ? "acc" : p.state === "ERROR" || p.state === "ATTENTION" ? "err" : p.state === "PAUSED" ? "warn" : "ok"}">${esc(p.state_da || p.state)}</span>`;
  // PrusaLink reports -1 (or 0) for the nozzle on INDX, which has one hotend per tool – show a dash instead of a wrong number
  const t = (a, b) => (a == null || a <= 0 ? "–" : Math.round(a) + " °C") + (b > 0 ? ` → ${Math.round(b)} °C` : "");
  // the status always sits beside the name (agreed 2 Jan 2027); a name too long for the card is cut with … (full name on hover)
  return `<div class="card"><div class="row sp phead"><b title="${esc(p.name)}">${esc(p.name)}</b>${pill}</div>
    ${p.ok && (p.state === "PRINTING" || p.state === "PAUSED") ? L`<div class="small fname" style="margin-top:var(--sp-2)" title="${esc(p.file || "")}">${esc(p.file || "")}</div>${bar(p.progress)}<div class="small muted">${Math.round(p.progress || 0)} % · ${fmtDur(p.time_remaining)} tilbage</div>${jobUse(p)}` : ""}
    ${p.ok ? L`<div class="small muted" style="margin-top:var(--sp-1)">${p.tools > 1 && !(p.temp_nozzle > 0) ? "" : L`Dyse ${t(p.temp_nozzle, p.target_nozzle)} · `}Plade ${t(p.temp_bed, p.target_bed)}</div>` : p.linked ? `<div class="small muted">${esc(p.error || L("Venter på første svar…"))}</div>` : L`<div class="small muted">Tilføj PrusaLink under <a href="#/settings">Indstillinger</a></div>`}
    ${mountedBlock(p)}
    ${p.finished ? L`<div class="upd small" style="margin:.5rem 0 0">Print ${p.finished.stopped ? L("stoppet") : L("færdigt")}${p.finished.grams ? ` · ${p.finished.grams.filter(Boolean).map((g) => g + " g").join(" + ")}` : ""}<b class="fname" title="${esc(p.finished.name)}">${esc(p.finished.name)}</b>
      ${p.finished.run_id ? (p.finished.rated ? L`<div style="margin-top:var(--sp-1)">Bedømt ${+p.finished.rated > 0 ? "👍" : "👎"} · <a href="#/runs">Se print-resultater</a></div>`
        : L`<div class="row" style="margin-top:var(--sp-2);align-items:center"><span>Hvordan blev printet?</span><button class="sm" data-rate="${p.finished.run_id}" data-v="1">👍 Godt</button><button class="sm" data-rate="${p.finished.run_id}" data-v="-1">👎 Dårligt</button></div>`) : ""}
      ${p.finished.job_id ? L`<div style="margin-top:var(--sp-1)">✓ Trukket fra rullen automatisk.</div><div class="row" style="margin-top:var(--sp-2)"><a class="btn sm" href="#/jobs">Se print-log</a><button class="sm" data-fundo="${p.finished.job_id}" data-fp="${p.id}">Fortryd</button><button class="sm" data-fclr="${p.id}">Skjul</button></div>`
        : L`<div class="row" style="margin-top:var(--sp-2)"><a class="btn sm pri" href="#/jobs?new=1&printer=${p.id}&name=${encodeURIComponent(p.finished.name)}${p.finished.grams ? "&grams=" + p.finished.grams.join(",") : ""}">Registrér forbrug</a><button class="sm" data-fclr="${p.id}">Skjul</button></div>`}</div>` : ""}
  </div>`;
}
let statusTimer = null;
route("overview", async () => {
  // the demo line is filled in when both the page and the numbers are there – whichever comes first (before, a fast answer found no page yet)
  const demoSt = !VERSION.demo && VERSION.demo_host ? api("/api/demo/stats").catch(() => null) : Promise.resolve(null);
  const [o, ps, sys, nx] = await Promise.all([api("/api/overview"), api("/api/printers/status").catch(() => []), api("/api/system").catch(() => null), api("/api/next-code").catch(() => ({}))]);
  app.innerHTML = L`
  <div class="row sp"><div class="row" style="align-items:center;gap:var(--sp-3)"><h1>Oversigt</h1><a id="ovDemo" class="small" href="#/settings?tab=deling" hidden></a></div><div class="row"><a class="btn pri" href="#/catalog">+ Fra katalog</a><a class="btn" href="#/filaments?new=1">+ Manuelt</a></div></div>
  ${nx.code ? L`<div class="small muted nextk-lbl">Næste rulle får ID</div><a href="#/scan" class="nextk" title="${L("Scan rullen ind")}">${kcode(nx.code, "xl")}</a><div class="small muted nextk-help">${L`Skriv ${kcode(nx.code, "sm")} tydeligt på rullen med en tynd pen – eller <a href="#/labels">print labelen</a>, når rullen er scannet ind.`}</div><div class="small nextk-help"><a href="#/scan">${L("📷 Scan rullen ind →")}</a></div>` : ""}
  ${ps.length ? L`<h2 style="margin-top:0">Printere</h2><div class="grid wide" id="pcards">${ps.map(printerCard).join("")}</div>` : ""}
  <h2>Lager</h2>${(() => {
    // one compact card: the total on one line, then one row per material with a bar for its share
    const has = o.types.filter((t) => t.spools > 0).sort((a, b) => b.grams - a.grams), none = o.types.filter((t) => !t.spools);
    const max = Math.max(1, ...has.map((t) => t.grams));
    return `<div class="card stockcard"><div class="row sp" style="margin-bottom:.4rem"><div><span class="big" style="font-size:1.5rem">${gr(o.total.grams)}</span> <span class="muted small">${L`${o.total.spools} aktive ruller · ${o.filaments} filamenter`}</span></div><a class="small" href="#/stock">${L("Lagerstatus og værdi →")}</a></div>
      <div class="srows">${has.map((t) => `<a class="srow2" href="#/spools?type=${encodeURIComponent(t.type)}"><span class="sname">${mt(t.type, L("Ukendt type"))}</span><span class="sbar"><i style="width:${Math.max(3, Math.round(t.grams / max * 100))}%"></i></span><b class="nowrap">${gr(t.grams)}</b><span class="muted small nowrap">${t.spools === 1 ? L("1 rulle") : L`${t.spools} ruller`}</span></a>`).join("")}</div>
      ${none.length ? `<div class="small muted" style="margin-top:var(--sp-2)">${L("Ingen ruller:")} ${none.map((t) => `<a href="#/filaments?type=${encodeURIComponent(t.type)}">${esc(t.type || "?")}</a>`).join(", ")}</div>` : ""}</div>`;
  })()}
  ${o.low.length ? L`<h2>Lavt lager</h2><div class="list">${o.low.map((f) => L`<a class="item" href="#/filament/${f.id}">${thumb(f)}<div class="grow"><div class="t">${esc(f.brand)} ${esc(f.name)}</div><div class="small muted">${gr(f.remaining_g)} tilbage – grænse ${gr(f.low_g)}</div></div><span class="pill err">Køb</span></a>`).join("")}</div>` : ""}
  ${o.nearly_empty.length ? L`<h2>Næsten tomme ruller</h2><div class="list">${o.nearly_empty.map(spoolItem).join("")}</div>` : ""}
  <h2>${L("Seneste · ruller og filamenter")}</h2>${(() => {
    if (!o.recent.length) return L`<div class="card muted">Intet endnu. Start med at oprette et filament fra kataloget.</div>`;
    // the same thing done to many spools at once (e.g. an import) becomes one line
    const g = [];
    for (const e of o.recent) {
      const last = g[g.length - 1];
      if (last && !e.fil && !last.fil && last.kind === e.kind && last.note === e.note && Math.abs(last.ts - e.ts) < 600) last.items.push(e);
      else g.push({ kind: e.kind, note: e.note, ts: e.ts, fil: e.fil, items: [e] });
    }
    const line = (x) => {
      const e = x.items[0], many = x.items.length > 1;
      if (e.fil) {   // a change to the filament itself: no K-box (it is about no single spool), the fields after the kind
        const fl = filFields(e.changes || [], false), more = fl.length > 3 ? " …" : "";
        return `<div class="lrow latest"><span class="muted small nowrap when">${esc(filWhen(e.ts))}</span><span class="grow" style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${sw(e.color)} <a href="#/filament/${e.filament_id}" style="color:inherit">${esc(e.brand)} ${esc(e.name)}</a></span><span class="small nowrap what">${esc(FIL_KIND[e.kind] || e.kind)}${fl.length ? ` <span class="muted">– ${fl.slice(0, 3).join(", ")}${more}</span>` : ""}</span></div>`;
      }
      const what = many ? `<b>${L`${x.items.length} ruller`}</b> <span class="small kgroup">${x.items.slice(0, 4).map((i) => `<a href="#/spool/${i.spool_id}">${kcode(i.code, "sm")}</a>`).join(" ")}${x.items.length > 4 ? ` <span class="muted">…</span>` : ""}</span>`
        : `${sw(e.color)} <a href="#/spool/${e.spool_id}">${kcode(e.code, "sm")}</a> ${esc(e.brand)} ${esc(e.name)}`;
      const when = new Date(e.ts * 1000).toLocaleString(LOCALE, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
      return `<div class="lrow latest"><span class="muted small nowrap when">${esc(when)}</span><span class="grow" style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${what}</span><span class="small nowrap what">${esc(KIND[e.kind] || e.kind)}${e.note && L(e.note) !== (KIND[e.kind] || e.kind) && e.note !== (KIND[e.kind] || e.kind) ? ` <span class="muted">– ${esc(L(e.note))}</span>` : ""}${!many && e.delta_g ? " · " + gr(e.delta_g) : ""}</span></div>`;
    };
    // a grouped line ("10 spools K026, K025 …") opens to show every spool in it
    const groups = g.slice(0, 6);
    return `<div class="card" style="padding:.3rem .8rem">${groups.map((x, i) => x.items.length > 1
      ? `<div class="lgroup" data-lg="${i}">${line(x).replace('<div class="lrow latest">', `<div class="lrow latest more" role="button" tabindex="0" aria-expanded="false" title="${esc(L("Vis alle ruller"))}">`)}<div class="lsub" hidden>${x.items.map((e) => `<a class="lsubrow" href="#/spool/${e.spool_id}">${sw(e.color)}<span class="kbox sm">${esc(e.code)}</span><span class="t">${esc(e.brand)} ${esc(e.name)}</span></a>`).join("")}</div></div>`
      : line(x)).join("")}</div>`;
  })()}`;
  $$(".lrow.more").forEach((r) => {
    const tog = (e) => { if (e.target.closest("a")) return; const sub = r.parentElement.querySelector(".lsub"), open = sub.hidden; sub.hidden = !open; r.setAttribute("aria-expanded", String(open)); };
    r.onclick = tog; r.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); tog(e); } };
  });
  demoSt.then((st) => { const a = $("#ovDemo"); if (!st || !a) return;
    a.textContent = L`🌍 Demo: ${st.now.inside} kigger nu · ${st.visitors.today} i dag · ${st.visitors.month} på 30 dage →`; a.hidden = false; });
  const hook = () => {
    $$("[data-fclr]").forEach((b) => (b.onclick = async () => { await post(`/api/printers/${b.dataset.fclr}/finished/clear`); refresh(); }));
    $$("[data-rate]").forEach((b) => (b.onclick = () => quickRate(+b.dataset.rate, +b.dataset.v, refresh)));
    $$("[data-mnt]").forEach((b) => (b.onclick = () => { const pp = ps.find((x) => x.id === +b.dataset.mnt) || {}; mountDialog(+b.dataset.mnt, b.dataset.tool, pp.tools || 1); }));
    $$("[data-nset]").forEach((b) => (b.onclick = async () => { await run(() => post(`/api/printers/${b.dataset.nset}/tool`, { tool: +b.dataset.tool, spool_id: +b.dataset.sid, instance: b.dataset.inst }), L("Rullen er sat i")); await loadLoaded(); refresh(); }));
    $$("[data-nchg]").forEach((b) => (b.onclick = () => { const pp = ps.find((x) => x.id === +b.dataset.nchg) || {}; mountDialog(+b.dataset.nchg, +b.dataset.tool + 1, pp.tools || 1, b.dataset.inst); }));
    $$("[data-fundo]").forEach((b) => (b.onclick = async () => { if (!(await confirmDlg(L("Læg filamentet tilbage på rullen og slet print-loggen for dette print?"), L("Ja, fortryd")))) return;
      await run(() => del(`/api/jobs/${b.dataset.fundo}?restore=true`), L("Fortrudt")); await post(`/api/printers/${b.dataset.fp}/finished/clear`); refresh(); }));
  };
  const refresh = async () => { const el = $("#pcards"); if (!el) return; try { const p2 = await api("/api/printers/status"); el.innerHTML = p2.map(printerCard).join(""); hook(); } catch {} };
  hook();
  // what the printers read from the spools' NFC tags (Prusa Connect) – fetched after the page shows, then every minute
  const loadLoaded = async () => { try { if (!VERSION.demo) LOADED = (await api("/api/printers/loaded")).items || []; } catch {} };
  if (ps.some((p) => p.linked)) loadLoaded().then(refresh);
  let ldTick = 0;
  clearInterval(statusTimer);
  if (ps.some((p) => p.linked)) statusTimer = setInterval(() => { if (location.hash.replace(/^#\/?/, "") !== "") { clearInterval(statusTimer); return; }
    if (++ldTick % 6 === 0) loadLoaded().then(refresh); else refresh(); }, 10000);
});

// ------------------------------------------------------------------ filaments
// properties to filter filaments by – from the filament's own tags (OpenPrintTag) and what is typical for its material.
// "typical" is a rule of thumb: the spool's own data wins.
const famOf = (t) => (String(t || "").toUpperCase().match(/^(PLA|PETG|PCTG|ABS|ASA|PC|PA|TPU|TPE|PVA|BVOH|HIPS|PP|PVB|PEEK|PEI|PEKK|POM|PPS)/) || [""])[0];
const hasTag = (f, ...ts) => ts.some((t) => (f.tags || []).includes(t));
const fibre = (f) => hasTag(f, "contains_carbon_fiber", "contains_glass_fiber", "abrasive") || /(^|[-\s+])(CF|GF)\d*\b/i.test(`${f.type} ${f.name}`);
const PROPS = [
  ["glide", L("Selvsmørende / glidende"), (f) => ["PA", "POM", "PP"].includes(famOf(f.type)) || /iglidur|ptfe|low.?friction|slide|glide/i.test(f.name)],
  ["uv", L("UV- og vejrbestandig"), (f) => hasTag(f, "uv_resistant") || ["ASA", "PC"].includes(famOf(f.type))],
  ["tough", L("Sej / slagfast"), (f) => ["PC", "PA", "ABS", "ASA", "PETG", "PCTG", "TPU", "TPE", "PP"].includes(famOf(f.type)) || /tough|impact|\+/i.test(`${f.type} ${f.name}`)],
  ["stiff", L("Stiv (fiberfyldt)"), fibre],
  ["heat", L("Varmebestandig (over ca. 90 °C)"), (f) => hasTag(f, "high_temperature") || ["ABS", "ASA", "PC", "PA", "PEEK", "PEI", "PEKK", "PPS"].includes(famOf(f.type)) || /\bHT\b|high.?temp/i.test(`${f.type} ${f.name}`)],
  ["soft", L("Blød / fleksibel"), (f) => ["TPU", "TPE"].includes(famOf(f.type)) || f.shore_a != null || /flex/i.test(f.name)],
  ["chem", L("Kemikaliebestandig"), (f) => ["PP", "PETG", "PCTG", "PA", "PEEK", "PPS"].includes(famOf(f.type))],
  ["soluble", L("Vandopløselig (støtte)"), (f) => ["PVA", "BVOH"].includes(famOf(f.type))],
  ["esd", L("ESD / ledende"), (f) => hasTag(f, "esd_safe") || /esd|conductive/i.test(f.name)],
  ["fire", L("Selvslukkende"), (f) => hasTag(f, "self_extinguishing") || /\bfr\b|flame|v0/i.test(f.name)],
  ["looks", L("Effekt (silke, mat, glimmer …)"), (f) => hasTag(f, "silk", "matte", "glitter", "gradual_color_change", "glow_in_the_dark", "translucent", "transparent", "neon")],
];
route("filaments", async (_, q) => {
  const list = await api(`/api/filaments?q=${encodeURIComponent(q.q || "")}&type=${encodeURIComponent(q.type || "")}`);
  const all = q.type || q.q ? null : list;
  const types = [...new Set((all || list).map((f) => f.type))].sort();
  let P = []; try { P = JSON.parse(lsGet("filProps") || "[]"); } catch { P = []; }
  let sort = lsGet("filSort") || "type", col = lsGet("filCol") || "";
  // most of the time you want what you have: "In stock" is its own choice, first and default (remembered)
  let inStock = (lsGet("filStock") ?? "1") !== "0";
  const nStock = list.filter((f) => f.spools_active > 0).length;
  app.innerHTML = L`<div class="row sp"><h1>Filamenter${q.type ? " · " + mt(q.type) : ""}</h1><div class="row"><a class="btn pri" href="#/catalog">+ Fra katalog</a><button id="newF">+ Manuelt</button></div></div>
    <div class="row" style="margin-bottom:.6rem"><input id="fq" placeholder="Søg brand, navn, type, EAN…" value="${esc(q.q || "")}" style="flex:1;max-width:420px">
      <select id="fSort">${[["type", L("Sortér: materiale")], ["name", L("Sortér: navn")], ["most", L("Sortér: mest på lager")], ["least", L("Sortér: mindst på lager")]].map(([k, v]) => `<option value="${k}" ${sort === k ? "selected" : ""}>${v}</option>`).join("")}</select></div>
    <div class="row" style="gap:.6rem;flex-wrap:wrap;align-items:center"><div class="tabs seg" id="fStock"><a href="#" data-st="1">${L`På lager (${nStock})`}</a><a href="#" data-st="0">${L`Alle filamenter (${list.length})`}</a></div>
    <div class="tabs"><a href="#/filaments" class="${!q.type ? "on" : ""}">Alle</a>${types.map((t) => `<a href="#/filaments?type=${encodeURIComponent(t)}" class="${q.type === t ? "on" : ""}" data-type="${esc(t || "")}">${esc(t || "?")}</a>`).join("")}</div></div>
    <div class="row" style="flex-wrap:wrap;gap:.3rem;margin:.5rem 0 0"><span class="small muted">Farve:</span>${COLOURS.map(([k, n, hex]) => `<button type="button" class="chip" data-fcol="${k}" title="${esc(n)}"><span class="sw" style="background:${hex}"></span>${esc(n)}</button>`).join("")}</div>
    <div class="row" style="flex-wrap:wrap;gap:.3rem;margin:.35rem 0 .7rem"><span class="small muted">Egenskab:</span>${PROPS.map(([k, n]) => `<button type="button" class="chip" data-prop="${k}">${esc(n)}</button>`).join("")}<button type="button" class="clearf" id="pClear" hidden>✕ Nulstil</button></div>
    <div class="list" id="fList"></div>
    <p class="small muted" style="margin-top:var(--sp-2)">Egenskaberne er typiske for materialet (og fra filamentets egne data) – tommelfingerregler. Se <a href="#/glossary">ordlisten</a>.</p>`;
  const draw = () => {
    lsSet("filProps", JSON.stringify(P)); lsSet("filSort", sort); lsSet("filCol", col); lsSet("filStock", inStock ? "1" : "0");
    $$("#fStock [data-st]").forEach((a) => a.classList.toggle("on", (a.dataset.st === "1") === inStock));
    // material buttons: with "In stock", only the materials you have
    $$(".tabs [data-type]").forEach((a) => (a.hidden = inStock && !list.some((f) => f.type === a.dataset.type && f.spools_active > 0) && q.type !== a.dataset.type));
    // colour in broad families: the exact family first, then the rainbow neighbours (as on Spools)
    const sc = new Map(list.map((f) => [f.id, col ? colourScore(f.color, col, f.name) : 0]));
    let rows = list.filter((f) => (!inStock || f.spools_active > 0) && sc.get(f.id) != null && P.every((k) => { const p = PROPS.find((x) => x[0] === k); return !p || p[2](f); }));
    const by = { type: (a, b) => (a.type + a.brand + a.name).localeCompare(b.type + b.brand + b.name), name: (a, b) => (a.brand + a.name).localeCompare(b.brand + b.name),
      most: (a, b) => (b.remaining_g || 0) - (a.remaining_g || 0), least: (a, b) => (a.remaining_g || 0) - (b.remaining_g || 0) }[sort];
    rows.sort((a, b) => (col ? sc.get(a.id) - sc.get(b.id) : 0) || by(a, b));
    $("#fList").innerHTML = rows.map((f) => { const ps = PROPS.filter((p) => p[2](f)).map((p) => p[1]);
      return L`<a class="item" href="#/filament/${f.id}">${thumb(f)}<div class="grow"><div class="t">${sw(f.color)} ${esc(f.brand)} ${esc(f.name)}</div>
      <div class="small muted">${mt(f.type)} · Dyse ${f.nozzle_min || f.nozzle_max ? range(f.nozzle_min, f.nozzle_max) : `<span class="miss">${L("ikke angivet")}</span>`} · Plade ${f.bed_min || f.bed_max ? range(f.bed_min, f.bed_max) : `<span class="miss">${L("ikke angivet")}</span>`}</div>${ps.length ? `<div class="small" style="margin-top:var(--sp-1)">${ps.map((n) => `<span class="pill">${esc(n)}</span>`).join(" ")}</div>` : ""}</div>
      <div style="text-align:right"><b>${gr(f.remaining_g)}</b><div class="small muted">${f.spools_active} ruller</div>${f.low ? `<span class="pill err">lavt</span>` : ""}</div></a>`; }).join("")
      || L`<div class="card muted">Ingen filamenter fundet.</div>`;
    // a search must never look empty just because a colour or property from last time is still chosen
    const hidden = (inStock ? nStock : list.length) - rows.length;   // only what the colour/property filter hides
    if (hidden && (col || P.length)) $("#fList").insertAdjacentHTML("afterbegin", `<div class="issue warn" style="margin-bottom:.5rem">${hidden === 1 ? L("1 filament er skjult af farve-/egenskabsfiltret.") : L`${hidden} filamenter er skjult af farve-/egenskabsfiltret.`} <button class="sm clearf" id="fShowAll">${L("✕ Vis alle")}</button></div>`);
    if ($("#fShowAll")) $("#fShowAll").onclick = () => { P = []; col = ""; draw(); };
    $$("[data-prop]").forEach((b) => b.classList.toggle("on", P.includes(b.dataset.prop)));
    $$("[data-fcol]").forEach((b) => b.classList.toggle("on", b.dataset.fcol === col));
    $("#pClear").hidden = !P.length && !col;
  };
  $$("[data-prop]").forEach((b) => (b.onclick = () => { const k = b.dataset.prop; P = P.includes(k) ? P.filter((x) => x !== k) : [...P, k]; draw(); }));
  $("#pClear").onclick = () => { P = []; col = ""; draw(); };
  $$("[data-fcol]").forEach((b) => (b.onclick = () => { col = col === b.dataset.fcol ? "" : b.dataset.fcol; draw(); }));
  $("#fSort").onchange = (e) => { sort = e.target.value; draw(); };
  $$("#fStock [data-st]").forEach((a) => (a.onclick = (e) => { e.preventDefault(); inStock = a.dataset.st === "1"; draw(); }));
  $("#fq").onchange = (e) => go(`#/filaments?q=${encodeURIComponent(e.target.value)}${q.type ? "&type=" + encodeURIComponent(q.type) : ""}`);
  $("#newF").onclick = () => editFilament(null);
  if (q.new) editFilament(null);
  draw();
});

const FFORM = [["brand", "Brand"], ["name", L("Navn")], ["type", L("Materiale (PLA, PETG, PA11 …)")], ["color", L("Farve"), "color"],
  ["diameter", "Diameter (mm)"], ["density", L("Densitet (g/cm³)")], ["nozzle_min", L("Dyse min °C")], ["nozzle_max", L("Dyse max °C")],
  ["bed_min", L("Plade min °C")], ["bed_max", L("Plade max °C")], ["chamber", L("Kammer °C")], ["chamber_min", L("Kammer min °C")], ["chamber_max", L("Kammer max °C")],
  ["dry_temp", L("Tørring °C")], ["dry_time", L("Tørretid (min)")], ["shore_d", L("Hårdhed Shore D")], ["shore_a", L("Hårdhed Shore A")],
  ["nominal_g", L("Netto pr. rulle (g)")], ["empty_g", L("Tom spole (g)")], ["gtin", "EAN / GTIN"], ["low_g", L("Advar under (g)")]];

// filament colour: a list of named colours (see-through first) – "Other colour …" opens the browser's picker
const SEE_HEX = "#e8eef0";          // the server uses the same value for "transparent / clear"
const COLOUR_LIST = () => [[SEE_HEX, L("Gennemsigtig")], ["#efe8d8", L("Natur")], ["#f4f4f4", L("Hvid")], ["#1a1a1a", L("Sort")],
  ["#c8c8c8", L("Lysegrå")], ["#8a8a8a", L("Grå")], ["#4a4a4a", L("Mørkegrå")], ["#b8bcc2", L("Sølv")], ["#d32f2f", L("Rød")], ["#ef6c00", L("Orange")],
  ["#fbc02d", L("Gul")], ["#c9a227", L("Guld")], ["#9ccc3d", L("Lime")], ["#2e7d32", L("Grøn")], ["#16a39a", L("Turkis")], ["#64b5f6", L("Lyseblå")],
  ["#1565c0", L("Blå")], ["#1a237e", L("Mørkeblå")], ["#7b1fa2", L("Lilla")], ["#e91e78", L("Pink")], ["#6d4c41", L("Brun")], ["#d8c8a8", L("Beige")]];
function colourField(v, label) {
  v = /^#[0-9a-f]{6}$/i.test(v || "") ? v.toLowerCase() : "";
  const list = COLOUR_LIST(), known = list.some(([h]) => h === v);
  return `<label class="f">${label}<span class="colfield"><span class="sw" id="colSw"></span><select id="colSel">
    <option value="">${L("– ingen farve –")}</option>${list.map(([h, n]) => `<option value="${h}" ${h === v ? "selected" : ""}>${esc(n)}</option>`).join("")}
    ${v && !known ? `<option value="${v}" selected title="${v.toUpperCase()}">${L("Egen farve")}</option>` : ""}<option value="custom">${L("Anden farve …")}</option></select>
    <input type="color" id="colPick" value="${esc(v || "#888888")}" tabindex="-1" aria-hidden="true"><input type="hidden" name="color" value="${esc(v)}"></span></label>`;
}
function wireColourField(form) {
  const sel = $("#colSel", form), pick = $("#colPick", form), dot = $("#colSw", form); if (!sel) return;
  const show = (v) => { form.color.value = v; dot.className = "sw" + (!v ? " nocol" : v === SEE_HEX ? " see" : ""); dot.style.background = v && v !== SEE_HEX ? v : ""; dot.dataset.hex = v; };
  const set = (v) => { v = (v || "").toLowerCase(); if (v && ![...sel.options].some((o) => o.value === v)) sel.insertAdjacentHTML("beforeend", `<option value="${v}" title="${v.toUpperCase()}">${L("Egen farve")}</option>`); sel.value = v; show(v); };
  sel.onchange = () => { if (sel.value === "custom") { pick.click(); sel.value = form.color.value; } else show(sel.value); };
  pick.oninput = pick.onchange = () => set(pick.value);
  form.color.setColour = set;          // used when the AI look-up fills in a colour
  show(form.color.value);
}
// filament diameter is a choice, never free text: 1.75 (default) or 2.85 mm
const diaSelect = (v, name = "diameter") => { const d = parseFloat(v) >= 2.3 ? "2.85" : "1.75";
  return `<label class="f">Diameter (mm)<select name="${name}"><option value="1.75" ${d === "1.75" ? "selected" : ""}>${(1.75).toLocaleString(LOCALE)} mm</option><option value="2.85" ${d === "2.85" ? "selected" : ""}>${(2.85).toLocaleString(LOCALE)} mm</option></select></label>`; };
const tapeCol = (st, fix) => st && st.tape_color ? ` · <span class="tapesw" style="background:${esc(st.tape_hex || "#fff")};color:${esc(st.text_hex || "#000")}">Aa</span> ${L`${esc(LS(st.text_color || "?"))} på ${esc(LS(st.tape_color))}`}`
  + (st.color_fixed ? ` <span class="muted">${L`(rettet – kassetten melder ${esc(LS(st.reported_text || "?"))} på ${esc(LS(st.reported_tape || "?"))})`}</span>` : "")
  + (fix && st.cassette_key ? ` <a href="#" class="small" data-colorfix>${st.color_fixed ? L("Ret igen") : L("Ret farve")}</a>` : "") : "";
const AI_LBL = () => Object.fromEntries([...FFORM.map(([k, l]) => [k, l]), ["tags", L("Egenskaber")], ["link", L("Link og pris")]]);
const aiVal = (k, v) => k === "color" ? `<span class="sw" style="background:${esc(v)}"></span> ${esc(v)}` : k === "diameter" ? `${(+v).toLocaleString(LOCALE)} mm` : esc(Array.isArray(v) ? v.join(", ") : v);

// the filament's own history: which fields changed, and by whom – short names, the old → new value where it is short
const FNAME = { brand: L("mærke"), name: L("navn"), type: L("materiale"), color: L("farve"), colors2: L("farve"), diameter: L("diameter"), density: L("densitet"),
  nozzle_min: L("dyse"), nozzle_max: L("dyse"), bed_min: L("bord"), bed_max: L("bord"), chamber: L("kammer"), chamber_min: L("kammer"), chamber_max: L("kammer"),
  preheat: L("forvarmning"), dry_temp: L("tørring"), dry_time: L("tørring"), shore_a: L("hårdhed"), shore_d: L("hårdhed"), nominal_g: L("vægt pr. rulle"),
  empty_g: L("tom spole"), gtin: "EAN", low_g: L("advarsel"), notes: L("noter"), tags: L("egenskaber"), catalog_slug: L("katalog"), link: L("link"), price: L("pris") };
const FIL_KIND = { create: L("Oprettet"), edit: L("Rettet"), ai: L("Opdateret med AI") };
const FIL_SRC = { you: L("Dig"), ai: "AI", catalog: L("Kataloget"), partdb: "Part-DB", scan: "Scan", shop: L("Butik") };
const filFields = (ch, vals) => [...new Map(ch.map((x) => {
  const n = FNAME[x.k] || x.k, show = vals && (x.k === "price" || (x.k !== "notes" && x.k !== "link" && x.k !== "color" && x.k !== "colors2" && x.k !== "tags" && (x.new || "").length <= 14 && (x.old || "").length <= 14));
  return [n, show && (x.old || x.new) ? `${n} ${esc(x.old ?? "–")} → ${esc(x.new ?? "–")}` : x.k === "link" && !x.new && x.old ? L`link fjernet` : n];
})).values()];
const filWhen = (ts) => new Date(ts * 1000).toLocaleString(LOCALE, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
function filHist(h) {
  if (!h.length) return "";
  return L`<h2>Historik for filamentet</h2><div class="card" style="padding:.3rem .8rem">${h.map((e) => {
    const what = e.kind === "create" ? (e.src === "catalog" ? L("fra kataloget") : e.src === "partdb" ? L("fra Part-DB") : "") : filFields(e.changes || [], true).join(", ");
    return `<div class="lrow"><span class="muted small nowrap when">${esc(filWhen(e.ts))}</span><span class="grow" style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(FIL_KIND[e.kind] || e.kind)}${what ? ` <span class="muted">– ${what}</span>` : ""}</span><span class="small muted nowrap">${esc(FIL_SRC[e.src] || "")}</span></div>`;
  }).join("")}</div>`;
}

function editFilament(f, opts = {}) {
  f = f || { diameter: 1.75, color: "#888888" };
  let aiLinks = [];
  dialog(L`<h2>${f.id ? L("Ret filament") : L("Nyt filament")}</h2>
    <div class="aibox"><div class="row"><input id="aiQ" placeholder="Søg: link, EAN eller navn" title="Tomt felt: søger på filamentets eget navn"><button type="button" id="aiGo" title="Lad AI'en hente oplysningerne fra producentens side eller nettet – du vælger selv, hvad der bruges">🔎 Hent oplysninger</button></div><div id="aiRes" class="small"></div></div>
    <div class="form">
    ${FFORM.map(([k, l, t]) => k === "diameter" ? diaSelect(f[k]) : k === "color" ? colourField(f.color, l) : `<label class="f">${l}<input name="${k}" type="${t || "text"}" value="${esc(f[k] ?? "")}"></label>`).join("")}
    <label class="f full">Egenskaber (kommasepareret, fx silk, abrasive)<input name="tags" value="${esc((f.tags || []).join(", "))}"></label>
    <label class="f full">Noter<textarea name="notes">${esc(f.notes || "")}</textarea></label></div>
    <div class="row" style="margin-top:var(--sp-3)"><button class="pri">Gem</button></div>`,
  async (form) => {
    const b = {}; FFORM.forEach(([k]) => (b[k] = form[k].value)); b.tags = form.tags.value; b.notes = form.notes.value;
    b._src = $$(".aifilled", form).length || aiLinks.length ? "ai" : "you";      // the filament's history says who filled it in
    const addLink = async (id) => { for (const l of aiLinks) await post(`/api/filaments/${id}/links`, { ...l, _src: "ai" }).catch(() => {}); };
    if (f.id) { await run(() => put(`/api/filaments/${f.id}`, b), L("Gemt")); await addLink(f.id); render(); }
    else {
      const r = await run(() => post("/api/filaments", b), L("Oprettet")); await addLink(r.id); go(`#/filament/${r.id}`);
      // made from a scanned box: the spool is in your hand – ask for it right away (else it is in no stock and no "Latest")
      if (opts.scan) { await new Promise((ok) => setTimeout(ok, 350)); addSpools(await api(`/api/filaments/${r.id}`)); }
    }
  });
  const form = $("#dlgForm");
  wireColourField(form);
  $("#aiQ").onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); $("#aiGo").click(); } };
  $("#aiGo").onclick = async () => {
    // an empty search box means: look up this filament (its EAN, else brand + name from the fields below)
    const q = $("#aiQ").value.trim() || form.gtin.value.trim() || [form.brand.value, form.name.value].map((x) => x.trim()).filter(Boolean).join(" "); if (!q) return;
    const res = $("#aiRes"), btn = $("#aiGo");
    btn.disabled = true; res.innerHTML = `<div class="muted" style="margin-top:var(--sp-2)">${L("Søger … (op til et minut)")}</div>`;
    let r;
    try { r = await post("/api/ai/filament", { q, current: { brand: form.brand.value, name: form.name.value }, country: (navigator.language || "").split("-")[1] || "" }); }
    catch (e) { res.innerHTML = `<div class="issue warn" style="margin-top:var(--sp-2)">${esc(e.message)}${/Indstillinger|Settings/.test(e.message) ? ` <a href="#/settings?tab=kilder" data-close>${L("Åbn Indstillinger")}</a>` : ""}</div>`; $$("[data-close]", res).forEach((a) => (a.onclick = () => $("#dlg").close())); return; }
    finally { btn.disabled = false; }
    const F = r.fields, lbl = AI_LBL(), rows = [], FS = r.field_sources || {};
    const host = (u) => (u || "").replace(/^https?:\/\/(www\.)?([^/]+).*/, "$2");
    const cur = (k) => k === "tags" ? form.tags.value : (form[k] ? form[k].value : "");
    // 1) where it was found: every shop with its price and spool size (favourites first, also "not found there"), and the maker's page
    const OF = r.offers || (F.product_url ? [{ url: F.product_url, shop: "", price: F.price ?? null, currency: F.currency || null, net_g: F.nominal_g ?? null }] : []);
    const firstP = OF.findIndex((o) => o.price != null && !o.none);
    const place = (cb, name, extra, price, size) => `<div class="aiplace">${cb}<span class="ap-n">${name}${extra ? ` <span class="muted ap-x">· ${extra}</span>` : ""}</span><span class="ap-p">${price}</span><span class="ap-g muted">${size}</span></div>`;
    const places = OF.map((o, i) => o.none
      ? place(`<input type="checkbox" disabled>`, `<span class="muted">★ ${esc(o.shop)}</span>`, "", `<span class="muted">${L("ikke fundet der")}</span>`, "")
      : place(`<input type="checkbox" data-ai="offer" data-i="${i}" ${i === firstP ? "checked" : ""}>`, `<a href="${esc(o.url)}" target="_blank" rel="noopener">${o.fav ? "★ " : ""}${esc(o.shop || host(o.url))} ↗</a>`,
          o.fav ? L("foretrukken") : "", o.price != null ? `<b>${esc(Number(o.price).toLocaleString(LOCALE, { minimumFractionDigits: 2, maximumFractionDigits: 2 }))} ${esc(o.currency || "")}</b>` : `<span class="muted">${L("ingen pris")}</span>`, o.net_g ? gr(o.net_g) : ""));
    if (F.maker_url && !OF.some((o) => o.url === F.maker_url)) places.push(place(`<input type="checkbox" data-ai="maker" checked>`, `<a href="${esc(F.maker_url)}" target="_blank" rel="noopener">${esc(host(F.maker_url))} ↗</a>`, L("producentens side"), `<span class="muted">${L("ingen pris")}</span>`, ""));
    // 2) one overview of the fields – each suggestion with the page it came from
    for (const k of [...FFORM.map(([k]) => k), "tags"]) {
      if (F[k] == null) continue;
      const now = cur(k), sug = Array.isArray(F[k]) ? F[k].join(", ") : String(F[k]);
      const same = k === "diameter" ? parseFloat(now) === parseFloat(sug) : now.toLowerCase() === sug.toLowerCase();
      if (same) continue;
      rows.push(`<tr><td><input type="checkbox" data-ai="${k}" ${now && !(k === "color" && /^#888888$/i.test(now)) ? "" : "checked"}></td><td class="muted">${esc(lbl[k] || k)}</td><td class="muted">${now ? aiVal(k, now) : "–"}</td><td><b>${aiVal(k, F[k])}</b></td><td class="muted aifrom">${FS[k] ? `<a href="${esc(FS[k])}" target="_blank" rel="noopener">${esc(host(FS[k]))}</a>` : ""}</td></tr>`);
    }
    const src = r.sources.map((u) => `<a href="${esc(u)}" target="_blank" rel="noopener">${esc(host(u))}</a>`).join(", ");
    const warn = (r.warnings || []).map((w) => `<div class="issue warn" style="margin-top:var(--sp-2)">${esc(LS(w))}</div>`).join("");
    const nPl = OF.filter((o) => !o.none).length + (F.maker_url && !OF.some((o) => o.url === F.maker_url) ? 1 : 0);
    res.innerHTML = warn + (rows.length || places.length
      ? `${places.length ? `<h4 class="aih">${L("Fundet hos")} <span class="muted">· ${nPl === 1 ? L("1 sted") : L`${nPl} steder`}</span></h4><div class="aiplaces">${places.join("")}</div>` : ""}
        ${rows.length ? `<h4 class="aih">${L("Parametre")}</h4><table class="aitab"><tr><th></th><th>${L("Felt")}</th><th>${L("Nu")}</th><th>${L("Forslag")}</th><th>${L("Fra")}</th></tr>${rows.join("")}</table>` : ""}
        <div class="row" style="margin-top:var(--sp-2)"><button type="button" class="sm pri" id="aiUse">${L("Brug valgte")}</button><span class="muted">${esc(r.model)}${r.cost != null ? ` · $${(+r.cost).toFixed(4)}` : ""}</span></div>
        <div class="muted" style="margin-top:var(--sp-1)">${L("Tjek forslagene – AI'en kan tage fejl. Intet gemmes, før du trykker Gem.")}${src ? " " + L`Kilder: ${src}` : ""}</div>`
      : `<div class="muted" style="margin-top:var(--sp-2)">${L("Intet nyt fundet – felterne passer allerede, eller siden havde ikke oplysningerne.")} ${src}</div>`);
    if ((r.warnings || []).some((w) => /anden EAN|different EAN/.test(w))) $$("[data-ai]:checked", res).forEach((c) => (c.checked = false));   // probably another product: nothing ticked
    if ($("#aiUse")) $("#aiUse").onclick = () => {
      let n = 0;
      $$("[data-ai]:checked", res).forEach((c) => {
        const k = c.dataset.ai; n++;
        if (k === "offer") { const o = OF[+c.dataset.i]; aiLinks.push({ url: o.url, kind: "buy", label: o.shop || "", price: o.price ?? null, currency: o.currency || "" }); return; }
        if (k === "maker") { aiLinks.push({ url: F.maker_url, kind: "product", label: "Producentens produktside" }); return; }
        const v = Array.isArray(F[k]) ? F[k].join(", ") : String(F[k]);
        const el = form[k]; if (!el) return;
        if (k === "color" && el.setColour) { el.setColour(v); $("#colSel", form)?.classList.add("aifilled"); return; }
        el.value = k === "diameter" ? (parseFloat(v) >= 2.3 ? "2.85" : "1.75") : v;
        el.classList.add("aifilled");
      });
      if (r.id) post("/api/ai/used", { id: r.id, used: n, offered: $$("[data-ai]", res).length }).catch(() => {});
      res.innerHTML = `<div class="issue ok" style="margin-top:var(--sp-2)">${L`${n} felter udfyldt – tjek dem og tryk Gem.`}</div>`;
    };
  };
  if (opts.ai) { $("#aiQ").value = opts.ai; $("#aiGo").click(); }   // started from a scanned unknown barcode
}

route("filament", async ([id]) => {
  const [f, comp, pool] = await Promise.all([api(`/api/filaments/${id}`), api(`/api/filaments/${id}/printers`), poolStock()]);
  await locs();
  const links = { product: [], buy: [], datasheet: [], other: [] };
  f.links.forEach((l) => (links[l.kind] || links.other).push(l));
  setTimeout(() => filamentRuns(f.id), 0);
  const TT = typTemps(f.type, f.name);
  // what is missing, in words – and how to fill it in
  const hasPrice = f.links.some((l) => l.price != null);
  const miss = [!(f.nozzle_min || f.nozzle_max) && L("dysetemperatur"), !(f.bed_min || f.bed_max) && L("pladetemperatur"), !f.nominal_g && L("vægt pr. rulle"),
    !f.empty_g && L("tom spoles vægt (bruges når rullen vejes)"), !hasPrice && L("pris (til lagerværdi)")].filter(Boolean);
  const canTyp = (!(f.nozzle_min || f.nozzle_max) && TT.nozzle) || (!(f.bed_min || f.bed_max) && TT.bed);
  // can it be printed? one line when all is fine – a line per printer only where there is something to say
  const bad = comp.filter((p) => !p.ok || (p.issues || []).some((i) => i.level !== "ok"));
  const printLine = !comp.length ? "" : !bad.length
    ? `<div class="issue ok" style="margin:0 0 .8rem">${comp.length === 1 ? L`Kan printes på ${esc(comp[0].printer)}` : L`Kan printes på alle dine printere (${esc(comp.map((p) => p.printer).join(", "))})`}</div>`
    : Object.values(bad.reduce((g, p) => {          // printers with the same problems share one line
        const t = (p.issues || []).filter((i) => i.level !== "ok").map((i) => i.text).join(" · ") || L("Problem");
        (g[t] = g[t] || { t, ok: p.ok, names: [] }).names.push(p.printer); return g;
      }, {})).map((x) => `<div class="issue ${x.ok ? "warn" : "error"}" style="margin:0 0 .8rem"><span><b>${esc(x.names.length === comp.length && comp.length > 1 ? L("Alle dine printere") : x.names.join(", "))}:</b> ${esc(x.t)}</span></div>`).join("")
      + (comp.length > bad.length ? `<div class="issue ok" style="margin:0 0 .8rem">${L`Kan printes på ${esc(comp.filter((p) => !bad.includes(p)).map((p) => p.printer).join(", "))}`}</div>` : "");
  const prusa = !hasPrice && (/prusament|prusa/i.test(f.brand || "") || (f.links || []).some((l) => /prusa3d\.com/.test(l.url || "")));
  const missHtml = miss.length ? `<div class="issue warn withbtn" style="margin:0 0 .8rem"><span>${L("Mangler:")} ${miss.map(esc).join(", ")}.</span><span class="ibtns">${canTyp ? `<button class="sm" id="useTyp">${L`Brug typiske temperaturer for ${esc(TT.k)}`}</button>` : ""}${prusa ? `<button class="sm" id="prusaPrice">${L("Hent pris fra Prusa")}</button>` : ""}<button class="sm" id="edit2">${L("Ret")}</button></span></div><div id="prusaRes"></div>` : "";
  app.innerHTML = L`<p class="small"><a href="#/filaments">← Filamenter</a></p>
  <div class="hero"><div>${f.image ? `<img class="main" src="${esc(f.image)}" alt="">` : `<div class="ph"><div class="disc" style="background:${esc(f.color || "#ccc")}"></div></div>`}</div>
  <div><div class="row sp"><h1>${sw(f.color)} ${esc(f.brand)} ${esc(f.name)}</h1><div class="row"><button id="edit">Ret</button><button id="delF" class="del">Slet</button></div></div>
    <div class="row" style="margin:-.5rem 0 .8rem"><a class="pill acc" href="#/glossary?m=${encodeURIComponent(f.type || "")}" title="Hvad er ${esc(f.type || "")}?">${mt(f.type, "?")}</a>${shownTags(f.tags).map((t) => `<span class="pill">${esc(tagName(t))}</span>`).join(" ")}</div>
    ${friendLine(friendHas(pool, f.brand, f.name))}
    ${matLine(f.type, f.name)}${missHtml}${printLine}
    <div class="card facts">
      <div><div class="muted small">På lager</div><div class="big">${gr(f.remaining_g)}</div><div class="small muted">${f.spools_active} aktive ruller${f.low_g ? L` · advarsel under ${gr(f.low_g)}` : ""}</div></div>
      <div><dl class="kv"><dt>Dyse</dt><dd>${rangeOr(f.nozzle_min, f.nozzle_max, TT.nozzle, TT.k)}</dd><dt>Plade</dt><dd>${rangeOr(f.bed_min, f.bed_max, TT.bed, TT.k)}</dd>
        <dt>Kammer</dt><dd>${f.chamber ? f.chamber + " °C" : f.chamber_min || f.chamber_max ? range(f.chamber_min, f.chamber_max) : `<span class="miss" title="${esc(L("Ingen kammertemperatur angivet – de fleste materialer kræver ikke opvarmet kammer"))}">${L("ikke angivet")}</span>`}</dd><dt>Tørring</dt><dd>${f.dry_temp ? `${f.dry_temp} °C${f.dry_time ? " · " + (f.dry_time >= 60 ? (f.dry_time / 60).toLocaleString(LOCALE) + " t" : f.dry_time + " min") : ""}` : `<span class="miss" title="${esc(L("Ikke angivet for dette filament – tryk Ret for at angive det"))}">${L("ikke angivet")}</span>`}</dd></dl></div>
      <div><dl class="kv"><dt>Diameter</dt><dd>${f.diameter ?? "–"} mm</dd><dt>Densitet</dt><dd>${f.density ?? "–"}</dd><dt>Rulle</dt><dd>${f.nominal_g ? L`${gr(f.nominal_g)} netto` : `<span class="miss">${L("ikke angivet")}</span>`}</dd><dt>Tom spole</dt><dd>${f.empty_g ? gr(f.empty_g) : `<span class="miss" title="${esc(L("Uden den kan restvægten ikke regnes ud, når rullen vejes"))}">${L("ikke angivet")}</span>`}</dd><dt>EAN</dt><dd>${f.gtin ? esc(f.gtin) : `<span class="muted">${L("ingen")}</span>`}</dd></dl></div>
    </div>
    ${f.notes ? `<div class="card" style="margin-top:var(--sp-3);white-space:pre-wrap">${esc(f.notes)}</div>` : ""}
  </div></div>

  <div id="fRuns"></div>
  <div class="row sp h2row"><h2>Ruller</h2><button class="pri sm" id="addS">+ Tilføj rulle(r)</button></div>
  <div class="list">${f.spools.map(spoolItem).join("") || L`<div class="small muted">Ingen ruller endnu.</div>`}</div>

  <div class="lpgrid">
  <div class="card"><h3 class="chead">Links</h3>${f.links.length ? `<div class="lrows">${[...f.links].sort((x, y) => (x.kind !== "product") - (y.kind !== "product")).map((l) => { const h = (l.url || "").replace(/^https?:\/\/(www\.)?([^/]+).*/, "$2"); return `<div class="lrow2"><span class="ltag k-${esc(l.kind)}">${esc(LINK[l.kind] || l.kind)}</span><a class="lname" href="${esc(l.url)}" target="_blank" rel="noopener" title="${esc(l.url)}">${esc(l.label && l.label !== h ? LS(l.label) : h)}${l.label && l.label !== h ? ` <span class="muted small">${esc(h)}</span>` : ""} ↗</a><span class="lprice">${l.price != null ? `${l.price.toLocaleString(LOCALE)} ${esc(l.currency || "")}` : ""}</span><span class="lbtns">${L`<button class="sm" data-el="${l.id}">Ret</button>`}<button class="sm del" data-dl="${l.id}" title="${esc(L("Slet"))}">✕</button></span></div>`; }).join("")}</div>` : L`<div class="muted small">Ingen links endnu.</div>`}
    <div class="row cbtns"><button class="sm" id="addL">+ Tilføj link</button>
    <a class="btn sm" target="_blank" rel="noopener" href="https://www.google.com/search?tbm=shop&q=${encodeURIComponent(L`${f.brand} ${f.name} ${f.type} filament`)}">Find priser ↗</a></div></div>

  <div class="card"><h3 class="chead">Billeder</h3>${f.images.length ? `<div class="thumbs">${f.images.map((i, n) => `<figure><a href="${esc(i.src)}" target="_blank"><img src="${esc(i.src)}" loading="lazy" alt=""></a>${n ? L`<button class="sm tmain" data-im="${i.id}">Gør til hoved</button>` : L`<span class="pill acc tmain">★ Hovedbillede</span>`}<button class="sm del tdel" data-di="${i.id}" title="${esc(L("Slet"))}">✕</button></figure>`).join("")}</div>` : L`<div class="muted small">Ingen billeder endnu.</div>`}
    <div class="row cbtns"><label class="btn sm">📷 Upload billede<input type="file" id="upl" accept="image/*" multiple hidden></label><button class="sm" id="addU">🔗 Billede fra adresse</button><button class="sm" id="getImg" title="${esc(L("Henter billedet fra producentens egen side – ellers fra en forhandler, du har link til"))}">🌐 Hent fra producenten</button></div></div>
  </div>
  ${filHist(f.history || [])}`;

  $("#edit").onclick = () => editFilament(f);
  if ($("#edit2")) $("#edit2").onclick = () => editFilament(f);
  if ($("#prusaPrice")) $("#prusaPrice").onclick = async () => {
    const b = $("#prusaPrice"), out = $("#prusaRes"); b.disabled = true; out.innerHTML = `<div class="muted small" style="margin:-.4rem 0 .8rem">${L("Henter prisen hos Prusa …")}</div>`;
    try {
      const r = await post(`/api/filaments/${f.id}/prusa-price`, {});
      out.innerHTML = `<div class="card" style="margin:-.3rem 0 .8rem;padding:.6rem .8rem"><div class="row sp" style="align-items:center"><div><div class="small muted">${L("Prusa skriver")}</div>
        <b>${esc(r.title || "")}</b><div>${esc(money(r.price, r.currency))} ${L("med moms")} · <a href="${esc(r.url)}" target="_blank" rel="noopener">prusa3d.com ↗</a></div></div>
        <button class="pri sm" id="prusaTake">${L("Overfør")}</button></div></div>`;
      $("#prusaTake").onclick = async () => { await run(() => post(`/api/filaments/${f.id}/links`, { url: r.url, kind: "buy", label: "Prusa", price: r.price, currency: r.currency }), L("Pris gemt")); render(); };
    } catch (e) { out.innerHTML = `<div class="issue warn" style="margin:-.4rem 0 .8rem">${esc(LS(e.message))}</div>`; }
    finally { b.disabled = false; }
  };
  if ($("#useTyp")) $("#useTyp").onclick = async () => {
    const b = {};
    if (!(f.nozzle_min || f.nozzle_max) && TT.nozzle) [b.nozzle_min, b.nozzle_max] = TT.nozzle;
    if (!(f.bed_min || f.bed_max) && TT.bed) [b.bed_min, b.bed_max] = TT.bed;
    await run(() => put(`/api/filaments/${f.id}`, b), L`Typiske værdier for ${TT.k} sat – ret dem gerne til rullens egne`); render();
  };
  $("#delF").onclick = async () => { if (await confirmDlg(L`Slet ${esc(f.brand)} ${esc(f.name)}?`)) { await run(() => del(`/api/filaments/${f.id}`), L("Slettet")); go("#/filaments"); } };
  $("#addS").onclick = () => addSpools(f);
  $("#addL").onclick = () => editLink(f.id, null);
  $$("[data-el]").forEach((b) => (b.onclick = () => editLink(f.id, f.links.find((l) => l.id === +b.dataset.el))));
  $$("[data-dl]").forEach((b) => (b.onclick = async () => { await run(() => del(`/api/links/${b.dataset.dl}`)); render(); }));
  $$("[data-im]").forEach((b) => (b.onclick = async () => { await run(() => post(`/api/images/${b.dataset.im}/main`)); render(); }));
  $$("[data-di]").forEach((b) => (b.onclick = async () => { if (await confirmDlg(L("Slet billedet?"))) { await run(() => del(`/api/images/${b.dataset.di}`)); render(); } }));
  $("#upl").onchange = async (e) => {
    for (const file of e.target.files) { const fd = new FormData(); fd.append("file", file); await run(() => api(`/api/filaments/${f.id}/images`, { method: "POST", body: fd })); }
    toast(L("Billede gemt")); render();
  };
  const fetchImg = async (quiet) => {
    try { const r = await post(`/api/filaments/${f.id}/images/online`, {}); if (!quiet) toast(r.maker ? L`Billede hentet fra producenten (${r.host})` : L`Producentens side blev ikke fundet – billedet er fra ${r.host}`); render(); }
    catch (e) { if (!quiet) toast(e.message, true); }
  };
  $("#getImg").onclick = () => fetchImg(false);
  if (!f.images.length && !triedImg.has(f.id)) { triedImg.add(f.id); fetchImg(true); }
  $("#addU").onclick = () => dialog(L`<h2>Billede fra adresse</h2><label class="f">Billedets adresse (URL)<input name="url" type="url" required placeholder="https://…"></label>
    <label class="row small" style="margin-top:var(--sp-2)"><input type="checkbox" name="copy" checked> Gem en kopi her, så billedet virker selv hvis siden forsvinder</label>
    <div class="row" style="margin-top:var(--sp-3)"><button class="pri">Tilføj</button></div>`,
  async (form) => { await run(() => post(`/api/filaments/${f.id}/images/url`, { url: form.url.value, copy: form.copy.checked }), L("Billede tilføjet")); render(); });
});

function editLink(fid, l) {
  l = l || { kind: "buy", currency: "DKK" };
  dialog(L`<h2>${l.id ? L("Ret link") : L("Nyt link")}</h2><div class="form">
    <label class="f">Type<select name="kind">${Object.entries(LINK).map(([k, v]) => `<option value="${k}" ${l.kind === k ? "selected" : ""}>${v}</option>`).join("")}</select></label>
    <label class="f">Navn (fx butik)<input name="label" value="${esc(l.label || "")}" placeholder="fx 3DJake"></label>
    <label class="f full">Adresse<input name="url" type="url" required value="${esc(l.url || "")}" placeholder="https://…"></label>
    <label class="f">Pris<span class="pricecur"><input name="price" inputmode="decimal" value="${esc(l.price ?? "")}">${curSel("currency", l.currency)}</span></label></div>
    <div class="row" style="margin-top:var(--sp-3)"><button class="pri">Gem</button></div>`,
  async (form) => {
    const b = { kind: form.kind.value, label: form.label.value, url: form.url.value, price: form.price.value, currency: form.currency.value };
    const r = await run(() => (l.id ? put(`/api/links/${l.id}`, b) : post(`/api/filaments/${fid}/links`, b)), L("Gemt"));
    if (r && r.learned) toast(L`Ny butik lært: ${esc(new URL(b.url).host)} – den læses nu, så brandets andre filamenter kommer i kataloget`);
    render();
  });
}

async function addSpools(f, like = {}) {   // like: a spool to copy place and price from
  const nx = await api("/api/next-code").catch(() => ({}));
  dialog(L`<h2>Tilføj rulle(r)</h2><p class="muted small">${esc(f.brand)} ${esc(f.name)}${nx.code ? L` · næste nummer: <b>${esc(nx.code)}</b>` : ""}</p><div class="form">
    <label class="f">Antal<input name="count" type="number" min="1" max="50" value="1"></label>
    <label class="f">Filament pr. rulle (g)<input name="remaining_g" inputmode="decimal" value="${esc(f.nominal_g ?? 1000)}"></label>
    <label class="f">Placering<select name="location_id">${locOptions(like.location_id)}</select></label>
    <label class="f">Pris pr. rulle<span class="pricecur"><input name="price" inputmode="decimal" value="${esc(like.price ?? "")}">${curSel("currency", like.currency)}</span></label>
    <label class="f full">NFC-tag (kun ved 1 rulle)<input name="nfc_uid" placeholder="fx E004015012345678"></label></div>
    <div class="row" style="margin-top:var(--sp-3)"><button class="pri">Tilføj</button></div>`,
  async (form) => {
    const r = await run(() => post("/api/spools", { filament_id: f.id, count: form.count.value, remaining_g: form.remaining_g.value, location_id: form.location_id.value || null, price: form.price.value, currency: form.currency.value, nfc_uid: form.nfc_uid.value }));
    toast(L`Oprettet: ${r.codes.join(", ")}`); render();
  });
}

// ------------------------------------------------------------------ spools
// colour families for the spool filter – hue in degrees; neighbours along the rainbow are shown too
const COLOURS = [
  ["red", L("Rød"), "#e03131", 0], ["orange", L("Orange"), "#f76707", 28], ["gold", L("Guld"), "#e8b400", 45], ["yellow", L("Gul"), "#fcc419", 55],
  ["lime", L("Lime"), "#94d82d", 85], ["green", L("Grøn"), "#2f9e44", 125], ["teal", L("Turkis"), "#12b886", 165], ["cyan", L("Cyan"), "#15aabf", 190],
  ["blue", L("Blå"), "#1c7ed6", 218], ["violet", L("Violet"), "#7048e8", 258], ["purple", L("Lilla"), "#ae3ec9", 285], ["pink", L("Pink"), "#e64980", 330],
  ["brown", L("Brun"), "#8d5524", null], ["white", L("Hvid"), "#ffffff", null], ["grey", L("Grå"), "#adb5bd", null], ["black", L("Sort"), "#212529", null],
];
function hsl(hex) {
  const m = /^#?([0-9a-f]{6})$/i.exec(String(hex || "").trim());
  if (!m) return null;
  const n = parseInt(m[1], 16), r = (n >> 16) / 255, g = ((n >> 8) & 255) / 255, b = (n & 255) / 255;
  const mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2, d = mx - mn;
  const sat = d === 0 ? 0 : d / (1 - Math.abs(2 * l - 1));
  let h = 0;
  if (d) h = mx === r ? 60 * (((g - b) / d) % 6) : mx === g ? 60 * ((b - r) / d + 2) : 60 * ((r - g) / d + 4);
  return { h: (h + 360) % 360, s: sat, l };
}
const hueDist = (a, b) => { const d = Math.abs(a - b) % 360; return d > 180 ? 360 - d : d; };
// colour words in filament names (English and Danish) – a spool called "Light Grey" is grey whatever its colour code says
const COLOUR_WORDS = { red: /\b(red|rød|crimson|scarlet|burgundy|bordeaux|ruby)/i, orange: /\b(orange|tangerine|amber)/i, gold: /\b(gold|guld|brass|messing|bronze)/i,
  yellow: /\b(yellow|gul|lemon|citron)/i, lime: /\b(lime|neon green|chartreuse)/i, green: /\b(green|grøn|olive|oliven|army|mint|jade|emerald)/i,
  teal: /\b(teal|turquoise|turkis|petrol)/i, cyan: /\b(cyan|aqua|sky|azure)/i, blue: /\b(blue|blå|navy|cobalt|marine|ultramarine)/i,
  violet: /\b(violet|indigo|lavender|lavendel)/i, purple: /\b(purple|lilla|magenta|plum|grape)/i, pink: /\b(pink|rosa|rose|lyserød|fuchsia|coral)/i,
  brown: /\b(brown|brun|chocolate|coffee|kaffe|wood|træ|beige|tan|sand|terracotta|copper|kobber)/i,
  white: /\b(white|hvid|ivory|cream|natural|natur|transparent|clear|klar)/i, grey: /\b(gr[ae]y|grå|silver|sølv|graphite|grafit|titan|steel|stål|concrete|beton|ash)/i,
  black: /\b(black|sort|jet|onyx|carbon|charcoal|kul|anthracite|antracit)/i };
// how close a colour is to a family: 0 = right in it, larger = further away, null = not shown.
// Broad on purpose: neighbours along the rainbow (and light/dark greys next to white/black) are shown after the exact matches.
function colourScore(hex, fam, name) {
  const byName = COLOUR_WORDS[fam] && COLOUR_WORDS[fam].test(String(name || ""));
  const c = hsl(hex);
  if (!c) return byName ? 0 : null;
  const grey = c.s < 0.22 || c.l > 0.94 || c.l < 0.08;
  const brown = !grey && c.h >= 10 && c.h <= 50 && c.l < 0.45;
  const [key, , , hue] = COLOURS.find((x) => x[0] === fam) || [];
  let d = null;
  if (key === "white") d = grey ? (c.l >= 0.55 ? (1 - c.l) * 0.6 : null) : c.l > 0.8 ? 0.4 + (1 - c.l) : null;
  else if (key === "black") d = grey ? (c.l <= 0.45 ? c.l * 0.6 : null) : c.l < 0.2 ? 0.4 + c.l : null;
  else if (key === "grey") d = grey ? Math.abs(c.l - 0.55) * 0.5 : c.s < 0.35 ? 0.5 + c.s : null;
  else if (key === "brown") d = brown ? 0 : !grey && (c.h <= 50 || c.h >= 345) && c.l < 0.6 ? 0.5 : null;
  else if (!grey && hue != null && !(brown && !["red", "orange", "gold", "yellow"].includes(key))) { const h = hueDist(c.h, hue); d = h <= 60 ? h / 60 : null; }
  return byName ? 0 : d;
}
// the colour in words, for when the dot is not enough: the nearest family, lighter or darker
function colourName(hex) {
  const c = hsl(hex); if (!c) return "";
  let best = null;
  for (const [k, n] of COLOURS) { const d = colourScore(hex, k, ""); if (d != null && (!best || d < best[0])) best = [d, k, n]; }
  if (!best) return "";
  const [, k, n] = best, plain = ["white", "black"].includes(k);
  const tone = plain ? "" : c.l > 0.72 ? L("lys") : c.l < 0.3 ? L("mørk") : "";
  return tone ? `${tone} ${n.toLowerCase()}`.replace(/^./, (x) => x.toUpperCase()) : n;
}
// the maker's colour name, read from the filament's name: "PVB Natural Transparent 500g" → "Natural Transparent"
const SEE_THROUGH = /\b(transparent|translucent|clear|klar|gennemsigtig|natural|natur)\b/i;
const COLOURISH = new RegExp([...Object.values(COLOUR_WORDS).map((r) => r.source.replace(/^\\b/, "")), "transparent|translucent|clear|klar|gennemsigtig|galaxy|neon|pastel|metallic|pearl"].join("|"), "i");
const NOT_COLOUR = /^(pla|petg|pctg|abs|asa|pc|pa\d*|pa-?cf|tpu|tpe|pvb|pp|pva|hips|cpe|blend|basic|pro|plus|hyper|high|speed|matte|matt|silk|cf\d*|gf\d*|carbon|fiber|fibre|esd|hs|hf|prusament|filament|\d.*)$/i;
function makerColour(name, brand) {
  const w = String(name || "").replace(new RegExp("^" + String(brand || "").replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\s*", "i"), "").split(/\s+/).filter(Boolean);
  const i = w.findIndex((x) => COLOURISH.test(x) && !/^\d/.test(x)); if (i < 0) return "";
  let j = i; while (j > 0 && !NOT_COLOUR.test(w[j - 1]) && !/\d/.test(w[j - 1]) && j > i - 2) j--;     // "Mango Yellow", "Galaxy Black"
  return w.slice(j).filter((x) => !/^\d+(\.\d+)?\s*(k?g|kg|mm)$/i.test(x) && !/^\d/.test(x)).join(" ");
}
function colourInfo(el) {
  const row = el.closest("tr, .item, .lrow, .latest, .fband, .card, .ksib");
  const a = row && row.querySelector("a[href^='#/filament/']");
  const full = (a ? a.textContent : (row && (row.querySelector(".t, .fbname, h1") || {}).textContent) || "").trim();
  const brand = full.split(/\s+/)[0] || "";
  const maker = makerColour(full, brand), guess = el.dataset.hex ? colourName(el.dataset.hex) : "";
  return { maker, guess, see: SEE_THROUGH.test(maker || full) || (el.dataset.hex || "").toLowerCase() === "#e8eef0", full };
}
const colDot = (hex, see, cls) => hex ? `<span class="${cls}${see ? " see" : ""}"><i style="background:${esc(hex)}"></i></span>` : `<span class="${cls} nocol"></span>`;
const colTitle = (c, hex) => c.maker || c.guess || (hex ? L("Ukendt farve") : L("Ingen farve angivet"));
function showColour(el) {
  const c = colourInfo(el), hex = el.dataset.hex;
  dialog(`<div class="colpop">${colDot(hex, c.see, "bigsw")}<div><div class="colname">${esc(colTitle(c, hex))}</div>
    ${c.see ? `<div>${L("Gennemsigtig")}</div>` : ""}
    ${!hex ? `<div class="muted small">${L("Filamentet har ingen farve gemt – sæt den under Ret filament")}</div>` : c.maker && c.guess ? `<div class="muted small">${L`ligner ${esc(c.guess.toLowerCase())} på skærmen`}</div>` : !c.maker ? `<div class="muted small">${L("gættet ud fra farven på skærmen")}</div>` : ""}
    ${c.full ? `<div class="muted small" style="margin-top:var(--sp-1)">${esc(c.full)}</div>` : ""}</div></div>`, null);
  // closing the pop-up gives the focus back to the dot, which then shows a focus ring (cut off by its row) – drop it
  $("#dlg").addEventListener("close", () => { try { el.blur(); } catch {} }, { once: true });
}
// capture phase: a dot inside a row link shows the colour instead of opening the row
document.addEventListener("click", (e) => { const el = e.target.closest(".sw[data-hex]"); if (el && !el.closest("button, label, .chip, #dlg, .aitab")) { e.preventDefault(); e.stopPropagation(); showColour(el); } }, true);
// hover: a small card with the colour bigger and its name (mouse only – touch uses the click)
let colTip = null;
document.addEventListener("pointerover", (e) => {
  const el = e.pointerType === "mouse" && e.target.closest?.(".sw[data-hex]"); if (!el || el.closest("#dlg")) return;
  const c = colourInfo(el);
  colTip?.remove(); colTip = document.createElement("div"); colTip.className = "coltip";
  colTip.innerHTML = `${colDot(el.dataset.hex, c.see, "midsw")}<span><b>${esc(colTitle(c, el.dataset.hex))}</b>${c.see ? `<br><span>${L("Gennemsigtig")}</span>` : ""}${!el.dataset.hex ? `<br><span class="muted">${L("ingen farve gemt")}</span>` : !c.maker && c.guess ? `<br><span class="muted">${L("gættet ud fra skærmfarven")}</span>` : ""}</span>`;
  document.body.appendChild(colTip);
  const r = el.getBoundingClientRect(), t = colTip.getBoundingClientRect();
  colTip.style.left = Math.max(6, Math.min(innerWidth - t.width - 6, r.left + r.width / 2 - t.width / 2)) + "px";
  colTip.style.top = (r.top - t.height - 8 < 6 ? r.bottom + 8 : r.top - t.height - 8) + "px";
});
document.addEventListener("pointerout", (e) => { if (colTip && e.target.closest?.(".sw[data-hex]")) { colTip.remove(); colTip = null; } });
addEventListener("scroll", () => { colTip?.remove(); colTip = null; }, { passive: true });
document.addEventListener("keydown", (e) => { if ((e.key === "Enter" || e.key === " ") && e.target.matches?.(".sw[data-hex]")) { e.preventDefault(); showColour(e.target); } });
route("spools", async (_, q) => {
  await locs();
  const st = q.status || "active";
  const [list, pl] = await Promise.all([api(`/api/spools?status=${st}${q.location ? "&location_id=" + q.location : ""}`), VERSION.demo || st !== "active" ? null : api("/api/pool/stock").catch(() => null)]);
  // friends' spools (shared in the pool with their K-numbers): same K-box, their name tag after the name – never their places
  const FR = (pl?.members || []).flatMap((m) => (m.items || []).flatMap((it) => (it.ks || []).map((k) => ({ who: m.name, code: k.k, remaining_g: k.g, filament: { brand: it.brand, name: it.name, type: it.type, color: it.color } }))));
  const frNames = [...new Set(FR.map((x) => x.who))];
  let F = {};
  try { F = JSON.parse(lsGet("spoolFilter") || "{}"); } catch { F = {}; }
  if (q.type || q.q) F = { type: q.type || "", q: q.q || "" };     // a link with a material or search starts from that alone
  const uniq = (fn) => [...new Set(list.map(fn).filter(Boolean))].sort((a, b) => a.localeCompare(b));
  const types = uniq((s) => s.filament && s.filament.type), brands = uniq((s) => s.filament && s.filament.brand), places = uniq((s) => s.location);
  const opt = (v, cur) => `<option value="${esc(v)}" ${cur === v ? "selected" : ""}>${esc(v)}</option>`;
  app.innerHTML = L`<div class="row sp"><h1>Ruller</h1><span class="muted small" id="fCount"></span></div>
    <div class="tabs">${[["active", L("Aktive")], ["empty", L("Tomme")], ["archived", L("Arkiverede")], ["all", L("Alle")]].map(([k, v]) => `<a href="#/spools?status=${k}" class="${st === k ? "on" : ""}">${v}</a>`).join("")}</div>
    <details class="card filters" ${matchMedia("(max-width: 700px)").matches && !(F.q || F.type || F.brand || F.loc || F.cond || F.colour) ? "" : "open"}><summary class="small muted">Filtre og sortering</summary>
      <div class="row" style="gap:.5rem;flex-wrap:wrap;margin-top:var(--sp-2)">
        <input id="fQ" placeholder="Søg: K-nummer, navn, brand…" value="${esc(F.q || "")}" style="flex:1;min-width:12rem">
        <select id="fType"><option value="">Alle materialer</option>${types.map((t) => opt(t, F.type)).join("")}</select>
        <select id="fBrand"><option value="">Alle producenter</option>${brands.map((t) => opt(t, F.brand)).join("")}</select>
        <select id="fLoc"><option value="">Alle placeringer</option>${places.map((t) => opt(t, F.loc)).join("")}</select>
        <select id="fCond"><option value="">Ny og brugt</option>
          ${[["new", L("Ny (uåbnet, fuld)")], ["used", L("Brugt (åbnet eller ikke fuld)")], ["low", L("Næsten tom (under 15 %)")], ["lent", L("Lånt ud")], ["nfc", L("Har NFC-tag")], ["nonfc", L("Mangler NFC-tag")]].map(([k, v]) => `<option value="${k}" ${F.cond === k ? "selected" : ""}>${v}</option>`).join("")}</select>
        ${frNames.length ? `<select id="fWho"><option value="">${L("Mine ruller")}</option><option value="all" ${F.who === "all" ? "selected" : ""}>${L("Mine og venners")}</option>${frNames.map((n) => `<option value="${esc(n)}" ${F.who === n ? "selected" : ""}>${L`Kun ${esc(n)}s`}</option>`).join("")}</select>` : ""}
        <select id="fSort">${[["code", L("Sortér: K-nummer")], ["least", L("Sortér: mindst tilbage")], ["most", L("Sortér: mest tilbage")], ["name", L("Sortér: navn")]].map(([k, v]) => `<option value="${k}" ${F.sort === k ? "selected" : ""}>${v}</option>`).join("")}</select>
        <button type="button" class="clearf" id="fClear" hidden>✕ Nulstil filtre</button>
      </div>
      <div class="row colours" style="gap:.3rem;flex-wrap:wrap;margin-top:var(--sp-2)"><span class="small muted">Farve:</span>
        ${COLOURS.map(([k, n, hex]) => `<button type="button" class="chip ${F.colour === k ? "on" : ""}" data-col="${k}" title="${esc(n)}"><span class="sw" style="background:${hex}"></span>${esc(n)}</button>`).join("")}
</div>
    </details>
    <div class="list" id="fList"></div>`;
  const draw = () => {
    lsSet("spoolFilter", JSON.stringify(F));
    const words = String(F.q || "").toLowerCase().split(/\s+/).filter(Boolean);
    const pool = !F.who ? list : F.who === "all" ? [...list, ...FR] : FR.filter((x) => x.who === F.who);
    let rows = pool.filter((s) => {
      const f = s.filament || {};
      if (F.type && f.type !== F.type) return false;
      if (F.brand && f.brand !== F.brand) return false;
      if (F.loc && s.location !== F.loc) return false;
      if (s.who && F.cond) return false;          // a friend's spool has no open/NFC/lent state here
      const full = s.pct == null || s.pct >= 98;
      if (F.cond === "new" && (s.opened_at || !full)) return false;
      if (F.cond === "used" && !(s.opened_at || !full)) return false;
      if (F.cond === "low" && !(s.pct != null && s.pct < 15)) return false;
      if (F.cond === "lent" && !s.loan_to) return false;
      if (F.cond === "nfc" && !["factory", "app"].includes(s.nfc_state)) return false;
      if (F.cond === "nonfc" && ["factory", "app"].includes(s.nfc_state)) return false;
      if (words.length) { const hay = [s.code, f.brand, f.name, f.type, s.location, s.slot].join(" ").toLowerCase(); if (!words.every((w) => hay.includes(w))) return false; }
      return true;
    }).map((s) => ({ s, c: F.colour ? colourScore((s.filament || {}).color, F.colour, (s.filament || {}).name) : 0 })).filter((x) => x.c != null);
    const num = (s) => parseInt(String(s.code).replace(/\D/g, "")) || 0;
    const by = { code: (a, b) => num(a.s) - num(b.s), least: (a, b) => (a.s.remaining_g ?? 1e9) - (b.s.remaining_g ?? 1e9), most: (a, b) => (b.s.remaining_g ?? -1) - (a.s.remaining_g ?? -1),
      name: (a, b) => ((a.s.filament || {}).brand + (a.s.filament || {}).name).localeCompare((b.s.filament || {}).brand + (b.s.filament || {}).name) }[F.sort || "code"];
    rows.sort((a, b) => (F.colour ? a.c - b.c : 0) || by(a, b));
    $("#fList").innerHTML = rows.map((x) => (x.s.who ? friendItem(x.s) : spoolItem(x.s))).join("") || L`<div class="card muted">Ingen ruller passer til filtrene.</div>`;
    $("#fCount").textContent = rows.length === pool.length ? L`${pool.length} ruller` : L`${rows.length} af ${pool.length} ruller`;
    $$("[data-col]").forEach((b) => b.classList.toggle("on", b.dataset.col === F.colour));
    const active = ["q", "type", "brand", "loc", "cond", "colour"].filter((k) => F[k]).length;
    $("#fClear").hidden = !active;
    $("#fClear").textContent = active > 1 ? L`✕ Nulstil ${active} filtre` : L("✕ Nulstil filter");
  };
  $("#fQ").oninput = (e) => { F.q = e.target.value; draw(); };
  if ($("#fWho")) $("#fWho").onchange = (e) => { F.who = e.target.value; draw(); };
  for (const [id, k] of [["#fType", "type"], ["#fBrand", "brand"], ["#fLoc", "loc"], ["#fCond", "cond"], ["#fSort", "sort"]]) $(id).onchange = (e) => { F[k] = e.target.value; draw(); };
  $$("[data-col]").forEach((b) => (b.onclick = () => { F.colour = F.colour === b.dataset.col ? "" : b.dataset.col; draw(); }));
  $("#fClear").onclick = () => { F = { sort: F.sort }; $("#fQ").value = ""; ["#fType", "#fBrand", "#fLoc", "#fCond"].forEach((i) => ($(i).value = "")); draw(); };
  draw();
});

const dday = (v) => { if (!v) return "–"; const d = new Date(v + "T12:00"); return isNaN(d) ? esc(v) : d.toLocaleDateString(LOCALE, { day: "numeric", month: "short", year: "numeric" }); };

route("spool", async ([id]) => {
  const [s] = await Promise.all([api(`/api/spools/${id}`), locs()]);
  const f = s.filament;
  const ff = await api(`/api/filaments/${f.id}`).catch(() => null);
  const TT = typTemps(f.type, ff ? ff.name : f.name);
  const fi = (k, v) => `<span class="fi"><span class="muted">${k}</span> ${v}</span>`;
  const fband = ff ? `<div class="card fband hasimg">${ff.image ? `<a href="#/filament/${ff.id}" class="fbimg"><img src="${esc(ff.image)}" alt="" loading="lazy"></a>`
    : `<button type="button" class="fbimg fbnoimg" id="fbAddImg" title="${esc(L("Tilføj et billede af filamentet"))}"><span>📷</span><span class="small">${L("Billede")}</span></button>`}<div class="fbbody"><div class="row sp chead"><b>${L("Filament")}</b><a class="small" href="#/filament/${ff.id}">${L("Alt om filamentet →")}</a></div><div class="fbname">${sw(ff.color)} <a href="#/filament/${ff.id}">${esc(ff.brand)} ${esc(ff.name)}</a></div>
      <div class="fis">${fi(L("Materiale"), `<a href="#/glossary?m=${encodeURIComponent(ff.type || "")}" title="${esc(L("Hvad er"))} ${esc(ff.type || "")}?">${esc(ff.type || "–")}</a> · ${(ff.diameter ?? 1.75).toLocaleString(LOCALE)} mm`)}${fi(L("Dyse"), rangeOr(ff.nozzle_min, ff.nozzle_max, TT.nozzle, TT.k))}${fi(L("Plade"), rangeOr(ff.bed_min, ff.bed_max, TT.bed, TT.k))}${fi(L("Rulle"), (ff.nominal_g ? gr(ff.nominal_g) : "–") + (ff.empty_g ? L` · tom spole ${gr(ff.empty_g)}` : ""))}${fi("EAN", esc(ff.gtin || "–"))}
      </div>${(() => { const sib = ff.spools.filter((x) => x.status === "active" || x.id === s.id); const show = sib.slice(0, 14);
        return `<div class="ksibs"><span class="muted">${L("Ruller")}</span>${show.map((x) => `<a class="ksib ${x.id === s.id ? "on" : ""}" href="#/spool/${x.id}" title="${esc(x.location || "")}"><span class="kbox sm">${esc(x.code)}</span> ${gr(x.remaining_g)}</a>`).join("")}${sib.length > show.length ? `<a class="small" href="#/filament/${ff.id}">${L`+${sib.length - show.length} flere →`}</a>` : ""}<button type="button" class="ksib addk" id="moreS" title="${esc(L("En rulle mere af samme filament – samme placering og pris som denne"))}">${L("+ Tilføj en rulle mere")}</button><span class="small muted">${L`${ff.spools_active} aktive · ${gr(ff.remaining_g)} i alt`}</span>`; })()}
      <span class="fbbtn"><button class="sm" id="editF" title="${esc(L("Ret navn, temperaturer, vægt, EAN osv. – gælder alle ruller af dette filament"))}">${L("✎ Ret filament")}</button><button class="sm" id="swapF" title="${esc(L("Rullen er et andet filament end registreret – flyt den til det rigtige"))}">${L("⇄ Forkert filament?")}</button></span></div></div></div>` : "";
  app.innerHTML = L`<p class="small"><a href="#/spools">← Ruller</a></p>
  ${fband}
  ${s.loan_to ? L`<div class="card upd row sp" style="margin:-.3rem 0 .8rem;align-items:center"><div>Lånt ud til <b>${esc(s.loan_to)}</b> siden ${dt(s.loan_since)}${s.loan_out_g != null ? L` · ${gr(s.loan_out_g)} da den gik` : ""}</div><button class="pri sm" id="ret">Modtag retur og vej</button></div>` : ""}
  <div class="sgrid2">
    <div class="card facts"><div class="row chead"><b>Rulle</b><span class="kbox lg">${esc(s.code)}</span></div><div><div class="muted small">Tilbage</div><div class="big">${gr(s.remaining_g)}</div>${bar(s.pct, s.pct != null && s.pct < 15)}<div class="small muted">${s.pct != null ? s.pct + L(" % af ") + gr(s.full_g || f.nominal_g) : ""}${s.gross_g ? L` · sidst vejet ${gr(s.gross_g)} brutto` : ""}</div><div class="row actions sm"><button class="pri" id="weigh">${I_SCALE} ${L("Vej")}</button><button id="use">− Brugt</button><button id="adj">Ret restmængde</button></div></div>
    <div><dl class="kv"><dt>Placering</dt><dd>${esc(s.location || "–")}${s.slot ? " · " + esc(s.slot) : ""}</dd><dt>Status</dt><dd>${{ active: L("Aktiv"), empty: L("Tom"), archived: L("Arkiveret") }[s.status] || s.status}</dd>
      <dt>Tom spole</dt><dd>${gr(s.empty_eff)}${s.empty_eff == null ? "" : s.empty_g != null ? ` <span class="muted">${L("· målt på denne rulle")}</span>` : ` <span class="muted" title="${esc(L("Vægten af en tom spole fra filamentets oplysninger. Ret den under Ret rulle, hvis netop denne spole vejer noget andet."))}">${L("· filamentets standard")}</span>`}</dd><dt>NFC-tag</dt><dd>${esc(s.nfc_uid || "–")}</dd>
      <dt>Åbnet</dt><dd>${dday(s.opened_at)}</dd><dt>Tørret</dt><dd>${dday(s.dried_at)}</dd><dt>Pris</dt><dd>${s.price != null ? kr(s.price, s.currency) : "–"}</dd><dt>Batch</dt><dd>${esc(s.batch || "–")}</dd>${s.notes ? L`<dt>Noter</dt><dd class="snote">${esc(s.notes)}</dd>` : ""}</dl>
      <div class="row actions sm"><button id="editS">Ret rulle</button><button id="dried" title="Notér hvornår rullen sidst blev tørret">Tørret…</button>${s.led != null ? L`<button id="find">💡 Find</button>` : ""}${s.loan_to ? "" : L`<button id="lend">Lån ud</button>`}${ff ? "" : L`<button id="swapF">Skift filament</button>`}</div></div></div>
    <div class="card labelcard"><div class="row sp chead"><b>Label</b></div><p class="small muted" style="margin-top:0">Til Brother P-touch (TZe-tape). Sådan bliver den:</p>
      <img id="lPrev" class="lprev" alt="Forhåndsvisning af labelen" src="/label/preview.png?src=${encodeURIComponent(`/label/spool/${s.id}.pdf?tape=${lsGet("tape") || 24}`)}">
      <div class="row"><select id="tape">${[12, 18, 24, 36].map((t) => `<option ${t === 24 ? "selected" : ""}>${t}</option>`).join("")}</select> mm
      <a class="btn pri" id="lbl" data-print target="_blank" href="/label/spool/${s.id}.pdf?tape=${lsGet("tape") || 24}">🖨️ Print label</a></div>
      <div class="row" style="margin-top:var(--sp-2)"><button class="sm" id="toQ">+ Læg i label-køen</button> <a class="small" href="#/labels">Label-kø →</a></div></div>
  </div>
  <div class="card tagcard" id="tagCard"><div class="row sp chead"><b>NFC-tag</b><span class="small muted">OpenPrintTag – printeren læser rullen herfra</span></div><div id="tagBody" class="small muted">…</div></div>
  <h2 class="hk">${L("Historik for rulle")}<span class="kbox">${esc(s.code)}</span></h2><div class="card"><table class="rt"><tr><th>Tid</th><th>Hændelse</th><th style="text-align:right">Ændring</th><th style="text-align:right">Tilbage</th></tr>
    ${s.events.map((e) => `<tr><td class="small muted">${dt(e.ts)}</td><td>${esc(KIND[e.kind] || e.kind)}${e.note && L(e.note) !== (KIND[e.kind] || e.kind) && e.note !== (KIND[e.kind] || e.kind) ? ` – <span class="muted">${esc(L(e.note))}</span>` : ""}</td><td style="text-align:right">${e.delta_g != null ? gr(e.delta_g) : ""}</td><td style="text-align:right">${gr(e.remaining_g)}</td></tr>`).join("")}</table></div>
  <div class="row" style="margin-top:var(--sp-3)"><button id="renum" title="Giv rullen et andet K-nummer – fx det der allerede står på rullen. Er nummeret i brug, bytter de to ruller numre">🔢 Skift K-nummer</button><button class="del" id="delS">Slet rulle</button></div>`;
  // no picture yet: fetch one from the maker by itself once, or let the user add their own right here
  if (ff && !ff.image && !triedImg.has(ff.id)) { triedImg.add(ff.id); post(`/api/filaments/${ff.id}/images/online`, {}).then(() => render()).catch(() => {}); }
  if ($("#fbAddImg")) $("#fbAddImg").onclick = () => {
    dialog(L`<h2>Billede af filamentet</h2><p class="small muted" style="margin-top:0">Billedet hører til filamentet og vises på alle dets ruller.</p>
      <div class="row"><label class="btn pri" style="cursor:pointer">📷 Tag eller vælg et billede<input type="file" id="fbFile" accept="image/*" hidden></label><button type="button" id="fbOnline">🌐 Hent fra producenten</button></div>`, null);
    $("#fbFile").onchange = async (e) => { const file = e.target.files[0]; if (!file) return; const fd = new FormData(); fd.append("file", file);
      await run(() => api(`/api/filaments/${ff.id}/images`, { method: "POST", body: fd }), L("Billede gemt")); $("#dlg").close(); render(); };
    $("#fbOnline").onclick = async () => { const r = await run(() => post(`/api/filaments/${ff.id}/images/online`, {})); if (r) { toast(r.maker ? L`Billede hentet fra producenten (${r.host})` : L`Producentens side blev ikke fundet – billedet er fra ${r.host}`); $("#dlg").close(); render(); } };
  };
  // OpenPrintTag: what goes on this spool's tag, written (and checked) through the station – the printer then knows the spool
  (async () => {
    const body = $("#tagBody"); if (!body) return;
    const on = await stationOn();
    const pre = await api(`/api/spools/${s.id}/openprinttag`).catch(() => null);
    const st = on ? await api("/api/station").catch(() => null) : null, rd = st?.status?.reader;
    body.className = "";
    // what tag the spool has: factory (e.g. Prusament from Oct 2025), written by the app, none – or not known yet; settable by hand
    if (!s.nfc_state && String(s.ext_id || "").startsWith("prusament:")) {   // a Prusament spool from before: ask Prusa once
      try { const u = await post(`/api/spools/${s.id}/nfc/check`, {}); s.nfc_state = u.nfc_state; s.nfc_info = u.nfc_info; } catch {}
    }
    const ns = s.nfc_state || "";
    const made = /^\d{4}-\d\d/.test(s.nfc_info || "") ? s.nfc_info : "";
    // what the app expects on the NFC tag: its own data – and for a factory tag also what the maker put on it
    // (the weight Prusa gave and the production date), but not our K-number unless it has been added
    const guess = pre ? { ...pre, main: { ...(pre.main || {}) }, aux: { ...(pre.aux || {}) } } : { main: {}, aux: {} };
    if (ns === "factory") {
      if (s.full_g) {
        guess.main.actual_netto_full_weight = s.full_g;
        // the package it is sold as: the nearest standard size to what Prusa weighed (1047 g → 1000 g)
        guess.main.nominal_netto_full_weight = [250, 500, 750, 1000, 2000, 2500, 3000, 5000, 8000].reduce((b, x) => Math.abs(x - s.full_g) < Math.abs(b - s.full_g) ? x : b);
      }
      if (made) guess.main.manufactured_date = made;
      delete guess.aux.general_purpose_range_user;
    }
    const codeOn = ns === "app" || (ns === "factory" && !!s.nfc_k);
    const pill = ns === "factory" ? `<span class="expill">${IC.clock}${L("Forventet indhold – NFC-tagget er ikke læst endnu")}</span>`
      : ns === "app" ? stPill(true, L("NFC-tag skrevet af appen"))
      : ns === "none" ? stPill(false, L("Intet NFC-tag")) : `<span class="small muted">${L("Ukendt, om rullen har et NFC-tag")}</span>`;
    const head = $("#tagCard .chead"); if (head) head.innerHTML = `<b>${L("NFC-tag")} <span class="small muted" style="font-weight:400">· OpenPrintTag</span></b>${pill}`;
    const nSel = `<select id="nfcSet" class="sm" title="${esc(L("Ret, hvilket NFC-tag rullen har"))}">${[["", L("ukendt")], ["factory", L("NFC-tag fra fabrikken")], ["app", L("NFC-tag skrevet af appen")], ["none", L("intet NFC-tag")]].map(([k, v]) => `<option value="${k}" ${k === ns ? "selected" : ""}>${v}</option>`).join("")}</select>`;
    const lead = ns === "none" || !ns ? `<div class="small muted" style="margin-bottom:var(--sp-2)">${ns === "none" && made ? L`Prusament lavet ${made} – før okt. 2025, så uden NFC-tag. ` : ""}${L("Dette bliver skrevet på NFC-tagget:")}</div>` : "";
    const kind = ns === "app" ? "tag" : "guess";
    const src = ns === "factory" ? L("Gættet ud fra Prusas QR-kode og kataloget") : "";
    const addK = ns === "factory" && !s.nfc_k;
    body.innerHTML = `${lead}<div id="tagShow">${tagBoxes(guess, { kind, code: s.code, codeOn })}</div>
      <div class="tagact">${on ? `<span class="st">${I_NFC}${esc(L("NFC-læser"))} ${rdLine(rd)}</span>` : `<span class="st">${src ? IC.help + esc(src) : ""}</span>`}${nSel}
        ${on ? `<button id="tagR" class="${ns === "factory" ? "pri" : ""}">${I_NFC} ${L("Læs NFC-tagget")}</button>
          ${addK ? `<button id="tagK">${IC.pen} ${L`Skriv ${kcode(s.code, "sm")} på NFC-tagget`}</button>` : ns !== "factory" ? `<button class="pri" id="tagW">${IC.pen} ${L("Skriv NFC-tag")}</button>` : ""}`
        : `<a class="small" href="/api/spools/${s.id}/openprinttag.bin" title="${esc(L("NFC-taggets indhold som fil – til test, eller til at skrive med et andet værktøj"))}">${L("NFC-tag (fil)")}</a>`}</div>
      ${on || ns === "factory" ? "" : `<div class="small muted">${L("Med en KOCH Spool-station skrives NFC-tagget herfra.")}</div>`}<div class="small" id="tagMsg"></div>`;
    $("#nfcSet").onchange = async (e) => { await run(() => post(`/api/spools/${s.id}/nfc`, { state: e.target.value }), L("Gemt")); render(); };
    if (!on) return;
    const busy = (b, t) => { $$("#tagBody button").forEach((x) => (x.disabled = b)); $("#tagMsg").innerHTML = t ? `<span class="muted">${t}</span>` : ""; };
    if ($("#tagW")) $("#tagW").onclick = async () => { busy(true, L("Skriver … lad NFC-tagget ligge på læseren"));
      try { const r = await post(`/api/spools/${s.id}/tag/write`, {}); toast(L`NFC-tag skrevet til ${r.code}`); render(); }
      catch (e) { busy(false); $("#tagMsg").innerHTML = `<span class="warn">${esc(LS(e.message))}</span>`; } };
    if ($("#tagK")) $("#tagK").onclick = async () => { busy(true, L("Skriver K-nummeret i de frie felter … lad NFC-tagget ligge på læseren"));
      try { const r = await post(`/api/spools/${s.id}/tag/add-code`, {}); toast(L`${r.code} står nu på NFC-tagget`); render(); }
      catch (e) { busy(false); $("#tagMsg").innerHTML = `<span class="warn">${esc(LS(e.message))}</span>`; } };
    $("#tagR").onclick = async () => { busy(true, L("Læser … læg NFC-tagget på læseren"));
      try { const r = await post("/api/station/tag/read", {});
        busy(false);
        const has = r.main && (r.main.brand_name || r.main.material_name);
        const mine = r.spool_id === s.id, onTag = r.tag_code === s.code;
        if (head) head.innerHTML = `<b>${L("NFC-tag")} <span class="small muted" style="font-weight:400">· OpenPrintTag</span></b>${stPill(!!has, has ? (onTag && ns === "app" ? L("NFC-tag skrevet af appen · læst nu") : L("NFC-tag fra fabrikken · læst nu")) : L("NFC-tagget er tomt"))}`;
        $("#tagShow").innerHTML = tagBoxes(r, { kind: "tag", code: s.code, codeOn: onTag, cmp: mine || !r.spool_id ? guess : null });
        $("#tagMsg").innerHTML = r.spool_id && !mine ? `<span class="warn">${L`NFC-tagget hører til`} <a href="#/spool/${r.spool_id}">${kcode(r.code, "sm")}</a></span>`
          : has && !mine ? `<button class="sm pri" id="tagMine">${L`Det er ${esc(s.code)}s NFC-tag – gem det`}</button>`
          : !has ? `<span class="muted">${L("NFC-tagget er tomt eller ikke skrevet til en rulle endnu")}</span>` : "";
        const tm = $("#tagMine");
        if (tm) tm.onclick = async () => { await run(() => post(`/api/spools/${s.id}/nfc`, { state: "factory", uid: r.uid, info: "station" }), L("Gemt")); render(); };
      } catch (e) { busy(false); $("#tagMsg").innerHTML = `<span class="warn">${esc(LS(e.message))}</span>`; } };
  })();
  if ($("#editF")) $("#editF").onclick = () => editFilament(ff);
  if ($("#moreS")) $("#moreS").onclick = () => addSpools(ff, s);
  $("#tape").value = lsGet("tape") || "24";
  tapeFromPrinter($("#tape"), () => $("#tape").onchange({ target: $("#tape") }));
  $("#tape").onchange = (e) => { lsSet("tape", e.target.value); const u = `/label/spool/${s.id}.pdf?tape=${e.target.value}`; $("#lbl").href = u; $("#lPrev").src = "/label/preview.png?src=" + encodeURIComponent(u); };
  $("#toQ").onclick = async () => { await run(() => post("/api/labels/queue", { add: [s.id] }), L("Lagt i label-køen")); labelBadge(); };
  const loanWeigh = (pk) => L`<label class="f">Bruttovægt (g)<input name="g" inputmode="decimal"></label>
    <label class="row small" style="gap:.4rem"><input type="checkbox" name="bag"> I plastikpose (−${pk.bag_g} g)</label><label class="row small" style="gap:.4rem"><input type="checkbox" name="box"> I papæske (−${pk.box_g} g)</label>`;
  if ($("#lend")) $("#lend").onclick = async () => {
    const [pk, pl, ln] = await Promise.all([api("/api/packaging"), api("/api/pool/stock").catch(() => ({ members: [] })), api("/api/lend/names").catch(() => ({ names: [] }))]);
    // people you know, as buttons: the ones you share stock with (marked) first, then whom you lent to before; any other name can be typed
    const shares = (pl.members || []).map((m) => m.name).filter(Boolean);
    const names = [...shares.map((n) => ({ n, share: true })), ...(ln.names || []).filter((n) => !shares.some((x) => x.toLowerCase() === n.toLowerCase())).map((n) => ({ n }))];
    dialog(L`<h2>Lån ${kcode(s.code, "sm")} ud</h2>
      <div class="f">Til hvem?</div>
      ${names.length ? `<div class="chips lendto">${names.map((x) => `<button type="button" class="chip" data-lt="${esc(x.n)}">${esc(x.n)}${x.share ? ` <span class="pill who">${L("deler")}</span>` : ""}</button>`).join("")}</div>` : ""}
      <input name="to" required autofocus aria-label="${esc(L("Til hvem?"))}" style="width:100%;box-sizing:border-box">
      <div class="small muted" style="margin-top:var(--sp-1)">${names.length ? L("Tryk på et navn, eller skriv et hvilket som helst navn – også en uden KOCH Spool.") : L("Skriv navnet – også en uden KOCH Spool.")}</div>
      <p class="small muted" style="margin:.6rem 0 .3rem">Vej rullen, før den går – så kan du se, hvor meget der er brugt, når den kommer tilbage. Lad feltet stå tomt for at bruge den nuværende mængde (${gr(s.remaining_g)}).</p>
      ${loanWeigh(pk)}
      <div class="row" style="margin-top:var(--sp-3)"><button class="pri">Lån ud</button></div>`,
    async (f) => { await run(() => post(`/api/spools/${s.id}/lend`, { to: f.to.value, gross_g: f.g.value || null, bag: f.bag.checked, box: f.box.checked }), L("Lånt ud")); render(); });
    const inp = $("#dlg [name=to]");
    $$("#dlg [data-lt]").forEach((b) => (b.onclick = () => { inp.value = b.dataset.lt; $$("#dlg [data-lt]").forEach((x) => x.classList.toggle("on", x === b)); }));
    inp.oninput = () => $$("#dlg [data-lt]").forEach((x) => x.classList.toggle("on", x.dataset.lt.toLowerCase() === inp.value.trim().toLowerCase()));
  };
  if ($("#ret")) $("#ret").onclick = async () => {
    const pk = await api("/api/packaging");
    dialog(L`<h2>${esc(s.code)} er tilbage fra ${esc(s.loan_to)}</h2>
      <p class="small muted">Vej rullen nu – forskellen fra da den gik (${gr(s.loan_out_g)}) er det, ${esc(s.loan_to)} har brugt.</p>
      ${loanWeigh(pk)}
      <div class="row" style="margin-top:var(--sp-3)"><button class="pri">Modtag retur</button></div>`,
    async (f) => {
      const r = await run(() => post(`/api/spools/${s.id}/return`, { gross_g: f.g.value || null, bag: f.bag.checked, box: f.box.checked }));
      toast(r.borrower_used_g != null ? L`${s.loan_to} brugte ${gr(r.borrower_used_g)}` : L("Modtaget retur (ikke vejet)")); render();
    });
  };
  $("#weigh").onclick = () => weighSpool(s, render);
  $("#use").onclick = () => dialog(L`<h2>Brugt filament</h2><label class="f">Gram<input name="g" inputmode="decimal" autofocus required></label><label class="f">Note<input name="n" placeholder="fx testprint"></label>
    <div class="row" style="margin-top:var(--sp-3)"><button class="pri">Træk fra</button></div>`, async (form) => { await run(() => post(`/api/spools/${s.id}/use`, { grams: form.g.value, note: form.n.value }), L("Trukket fra")); render(); });
  $("#adj").onclick = () => dialog(L`<h2>Ret restmængde</h2><label class="f">Tilbage (g)<input name="g" inputmode="decimal" value="${esc(s.remaining_g ?? "")}" autofocus></label>
    <div class="row" style="margin-top:var(--sp-3)"><button class="pri">Gem</button></div>`, async (form) => { await run(() => put(`/api/spools/${s.id}`, { remaining_g: form.g.value }), L("Gemt")); render(); });
  $("#dried").onclick = () => {
    const today = new Date(Date.now() - new Date().getTimezoneOffset() * 6e4).toISOString().slice(0, 10);
    dialog(L`<h2>Tørret – ${esc(s.code)}</h2><label class="f">Dato<input name="d" type="date" value="${today}" max="${today}" required></label>
      <div class="row" style="margin-top:var(--sp-3)"><button type="button" class="pri" id="dToday">I dag</button><button>Gem dato</button></div>`,
    async (form) => { await run(() => put(`/api/spools/${s.id}`, { dried_at: form.d.value }), L("Noteret")); render(); });
    $("#dToday").onclick = async () => { $("dialog[open]") && $("dialog[open]").close(); await run(() => put(`/api/spools/${s.id}`, { dried_at: today }), L("Noteret")); render(); };
  };
  if ($("#find")) $("#find").onclick = () => run(() => post(`/api/spools/${s.id}/find`), L("LED tændt"));
  $("#editS").onclick = () => dialog(L`<h2>Ret ${esc(s.code)}</h2><div class="form">
    <label class="f">Placering<select name="location_id">${locOptions(s.location_id)}</select></label>
    <label class="f">Plads (fx hylde 2, plads 5)<input name="slot" value="${esc(s.slot || "")}"></label>
    <label class="f">LED-nummer (til Find)<input name="led" inputmode="numeric" value="${esc(s.led ?? "")}"></label>
    <label class="f">Status<select name="status">${[["active", L("Aktiv")], ["empty", L("Tom")], ["archived", L("Arkiveret")]].map(([k, v]) => `<option value="${k}" ${s.status === k ? "selected" : ""}>${v}</option>`).join("")}</select></label>
    <label class="f" title="${esc(L("Hvor meget filament rullen havde, da den var fuld – retter en forkert vægt på en ny rulle"))}">Fuld rulle (g)<input name="full_g" inputmode="decimal" value="${esc(s.full_g ?? "")}"></label>
    <label class="f" title="${esc(L("Kun hvis den tomme spole vejer anderledes end filamentets"))}">Tom spole (g)<input name="empty_g" inputmode="decimal" value="${esc(s.empty_g ?? "")}" placeholder="${esc(f.empty_g ?? "")}"></label>
    <label class="f">NFC-tag<input name="nfc_uid" value="${esc(s.nfc_uid || "")}"></label>
    <label class="f">Åbnet<input name="opened_at" type="date" value="${esc(s.opened_at || "")}"></label>
    <label class="f">Tørret<input name="dried_at" type="date" value="${esc(s.dried_at || "")}"></label>
    <label class="f">Købspris<span class="pricecur"><input name="price" inputmode="decimal" value="${esc(s.price ?? "")}">${curSel("currency", s.currency)}</span></label>
    <label class="f">Batch / lot-nr.<input name="batch" value="${esc(s.batch || "")}" placeholder="fra mærkaten på rullen" autocomplete="off"></label>
    <label class="f full">Noter<textarea name="notes">${esc(s.notes || "")}</textarea></label></div>
    <div class="row" style="margin-top:var(--sp-3)"><button class="pri">Gem</button></div>`,
  async (form) => {
    const b = {}; ["location_id", "slot", "led", "status", "full_g", "empty_g", "nfc_uid", "opened_at", "dried_at", "price", "currency", "batch", "notes"].forEach((k) => (b[k] = form[k].value));
    b.location_id = b.location_id ? +b.location_id : null;
    await run(() => put(`/api/spools/${s.id}`, b), L("Gemt")); render();
  });
  $("#swapF").onclick = () => {
    dialog(L`<h2>Skift filament på ${esc(s.code)}</h2><p class="small muted">Nu: ${esc(f.brand)} ${esc(f.name)}. Vægt, placering og historik bliver på rullen.</p>
      <div class="row"><input id="swQ" placeholder="fx prusament pc blend light grey" style="flex:1"><button type="button" id="swGo">Søg</button></div>
      <div id="swHits" class="list" style="margin-top:var(--sp-2)"></div>`, null);
    const find = async () => {
      const q = await api(`/api/catalog?q=${encodeURIComponent($("#swQ").value)}&limit=8`);
      $("#swHits").innerHTML = q.items.map((m, i) => L`<div class="item">${sw(m.color)}<div class="grow"><b>${esc(m.brand)} ${esc(m.name)}</b><div class="small muted">${mt(m.type)}</div></div><button type="button" class="sm pri" data-w="${i}">Vælg</button></div>`).join("") || L`<div class="muted small">Intet fundet – prøv færre ord.</div>`;
      $$("[data-w]").forEach((b) => (b.onclick = async () => {
        const m = q.items[+b.dataset.w];
        const nf = await run(() => post("/api/filaments", { catalog_slug: m.slug, from_catalog: true, prefer_d: f.diameter, prefer_w: f.nominal_g }));
        if (!nf) return;
        await run(() => put(`/api/spools/${s.id}`, { filament_id: nf.id }), L`Skiftet til ${m.brand} ${m.name}`);
        $("#dlg").close(); render();
      }));
    };
    $("#swGo").onclick = find;
    $("#swQ").onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); find(); } };
    $("#swQ").focus();
  };
  $("#renum").onclick = () => {
    dialog(L`<h2>Skift K-nummer på ${esc(s.code)}</h2><div class="form"><label class="f full">Nyt nummer<input name="to" required placeholder="fx K012" autocomplete="off" style="text-transform:uppercase"></label></div>
      <div class="small muted" id="rnInfo">Historik, printere og printresultater følger med. Labelen skal printes igen.</div>
      <div class="row" style="margin-top:var(--sp-3)"><button class="pri">Skift nummer</button></div>`,
    async (fm) => {
      const to = fm.to.value;
      let r;
      try { r = await post(`/api/spools/${s.id}/renumber`, { to }); }
      catch (e) {
        if (!/bruges allerede|already used/i.test(e.message)) throw e;
        if (!(await confirmDlg(L`${esc(e.message)}. Byt numre? Så får den anden rulle ${esc(s.code)}.`))) return;
        r = await post(`/api/spools/${s.id}/renumber`, { to, swap: true });
      }
      toast(r.swapped ? L`Byttet: denne er nu ${r.code}, den anden ${r.swapped}` : L`Rullen er nu ${r.code}`);
      go(`#/spool/${r.id}`);
    });
    const inp = $("#dlgForm").to;
    inp.oninput = async () => { const v = inp.value.trim(); const info = $("#rnInfo"); if (!/\d/.test(v)) return;
      try { const h = await api(`/api/lookup?code=${encodeURIComponent(/^[ks]/i.test(v) ? v : "K" + v)}`);
        info.innerHTML = h && h.kind === "spool" && h.id !== s.id ? L`⚠️ Nummeret bruges af en anden rulle – I bytter numre.` : L("Historik, printere og printresultater følger med. Labelen skal printes igen."); } catch {} };
  };
  $("#delS").onclick = async () => { if (await confirmDlg(L`Slet ${esc(s.code)} og dens historik? Brug hellere "Arkiveret", hvis rullen bare er brugt op.`)) { await run(() => del(`/api/spools/${s.id}`), L("Slettet")); go(`#/filament/${f.id}`); } };
});

// ------------------------------------------------------------------ catalog
route("catalog", async (_, q) => {
  if (q.slug) return catalogItem(q.slug, +q.package || 0);
  const [facets, ownAll] = await Promise.all([api("/api/catalog/facets"), api("/api/filaments").catch(() => [])]);
  // your own stock comes first, on every visit and in every filter – the rest of the world only when you ask for it
  let scope = q.scope === "all" ? "all" : "mine";
  const stockF = ownAll.filter((f) => f.spools_active > 0);
  const cnt = (arr, k) => { const m = {}; arr.forEach((f) => { const v = (f[k] || "").trim(); if (v) m[v] = (m[v] || 0) + 1; }); return Object.entries(m).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])); };
  const opts = () => scope === "mine" ? { types: cnt(stockF, "type"), brands: cnt(stockF, "brand").sort((a, b) => a[0].localeCompare(b[0])) } : { types: facets.types.slice(0, 80), brands: facets.brands };
  app.innerHTML = L`<div class="row sp"><h1>Katalog</h1><span class="muted small">${VERSION.catalog ? (VERSION.catalog.opt || VERSION.catalog.count).toLocaleString(LOCALE) + L(" filamenter fra OpenPrintTag-databasen · ") + esc(VERSION.catalog.built) + (VERSION.catalog.shops ? L` · ${VERSION.catalog.shops.toLocaleString(LOCALE)} fra butikker` : "") : ""}</span></div>
    <div class="row" style="margin-bottom:.8rem"><input id="cq" placeholder="Søg, fx prusament petg galaxy" value="${esc(q.q || "")}" style="flex:1;min-width:200px">
      <select id="ct"></select><select id="cb"></select>
      <select id="cs" title="Rækkefølge"><option value="type">Sortér: materiale</option><option value="name">Sortér: navn</option><option value="brand">Sortér: mærke</option><option value="most">Sortér: mest på lager</option><option value="least">Sortér: mindst på lager</option></select>
      <div class="tabs seg" id="cScope"><a href="#" data-sc="mine">${L`På lager (${stockF.length})`}</a><a href="#" data-sc="all">${L`Hele kataloget (${(VERSION.catalog && (VERSION.catalog.opt || VERSION.catalog.count) || 0).toLocaleString(LOCALE)})`}</a></div></div>
    <div id="cres" class="muted">Søg efter et filament – eller scan EAN-koden fra æsken i feltet øverst.</div>`;
  const fillSel = (keepT, keepB) => {
    const o = opts(), sel = (id, all, list, keep) => { const has = list.some(([v]) => v === keep);
      $(id).innerHTML = `<option value="">${all}</option>` + list.map(([v, n]) => `<option value="${esc(v)}" ${v === keep ? "selected" : ""}>${esc(v)} (${n})</option>`).join("") + (keep && !has ? `<option value="${esc(keep)}" selected>${esc(keep)} (0)</option>` : ""); };
    sel("#ct", L("Alle materialer"), o.types, keepT); sel("#cb", L("Alle brands"), o.brands, keepB);
    $$("#cScope a").forEach((a) => a.classList.toggle("on", a.dataset.sc === scope));
  };
  fillSel(q.type || "", q.brand || "");
  $("#cs").value = lsGet("catSort") || "type";
  $("#cs").onchange = () => { lsSet("catSort", $("#cs").value); doSearch(); };
  const doSearch = async () => {
    const qq = $("#cq").value.trim(), t = $("#ct").value, b = $("#cb").value;
    history.replaceState(null, "", `#/catalog?q=${encodeURIComponent(qq)}&type=${encodeURIComponent(t)}&brand=${encodeURIComponent(b)}${scope === "all" ? "&scope=all" : ""}`);
    const mine = scope === "mine";
    if (!mine && !qq && !t && !b) { $("#cres").className = "muted"; $("#cres").innerHTML = L("Søg efter et filament – eller scan EAN-koden fra æsken i feltet øverst."); return; }
    const toks = qq.toLowerCase().split(/\s+/).filter(Boolean);
    const match = (f) => (!t || (f.type || "").toLowerCase() === t.toLowerCase()) && (!b || (f.brand || "").toLowerCase() === b.toLowerCase())
      && toks.every((w) => `${f.brand} ${f.name} ${f.type} ${f.gtin || ""} ${f.color_name || ""}`.toLowerCase().includes(w));
    const [r, own0] = await Promise.all([mine ? { total: 0, items: [] } : api(`/api/catalog?q=${encodeURIComponent(qq)}&type=${encodeURIComponent(t)}&brand=${encodeURIComponent(b)}&limit=60`),
      mine ? stockF : api(`/api/filaments?q=${encodeURIComponent(qq)}&type=${encodeURIComponent(t)}`).catch(() => [])]);
    const own = own0.filter(mine ? match : (f) => !b || (f.brand || "").toLowerCase() === b.toLowerCase());
    // the order of your own filaments: chosen in the toolbar, remembered
    const cs = $("#cs").value, nm = (f) => `${f.brand || ""} ${f.name || ""}`.toLowerCase();
    const byKey = { type: (x, y) => (x.type || "").localeCompare(y.type || "") || nm(x).localeCompare(nm(y)), name: (x, y) => (x.name || "").localeCompare(y.name || ""),
      brand: (x, y) => nm(x).localeCompare(nm(y)), most: (x, y) => (y.remaining_g || 0) - (x.remaining_g || 0), least: (x, y) => (x.remaining_g || 0) - (y.remaining_g || 0) };
    own.sort(byKey[cs] || byKey.type);
    // catalogue rows you already own are marked and come first, so "do I have it?" is answered right here
    const ownBy = {}; own0.forEach((f) => { if (f.catalog_slug) ownBy[f.catalog_slug] = f; });
    r.items.sort((x, y) => (ownBy[y.slug] ? 1 : 0) - (ownBy[x.slug] ? 1 : 0));
    const has = (f) => f.spools_active ? L`<span class="pill ok">✓ ${f.spools_active === 1 ? L("1 rulle") : L`${f.spools_active} ruller`} · ${gr(f.remaining_g)}</span>` : L`<span class="pill">ingen ruller</span>`;
    $("#cres").className = "";
    // the catalogue only holds the brands in OpenPrintTag – your own filaments of other brands are shown too, and one can be made from here
    const ownHtml = own.length ? L`<h2 style="margin:.2rem 0 .4rem">Dine egne filamenter (${own.length})</h2><div class="list">${own.slice(0, mine ? 200 : 30).map((f) => `<a class="item" href="#/filament/${f.id}">${sw(f.color, "lg")}<div class="grow"><div class="t">${esc(f.brand)} ${esc(f.name)}</div><div class="small muted">${mt(f.type, "")}${f.gtin ? " · EAN " + esc(f.gtin) : ""}</div></div>${has(f)}</a>`).join("")}</div>` : (mine ? L`<p class="muted">Du har ingen filamenter, der passer til søgningen.</p>` : "");
    if (mine) {
      $("#cres").innerHTML = (own.length ? ownHtml.replace(L`Dine egne filamenter (${own.length})`, L`På dit lager (${own.length})`) : L`<p class="muted">Intet på dit lager passer til søgningen.</p>`)
        + L`<div class="row small" style="margin-top:var(--sp-3);align-items:center"><span class="muted">Leder du efter noget, du ikke har?</span><button class="sm" id="cAll">🌍 Søg i hele kataloget</button></div>`;
      $("#cAll").onclick = () => { scope = "all"; fillSel($("#ct").value, $("#cb").value); doSearch(); };
      return;
    }
    const none = !r.total ? L`<div class="card small" style="margin:.4rem 0">${esc(qq || b)} findes ikke i kataloget (OpenPrintTag og dine butikker under Indstillinger → Butikker – ${VERSION.catalog ? VERSION.catalog.brands || "" : ""} brands). <button class="sm pri" id="cNew">+ Opret ${esc(qq)} selv</button><div class="muted" style="margin-top:var(--sp-1)">Tip: scan stregkoden på rullen – så udfyldes EAN og brand for dig.</div></div>` : "";
    const look = r.looking && r.looking.length ? L`<div class="small muted">🔎 Leder igen hos ${r.looking.map((u) => esc(new URL(u).host)).join(", ")} – søg igen om et øjeblik.</div>` : "";
    $("#cres").innerHTML = ownHtml + none + look + (r.total || !own.length ? "" : "") + L`<p class="muted small">${r.total} fundet i kataloget${r.total > r.items.length ? L` – viser ${r.items.length}` : ""}</p><div class="list">${r.items.map((m) => L`<a class="item" href="#/catalog?slug=${encodeURIComponent(m.slug)}">
      ${m.photos[0] ? `<img class="thumb" src="${esc(m.photos[0])}" loading="lazy" alt="">` : `<span class="thumb">${sw(m.color, "lg")}</span>`}
      <div class="grow"><div class="t">${sw(m.color)} ${esc(m.brand)} ${esc(m.name)}${m.source ? ` <span class="pill">${esc(m.source)}</span>` : ""}</div><div class="small muted">${m.source && m.packages[0] && m.packages[0].price ? esc(money(m.packages[0].price, m.packages[0].currency)) + " · " : ""}${mt(m.type)} · ${L("Dyse")} ${range(m.props.min_print_temperature, m.props.max_print_temperature)} · ${L("Plade")} ${range(m.props.min_bed_temperature, m.props.max_bed_temperature)}</div></div>
      ${ownBy[m.slug] ? has(ownBy[m.slug]) : m.packages.length ? `<span class="small muted">${m.packages.length === 1 ? L("1 pakning") : L`${m.packages.length} pakninger`}</span>` : ""}</a>`).join("")}</div>`;
    if ($("#cNew")) $("#cNew").onclick = () => { const w = qq.split(/\s+/); const known = own[0] && own[0].brand; editFilament({ diameter: 1.75, color: "#888888", brand: known || (b || w[0] || "").toUpperCase(), name: known ? qq : w.slice(1).join(" "), type: t || "" }); };
  };
  let h; $("#cq").oninput = () => { clearTimeout(h); h = setTimeout(doSearch, 300); };
  $("#ct").onchange = doSearch; $("#cb").onchange = doSearch;
  $$("#cScope a").forEach((a) => (a.onclick = (e) => { e.preventDefault(); if (scope === a.dataset.sc) return; scope = a.dataset.sc; fillSel($("#ct").value, $("#cb").value); doSearch(); }));
  doSearch();
  $("#cq").focus();
});

async function catalogItem(slug, pk) {
  const [m, , pool] = await Promise.all([api(`/api/catalog/item/${encodeURIComponent(slug)}`), locs(), poolStock()]);
  const p = m.props || {};
  app.innerHTML = L`<p class="small"><a href="javascript:history.back()">← Tilbage</a></p>
  <div class="hero"><div>${m.photos[0] ? `<img class="main" src="${esc(m.photos[0])}" alt="">` : `<div class="ph"><div class="disc" style="background:${esc(m.color || "#ccc")}"></div></div>`}</div>
  <div><h1>${sw(m.color)} ${esc(m.brand)} ${esc(m.name)}</h1>
    <div class="row" style="margin:-.5rem 0 .8rem"><span class="pill acc">${mt(m.type)}</span>${shownTags(m.tags).map((t) => `<span class="pill">${esc(tagName(t))}</span>`).join(" ")}</div>
    ${friendLine(friendHas(pool, m.brand, m.name))}
    <div class="card"><dl class="kv"><dt>Dyse</dt><dd>${range(p.min_print_temperature, p.max_print_temperature)}</dd><dt>Plade</dt><dd>${range(p.min_bed_temperature, p.max_bed_temperature)}</dd>
      <dt>Kammer</dt><dd>${p.chamber_temperature ? p.chamber_temperature + " °C" : range(p.min_chamber_temperature, p.max_chamber_temperature)}</dd><dt>Tørring</dt><dd>${p.drying_temperature ? p.drying_temperature + " °C" + (p.drying_time ? " · " + p.drying_time + " min" : "") : "–"}</dd><dt>Densitet</dt><dd>${p.density ?? "–"}</dd></dl></div>
    <h2>Pakning</h2><form id="cf"><div class="list">${m.packages.map((x, i) => `<label class="item"><input type="radio" name="pk" value="${i}" ${i === pk ? "checked" : ""}><div class="grow"><b>${gr(x.w)}</b> ${esc(x.spool || "")}${x.empty ? L` · tom spole ${gr(x.empty)}` : ""}<div class="small muted">${x.price ? esc(money(x.price, x.currency)) + " · " : ""}EAN ${esc(x.gtin || "–")} · ${x.d || 1.75} mm${x.url ? L` · <a href="${esc(x.url)}" target="_blank" rel="noopener">${m.source ? esc(m.source) : L("produktside")} ↗</a>` : ""}</div></div></label>`).join("") || L`<span class="muted">Ingen pakninger i kataloget – angiv vægt bagefter.</span>`}</div>
    <div class="form" style="margin-top:var(--sp-3)"><label class="f">Ruller at oprette nu<input name="count" type="number" min="0" max="50" value="1"></label><label class="f">Placering<select name="loc">${locOptions()}</select></label></div>
    <div class="row" style="margin-top:var(--sp-3)"><button class="pri">Opret filament${""}</button></div></form></div></div>`;
  $("#cf").onsubmit = async (e) => {
    e.preventDefault();
    const fm = e.target, pki = fm.pk ? +(fm.querySelector("[name=pk]:checked") || { value: 0 }).value : 0;
    const r = await run(() => post("/api/filaments", { catalog_slug: slug, from_catalog: true, package: pki }));
    if (r.existing) toast(L("Filamentet findes allerede – ruller lægges på det"));
    const n = +fm.count.value;
    if (n > 0) await run(() => post("/api/spools", { filament_id: r.id, count: n, location_id: fm.loc.value || null }));
    go(`#/filament/${r.id}`);
  };
}

// ------------------------------------------------------------------ jobs (multi-filament)
route("jobs", async (_, q) => {
  if (q.new) return newJob(q);
  const list = await api("/api/jobs");
  app.innerHTML = L`<div class="row sp"><h1>Print</h1><div class="row"><button data-pfind>🧩 Materialekombinationer</button><a class="btn" href="#/runs">⭐ Print-resultater</a><a class="btn pri" href="#/jobs?new=1">+ Nyt print / tjek kombination</a></div></div>
  <div class="list">${list.map((j) => L`<div class="card"><div class="row sp"><div><b>${esc(j.name)}</b> <span class="muted small">${esc(j.printer || "")} · ${dt(j.ts)}</span> ${j.status === "planned" ? L`<span class="pill warn">planlagt</span>` : ""}</div>
    <div class="row">${j.status === "planned" ? L`<button class="sm pri" data-done="${j.id}">Færdig – træk fra</button>` : ""}<button class="sm del" data-dj="${j.id}">Slet</button></div></div>
    <div class="row small" style="margin-top:var(--sp-2)">${j.lines.map((l) => `<span class="chip">T${l.tool ?? "?"} ${sw(l.color)} ${l.spool_id ? `<a href="#/spool/${l.spool_id}">${esc(l.code)}</a>` : ""} ${mt(l.type, "")} ${gr(l.grams)}</span>`).join("")}</div>
    <div class="small muted">I alt ${gr(j.grams)}</div></div>`).join("") || L`<div class="card muted">Ingen print registreret endnu.</div>`}</div>`;
  $$("[data-done]").forEach((b) => (b.onclick = async () => { await run(() => post(`/api/jobs/${b.dataset.done}/complete`), L("Trukket fra rullerne")); render(); }));
  $$("[data-dj]").forEach((b) => (b.onclick = async () => { if (await confirmDlg(L("Slet printet? Filamentet lægges tilbage på rullerne."))) { await run(() => del(`/api/jobs/${b.dataset.dj}`), L("Slettet")); render(); } }));
});

async function newJob(q = {}) {
  const [ps, spools] = await Promise.all([printers(true), api("/api/spools?status=active")]);
  const opt = (sel) => L`<option value="">– vælg rulle –</option>` + spools.map((s) => `<option value="${s.id}" ${+sel === s.id ? "selected" : ""}>${esc(s.code)} · ${mt(s.filament.type)} · ${esc(s.filament.brand)} ${esc(s.filament.name)} (${gr(s.remaining_g)})</option>`).join("");
  app.innerHTML = L`<p class="small"><a href="#/jobs">← Print</a></p><h1>Nyt print</h1>
  <form id="jf" class="card"><div class="form"><label class="f">Navn<input name="name" placeholder="fx Beslag v3"></label>
    <label class="f">Printer<select name="printer">${ps.map((p) => `<option value="${p.id}">${esc(p.name)} (${p.tools > 1 ? L`${p.tools} værktøjer` : L`${p.tools} værktøj`})</option>`).join("")}</select></label></div>
    <h3>Værktøjer / filamenter</h3><div class="small muted">Gram pr. værktøj finder du i PrusaSlicer under "Filament forbrug".</div>
    <div id="tools"></div><button type="button" id="addT" class="sm">+ Værktøj</button>
    <div id="cres" style="margin-top:var(--sp-3)"></div>
    <div class="row" style="margin-top:var(--sp-3)"><button type="button" id="chk">Tjek kombination</button><button class="pri" value="done">Gem og træk fra</button><button value="planned">Gem som planlagt</button></div></form>`;
  const tools = $("#tools");
  const addRow = (n) => { const d = document.createElement("div"); d.className = "tool"; d.innerHTML = `<b>T${n}</b><select name="spool">${opt()}</select><input name="grams" inputmode="decimal" placeholder="gram"><button type="button" class="sm del">✕</button>`; $("button", d).onclick = () => { d.remove(); renum(); }; tools.append(d); };
  const renum = () => $$(".tool", tools).forEach((d, i) => ($("b", d).textContent = "T" + (i + 1)));
  const gq = (q.grams || "").split(",").map(Number).filter((g) => g > 0);
  if (gq.length) gq.forEach((_, i) => addRow(i + 1)); else { addRow(1); addRow(2); }
  if (q.printer) $("[name=printer]").value = q.printer;
  if (q.name) $("[name=name]").value = q.name;
  gq.forEach((g, i) => ($$(".tool input")[i].value = g));
  $("#addT").onclick = () => addRow($$(".tool", tools).length + 1);
  const lines = () => $$(".tool", tools).map((d, i) => ({ tool: i + 1, spool_id: +$("select", d).value || null, grams: $("input", d).value })).filter((l) => l.spool_id);
  const check = async () => {
    const r = await run(() => post("/api/compat", { printer_id: +$("[name=printer]").value, tools: lines() }));
    $("#cres").innerHTML = L`<div class="card" style="background:#fafbfc"><div class="row sp"><b>Resultat</b>${{ ok: L`<span class="pill ok">Ser fint ud</span>`, warn: L`<span class="pill warn">Bemærk</span>`, error: L`<span class="pill err">Problem</span>` }[r.result]}</div>
      ${issues(r.issues)}${r.items.map((i) => `<div style="margin-top:var(--sp-2)"><b>T${i.tool}</b> ${sw(i.filament.color)} ${mt(i.filament.type)} ${esc(i.filament.brand)} ${esc(i.filament.name)}${issues(i.issues) || `<div class="issue ok">OK</div>`}</div>`).join("")}</div>`;
    return r;
  };
  $("#chk").onclick = check;
  $("#jf").onsubmit = async (e) => {
    e.preventDefault();
    const ls = lines(); if (!ls.length) return toast(L("Vælg mindst én rulle"), true);
    const r = await check();
    if (r.result === "error" && !(await confirmDlg(L("Kombinationen har problemer (se listen). Gem alligevel?"), L("Gem alligevel")))) return;
    await run(() => post("/api/jobs", { name: e.target.name.value, printer_id: +e.target.printer.value, status: e.submitter?.value === "planned" ? "planned" : "done", lines: ls }), L("Gemt"));
    if (q.printer) post(`/api/printers/${q.printer}/finished/clear`).catch(() => {});
    go("#/jobs");
  };
}

// ------------------------------------------------------------------ locations
let ROOMS = null;
async function rooms(force) { if (!ROOMS || force) ROOMS = await api("/api/rooms"); return ROOMS; }
route("locations", async () => {
  const [ls, rs, as] = await Promise.all([locs(true), rooms(true), api("/api/areas")]);
  const tp = () => lsGet("tape") || 24;
  const n = (k) => (k === 1 ? L("1 rulle") : L`${k} ruller`);
  const lbl = (list, title) => list.length ? `<a class="ib" data-print target="_blank" href="/label/locations.pdf?tape=${tp()}&ids=${list.map((l) => l.id).join(",")}" title="${esc(title)}">🖨️<small>${list.length}</small></a>` : "";
  // one place = one compact row
  // mouse over says what each line is: a room, an area that holds places, or a place where spools lie
  const where = (l) => { const r = rs.find((x) => x.id === l.room_id), a = as.find((x) => x.id === l.area_id); return [r && r.name, a && a.name].filter(Boolean).join(" → "); };
  const row = (l) => `<div class="lrow" title="${esc(where(l) ? L`Placering i ${where(l)} – her ligger rullerne, og den har sin egen label` : L("Placering – her ligger rullerne, og den har sin egen label"))}"><a href="#/location/${l.id}" class="grow"><b>${esc(l.name)}</b>${l.notes ? ` <span class="muted small">· ${esc(l.notes)}</span>` : ""}</a>
    <span class="muted small nowrap">${l.spools ? `${n(l.spools)} · ${gr(l.grams)}` : L("tom")}</span>
    <a class="ib" data-print target="_blank" href="/label/location/${l.id}/tape.pdf?tape=${tp()}" title="${esc(L`Print label (${tp()} mm tape)`)}">🖨️</a></div>`;
  const roomCard = (r) => {
    const rl = ls.filter((l) => l.room_id === r.id), ra = as.filter((a) => a.room_id === r.id);
    const free = rl.filter((l) => !l.area_id || !ra.some((a) => a.id === l.area_id));
    return `<div class="card room"><div class="rhead" title="${esc(L`Rum – ${rl.length} placering(er) og ${ra.length} område(r)`)}"><div class="grow"><h2>${esc(r.name)}</h2><span class="muted small">${r.spools ? `${n(r.spools)} · ${gr(r.grams)}` : L("tom")}${r.notes ? " · " + esc(r.notes) : ""}</span></div>
      <div class="ibs">${lbl(rl, L`Labels til alle ${rl.length} i ${r.name}`)}<button class="ib" data-addarea="${r.id}" title="${esc(L("Nyt område i rummet, fx Gulv eller Reol 2"))}">${L("+ Område")}</button><button class="ib" data-addloc="${r.id}" title="${esc(L("Ny placering i rummet"))}">${L("+ Placering")}</button><button class="ib" data-er="${r.id}" title="${esc(L("Ret rum"))}">✎</button></div></div>
      ${free.map(row).join("")}
      ${ra.map((a) => { const al = rl.filter((l) => l.area_id === a.id);
        return `<div class="ahead" title="${esc(L`Område i ${r.name} – samler ${al.length} placering(er), fx en reol med hylder`)}"><span class="grow"><b>${esc(a.name)}</b> <span class="muted small">${a.spools ? n(a.spools) + " · " + gr(a.grams) : ""}${a.notes ? (a.spools ? " · " : "") + esc(a.notes) : ""}</span></span>
          <span class="ibs">${lbl(al, L`Labels til alle ${al.length} i ${a.name}`)}<button class="ib" data-addloc="${r.id}" data-area="${a.id}" title="${esc(L`Ny placering i ${a.name}`)}">＋</button><button class="ib" data-ea="${a.id}" title="${esc(L("Ret område"))}">✎</button></span></div>
          <div class="aplaces">${al.map(row).join("") || `<div class="muted small lrow">${L("Ingen placeringer endnu.")}</div>`}</div>`; }).join("")}
      ${!rl.length && !ra.length ? `<div class="muted small lrow">${L("Ingen placeringer endnu.")}</div>` : ""}</div>`;
  };
  const loose = ls.filter((l) => !l.room_id || !rs.some((r) => r.id === l.room_id));
  // how room, area and location fit together – a small drawing that can be closed (and opened again with ?)
  let hideHelp = false; try { hideHelp = localStorage.getItem("locHelp") === "0"; } catch (e) { /* private mode */ }
  const help = `<div class="card lochelp" id="locHelp"${hideHelp ? " hidden" : ""}><button type="button" class="sm lhx" id="locHelpX" title="${esc(L("Skjul"))}">✕</button>
    <svg viewBox="0 0 300 170" class="lhsvg" role="img" aria-label="${esc(L("Rum, område og placering set fra oven"))}">
      <defs><linearGradient id="lhWind" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#000" stop-opacity=".28"/><stop offset=".45" stop-color="#fff" stop-opacity=".18"/><stop offset="1" stop-color="#000" stop-opacity=".32"/></linearGradient>
        <pattern id="lhFloor" width="10" height="10" patternUnits="userSpaceOnUse"><rect width="10" height="10" fill="#f7f4ee"/><path d="M0 10H10M10 0V10" stroke="#ece6da" stroke-width=".8"/></pattern>
        <filter id="lhSh" x="-20%" y="-20%" width="140%" height="140%"><feDropShadow dx="1.2" dy="1.6" stdDeviation="1.3" flood-color="#000" flood-opacity=".18"/></filter>
        <marker id="lhAr" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0L8 4L0 8z" fill="context-stroke"/></marker>
      </defs>
      <!-- the room from above: floor, walls, a door and a window -->
      <rect x="96" y="10" width="194" height="150" fill="url(#lhFloor)"/>
      <path d="M96 10H290V160H196M168 160H96V10" fill="none" stroke="#3b4652" stroke-width="7" stroke-linejoin="round"/>
      <path d="M168 160A28 28 0 0 1 196 132" fill="none" stroke="#9aa3ad" stroke-width="1.2" stroke-dasharray="3 3"/><line x1="196" y1="160" x2="196" y2="132" stroke="#9aa3ad" stroke-width="2"/>
      <line x1="290" y1="60" x2="290" y2="110" stroke="#cfe3f3" stroke-width="7"/><line x1="290" y1="60" x2="290" y2="110" stroke="#7aa7cc" stroke-width="1.2"/>
      <!-- a desk with a printer -->
      <rect x="218" y="122" width="62" height="30" rx="2" fill="#e8dcc7" stroke="#b9a883" filter="url(#lhSh)"/>
      <rect x="236" y="127" width="26" height="20" rx="2" fill="#5b6672"/><rect x="241" y="131" width="16" height="12" rx="1" fill="#8d97a2"/>
      <!-- the rack against the top wall = the area -->
      <rect x="112" y="18" width="128" height="34" rx="2" fill="#fff" stroke="#1f2933" stroke-width="2" filter="url(#lhSh)"/>
      <path d="M144 18V52M176 18V52M208 18V52" stroke="#c4cad1" stroke-width="1.2"/>
      <!-- spools stand on edge on the rack, seen from above: a flange at each end, the filament wound between -->
      <rect x="123.2" y="24.5" width="9.6" height="21.0" fill="#9aa3ad"/><rect x="123.2" y="24.5" width="9.6" height="21.0" fill="url(#lhWind)"/><rect x="121.0" y="21.0" width="2.2" height="28" rx="1" fill="#4a5561"/><rect x="132.8" y="21.0" width="2.2" height="28" rx="1" fill="#4a5561"/><rect x="155.2" y="24.5" width="9.6" height="21.0" fill="#2e7d32"/><rect x="155.2" y="24.5" width="9.6" height="21.0" fill="url(#lhWind)"/><rect x="153.0" y="21.0" width="2.2" height="28" rx="1" fill="#4a5561"/><rect x="164.8" y="21.0" width="2.2" height="28" rx="1" fill="#4a5561"/><rect x="219.2" y="24.5" width="9.6" height="21.0" fill="#1565c0"/><rect x="219.2" y="24.5" width="9.6" height="21.0" fill="url(#lhWind)"/><rect x="217.0" y="21.0" width="2.2" height="28" rx="1" fill="#4a5561"/><rect x="228.8" y="21.0" width="2.2" height="28" rx="1" fill="#4a5561"/>
      <!-- the box on the rack = the location, open, with its spool and its label -->
      <rect x="179" y="21" width="26" height="28" rx="2" fill="#fff4ec" stroke="#e8590c" stroke-width="2.2"/>
      <rect x="188.2" y="27.0" width="7.6" height="13.0" fill="#ef6c00"/><rect x="188.2" y="27.0" width="7.6" height="13.0" fill="url(#lhWind)"/><rect x="186.0" y="23.5" width="2.2" height="20" rx="1" fill="#4a5561"/><rect x="195.8" y="23.5" width="2.2" height="20" rx="1" fill="#4a5561"/>
      <rect x="183" y="45.5" width="18" height="5.5" rx="1" fill="#fff" stroke="#e8590c" stroke-width="1"/>
      <!-- names with arrows -->
      <!-- names with arrows, top to bottom in the same order as the words beside: room, area, location -->
      <text x="6" y="30" class="lt room">${esc(L("Rum"))}</text><text x="6" y="42" class="lt sub room">${esc(L("Kontor"))}</text>
      <path d="M44 33C64 33 78 30 92 30" fill="none" stroke="#6b7682" stroke-width="1.3" marker-end="url(#lhAr)"/>
      <text x="6" y="82" class="lt area">${esc(L("Område"))}</text><text x="6" y="94" class="lt sub">${esc(L("Reol 2"))}</text>
      <path d="M52 86C90 86 118 74 126 55" fill="none" stroke="#1f2933" stroke-width="1.3" marker-end="url(#lhAr)"/>
      <text x="6" y="134" class="lt loc">${esc(L("Placering"))}</text><text x="6" y="146" class="lt sub loc">Box 1</text>
      <path d="M62 138C140 140 190 110 192 54" fill="none" stroke="#e8590c" stroke-width="1.3" marker-end="url(#lhAr)"/>
    </svg>
    <div class="lhtxt"><div><b>${L("Rum")}</b> ${L("– fx Kontor, Gang, Lager.")}</div>
      <div><b>${L("Område")}</b> <span class="muted">${L("(valgfrit)")}</span> ${L("– noget, der rummer flere placeringer: en reol med hylder, et skab, gulvet.")}</div>
      <div><b class="acc">${L("Placering")}</b> ${L("– det præcise sted, rullen ligger, og som får sin egen label: Box 1, Hylde 3, Under skrivebordet.")}</div>
      <div class="small muted">${L("Tommelfingerregel: kan du sætte en label på tingen, er det en placering.")}</div></div></div>`;
  app.innerHTML = L`<div class="row sp"><h1>Placeringer <button type="button" class="sm lhq" id="locHelpQ" title="${esc(L("Hvad er rum, område og placering?"))}"${hideHelp ? "" : " hidden"}>?</button></h1><div class="row"><span class="small" title="${esc(L("Bruges, når du printer labels til placeringerne med printer-knapperne nedenfor"))}">${L("Labels til placeringerne:")}</span><label class="row small muted" style="gap:.3rem" title="Tapen i labelprinteren">Tape<select id="locTape" style="width:auto">${[12, 18, 24, 36].map((t) => `<option ${String(t) === String(tp()) ? "selected" : ""}>${t}</option>`).join("")}</select>mm</label><span class="row nodemo"><button id="addRoom">+ Nyt rum</button><button class="pri" id="addLoc">+ Ny placering</button></span></div></div>
  ${help}
  <div class="rooms">${rs.map(roomCard).join("")}
  ${loose.length ? `<div class="card room"><div class="rhead"><div class="grow"><h2>${rs.length ? L("Uden rum") : L("Alle placeringer")}</h2></div></div>${loose.map(row).join("")}</div>` : ""}</div>
  ${!ls.length && !rs.length ? L`<div class="card muted">Start med et rum (fx Kontor, Gang, Lager), giv det områder (fx Gulv, Reol 1, Reol 2), og læg placeringer i dem (fx "Hylde 2" eller "Under skrivebordet").</div>` : ""}`;
  $("#addLoc").onclick = () => editLoc(null);
  const setHelp = (show) => { $("#locHelp").hidden = !show; $("#locHelpQ").hidden = show; try { localStorage.setItem("locHelp", show ? "1" : "0"); } catch (e) { /* private mode */ } };
  $("#locHelpX").onclick = () => setHelp(false); $("#locHelpQ").onclick = () => setHelp(true);
  $("#locTape").onchange = (e) => { lsSet("tape", e.target.value); render(); };
  const tBefore = String(tp());
  tapeFromPrinter($("#locTape"), () => { if (String(lsGet("tape")) !== tBefore) render(); });
  $("#addRoom").onclick = () => editRoom(null);
  $$("[data-addloc]").forEach((b) => (b.onclick = () => editLoc({ room_id: +b.dataset.addloc, area_id: b.dataset.area ? +b.dataset.area : null })));
  $$("[data-addarea]").forEach((b) => (b.onclick = () => editArea({ room_id: +b.dataset.addarea })));
  $$("[data-ea]").forEach((b) => (b.onclick = () => editArea(as.find((a) => a.id === +b.dataset.ea))));
  $$("[data-er]").forEach((b) => (b.onclick = () => editRoom(rs.find((r) => r.id === +b.dataset.er))));
});
// the search field at the top: everything that matches, in groups – independent of the filters on the other pages
route("search", async (_, q) => {
  const qq = q.q || "";
  const [r, pool] = await Promise.all([api(`/api/search?q=${encodeURIComponent(qq)}`), poolStock()]);
  const words = normN(qq).split(" ").filter(Boolean);
  const fr = words.length ? friendItems(pool).filter((i) => { const h = normN(`${i.brand} ${i.name} ${i.type}`); return words.every((w) => h.includes(w)); }) : [];
  const rn = r.runs || { total: 0, items: [] };
  const n = r.stock.length + r.locations.length + r.catalog.total + fr.length + rn.total;
  const grp = (title, count, body, more) => count ? `<h2 style="margin:1rem 0 .4rem">${title} <span class="muted small" style="font-weight:400">${count}</span>${more ? ` <a class="small" style="font-weight:400" href="${more}">${L("se alle")} →</a>` : ""}</h2>${body}` : "";
  const nr = (k) => (k === 1 ? L("1 rulle") : L`${k} ruller`);
  app.innerHTML = `<h1>${L`Søgning: “${esc(qq)}”`}</h1>
    ${!n ? `<div class="card muted">${L`Intet fundet for “${esc(qq)}” – hverken i dine ruller, filamenter, placeringer eller kataloget.`}</div>` : ""}
    ${grp(L("I dit lager"), r.stock.length, `<div class="list">${r.stock.map(({ filament: f, spools }) => `<div class="item stockhit"><a class="sh-f" href="#/filament/${f.id}">${thumb(f)}<div class="grow"><div class="t">${sw(f.color)} ${esc(f.brand)} ${esc(f.name)}</div><div class="small muted">${mt(f.type)}</div></div></a>
      <div class="ksibs sh-s">${spools.length ? spools.map((x) => `<a class="ksib" href="#/spool/${x.id}" title="${esc(x.location || "")}">${kcode(x.code, "sm")} ${gr(x.remaining_g)}</a>`).join("") : `<span class="muted small">${L("ingen ruller")}</span>`}</div></div>`).join("")}</div>`)}
    ${grp(L("Hos venner"), fr.length, `<div class="list">${fr.map((i) => `<div class="item">${sw(i.color)}<div class="grow"><div class="t">${esc(i.brand)} ${esc(i.name)} ${whoTag(i.owner)}</div><div class="ksibs" style="margin-top:.2rem">${friendSpools(i)}</div></div></div>`).join("")}</div>`)}
    ${grp(L("Prints"), rn.total, `<div class="list">${rn.items.map((x) => `<a class="item runhit" href="#/runs?q=${encodeURIComponent(qq)}"><div class="grow" style="min-width:0"><div class="t nowrap" style="overflow:hidden;text-overflow:ellipsis">${esc(x.file || "Print")}</div>
      <div class="small muted nowrap" style="overflow:hidden;text-overflow:ellipsis">${esc(x.printer || "")} · ${dt(x.ts)}</div>${(x.spools || []).length ? `<div class="small nowrap" style="overflow:hidden;text-overflow:ellipsis">${x.spools.map((y) => `${y.code ? kcode(y.code, "sm") + " " : ""}${esc(y.brand)} ${esc(y.name)}`).join(", ")}</div>` : ""}</div><span style="flex:none">${x.rating ? (x.rating > 0 ? "👍" : "👎") : ""}</span></a>`).join("")}</div>`, rn.total > rn.items.length ? `#/runs?q=${encodeURIComponent(qq)}` : "")}
    ${grp(L("Placeringer"), r.locations.length, `<div class="card room">${r.locations.map((l) => `<div class="lrow"><a class="grow" href="#/location/${l.id}"><b>${esc(l.label)}</b></a><span class="muted small nowrap">${nr(l.spools)}</span></div>`).join("")}</div>`)}
    ${grp(L("I kataloget"), r.catalog.total, `<div class="list">${r.catalog.items.map((m) => `<a class="item" href="#/catalog?slug=${encodeURIComponent(m.slug)}">${sw(m.color)}<div class="grow"><div class="t">${esc(m.brand)} ${esc(m.name)}${m.source ? ` <span class="pill">${esc(m.source)}</span>` : ""}</div><div class="small muted">${mt(m.type)}</div></div></a>`).join("")}</div>`, `#/catalog?q=${encodeURIComponent(qq)}`)}`;
});
const LOG_AREA = { partdb: "Part-DB", shops: L("Butikker"), barcode: L("Stregkoder"), printer: L("Printere"), labels: "Labels", community: L("Fællesskabet"), update: L("Opdateringer") };
route("log", async (_, q) => {
  const area = q.area || "", lvl = q.level || "info", qq = q.q || "";
  const r = await api(`/api/log?area=${encodeURIComponent(area)}&level=${lvl}&q=${encodeURIComponent(qq)}`);
  const ic = { debug: "·", info: "ℹ️", warn: "⚠️", error: "❌" };
  const go2 = (o) => go(`#/log?${new URLSearchParams({ area, level: lvl, q: qq, ...o })}`);
  app.innerHTML = L`<p class="small"><a href="${esc(BACK_TO || "#/settings?tab=system")}">← ${BACK_TO.startsWith("#/settings") || !BACK_TO ? L("Indstillinger") : L("Tilbage")}</a></p><div class="row sp"><h1>Log</h1><div class="row"><a class="btn sm" href="/api/log.txt">⬇️ Hent som tekst</a><button class="sm del" id="logClr">Ryd</button></div></div>
    <div class="row" style="margin-bottom:.5rem;gap:.35rem"><a class="chip ${!area ? "on" : ""}" href="#" data-la="">Alle</a>${r.areas.map((a) => `<a class="chip ${a === area ? "on" : ""}" href="#" data-la="${esc(a)}">${esc(LOG_AREA[a] || a)}</a>`).join("")}
      <select id="logLv" style="width:auto"><option value="debug" ${lvl === "debug" ? "selected" : ""}>${L("Alt (også detaljer)")}</option><option value="info" ${lvl === "info" ? "selected" : ""}>${L("Normal")}</option><option value="warn" ${lvl === "warn" ? "selected" : ""}>${L("Kun advarsler og fejl")}</option></select>
      <input id="logQ" placeholder="${L("Søg i loggen")}" value="${esc(qq)}" style="flex:1;min-width:10rem"></div>
    <div class="card" style="padding:.3rem .6rem">${r.items.map((e) => `<div class="logl ${e.level}"><span class="muted">${esc(new Date(e.t * 1000).toLocaleString(LOCALE, { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit" }))}</span> <span class="pill">${esc(LOG_AREA[e.area] || e.area)}</span> ${ic[e.level] || ""} ${esc(LS(e.msg))}${e.data ? `<div class="small muted">${Object.entries(e.data).filter(([, v]) => v !== "" && v != null).map(([k, v]) => `${esc(k)}: ${esc(v)}`).join(" · ")}</div>` : ""}</div>`).join("") || L`<div class="muted small" style="padding:.4rem 0">Intet i loggen endnu.</div>`}</div>
    <p class="small muted">${L`Viser ${r.items.length} af ${r.total} linjer. Gemmes i /data/app.log.`}</p>`;
  $$("[data-la]").forEach((a) => (a.onclick = (e) => { e.preventDefault(); go2({ area: a.dataset.la }); }));
  $("#logLv").onchange = (e) => go2({ level: e.target.value });
  let h; $("#logQ").oninput = (e) => { clearTimeout(h); h = setTimeout(() => go2({ q: e.target.value }), 400); };
  $("#logClr").onclick = async () => { if (await confirmDlg(L("Ryd hele loggen?"))) { await run(() => del("/api/log")); render(); } };
});
function editArea(a) {
  a = a || {};
  dialog(L`<h2>${a.id ? L("Ret område") : L("Nyt område")}</h2><div class="form">
    <label class="f full">Navn<input name="name" required value="${esc(a.name || "")}" placeholder="fx Gulv, Reol 1, Skab" autocomplete="off" data-lpignore="true" data-1p-ignore data-bwignore></label>
    <label class="f full">Noter<input name="notes" value="${esc(a.notes || "")}"></label></div>
    <p class="small muted">Et område samler flere placeringer i et rum – fx Gulv med "Ved vinduet" og "Under skrivebordet", eller Reol 2 med hylderne.</p>
    <div class="row" style="margin-top:var(--sp-3)"><button class="pri">Gem</button>${a.id ? L`<button type="button" class="del" id="delA">Slet område</button>` : ""}</div>`,
  async (f) => { const b = { name: f.name.value, notes: f.notes.value, room_id: a.room_id }; await run(() => (a.id ? put(`/api/areas/${a.id}`, b) : post("/api/areas", b)), L("Gemt")); await locs(true); render(); });
  if (a.id) $("#delA").onclick = async () => { $("#dlg").close(); if (await confirmDlg(L`Slet området ${esc(a.name)}? Placeringerne bliver i rummet.`)) { await run(() => del(`/api/areas/${a.id}`), L("Slettet")); await locs(true); render(); } };
}
function editRoom(r) {
  r = r || {};
  dialog(L`<h2>${r.id ? L("Ret rum") : L("Nyt rum")}</h2><div class="form"><label class="f full">Navn<input name="name" required value="${esc(r.name || "")}" placeholder="fx Kontor, Gang, Lager" autocomplete="off" data-lpignore="true" data-1p-ignore data-bwignore></label>
    ${(ROOMS || []).filter((x) => x.id !== r.id).length ? L`<div class="full small muted">Rum du har: ${(ROOMS || []).filter((x) => x.id !== r.id).map((x) => esc(x.name)).join(", ")}</div>` : ""}
    <label class="f full">Noter<input name="notes" value="${esc(r.notes || "")}"></label></div>
    <div class="row" style="margin-top:var(--sp-3)"><button class="pri">Gem</button>${r.id ? L`<button type="button" class="del" id="delR">Slet rum</button>` : ""}</div>`,
  async (f) => { const b = { name: f.name.value, notes: f.notes.value }; await run(() => (r.id ? put(`/api/rooms/${r.id}`, b) : post("/api/rooms", b)), L("Gemt")); await rooms(true); render(); });
  if (r.id) $("#delR").onclick = async () => { $("#dlg").close(); if (await confirmDlg(L`Slet rummet ${esc(r.name)}? Placeringerne beholdes, men mister rummet.`)) { await run(() => del(`/api/rooms/${r.id}`), L("Slettet")); await rooms(true); await locs(true); render(); } };
}
async function editLoc(l) {
  l = l || {};
  const [rs, ls, as] = await Promise.all([rooms(), locs(), api("/api/areas")]);
  const names = [...new Set(ls.filter((x) => x.id !== l.id).map((x) => x.name))].sort((a, b) => a.localeCompare(b, "da"));
  dialog(L`<h2>${l.id ? L("Ret placering") : L("Ny placering")}</h2><div class="form">
    <label class="f full">Rum<select name="room_id"><option value="">(intet rum)</option>${rs.map((r) => `<option value="${r.id}" ${l.room_id === r.id ? "selected" : ""}>${esc(r.name)}</option>`).join("")}</select></label>
    <label class="f full">${L("Område (valgfrit – samler flere placeringer, fx Reol 2 med hylderne)")}<select name="area_id"></select></label>
    <div class="full row newarea" id="newArea" hidden><input id="naName" placeholder="${esc(L("Navn på det nye område, fx Kasser"))}" autocomplete="off" data-lpignore="true" data-1p-ignore style="flex:1"><button type="button" class="sm pri" id="naMake">${L("Opret område")}</button><button type="button" class="sm" id="naCancel">${L("Fortryd")}</button></div>
    <label class="f full">Navn<input name="name" required value="${esc(l.name || "")}" placeholder="fx Reol A, hylde 2" list="locNames" autocomplete="off" data-lpignore="true" data-1p-ignore data-bwignore></label>
    <datalist id="locNames">${names.map((n) => `<option value="${esc(n)}">`).join("")}</datalist>
    <div class="full small muted" id="locSame"></div>
    <label class="f full">Noter<input name="notes" value="${esc(l.notes || "")}"></label>
    <label class="f full">LED-styring (WLED-adresse, valgfri)<input name="wled_url" value="${esc(l.wled_url || "")}" placeholder="fx http://10.0.0.50"></label></div>
    <div class="row" style="margin-top:var(--sp-3)"><button class="pri">Gem</button></div>`,
  async (f) => { const b = { name: f.name.value, notes: f.notes.value, wled_url: f.wled_url.value, room_id: f.room_id.value ? +f.room_id.value : null, area_id: f.area_id.value ? +f.area_id.value : null }; await run(() => (l.id ? put(`/api/locations/${l.id}`, b) : post("/api/locations", b)), L("Gemt")); await locs(true); render(); });
  // show what the other places in the chosen room are called, so new names follow the same pattern
  const f = $("#dlgForm"), same = $("#locSame");
  const showSame = () => {
    const rid = f.room_id.value ? +f.room_id.value : null;
    const inRoom = ls.filter((x) => x.id !== l.id && (x.room_id || null) === rid).map((x) => x.name).sort((a, b) => a.localeCompare(b, "da"));
    const room = rs.find((r) => r.id === rid);
    same.innerHTML = inRoom.length ? (room ? L`Allerede i ${esc(room.name)}:` : L("Allerede uden rum:")) + ` ${inRoom.map((n) => `<a href="#" class="chip" data-nm="${esc(n)}">${esc(n)}</a>`).join(" ")}` : (room ? L`Ingen placeringer i ${esc(room.name)} endnu.` : "");
    $$("[data-nm]", same).forEach((a) => (a.onclick = (e) => { e.preventDefault(); f.name.value = a.dataset.nm; f.name.focus(); }));
  };
  const fillAreas = () => { const rid = f.room_id.value ? +f.room_id.value : null; const cur = f.area_id.value || l.area_id;
    f.area_id.innerHTML = L`<option value="">(intet område)</option>` + as.filter((a) => a.room_id === rid).map((a) => `<option value="${a.id}" ${String(a.id) === String(cur) ? "selected" : ""}>${esc(a.name)}</option>`).join("")
      + (rid ? `<option value="new">${L("+ Nyt område …")}</option>` : ""); f.area_id.dataset.prev = f.area_id.value; };
  // "+ New area …" right in the list: a small field under it makes the area in the chosen room and selects it
  const na = $("#newArea"), naName = $("#naName");
  f.area_id.onchange = () => {
    if (f.area_id.value !== "new") { f.area_id.dataset.prev = f.area_id.value; na.hidden = true; return; }
    na.hidden = false; naName.value = ""; naName.focus();
  };
  const naDone = () => { na.hidden = true; if (f.area_id.value === "new") f.area_id.value = f.area_id.dataset.prev || ""; };
  $("#naCancel").onclick = naDone;
  const naMake = async () => {
    const name = naName.value.trim(); if (!name) { naName.focus(); return; }
    try { const r = await post("/api/areas", { name, room_id: +f.room_id.value }); as.push({ id: r.id, name, room_id: +f.room_id.value }); l.area_id = r.id; fillAreas(); f.area_id.value = String(r.id); f.area_id.dataset.prev = f.area_id.value; na.hidden = true; locs(true); f.name.focus(); }
    catch (e) { toast(e.message); }
  };
  $("#naMake").onclick = naMake;
  naName.onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); naMake(); } if (e.key === "Escape") { e.preventDefault(); naDone(); } };
  f.room_id.onchange = () => { na.hidden = true; fillAreas(); showSame(); };
  fillAreas(); showSame();
}
route("location", async ([id]) => {
  const ls = await locs(true), l = ls.find((x) => x.id === +id);
  if (!l) throw new Error(L("Placeringen findes ikke"));
  const sp = await api(`/api/spools?location_id=${id}`);
  const tape = lsGet("tape") || "24", u = (t) => `/label/location/${l.id}/tape.pdf?tape=${t}`;
  const crumbs = [l.room, l.area].filter(Boolean).map(esc).join(" · ");
  app.innerHTML = L`<p class="small"><a href="#/locations">← Placeringer</a></p>
    <div class="lhead"><div class="grow"><div class="muted small">${crumbs}</div><h1 style="margin:0">${esc(l.name)} <button class="ib" id="edL" title="Ret navn, rum, område og noter">✎ Ret</button></h1>
      ${l.notes ? `<div class="muted">${esc(l.notes)}</div>` : ""}<div class="muted small">${sp.length === 1 ? L("1 rulle") : L`${sp.length} ruller`}</div></div></div>
    <div class="card lcard"><img id="lPrev2" class="lprev" alt="" src="/label/preview.png?src=${encodeURIComponent(u(tape))}">
      <div class="row" style="gap:.4rem"><label class="row small muted" style="gap:.3rem" title="Tapen i labelprinteren">Tape<select id="lTape" style="width:auto">${[12, 18, 24, 36].map((t) => `<option ${String(t) === tape ? "selected" : ""}>${t}</option>`).join("")}</select>mm</label>
        <a class="btn pri" id="lLbl" data-print target="_blank" href="${u(tape)}">🖨️ Print label</a>
        <a class="btn" target="_blank" href="/label/location/${l.id}.pdf" title="Stor label med indholdsliste til Zebra 4×6&quot;">Zebra 4×6"</a></div></div>
    <h2 style="margin:1rem 0 .4rem">Ruller her</h2><div class="list">${sp.map(spoolItem).join("") || L`<div class="card muted">Ingen aktive ruller her.</div>`}</div>
    <div class="row" style="margin-top:var(--sp-3)"><button class="del sm" id="delL">Slet placering</button></div>`;
  tapeFromPrinter($("#lTape"), () => $("#lTape").onchange({ target: $("#lTape") }));
  $("#lTape").onchange = (e) => { lsSet("tape", e.target.value); $("#lLbl").href = u(e.target.value); $("#lPrev2").src = "/label/preview.png?src=" + encodeURIComponent(u(e.target.value)); };
  $("#edL").onclick = () => editLoc(l);
  $("#delL").onclick = async () => { if (await confirmDlg(L`Slet placeringen ${esc(l.name)}? Rullerne beholdes, men mister placeringen.`)) { await run(() => del(`/api/locations/${l.id}`), L("Slettet")); await locs(true); go("#/locations"); } };
});


// ------------------------------------------------------------------ scan with the camera: put spools where you are standing
let scanner = null, scanBusy = false, lastCode = "", lastAt = 0, lastPic = null;
// a copy of the picture a code was read from (for reading the label's text when the barcode is unknown)
function snapPic(src, w, h) { try { const k = Math.min(1, 1800 / w); const cv = document.createElement("canvas"); cv.width = Math.round(w * k); cv.height = Math.round(h * k); cv.getContext("2d").drawImage(src, 0, 0, cv.width, cv.height); lastPic = cv; } catch { lastPic = null; } }
const reEsc = (x) => x.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
// brand, material, colour, weight and diameter from a label's text
function parseLabel(txt, brands) {
  const lines = String(txt || "").split(/\n/).map((l) => l.replace(/[|_~"“”]+/g, " ").replace(/\s+/g, " ").trim()).filter((l) => l.length > 1);
  const all = lines.join(" ");
  const g = {};
  const bl = [...brands].sort((a, b) => b.length - a.length);
  g.brand = bl.find((b) => b.length > 2 && new RegExp(`(^|[^a-z0-9])${reEsc(b)}([^a-z0-9]|$)`, "i").test(all)) || (lines.find((l) => /^[A-Z0-9][A-Z0-9 &.-]{2,}$/.test(l) && /[A-Z]{3,}/.test(l) && !/\d{4,}/.test(l)) || "").trim();
  const TY = ["PETG-CF", "PLA-CF", "PA-CF", "PCTG", "PETG", "PLA+", "PLA", "ABS", "ASA", "TPU", "PC", "PA12", "PA6", "PA", "PBT", "PP", "PVA", "HIPS", "NYLON"];
  const has = (l, t) => new RegExp(`(^|[^A-Za-z])${reEsc(t)}([^A-Za-z]|$)`).test(l.replace(/nylon/i, "NYLON"));
  const tl = lines.find((l) => TY.some((t) => has(l, t))) || "";
  const ty = TY.find((t) => has(tl, t));
  if (ty) g.type = ty.replace("+", "").replace("NYLON", "PA");
  const w = all.match(/(\d+(?:[.,]\d+)?)\s*(kg|gr?)\b/i);
  if (w) g.nominal_g = Math.round(parseFloat(w[1].replace(",", ".")) * (/kg/i.test(w[2]) ? 1000 : 1));
  if (/2[.,]85/.test(all)) g.diameter = 2.85; else if (/1[.,]75/.test(all)) g.diameter = 1.75;
  if (tl) {
    let n = (g.brand ? tl.replace(new RegExp(reEsc(g.brand), "i"), " ") : tl)
      .replace(/\b\d+(?:[.,]\d+)?\s*(mm|kg|gr?)\b/gi, " ").replace(/batch:?\s*\S+/i, " ").replace(/\s+/g, " ").trim();
    if (n.split(" ").length < 2) { const nx = lines[lines.indexOf(tl) + 1] || ""; if (nx && !/\d/.test(nx)) n = `${n} ${nx}`; }
    g.name = n.replace(/^[^A-Za-z0-9]+|[^A-Za-z0-9+]+$/g, "");
    const CW = [["white", "#f4f4f4"], ["black", "#1a1a1a"], ["light grey", "#c8c8c8"], ["light gray", "#c8c8c8"], ["grey", "#808080"], ["gray", "#808080"], ["silver", "#c0c0c0"], ["gold", "#d4af37"], ["yellow", "#f2d21b"],
      ["orange", "#f28c1b"], ["red", "#d22b2b"], ["pink", "#f28cb8"], ["purple", "#7b3fa0"], ["violet", "#7b3fa0"], ["green", "#2e9b45"], ["blue", "#2a5fd2"], ["brown", "#7a4a26"], ["beige", "#d8c8a0"], ["natural", "#efe8d8"], ["transparent", "#e8eef0"], ["clear", "#e8eef0"]];
    const c = CW.find(([w]) => new RegExp(`\\b${w}\\b`, "i").test(g.name));
    if (c) g.color = c[1];
  }
  return g;
}
let liveLast = "";
let camStream = null;
// the camera must be off whenever the scan page is not showing – also when the page is left while the camera is still starting
// (the stream arrives after the page changed), when Start is pressed twice, or when the app goes to the background
let camGen = 0;
const onScan = () => location.hash.startsWith("#/scan");
function stopScanner() {
  camGen++;
  try { scanner && scanner.reset(); } catch {} scanner = null;
  try { camStream && camStream.getTracks().forEach((t) => t.stop()); } catch {} camStream = null;
  const v = document.getElementById("sVid"); if (v) { try { v.pause(); } catch {} v.srcObject = null; }
}
// the live reader's worker: made once and kept (loading the WebAssembly again for every camera start is slow)
let LIVE_WK = null;
// the worker file carries the same version as app.js, so a phone (also as an installed app) never keeps an old copy
const APP_V = (() => { try { return new URL(document.currentScript.src).searchParams.get("v") || ""; } catch { return ""; } })();
function liveWorker() {
  if (LIVE_WK === false) return null;
  try { if (!LIVE_WK) { LIVE_WK = new Worker("/static/scanworker.js?v=" + encodeURIComponent(APP_V)); LIVE_WK.onerror = () => { LIVE_WK = false; }; } } catch { LIVE_WK = false; return null; }
  return LIVE_WK;
}
window.addEventListener("hashchange", () => { if (!onScan()) stopScanner(); });
window.addEventListener("pagehide", stopScanner);
document.addEventListener("visibilitychange", () => { if (document.hidden) stopScanner(); });
// read a barcode/QR from a picture: the whole picture and enlarged bands across the middle, with two ways of turning it black and white
const ZX_FORMATS = () => [ZXing.BarcodeFormat.QR_CODE, ZXing.BarcodeFormat.EAN_13, ZXing.BarcodeFormat.EAN_8, ZXing.BarcodeFormat.UPC_A, ZXing.BarcodeFormat.UPC_E, ZXing.BarcodeFormat.CODE_128, ZXing.BarcodeFormat.CODE_39, ZXing.BarcodeFormat.ITF, ZXing.BarcodeFormat.DATA_MATRIX];
function zxDecode(cv, all) {
  const hints = new Map(); hints.set(ZXing.DecodeHintType.POSSIBLE_FORMATS, ZX_FORMATS()); hints.set(ZXing.DecodeHintType.TRY_HARDER, true);
  const got = [];
  for (const B of [ZXing.HybridBinarizer, ZXing.GlobalHistogramBinarizer]) {
    try { const t = new ZXing.MultiFormatReader().decode(new ZXing.BinaryBitmap(new B(new ZXing.HTMLCanvasElementLuminanceSource(cv))), hints).getText(); if (!all) return t; got.push(t); } catch {}
  }
  return all ? got : null;
}
// a plain number (EAN/UPC/ITF) can be "found" in noise – a trouser leg, wood grain – so it only counts when two
// different reads agree (another crop or the other black-and-white method). QR codes and codes with letters count at once.
function zxPicture(src, w, h) {
  const tries = [[0, 0, 1, 1, 1600], [0, .3, 1, .4, 2000], [.1, .25, .8, .5, 2000], [0, .15, 1, .35, 2000], [0, .5, 1, .35, 2000], [.2, .35, .6, .3, 1800], [.05, .05, .9, .9, 1300]];
  const seen = {};
  for (const [x, y, ww, hh, max] of tries) {
    const sw = w * ww, sh = h * hh, k = Math.min(3, max / sw);
    const cv = document.createElement("canvas"); cv.width = Math.round(sw * k); cv.height = Math.round(sh * k);
    const g = cv.getContext("2d", { willReadFrequently: true }); g.imageSmoothingEnabled = true; g.drawImage(src, x * w, y * h, sw, sh, 0, 0, cv.width, cv.height);
    for (const t of zxDecode(cv, true)) {
      if (!/^\d+$/.test(t)) return t;
      if ((seen[t] = (seen[t] || 0) + 1) >= 2) return t;
    }
  }
  return null;
}
// zxing-cpp as WebAssembly (zxing-wasm): far stronger than the old zxing-js – finds codes in the whole picture, any size,
// rotated or inverted, and also Code 128 with an EAN number inside (e.g. Creality boxes). zxing-js stays as the fallback.
let ZXW = null;
function loadZXW() {
  if (ZXW) return ZXW;
  ZXW = new Promise((res, rej) => {
    const sc = document.createElement("script"); sc.src = "/static/vendor/zxing-wasm/reader.js";
    sc.onload = () => {
      try {
        ZXingWASM.prepareZXingModule({ overrides: { locateFile: (p, pre) => (p.endsWith(".wasm") ? "/static/vendor/zxing-wasm/" + p : pre + p) }, fireImmediately: true });
        res(ZXingWASM);
      } catch (e) { rej(e); }
    };
    sc.onerror = rej; document.head.append(sc);
  }).catch((e) => { ZXW = null; throw e; });
  return ZXW;
}
const ZXW_FORMATS = ["QRCode", "EAN13", "EAN8", "UPCA", "UPCE", "Code128", "Code39", "ITF", "DataMatrix"];
async function zxwRead(cv, binarizer) {
  const Z = await loadZXW();
  const id = cv.getContext("2d", { willReadFrequently: true }).getImageData(0, 0, cv.width, cv.height);
  const r = await Z.readBarcodes(id, { formats: ZXW_FORMATS, tryHarder: true, tryRotate: true, tryInvert: true, tryDownscale: true, maxNumberOfSymbols: 4, binarizer });
  return r.filter((x) => x.isValid && x.text).map((x) => x.text.trim()).filter(Boolean);
}
// the whole picture (and, for plain numbers, a second black-and-white method that must agree – noise like a trouser leg
// can look like a number); then the old reader as a fallback
async function zxBest(src, w, h) {
  try {
    const k = Math.min(1, 3000 / Math.max(w, h));
    for (const deg of [0, -6, 6]) {                          // a photo held a little crooked: try it turned a few degrees
      const cv = document.createElement("canvas"); cv.width = Math.round(w * k); cv.height = Math.round(h * k);
      const g = cv.getContext("2d", { willReadFrequently: true });
      if (deg) { g.fillStyle = "#fff"; g.fillRect(0, 0, cv.width, cv.height); g.translate(cv.width / 2, cv.height / 2); g.rotate(deg * Math.PI / 180); g.translate(-cv.width / 2, -cv.height / 2); }
      g.drawImage(src, 0, 0, cv.width, cv.height);
      const a = await zxwRead(cv, "LocalAverage");
      const word = a.find((t) => !/^\d+$/.test(t)); if (word) return word;
      if (a.length) {
        const b = await zxwRead(cv, "GlobalHistogram");
        const both = a.find((t) => b.includes(t)); if (both) return both;
        if (a.length === 1 && /^\d{8,14}$/.test(a[0]) && eanOk(a[0])) return a[0];   // a valid EAN/UPC check digit is the second confirmation
      }
      if (w * h < 400000) break;                              // live video frames: no extra turns, keep it fast
    }
  } catch {}
  try { await loadZXing(); return zxPicture(src, w, h); } catch { return null; }
}
function eanOk(t) {
  if (![8, 12, 13, 14].includes(t.length)) return false;
  const d = t.split("").map(Number), c = d.pop();
  const s = d.reverse().reduce((a, x, i) => a + x * (i % 2 ? 1 : 3), 0);
  return (10 - (s % 10)) % 10 === c;
}
function loadZXing() {
  return window.ZXing ? Promise.resolve() : new Promise((res, rej) => { const sc = document.createElement("script"); sc.src = "/static/vendor/zxing.min.js"; sc.onload = res; sc.onerror = rej; document.head.append(sc); });
}
const lsGet = (k) => { try { return localStorage.getItem(k) || ""; } catch { return ""; } };
const lsSet = (k, v) => { try { localStorage.setItem(k, v); } catch {} };

route("scan", async (_, q = {}) => {
  const [ls, rs] = await Promise.all([locs(true), rooms(true)]);
  let room = lsGet("scanRoom"), loc = lsGet("scanLoc");
  app.innerHTML = L`<div class="card" style="padding:.5rem .7rem"><div class="row" style="gap:.5rem;flex-wrap:nowrap">
    <label class="f" style="flex:1;min-width:0;margin:0">Rum<select id="sRoom"><option value="">(alle)</option>${rs.map((r) => `<option value="${r.id}" ${String(r.id) === room ? "selected" : ""}>${esc(r.name)}</option>`).join("")}</select></label>
    <label class="f" style="flex:1;min-width:0;margin:0">Placering<select id="sLoc"></select></label></div>
    <div class="small muted" style="margin-top:var(--sp-2)">Næste nye rulle får ID <span id="sNext">…</span> – skriv det på rullen</div></div>
  <div class="card" style="margin-top:var(--sp-2);padding:.5rem">
    <div id="sCam" style="position:relative;display:none"><video id="sVid" class="camview" playsinline muted></video>
      <div class="ocrbox" title="Hold K-nummeret inden for rammen"></div><div class="camhint">QR- og stregkoder læses i hele billedet – hold koden skarp og tæt på</div></div>
    <div class="row" style="padding:.4rem"><button class="pri" id="sStart">Start kamera</button><button id="sTag" hidden title="Læs tagget, der ligger på stationens NFC-læser, og åbn rullen">📶 Læs tag</button><button id="sStop" style="display:none">Stop</button><button id="sK" style="display:none" title="Kig kun efter håndskrevne K-numre inden for rammen – ingen QR/stregkoder">🔤 K-scanner</button><label class="btn" id="sPhoto" title="Tag et skarpt foto af stregkoden – læses i fuld opløsning, og ellers læses tallene under stregerne">📸 Foto af koden<input type="file" accept="image/*" capture="environment" hidden></label><button id="sOcr" style="display:none" title="Læs det kameraet ser lige nu: stregkode/QR i fuld opløsning, ellers tallene under stregerne, ellers et håndskrevet K-nummer">Læs nu</button>
      <form id="sMan" class="row" style="flex:1"><input id="sCode" placeholder="…eller skriv/indsæt kode" style="flex:1;min-width:140px"><button>Slå op</button></form></div>
  </div>
  <div id="kStat" class="card small" style="display:none;margin-top:var(--sp-2);padding:.45rem .7rem;border-color:#a5d8ff;background:#e7f5ff"></div>
  <div id="sRes" style="margin-top:var(--sp-2)"></div><div id="sLog" class="list" style="margin-top:var(--sp-3)"></div>
  <div class="row" style="margin-top:var(--sp-3);align-items:center"><a class="btn" href="#/ocr">✍️ Øveark til håndskrift</a><span class="small muted">print arket, skriv K-numre i felterne, og indlæs et billede af det – så lærer appen din håndskrift</span></div>
  <p class="small muted" style="margin-top:var(--sp-2)">Scan QR-koden på Prusament-rullen, EAN-stregkoden på æsken eller en KOCH Spool-label. Rullen lægges på den valgte placering.</p>`;
  const showNext = async () => { try { $("#sNext").innerHTML = kcode((await api("/api/next-code")).code); } catch {} };
  // a spool with an NFC tag: lay it on the station and read it – the spool opens
  stationOn().then((on) => { const b = $("#sTag"); if (!b || !on) return; b.hidden = false;
    b.onclick = async () => { b.disabled = true;
      try { const r = await post("/api/station/tag/read", {}); if (r.spool_id) location.hash = `#/spool/${r.spool_id}`; else toast(L("Tagget er ikke skrevet til en rulle endnu"), true); }
      catch (e) { toast(LS(e.message), true); } b.disabled = false; }; });
  showNext();
  const fillLocs = () => {
    const rid = $("#sRoom").value;
    const opts = ls.filter((l) => !rid || String(l.room_id) === rid);
    $("#sLoc").innerHTML = L`<option value="">(ingen placering)</option>` + opts.map((l) => `<option value="${l.id}" ${String(l.id) === loc ? "selected" : ""}>${esc(rid ? String(l.label || l.name).replace(/^.*? · /, "") : l.label || l.name)}</option>`).join("");
  };
  fillLocs();
  $("#sRoom").onchange = () => { lsSet("scanRoom", $("#sRoom").value); loc = ""; fillLocs(); lsSet("scanLoc", $("#sLoc").value); };
  $("#sLoc").onchange = () => { loc = $("#sLoc").value; lsSet("scanLoc", loc); };
  const locId = () => ($("#sLoc").value ? +$("#sLoc").value : null);
  const locName = () => { const l = ls.find((x) => x.id === locId()); return l ? l.label || l.name : L("ingen placering"); };
  const logLine = (html) => $("#sLog").insertAdjacentHTML("afterbegin", `<div class="card small" style="padding:.5rem .7rem">${html}</div>`);

  // phones: the result slides up as a panel at the bottom, over the camera – the buttons under the thumb, no scrolling.
  // The camera pauses while it is open; ✕ or an action closes it, and the next spool can be scanned.
  const phone = () => matchMedia("(max-width: 700px)").matches;
  let sheetOpen = false;
  const sheetClose = () => { const r = $("#sRes"); if (!r) return; r.classList.remove("sheet"); r.innerHTML = ""; sheetOpen = false; lastCode = ""; };
  new MutationObserver(() => {
    const r = $("#sRes"); if (!r) return;
    const has = r.innerHTML.trim() !== "";
    if (!phone() || !has) { r.classList.remove("sheet"); sheetOpen = false; return; }
    if (!r.classList.contains("sheet")) r.classList.add("sheet");
    sheetOpen = true;
    if (!r.querySelector(".sheetx")) r.insertAdjacentHTML("afterbegin", `<button type="button" class="sheetx" aria-label="${esc(L("Luk"))}">✕</button>`);
    r.querySelector(".sheetx").onclick = sheetClose;
    // done (added / moved): say so briefly, and give the camera back
    if (r.querySelector(".card[style*='ebfbee']")) { toast(r.textContent.replace("✕", "").trim().slice(0, 120)); setTimeout(sheetClose, 1600); }
  }).observe($("#sRes"), { childList: true, subtree: false });
  // asked: the user asked for this read (photo, typed code, "Read now") – only the live camera is held back while a result is open
  async function handle(code, asked = false) {
    if (sheetOpen && phone() && !asked) return;      // a result is open: don't read the same code again underneath it
    if (scanBusy || (code === lastCode && Date.now() - lastAt < 4000)) return;
    scanBusy = true; lastCode = code; lastAt = Date.now();
    try { navigator.vibrate && navigator.vibrate(60); } catch {}
    const res = $("#sRes");
    const lm = code.match(/#\/location\/(\d+)/);
    if (lm) {
      const l = ls.find((x) => x.id === +lm[1]);
      if (l) {
        $("#sRoom").value = l.room_id ? String(l.room_id) : ""; lsSet("scanRoom", $("#sRoom").value);
        loc = String(l.id); fillLocs(); $("#sLoc").value = loc; lsSet("scanLoc", loc);
        res.innerHTML = L`<div class="card" style="border-color:#a5d8ff;background:#e7f5ff">📍 Placering valgt: <b>${esc(l.label || l.name)}</b>. Scan nu rullerne, der ligger her.</div>`;
        logLine(`📍 ${esc(l.label || l.name)}`);
      } else res.innerHTML = L`<div class="card"><div class="issue warn">Ukendt placering</div></div>`;
      setTimeout(() => (scanBusy = false), 800);
      return;
    }
    res.innerHTML = L`<div class="card muted">Slår ${esc(code)} op…</div>`;
    setTimeout(() => res.scrollIntoView({ behavior: "smooth", block: "nearest" }), 50);
    let r;
    try { r = await post("/api/scan/resolve", { code }); } catch (e) { res.innerHTML = `<div class="card"><div class="issue error">${esc(e.message)}</div></div>`; scanBusy = false; return; }
    const add = async (b, label) => {
      const out = await run(() => post("/api/scan/add", { ...b, location_id: locId() }));
      labelBadge(); showNext();
      logLine(`${out.existing ? "↪" : "✓"} <a href="#/spool/${out.id}">${kcode(out.code, "sm")}</a> ${esc(label)} → ${esc(locName())}${out.existing ? L(" (fandtes – flyttet)") : ""}`);
      res.innerHTML = L`<div class="card" style="border-color:#b2f2bb;background:#ebfbee">✓ ${out.existing ? L("Flyttet") : L("Tilføjet")}: ${kcode(out.code, "lg")} ${esc(label)} → ${esc(locName())}.${out.existing ? "" : L`<div class="small muted">Skriv ${esc(out.code)} på rullen${String(out.code).startsWith("K") && !(b.ext_id || "").startsWith("prusament:") ? L(", eller print labelen fra 🔖 Labels") : L(" – Prusament-QR'en virker også")}.</div>`} Scan næste rulle.</div>`;
    };
    if (r.kind === "foreign") { res.innerHTML = foreignMsg(r); scanBusy = false; return; }
    if (r.kind === "spool") {
      const s = r.spool;
      // already where you are (e.g. the camera read the same code again right after adding it): nothing to move
      const here = locId() && String(s.location_id || "") === String(locId());
      res.innerHTML = L`<div class="card"><div class="row sp"><div>${sw(s.filament.color)} ${kcode(s.code)} ${esc(s.filament.brand)} ${esc(s.filament.name)}<div class="small muted">${here ? L`${stPill(true, L("ligger allerede her"))} ${esc(locName())}` : L`Ligger på ${esc(s.location || L("ingen placering"))}`} · ${gr(s.remaining_g)}</div></div>
        <div class="row">${here ? "" : `<button class="pri" id="mv">${L("Flyt hertil")}</button>`}<a class="btn${here ? " pri" : ""}" href="#/spool/${s.id}">${L("Åbn")}</a></div></div></div>`;
      const seen = kSeen && kSeen.code === s.code ? kSeen : null;   // found by the K-scanner: say what it read, and let it be corrected
      if (seen) res.querySelector(".card").insertAdjacentHTML("beforeend", L`<div class="small muted" style="margin-top:var(--sp-2)">🔤 Læst som <b>${esc(seen.raw)}</b> · <a href="#" id="kWrong">Forkert nummer?</a></div>`);
      if ($("#mv")) $("#mv").onclick = async () => {
        await run(() => put(`/api/spools/${s.id}`, { location_id: locId() }), L("Flyttet")); logLine(`↪ <a href="#/spool/${s.id}">${kcode(s.code, "sm")}</a> → ${esc(locName())}`); res.innerHTML = "";
        if (seen && window.KochOCR) KochOCR.learn({ ...seen.r, tess: seen.raw }, seen.raw);   // moving it confirms the reading
      };
      if (seen) $("#kWrong").onclick = (e) => { e.preventDefault(); kFix(seen); };
    } else if (r.kind === "filament") {
      const f = r.filament;
      res.innerHTML = L`<div class="card"><div class="row sp"><div>${sw(f.color)} <b>${esc(f.brand)} ${esc(f.name)}</b><div class="small muted">${mt(f.type)} · du har ${f.spools_active} ruller</div></div><button class="pri" id="ad">+ Ny rulle hertil</button></div></div>`;
      $("#ad").onclick = () => add({ filament_id: f.id }, `${f.brand} ${f.name}`);
    } else if (r.kind === "catalog" || r.kind === "prusament") {
      const pr = r.prusament || {};
      const head = r.kind === "prusament" ? L`<div class="small muted">Prusament-rulle ${esc(pr.id)}${pr.weight_g ? L` · ${gr(pr.weight_g)} ifølge Prusa` : ""}${pr.made ? L` · lavet ${esc(String(pr.made).slice(0, 10))}` : ""} · <a href="${esc(pr.url)}" target="_blank" rel="noopener">prusament.com ↗</a></div>${pr.error ? `<div class="issue warn">${esc(pr.error)}</div>` : ""}${pr.name ? L`<div class="small muted">Prusa kalder den: <b>${esc(pr.name)}</b></div>` : ""}` : "";
      const extra = () => ({ image: pr.image || null, remaining_g: $("#sG").value || null, ext_id: pr.id ? `prusament:${pr.id}` : null, made: pr.made || null, notes: pr.id ? `Prusament ${pr.id}` : "" });
      const grams = L`<label class="f" style="max-width:9rem">Filament (g)<input id="sG" inputmode="decimal" value="${esc(pr.weight_g || "")}" placeholder="fra katalog"></label>`;
      const show = (cs, exact, q0) => {
        if (exact && cs.length) {
          const m = cs[0];
          res.innerHTML = L`<div class="card">${head}
            <div class="item" style="margin:.5rem 0">${sw(m.color)}<div class="grow"><b style="font-size:1.15rem">${esc(m.brand)} ${esc(m.name)}</b><div class="small muted">${mt(m.type)} · fundet ud fra QR-koden</div></div></div>
            <div class="row">${grams}<button class="pri" id="ad">+ Tilføj til ${esc(locName())}</button></div>
            <div style="margin-top:var(--sp-2)"><button class="sm" id="notIt">Ikke den? Søg selv</button></div></div>`;
          $("#ad").onclick = () => add({ catalog_slug: m.slug, package: m._package ?? null, ...extra() }, `${m.brand} ${m.name}`);
          $("#notIt").onclick = () => show([], false, `${m.brand} ${m.name}`);
          return;
        }
        if (cs.length) {
          res.innerHTML = L`<div class="card">${head}<div class="small muted" style="margin:.4rem 0">Hvilken er det?</div><div class="list">${cs.map((m, i) => `<label class="item"><input type="radio" name="cand" value="${i}" ${i ? "" : "checked"}>${sw(m.color)}<div class="grow"><b>${esc(m.brand)} ${esc(m.name)}</b><div class="small muted">${mt(m.type)}</div></div></label>`).join("")}</div>
            <div class="row" style="margin-top:var(--sp-2)">${grams}<button class="pri" id="ad">+ Tilføj til ${esc(locName())}</button></div></div>`;
          $("#ad").onclick = () => { const m = cs[+(($("[name=cand]:checked") || {}).value || 0)]; add({ catalog_slug: m.slug, package: m._package ?? null, ...extra() }, `${m.brand} ${m.name}`); };
          return;
        }
        res.innerHTML = L`<div class="card">${head}<div class="small muted" style="margin:.4rem 0">Vælg filamentet – søg i kataloget:</div><form id="sFind" class="row"><input id="sQ" value="${esc(q0 || pr.name || "")}" placeholder="fx prusament petg jet black" style="flex:1"><button>Søg</button></form><div id="sHits" class="list" style="margin-top:var(--sp-2)"></div>
          <div class="row" style="margin-top:var(--sp-2)">${grams}</div></div>`;
        const find = async (e) => {
          e && e.preventDefault();
          const q = await api(`/api/catalog?q=${encodeURIComponent($("#sQ").value)}&limit=8`);
          $("#sHits").innerHTML = q.items.map((m, i) => L`<div class="item">${sw(m.color)}<div class="grow"><b>${esc(m.brand)} ${esc(m.name)}</b><div class="small muted">${mt(m.type)}</div></div><button class="sm pri" data-h="${i}">Tilføj</button></div>`).join("") || L`<div class="muted small">Intet fundet – prøv færre ord.</div>`;
          $$("[data-h]").forEach((b) => (b.onclick = () => { const m = q.items[+b.dataset.h]; add({ catalog_slug: m.slug, ...extra() }, `${m.brand} ${m.name}`); }));
        };
        $("#sFind").onsubmit = find;
        if ($("#sQ").value) find();
      };
      show(r.candidates || [], !!r.exact);
    } else if (r.ean) {
      // a barcode that is neither yours nor in the catalogue (e.g. 3DSUPREME): show what was found and make a new filament with it in one tap
      const g = r.guess || {};
      res.innerHTML = L`<div class="card"><div class="issue warn"><span>Stregkoden <b>${esc(r.code)}</b> er ikke i kataloget endnu.</span></div>
        ${r.online ? L`<div style="margin-top:var(--sp-2)">Fundet online: <b>${esc(r.online.title)}</b> <span class="small muted">(${esc(r.online.source)})</span></div>` : ""}
        ${!r.online && r.brand_guess ? L`<div class="small" style="margin-top:var(--sp-2)">Samme firmanummer som dine ${esc(r.brand_guess)}-filamenter.</div>` : ""}
        ${(r.suggest || []).length ? L`<div class="small muted" style="margin-top:var(--sp-2)">Måske en af disse fra kataloget:</div><div class="list">${r.suggest.slice(0, 5).map((m) => `<a class="item" href="#/catalog?slug=${encodeURIComponent(m.slug)}">${sw(m.color)}<div class="grow"><b>${esc(m.brand)} ${esc(m.name)}</b><div class="small muted">${mt(m.type)}</div></div></a>`).join("")}</div>` : ""}
        <div class="row" style="margin-top:var(--sp-2)"><button class="pri" id="eanAi" title="Åbner Nyt filament og lader AI'en finde produktet på nettet ud fra stregkoden – du vælger selv, hvad der bruges (koster typisk et par cent)">🔎 Find med AI</button><button id="eanNew">+ Nyt filament med denne stregkode</button><a class="btn" target="_blank" rel="noopener" href="https://www.google.com/search?q=${encodeURIComponent(r.code)}">Søg ${esc(r.code)} ↗</a></div>
        <div id="eanTxt" class="small muted" style="margin-top:var(--sp-2)"></div>
        <div class="small muted" style="margin-top:var(--sp-1)">Næste gang du scanner samme stregkode, kender appen den.</div></div>`;
      let fromLabel = {};
      $("#eanNew").onclick = () => editFilament({ diameter: 1.75, color: "#888888", nominal_g: 1000, ...g, ...fromLabel, gtin: r.code }, { scan: true });
      $("#eanAi").onclick = () => editFilament({ diameter: 1.75, color: "#888888", nominal_g: 1000, ...g, ...fromLabel, gtin: r.code }, { ai: r.code, scan: true });
      // read the label's text from the same picture: brand, material, colour and weight fill in the new filament
      if (lastPic) {
        const pic = lastPic; $("#eanTxt").textContent = L("🔤 Læser teksten på etiketten…");
        (async () => { try {
          await loadOCR();
          const [txt, fac, fl] = await Promise.all([KochOCR.text(pic), api("/api/catalog/facets").catch(() => ({ brands: [] })), api("/api/filaments").catch(() => [])]);
          fromLabel = Object.fromEntries(Object.entries(parseLabel(txt, new Set([...fl.map((f) => f.brand), ...fac.brands.map((b) => b[0]), g.brand].filter(Boolean)))).filter(([, v]) => v));
          if (!$("#eanTxt")) return;
          const known = new Set([...fl.map((f) => f.brand), ...fac.brands.map((b) => b[0])].map((b) => String(b).toLowerCase()));
          const looksLikeLabel = (fromLabel.brand && known.has(fromLabel.brand.toLowerCase())) || (fromLabel.type && (fromLabel.nominal_g || fromLabel.diameter));
          if (!looksLikeLabel) fromLabel = {};
          const parts = [fromLabel.brand, fromLabel.name || fromLabel.type, fromLabel.nominal_g ? gr(fromLabel.nominal_g) : "", fromLabel.diameter ? fromLabel.diameter + " mm" : ""].filter(Boolean);
          $("#eanTxt").innerHTML = parts.length ? `${L("Læst på etiketten:")} <b>${esc(parts.join(" · "))}</b> ${L("– bruges i det nye filament.")}` : L("Ingen filament-etiket i billedet – tjek at stregkoden er rigtig.");
        } catch { if ($("#eanTxt")) $("#eanTxt").textContent = ""; } })();
      }
    } else {
      res.innerHTML = L`<div class="card"><div class="issue warn">Kender ikke koden <b>${esc(r.code)}</b>.</div></div>`;
    }
    setTimeout(() => (scanBusy = false), 800);
  }
  $("#sMan").onsubmit = (e) => { e.preventDefault(); const c = $("#sCode").value.trim(); if (c) { lastCode = ""; handle(c, true); $("#sCode").value = ""; } };
  // a barcode typed in the search field at the top that isn't known yet: the same result as here (Find with AI, New filament, search the web)
  if (q.code) { history.replaceState(null, "", "#/scan"); lastCode = ""; handle(String(q.code), true); }
  $("#sStart").onclick = async () => {
    let stream = null;
    // the browser only gives the camera to a page on https:// (or localhost) – on http://<ip> say so plainly, with the way out
    if (!window.isSecureContext || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      dialog(L`<h2>Kameraet kræver https</h2><p>Siden er åbnet på <b>${esc(location.origin)}</b>. Telefoner og browsere giver kun kameraet til sider på <b>https://</b> – det kan ikke slås til i browserens indstillinger.</p>
        <p>Brug <b>📸 Foto af koden</b> her – det virker også på http. Eller giv appen en https-adresse (Cloudflare Tunnel, Tailscale eller en reverse proxy).</p>
        <div class="row" style="margin-top:var(--sp-3)"><a class="btn pri" href="https://koch-engineering.github.io/koch-spool/docs/install/#using-it-from-the-phone-https" target="_blank" rel="noopener">Sådan får du https ↗</a></div>`);
      return;
    }
    stopScanner(); const gen = camGen;          // a second press never leaves the first camera running
    const stale = () => gen !== camGen || !onScan();
    try {
      // ask for the camera FIRST, straight from the tap: iPhone/iPad Safari and Chrome refuse the camera
      // ("not allowed") if the page waits for something else (loading the reader) between the tap and the request
      stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment", width: { ideal: 1920 }, height: { ideal: 1080 }, advanced: [{ focusMode: "continuous" }] } });
      if (stale()) { stream.getTracks().forEach((t) => t.stop()); return; }   // the page was left while the camera started
      camStream = stream;
      // the picture goes straight to the video; the codes are read in a worker (liveRead below), so the page stays responsive
      const v0 = $("#sVid"); v0.srcObject = stream; await v0.play().catch(() => {});
      if (stale()) { stopScanner(); return; }
      scanner = { reset() {} };                       // "the live reader runs" – stopScanner clears it
      $("#sCam").style.display = "block"; $("#sStart").style.display = "none"; $("#sStop").style.display = ""; $("#sOcr").style.display = ""; $("#sK").style.display = "";
    } catch (e) { toast(e && e.name === "NotAllowedError" ? L("Kameraet er ikke tilladt for siden. Tillad kamera for spool-siden i browseren (aA/⋯ ved adressen) og i iPad/iPhone Indstillinger → browser-appen → Kamera – og tryk Start kamera igen.") : L("Kameraet kunne ikke startes: ") + (e.message || e), true); stopScanner(); $("#sCam").style.display = "none"; $("#sStart").style.display = ""; $("#sStop").style.display = "none"; $("#sOcr").style.display = "none"; $("#sK").style.display = "none"; kOn = false; }
  };
  // the strong reader (zxing-cpp/WebAssembly) on the live picture, in a Web Worker: one frame at a time, the next only
  // when the last is done – the page's own thread only copies the frame, so the tabs and buttons answer at once
  let zxBusy = false, zxId = 0, zxLast = 0;
  const zxTimer = setInterval(() => {
    const v = $("#sVid");
    if (!v) { clearInterval(zxTimer); return; }
    if (kOn || !scanner || !v.videoWidth || scanBusy || zxBusy) return;
    const wk = liveWorker();
    if (!wk) {                                     // no worker in this browser: a small frame on the page itself, at most every 1.5 s
      if (Date.now() - zxLast < 1500) return;
      zxBusy = true; zxLast = Date.now();
      const k = Math.min(1, 800 / Math.max(v.videoWidth, v.videoHeight));
      zxBest(v, Math.round(v.videoWidth * k), Math.round(v.videoHeight * k)).then((t) => { if (t && scanner && onScan() && !kOn) { snapPic(v, v.videoWidth, v.videoHeight); handle(t); } }).catch(() => {}).finally(() => { zxBusy = false; });
      return;
    }
    zxBusy = true;
    const k = Math.min(1, 1600 / Math.max(v.videoWidth, v.videoHeight));
    const cv = document.createElement("canvas"); cv.width = Math.round(v.videoWidth * k); cv.height = Math.round(v.videoHeight * k);
    const g = cv.getContext("2d", { willReadFrequently: true }); g.drawImage(v, 0, 0, cv.width, cv.height);
    const id = g.getImageData(0, 0, cv.width, cv.height), my = ++zxId;
    const done = (ev) => {
      if (ev.data.id !== my) return;
      wk.removeEventListener("message", done); zxBusy = false;
      const t = ev.data.text;
      if (t && scanner && onScan() && !kOn && $("#sVid") === v) { lastPic = cv; handle(t); }
    };
    wk.addEventListener("message", done);
    setTimeout(() => { if (zxId === my && zxBusy) { wk.removeEventListener("message", done); zxBusy = false; } }, 5000);   // a lost answer never stops the reader
    wk.postMessage({ id: my, w: id.width, h: id.height, buf: id.data.buffer }, [id.data.buffer]);
  }, 250);
  $("#sPhoto input").onchange = async (e) => {
    const file = e.target.files[0]; e.target.value = ""; if (!file) return;
    const res = $("#sRes"); res.innerHTML = L`<div class="card muted">Læser stregkoden på billedet…</div>`;
    try {
      const img = await createImageBitmap(file, { imageOrientation: "from-image" });
      snapPic(img, img.width, img.height);
      let t = await zxBest(img, img.width, img.height);
      if (!t) {
        res.innerHTML = L`<div class="card muted">Stregerne kunne ikke læses – læser tallene under dem… (første gang hentes læseren, ca. 6 MB)</div>`;
        const cv = document.createElement("canvas"); const k = Math.min(1, 1800 / img.width); cv.width = img.width * k; cv.height = img.height * k;
        cv.getContext("2d").drawImage(img, 0, 0, cv.width, cv.height);
        await loadOCR(); t = await KochOCR.digits(cv);
      }
      if (t) { lastCode = ""; handle(t, true); } else res.innerHTML = L`<div class="card"><div class="issue warn">Kunne ikke læse stregkoden på billedet. Tag det tættere på og skarpt – eller skriv tallene under stregkoden i feltet.</div></div>`;
    } catch (err) { res.innerHTML = `<div class="card"><div class="issue error">${esc(err.message || err)}</div></div>`; }
  };
  // K-scanner: keeps reading the frame for a hand-written K-number only (QR/barcodes are ignored meanwhile).
  // A number counts when it is read the same twice in a row and the spool exists.
  let kOn = false, kSeen = null, kPrev = "", kPause = 0;
  const kStatus = (t) => { const e = $("#kStat"); if (e) e.innerHTML = t; };
  async function kLoop() {
    while (kOn && $("#sVid")) {
      if (scanBusy || Date.now() < kPause) { await new Promise((ok) => setTimeout(ok, 300)); continue; }
      try {
        const r = await KochOCR.read($("#sVid"));
        const m = r.text.match(/K?(\d{1,4})/);
        const raw = m ? (r.text.includes("K") ? "K" : "") + m[1] : "";
        const code = m ? "K" + String(parseInt(m[1], 10)).padStart(3, "0") : "";
        kStatus(raw ? L`🔤 Ser: <b>${esc(raw)}</b>${code === kPrev ? L(" – tjekker…") : ""}` : L`🔤 Leder efter et K-nummer i rammen…${r.seen ? L` <span class="muted">(ser: ${esc(r.seen)})</span>` : ""}`);
        if (code && code === kPrev) {
          let hit = null; try { hit = await api(`/api/lookup?code=${encodeURIComponent(code)}`); } catch {}
          if (hit && hit.kind === "spool") {
            kSeen = { code, raw: raw || code, r }; kPrev = ""; kPause = Date.now() + 3500;
            kStatus(L`🔤 Fundet: <b>${esc(code)}</b>`);
            lastCode = ""; await handle(code);
          } else kStatus(L`🔤 Ser <b>${esc(raw)}</b> – men der er ingen rulle ${esc(code)}`);
        }
        kPrev = code;
      } catch (e) { kStatus("🔤 " + esc(e.message || e)); await new Promise((ok) => setTimeout(ok, 1000)); }
      await new Promise((ok) => setTimeout(ok, 250));
    }
  }
  const kSet = async (on) => {
    kOn = on; $("#sK").classList.toggle("pri", on); $("#sCam").classList.toggle("kmode", on); $("#sK").textContent = on ? L("🔤 K-scanner til") : "🔤 K-scanner";
    $("#kStat").style.display = on ? "" : "none"; kStatus(L("🔤 Henter læseren… (første gang ca. 6 MB)"));
    if (on) { try { await loadOCR(); kLoop(); } catch (e) { kStatus(L("Kunne ikke hente læseren: ") + esc(e.message || e)); } }
  };
  $("#sK").onclick = () => kSet(!kOn);
  // wrong number read: type the right one, learn it, and look that spool up instead
  function kFix(seen) {
    const res = $("#sRes");
    res.innerHTML = L`<div class="card"><div class="small muted">Læst som <b>${esc(seen.raw)}</b>. Hvad står der?</div><form id="kF" class="row" style="margin-top:var(--sp-2)"><input id="kV" placeholder="fx K012" style="flex:1;text-transform:uppercase"><button class="pri">Ret</button></form></div>`;
    $("#kV").focus();
    $("#kF").onsubmit = async (e) => {
      e.preventDefault();
      const d = ($("#kV").value.match(/\d+/) || [""])[0]; if (!d) return;
      const written = (seen.raw.startsWith("K") ? "K" : "") + String(parseInt(d, 10)).padStart(Math.max(seen.raw.replace("K", "").length, String(parseInt(d, 10)).length), "0");
      await KochOCR.learn({ ...seen.r, tess: seen.raw }, written);
      kSeen = null; kPause = Date.now() + 2500; lastCode = ""; handle("K" + d);
    };
  }
  // hand-written K-number: OCR + examples of the handwriting that grow every time a reading is confirmed or corrected
  $("#sOcr").onclick = async () => {
    const res = $("#sRes");
    $("#sCam").classList.add("kmode"); setTimeout(() => { if (!kOn) $("#sCam").classList.remove("kmode"); }, 2500);
    // first the barcode/QR in the full-resolution frame, then the digits under the bars, and only then a handwritten K-number
    const v = $("#sVid");
    if (v.videoWidth && !kOn) {
      snapPic(v, v.videoWidth, v.videoHeight);
      try { const t = await zxBest(v, v.videoWidth, v.videoHeight); if (t) { $("#sCam").classList.remove("kmode"); lastCode = ""; return handle(t, true); } } catch {}
      res.innerHTML = L`<div class="card muted">🔢 Læser tallene under stregkoden…</div>`;
      try { await loadOCR(); const cv = document.createElement("canvas"); cv.width = v.videoWidth; cv.height = v.videoHeight; cv.getContext("2d").drawImage(v, 0, 0);
        const d = await KochOCR.digits(cv); if (d) { $("#sCam").classList.remove("kmode"); lastCode = ""; return handle(d); } } catch {}
    }
    res.innerHTML = L`<div class="card muted">🔤 Læser K-nummeret… (første gang hentes læseren, ca. 6 MB)</div>`;
    try {
      await loadOCR();
      const r = await KochOCR.read($("#sVid"));
      const digits = (r.text.match(/\d+/) || [""])[0];
      const code = digits ? "K" + digits.padStart(3, "0") : "";
      let hit = null;
      if (code) { try { hit = await api(`/api/lookup?code=${encodeURIComponent(code)}`); } catch {} }
      const sp = hit && hit.kind === "spool" ? await api(`/api/spools/${hit.id}`) : null;
      const stats = await api("/api/ocr/samples").catch(() => null);
      const learnt = stats ? L`<div class="small muted">Har lært af ${stats.items.length} tegn i din håndskrift${stats.recent ? L` · rigtig læst ${stats.recent_ok} af de sidste ${stats.recent}` : ""}.</div>` : "";
      res.innerHTML = L`<div class="card"><div class="row" style="gap:.7rem;align-items:center"><img src="${r.preview}" alt="" style="height:46px;border:1px solid var(--line);border-radius:6px;max-width:45%">
          <div>Læste: <b style="font-size:1.5rem;letter-spacing:.05em">${esc(code || r.text || "?")}</b></div></div>
        ${sp ? `<div class="item" style="margin:.5rem 0">${sw(sp.filament.color)}<div class="grow">${kcode(sp.code, "sm")} ${esc(sp.filament.brand)} ${esc(sp.filament.name)}<div class="small muted">${esc(sp.location || L("ingen placering"))}</div></div></div>`
          : `<div class="issue warn" style="margin:.5rem 0">${code ? L`Der er ingen rulle med nummeret ${esc(code)}.` : L("Kunne ikke læse et nummer – hold det inden for rammen i godt lys.")}</div>`}
        <form id="oFix" class="row"><input id="oVal" value="${esc(code)}" placeholder="Hvad står der? fx K012" style="flex:1;min-width:8rem;text-transform:uppercase">
          ${sp ? L`<button type="button" class="pri" id="oOk">✓ Rigtigt</button>` : ""}<button>Ret til dette</button></form>${learnt}</div>`;
      const go = async (answer) => {
        const a = answer.toUpperCase().replace(/\s/g, "");
        const ad = (a.match(/\d+/) || [""])[0];
        if (!ad) return toast(L("Skriv nummeret, fx K012"), true);
        const full = "K" + ad.padStart(3, "0");
        // learn from the characters exactly as they were written: "K12" is the same spool as K012, but the picture holds 3 characters
        const n = String(parseInt(ad, 10));
        const shown = (r.text.match(/K?\d+/) || [""])[0], kSeen = shown.startsWith("K"), nd = shown.replace("K", "").length;
        const written = (kSeen ? "K" : "") + n.padStart(Math.max(nd, n.length), "0");
        await KochOCR.learn({ ...r, tess: code }, written);
        lastCode = ""; handle(full);
      };
      if ($("#oOk")) $("#oOk").onclick = () => go(code);
      $("#oFix").onsubmit = (e) => { e.preventDefault(); go($("#oVal").value); };
    } catch (e) { res.innerHTML = L`<div class="card"><div class="issue error">Kunne ikke læse: ${esc(e.message || e)}</div></div>`; }
  };
  $("#sStop").onclick = () => { stopScanner(); $("#sCam").style.display = "none"; $("#sStart").style.display = ""; $("#sStop").style.display = "none"; $("#sOcr").style.display = "none"; $("#sK").style.display = "none"; kOn = false; $("#kStat").style.display = "none"; };
});


// ------------------------------------------------------------------ stock status with list prices
const CURS = ["DKK", "EUR", "SEK", "NOK", "USD", "GBP", "CHF", "PLN", "CZK"];
const curSel = (name, v) => { v = (v || "DKK").toUpperCase(); return `<select name="${name}" class="cursel">${(CURS.includes(v) ? CURS : [v, ...CURS]).map((c) => `<option ${c === v ? "selected" : ""}>${c}</option>`).join("")}</select>`; };
const kr = (v, c = "DKK") => v == null ? "–" : v.toLocaleString(LOCALE, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + " " + (c === "DKK" ? "kr" : c);
route("stock", async (_, q) => {
  // whose stock: mine (default), one friend's or everybody's ("all") – friends only share totals per filament
  const [d, pl] = await Promise.all([api("/api/stock"), VERSION.demo ? null : api("/api/pool/stock").catch(() => null)]);
  // the people in a shared pool count as friends too – their stock comes with the pool's last sync
  const poolF = (pl?.members || []).map((m, i) => ({ id: m.id != null ? "m" + m.id : "p" + i, name: m.name, pool: { items: m.items || [], fetched: m.synced } }));   // "m<id>": a link can open one person's stock
  const friends = poolF, who = friends.some((t) => String(t.id) === q.who) || (q.who === "all" && friends.length) ? q.who : "";
  if (who) return stockOthers(d, friends, who, q);
  const view = stockView(q);
  // sorting: click a column heading (again = the other way); remembered per view
  let mem = {}; try { mem = JSON.parse(localStorage.getItem("stockSort") || "{}"); } catch (e) { /* private mode */ }
  const sort = q.sort || mem[view]?.sort || (view === "spools" ? "room" : "type"), dir = q.dir || (q.sort ? "" : mem[view]?.dir) || "";
  try { mem[view] = { sort, dir }; localStorage.setItem("stockSort", JSON.stringify(mem)); } catch (e) { /* private mode */ }
  const rooms = [...new Set(d.spools.map((x) => x.room || ""))].sort((a, b) => (!a) - (!b) || a.localeCompare(b, LOCALE));
  const link = (o) => "#/stock?" + new URLSearchParams({ view, sort, ...(dir ? { dir } : {}), ...(q.room != null ? { room: q.room } : {}), ...o }).toString();
  const kn = (c) => parseInt(String(c || "").replace(/\D/g, ""), 10) || 1e9;                 // K027 → 27
  const txt = (a, b) => String(a || "").localeCompare(String(b || ""), LOCALE, { numeric: true, sensitivity: "base" });
  const last = (a, b) => (!a) - (!b);                                                         // empty values at the end, both ways
  const ordered = (rows, cmp) => { const k = rows.slice().sort(cmp); return dir === "rev" ? k.reverse() : k; };
  const DESCK = new Set(["grams", "value", "spools", "list_price", "per_kg"].filter((k) => view !== "spools" || k !== "grams"));
  const th = (key, label, right) => { const on = sort === key, down = DESCK.has(key) !== (dir === "rev");
    return `<th class="sortable"${on ? ` data-dir="${down ? "desc" : "asc"}"` : ""}${right ? ' style="text-align:right"' : ""}><a href="${link({ sort: key, dir: on && dir !== "rev" ? "rev" : "" })}">${label}</a></th>`; };
  let body, bar;
  if (view === "spools") {
    const sp0 = d.spools.filter((x) => q.room == null || q.room === "*" || (x.room || "") === q.room);
    const C = {
      code: (a, b) => kn(a.code) - kn(b.code),
      name: (a, b) => txt(a.brand + " " + a.name, b.brand + " " + b.name) || kn(a.code) - kn(b.code),
      type: (a, b) => txt(a.type, b.type) || txt(a.brand + " " + a.name, b.brand + " " + b.name) || kn(a.code) - kn(b.code),
      room: (a, b) => last(a.room, b.room) || txt(a.room, b.room) || last(a.location, b.location) || txt(a.location, b.location) || kn(a.code) - kn(b.code),
      grams: (a, b) => a.grams - b.grams || kn(a.code) - kn(b.code),
      value: (a, b) => last(a.value_dkk != null, b.value_dkk != null) * -1 || (b.value_dkk || 0) - (a.value_dkk || 0) || kn(a.code) - kn(b.code),
    };
    const sp = ordered(sp0, C[sort] || C.room);
    const sumG = sp.reduce((t, x) => t + x.grams, 0), sumV = sp.reduce((t, x) => t + (x.value_dkk || 0), 0);   // totals always in kroner
    bar = L`<div class="tabs">${[["*", L("Alle rum")], ...rooms.map((r) => [r, r || L("Uden rum")])].map(([k, v]) => `<a href="${link({ room: k })}" class="${(q.room ?? "*") === k ? "on" : ""}">${esc(v)}</a>`).join("")}</div>`;
    body = L`<div class="card tblcard" style="overflow-x:auto"><table class="stocktab"><tr><th></th>${th("code", L("Rulle"))}${th("name", L("Filament"))}${th("type", L("Materiale"))}${th("room", L("Rum · placering"))}${th("grams", L("Tilbage"), 1)}${th("value", L("Værdi"), 1)}</tr>
    ${sp.map((x) => `<tr><td class="swc">${sw(x.color)}</td><td><a href="#/spool/${x.id}"><span class="kbox sm">${esc(x.code)}</span></a></td>
      <td><a href="#/filament/${x.filament_id}">${esc(x.brand)} ${esc(x.name)}</a></td><td><span class="pill">${mt(x.type)}</span></td>
      <td class="small">${x.room ? `<b>${esc(x.room)}</b>${x.location ? " · " : ""}` : ""}${esc(x.location || (x.room ? "" : "–"))}</td>
      <td class="gcell"><span class="gwrap">${x.pct != null ? `<span class="bar ${x.pct < 15 ? "low" : ""}"><i style="width:${Math.min(100, x.pct)}%"></i></span>` : ""}<span>${gr(x.grams)}</span></span></td>
      <td style="text-align:right;white-space:nowrap">${x.value != null ? kr(x.value, x.currency) : "–"}</td></tr>`).join("") || L`<tr><td colspan="7" class="muted">Ingen ruller her.</td></tr>`}
    <tr class="totrow"><th></th><th>${L`${sp.length} ruller`}</th><th></th><th></th><th></th><th style="text-align:right">${gr(sumG)}</th><th style="text-align:right">${sumV ? kr(sumV) : "–"}</th></tr></table></div>`;
    body += mlist(sp.map((x) => mrow({ href: `#/spool/${x.id}`, color: x.color, code: x.code, name: `${x.brand} ${x.name}`, grams: x.grams,
      sub: [mt(x.type), [x.room, x.location].filter(Boolean).map(esc).join(" · ")].filter(Boolean).join(" · "), right: x.value != null ? kr(x.value, x.currency) : "" })),
      [L`${sp.length} ruller`, gr(sumG), sumV ? kr(sumV) : ""]);
  } else {
    const C = {
      type: (a, b) => txt(a.type, b.type) || txt(a.brand + " " + a.name, b.brand + " " + b.name),
      name: (a, b) => txt(a.brand + " " + a.name, b.brand + " " + b.name),
      spools: (a, b) => b.spools - a.spools || txt(a.brand + a.name, b.brand + b.name),
      grams: (a, b) => b.grams - a.grams || txt(a.brand + a.name, b.brand + b.name),
      list_price: (a, b) => last(a.list_price != null, b.list_price != null) * -1 || (b.list_price || 0) - (a.list_price || 0),
      per_kg: (a, b) => (b.per_kg || 0) - (a.per_kg || 0),
      value: (a, b) => (b.value_dkk || 0) - (a.value_dkk || 0) || txt(a.brand + a.name, b.brand + b.name),
    };
    const items = ordered(d.items.filter((i) => q.all || i.spools), C[sort] || C.type);
    bar = L`<div class="tabs"><a href="${link({ all: q.all ? "" : "1" })}" class="${q.all ? "on" : ""}">Også uden ruller</a></div>`;
    body = L`<div class="card tblcard" style="overflow-x:auto"><table class="stocktab"><tr><th></th>${th("name", L("Filament"))}${th("type", L("Materiale"))}${th("spools", L("Ruller"), 1)}${th("grams", L("Tilbage"), 1)}${th("list_price", L("Listepris"), 1)}${th("per_kg", L("Pr. kg"), 1)}${th("value", L("Værdi"), 1)}</tr>
    ${items.map((i) => `<tr><td class="swc">${sw(i.color)}</td><td><a href="#/filament/${i.id}">${esc(i.brand)} ${esc(i.name)}</a>${i.low ? L` <span class="pill err">lavt</span>` : ""}</td><td><span class="pill">${mt(i.type)}</span></td>
      <td style="text-align:right">${i.spools}</td><td style="text-align:right">${gr(i.grams)}</td>
      <td style="text-align:right">${i.list_price != null ? kr(i.list_price, i.currency) : L`<a class="small" href="#/filament/${i.id}">+ pris</a>`}</td>
      <td style="text-align:right">${kr(i.per_kg, i.currency)}</td><td style="text-align:right"><b>${i.priced ? kr(i.value, i.value_currency) : "–"}</b></td></tr>`).join("")}
    <tr class="totrow"><th></th><th>I alt</th><th></th><th style="text-align:right">${d.total.spools}</th><th style="text-align:right">${gr(d.total.grams)}</th><th></th><th></th><th style="text-align:right">${kr(d.total.value)}</th></tr></table></div>`;
    body += mlist(items.map((i) => mrow({ href: `#/filament/${i.id}`, color: i.color, name: `${i.brand} ${i.name}`, grams: i.grams,
      sub: [mt(i.type), i.spools === 1 ? L("1 rulle") : L`${i.spools} ruller`, i.low ? L`<span class="pill err">lavt</span>` : ""].filter(Boolean).join(" · "), right: i.priced ? kr(i.value, i.value_currency) : "" })),
      [L("I alt"), gr(d.total.grams), d.total.value ? kr(d.total.value) : ""]);
  }
  // one compact card: totals on one line, then a row per material you actually have (no 0 kr tiles)
  const types = d.types.filter((t) => t.spools).sort((a, b) => b.grams - a.grams), maxG = Math.max(1, ...types.map((t) => t.grams)), priced = d.total.value > 0;
  app.innerHTML = L`<div class="row sp"><h1>Lagerstatus</h1><div class="row nodemo hbtns"><a class="btn" href="#/settings?tab=deling">👥 Deling</a><a class="btn" href="/api/stock.csv">⬇️ Regneark (CSV)</a></div></div>
  ${whoTabs(friends, "")}<div class="card stockcard"><div class="row sp" style="margin-bottom:.4rem"><div><b style="font-size:1.25rem">${gr(d.total.grams)}</b> <span class="muted">· ${d.total.spools} aktive ruller</span></div>
    <div class="small">${priced ? L`Lagerværdi <b>${kr(d.total.value)}</b>` : L`<span class="muted">Ingen priser endnu</span>`}</div></div>
    <div class="srows${priced ? " wv" : ""}">${types.map((t) => `<a class="srow2" href="#/spools?type=${encodeURIComponent(t.type)}"><span class="sname">${mt(t.type)}</span><span class="sbar"><i style="width:${Math.round(100 * t.grams / maxG)}%"></i></span><b>${gr(t.grams)}</b><span class="small muted" style="text-align:right">${t.spools === 1 ? L("1 rulle") : L`${t.spools} ruller`}${priced && t.value ? " · " + kr(t.value) : ""}</span></a>`).join("")}</div>
    ${d.fx && (Object.keys(d.fx.rates).length || d.fx.unknown.length) ? `<div class="small muted" style="margin-top:var(--sp-2)">${L("Samlet værdi i DKK")} · ${Object.entries(d.fx.rates).map(([k, v]) => `1 ${esc(k)} = ${v.toLocaleString(LOCALE, { minimumFractionDigits: 4 })} kr`).join(" · ")} (${d.fx.source === "ECB" && d.fx.date ? L`ECB-kurs ${new Date(d.fx.date).toLocaleDateString(LOCALE, { day: "numeric", month: "short" })}` : L`kronens faste centralkurs – dagens kurs kunne ikke hentes`})${d.fx.unknown.length ? " · " + L`kender ikke kursen for ${esc(d.fx.unknown.join(", "))} – tæller ikke med` : ""}</div>` : ""}
    ${d.missing_price ? L`<div class="small muted" style="margin-top:var(--sp-2)">${d.missing_price} ruller uden pris tæller ikke med i værdien – tilføj et købslink med pris på filamentet eller en købspris på rullen.</div>` : ""}</div>
  <div class="tabbar">${viewTabs(view, "#/stock?")}${bar}</div>
  ${body}`;
});

// phone: the stock tables become one compact row per item – colour, name on one line, details below, grams on the right
const mrow = (x) => `<a class="mrow"${x.href ? ` href="${x.href}"` : ""}><span class="swc">${sw(x.color)}</span><span class="mmain"><span class="mname">${x.code ? `<span class="kbox sm${x.guest ? " guest" : ""}">${esc(x.code)}</span> ` : ""}${esc(x.name)}</span><span class="small muted msub">${x.sub}</span></span><span class="mright"><b>${gr(x.grams)}</b>${x.right ? `<span class="small muted">${x.right}</span>` : ""}</span></a>`;
const mlist = (rows, total) => `<div class="card mlist">${rows.join("") || `<div class="muted small">${L("Ingen ruller her.")}</div>`}${total ? `<div class="mrow mtot"><span></span><span class="mmain"><b>${total[0]}</b></span><span class="mright"><b>${total[1]}</b>${total[2] ? `<b>${total[2]}</b>` : ""}</span></div>` : ""}</div>`;
// "Mit lager · Kim · Alle" – only when you share with at least one person
function whoTabs(friends, who) {
  if (!friends.length) return "";
  const t = [["", L("📦 Mit lager")], ...friends.map((f) => [String(f.id), "👤 " + f.name]), ["all", L("Alle")]];
  return `<div class="tabs whotabs">${t.map(([k, v]) => `<a href="#/stock${k ? "?who=" + encodeURIComponent(k) : ""}" class="${who === k ? "on" : ""}">${esc(v)}</a>`).join("")}</div>`;
}
const whoTag = (n) => (n ? `<span class="pill who">👤 ${esc(n)}</span>` : "");
// friends' shared stock, fetched at most once a minute – for "Kim has this" on search, catalogue and filament pages
let POOLC = null, POOLT = 0;
async function poolStock() {
  if (!POOLC || Date.now() - POOLT > 60000) { try { POOLC = await api("/api/pool/stock"); } catch { POOLC = { members: [] }; } POOLT = Date.now(); }
  return POOLC;
}
const normN = (x) => (x || "").toLowerCase().replace(/[^a-z0-9æøå]+/g, " ").trim();
const friendItems = (pool) => (pool.members || []).flatMap((m) => (m.items || []).map((i) => ({ ...i, owner: m.name })));
const friendHas = (pool, brand, name) => { const k = normN(`${brand} ${name}`); return friendItems(pool).filter((i) => normN(`${i.brand} ${i.name}`) === k); };
const friendSpools = (i) => i.ks?.length ? i.ks.map((k) => `<span class="ksib">${kcode(k.k, "sm guest")} ${gr(k.g)}</span>`).join("") : `<span class="muted small">${i.spools === 1 ? L("1 rulle") : i.spools ? L`${i.spools} ruller` : ""} · ${gr(i.grams)}</span>`;
const friendLine = (hits) => hits.map((i) => `<div class="friendhas">${whoTag(i.owner)} <span class="small">${L("har den")}</span> <span class="ksibs">${friendSpools(i)}</span></div>`).join("");
// "Per spool | Per filament" – the same choice on My stock, a friend's stock and All; the last one chosen is remembered
const stockView = (q) => { const v = q.view === "filaments" || q.view === "spools" ? q.view : (lsGet("stockView") === "filaments" ? "filaments" : "spools"); lsSet("stockView", v); return v; };
const viewTabs = (view, base) => `<div class="tabs">${[["spools", L("Pr. rulle")], ["filaments", L("Pr. filament")]].map(([k, v]) => `<a href="${base}view=${k}" class="${view === k ? "on" : ""}">${v}</a>`).join("")}</div>`;
// a friend's stock, or everybody's together – one row per filament, the owner's name on the rows that are not yours
async function stockOthers(d, friends, who, q) {
  const pick = who === "all" ? friends : friends.filter((f) => String(f.id) === who);
  const got = pick.map((f) => ({ f, s: f.pool }));
  let rowsA = [];
  if (who === "all") rowsA = d.items.filter((i) => i.spools).map((i) => ({ id: i.id, brand: i.brand, name: i.name, type: i.type, color: i.color, grams: i.grams, spools: i.spools, owner: "" }));
  for (const g of got) if (g.s) rowsA.push(...g.s.items.map((i) => ({ ...i, owner: g.f.name })));
  const txt = (a, b) => String(a || "").localeCompare(String(b || ""), LOCALE, { numeric: true, sensitivity: "base" });
  const view = stockView(q);
  const sort = q.sort || "type", rev = q.dir === "rev";
  const kn = (c) => parseInt(String(c || "").replace(/\D/g, ""), 10) || 1e9;
  const C = {
    code: (a, b) => (!a.code) - (!b.code) || txt(a.owner, b.owner) || kn(a.code) - kn(b.code),
    name: (a, b) => txt(a.brand + " " + a.name, b.brand + " " + b.name) || txt(a.owner, b.owner),
    type: (a, b) => txt(a.type, b.type) || txt(a.brand + " " + a.name, b.brand + " " + b.name) || txt(a.owner, b.owner),
    owner: (a, b) => (!b.owner) - (!a.owner) || txt(a.owner, b.owner) || txt(a.type, b.type) || txt(a.brand + a.name, b.brand + b.name),
    spools: (a, b) => (b.spools || 0) - (a.spools || 0),
    grams: (a, b) => b.grams - a.grams,
  };
  // "Who has …? petg black": every word must be in the filament, material, owner or place
  const words = String(q.q || "").toLowerCase().split(/\s+/).filter(Boolean);
  const hit = (x) => !words.length || words.every((w) => [x.brand, x.name, x.type, x.owner, ...(x.locations || [])].join(" ").toLowerCase().includes(w));
  const list = rowsA.filter(hit).sort(C[sort] || C.type); if (rev) list.reverse();
  const link = (o) => "#/stock?" + new URLSearchParams({ who, view, sort, ...(q.q ? { q: q.q } : {}), ...o }).toString();
  // per spool: your own spools one by one, a friend's by K-number when they share them – else their filament stays one row ("5 spools")
  const spRows = view !== "spools" ? [] : list.flatMap((x) => {
    const base = { brand: x.brand, name: x.name, type: x.type, color: x.color, owner: x.owner };
    if (!x.owner) return d.spools.filter((s) => s.filament_id === x.id).map((s) => ({ ...base, id: s.id, code: s.code, grams: s.grams, fid: x.id }));
    if (x.ks?.length) return x.ks.map((k) => ({ ...base, code: k.k, grams: k.g ?? 0 }));
    return [{ ...base, grams: x.grams, spools: x.spools }];
  });
  if (view === "spools" && sort === "code") { spRows.sort(C.code); if (rev) spRows.reverse(); }
  const th = (key, label, right) => `<th class="sortable"${sort === key ? ` data-dir="${(key === "grams" || key === "spools") !== rev ? "desc" : "asc"}"` : ""}${right ? ' style="text-align:right"' : ""}><a href="${link({ sort: key, dir: sort === key && !rev ? "rev" : "" })}">${label}</a></th>`;
  const hasN = list.some((x) => x.spools != null), hasLoc = list.some((x) => x.locations?.length), ownerCol = who === "all";
  const sumG = list.reduce((t, x) => t + (x.grams || 0), 0);
  const types = Object.values(list.reduce((m, x) => { const t = (m[x.type] ||= { type: x.type, grams: 0, n: 0, s: 0 }); t.grams += x.grams || 0; t.n++; t.s += x.spools || 0; return m; }, {})).sort((a, b) => b.grams - a.grams);
  // count spools like "My stock" does – only when every row says how many spools it has, else filaments
  const allN = list.length > 0 && list.every((x) => x.spools != null), nSp = list.reduce((t, x) => t + (x.spools || 0), 0);
  const cnt = (sp, n) => allN ? (sp === 1 ? L("1 rulle") : L`${sp} ruller`) : (n === 1 ? L("1 filament") : L`${n} filamenter`);
  const maxG = Math.max(1, ...types.map((t) => t.grams));
  const title = who === "all" ? L("Alles lager") : L`${esc(pick[0].name)}s lager`;
  const errs = got.filter((g) => g.err).map((g) => `<div class="issue warn">${esc(g.f.name)}: ${esc(g.err)}</div>`).join("");
  const when = got.find((g) => g.s?.fetched)?.s.fetched;
  const SPOOLS_HTML = () => L`<div class="card tblcard" style="overflow-x:auto"><table class="stocktab"><tr><th></th>${th("code", L("Rulle"))}${th("name", L("Filament"))}${th("type", L("Materiale"))}${ownerCol ? th("owner", L("Ejer")) : ""}${th("grams", L("Tilbage"), 1)}</tr>
  ${spRows.map((x) => `<tr><td class="swc">${sw(x.color)}</td><td>${x.code ? (x.id ? `<a href="#/spool/${x.id}"><span class="kbox sm">${esc(x.code)}</span></a>` : `<span class="kbox sm${x.owner ? " guest" : ""}">${esc(x.code)}</span>`) : `<span class="small muted">${x.spools === 1 ? L("1 rulle") : L`${x.spools ?? "?"} ruller`}</span>`}</td>
    <td>${x.fid ? `<a href="#/filament/${x.fid}">${esc(x.brand)} ${esc(x.name)}</a>` : `${esc(x.brand)} ${esc(x.name)}`}${!ownerCol ? " " + whoTag(x.owner) : ""}</td><td><span class="pill">${mt(x.type)}</span></td>
    ${ownerCol ? `<td>${x.owner ? whoTag(x.owner) : `<span class="pill">${L("Mit")}</span>`}</td>` : ""}<td style="text-align:right">${gr(x.grams)}</td></tr>`).join("") || L`<tr><td colspan="6" class="muted">Ingen ruller her.</td></tr>`}
  <tr class="totrow"><th></th><th>${allN ? cnt(nSp) : ""}</th><th></th><th></th>${ownerCol ? "<th></th>" : ""}<th style="text-align:right">${gr(sumG)}</th></tr></table></div>
  ${mlist(spRows.map((x) => mrow({ href: x.id ? `#/spool/${x.id}` : "", color: x.color, code: x.code, guest: !!x.owner, name: `${x.brand} ${x.name}`, grams: x.grams,
    sub: [mt(x.type), x.owner ? whoTag(x.owner) : (ownerCol ? `<span class="pill">${L("Mit")}</span>` : ""), !x.code ? (x.spools === 1 ? L("1 rulle") : L`${x.spools ?? "?"} ruller`) : ""].filter(Boolean).join(" · ") })),
    [allN ? cnt(nSp) : L("I alt"), gr(sumG)])}`;
  const FILS_HTML = () => L`<div class="card tblcard" style="overflow-x:auto"><table class="stocktab"><tr><th></th>${th("name", L("Filament"))}${th("type", L("Materiale"))}${ownerCol ? th("owner", L("Ejer")) : ""}${hasN ? th("spools", L("Ruller"), 1) : ""}${th("grams", L("Tilbage"), 1)}${hasLoc ? `<th>${L("Placering")}</th>` : ""}</tr>
  ${list.map((x) => `<tr><td class="swc">${sw(x.color)}</td><td>${x.owner ? `${esc(x.brand)} ${esc(x.name)}` : `<a href="#/filament/${x.id}">${esc(x.brand)} ${esc(x.name)}</a>`}${!ownerCol ? " " + whoTag(x.owner) : ""}</td><td><span class="pill">${mt(x.type)}</span></td>
    ${ownerCol ? `<td>${x.owner ? whoTag(x.owner) : `<span class="pill">${L("Mit")}</span>`}</td>` : ""}${hasN ? `<td style="text-align:right">${x.spools ?? "–"}</td>` : ""}<td style="text-align:right">${gr(x.grams)}</td>${hasLoc ? `<td class="small">${esc((x.locations || []).join(", ")) || "–"}</td>` : ""}</tr>`).join("") || L`<tr><td colspan="7" class="muted">Intet delt endnu.</td></tr>`}
  <tr class="totrow"><th></th><th>I alt</th><th></th>${ownerCol ? "<th></th>" : ""}${hasN ? `<th style="text-align:right">${list.reduce((t, x) => t + (x.spools || 0), 0)}</th>` : ""}<th style="text-align:right">${gr(sumG)}</th>${hasLoc ? "<th></th>" : ""}</tr></table></div>
  ${mlist(list.map((x) => mrow({ href: x.owner ? "" : `#/filament/${x.id}`, color: x.color, name: `${x.brand} ${x.name}`, grams: x.grams,
    sub: [mt(x.type), x.owner ? whoTag(x.owner) : (ownerCol ? `<span class="pill">${L("Mit")}</span>` : ""), x.spools != null ? (x.spools === 1 ? L("1 rulle") : L`${x.spools} ruller`) : "", (x.locations || []).map(esc).join(", ")].filter(Boolean).join(" · ") })),
    [L("I alt"), gr(sumG)])}`;
  app.innerHTML = L`<div class="row sp"><h1>${title}</h1><div class="row hbtns"><a class="btn" href="#/settings?tab=deling">👥 Deling</a></div></div>
  ${whoTabs(friends, who)}${errs}
  <div class="card"><input id="oQ" value="${esc(q.q || "")}" placeholder="${esc(L("Hvem har …? fx petg sort"))}" style="width:100%" autocomplete="off"></div>
  <div class="card stockcard"><div class="row sp" style="margin-bottom:.4rem"><div><b style="font-size:1.25rem">${gr(sumG)}</b> <span class="muted">· ${allN ? `${cnt(nSp)} · ` : ""}${list.length === 1 ? L("1 filament") : L`${list.length} filamenter`}</span></div>
    <div class="small muted">${who === "all" ? L("Dit lager og dem du følger") : L("Delt med dig – kun visning")}</div></div>
    <div class="srows">${types.map((t) => `<div class="srow2"><span class="sname">${mt(t.type)}</span><span class="sbar"><i style="width:${Math.round(100 * t.grams / maxG)}%"></i></span><b>${gr(t.grams)}</b><span class="small muted" style="text-align:right">${cnt(t.s, t.n)}</span></div>`).join("")}</div>
    ${when ? `<div class="small muted" style="margin-top:var(--sp-2)">${L`Hentet ${new Date(when * 1000).toLocaleTimeString(LOCALE, { hour: "2-digit", minute: "2-digit" })}`}</div>` : ""}</div>
  <div class="tabbar">${viewTabs(view, link({}).replace(/view=[^&]*&?/, "") + "&")}</div>
  ${view === "spools" ? SPOOLS_HTML() : FILS_HTML()}`;
  const qi = $("#oQ");
  qi.oninput = () => { clearTimeout(stockOthers.t); stockOthers.t = setTimeout(async () => {
    const v = qi.value, pos = qi.selectionStart, nq = { ...q, q: v }; if (!v) delete nq.q;
    history.replaceState(null, "", "#/stock?" + new URLSearchParams(nq).toString());
    await stockOthers(d, friends, who, nq); const n = $("#oQ"); n.focus(); n.setSelectionRange(pos, pos);
  }, 250); };
}

// ------------------------------------------------------------------ settings
// a quick label with your own text: preview while you type, printed on the tape that is in the printer
function quickLabel() {
  const qt = $("#qlTxt");   // one line high; grows with the text (up to three lines)
  if (qt) qt.addEventListener("input", () => { qt.style.height = "auto"; qt.style.height = qt.scrollHeight + 2 + "px"; });
  const t = $("#qlTxt"); if (!t) return;
  const src = () => `/label/text.pdf?${new URLSearchParams({ t: t.value, tape: lsGet("tape") || "12" })}`;
  let tm;
  t.oninput = () => { clearTimeout(tm); tm = setTimeout(() => { $("#qlPrev").innerHTML = t.value.trim() ? `<img class="lprev" alt="" src="/label/preview.png?src=${encodeURIComponent(src())}">` : ""; }, 350); };
  $("#qlGo").onclick = async () => {
    if (!t.value.trim()) { t.focus(); return; }
    const b = $("#qlGo"); b.disabled = true;
    try { const r = await post("/api/brother/print", { src: src() }); toast(L`Printet på ${r.tape_mm} mm tape`); }
    catch (e) { toast(LS(e.message), true); }
    b.disabled = false;
  };
}
async function connectSettings() {
  const card = $("#pcCard"); if (!card) return;
  const draw = (r, fail) => {
    const on = !!r.set && !r.change;
    const body = (on ? `<div class="small muted" style="margin-top:var(--sp-2)">${r.printers ? (r.printers.length ? L`Dine printere: ${r.printers.map(esc).join(" · ")}` : L("Ingen af printerne her er fundet i Prusa Connect endnu")) + (r.others ? " · " + L`${r.others} andre på kontoen vises ikke` : "") : L("Tester …")}${r.tested ? " · " + L`testet ${esc(r.tested)}` : ""}</div>
        ${r.error ? `<div class="pcfail"><b>✕</b> ${esc(LS(r.error))}</div>` : ""}
        <div class="row" style="gap:var(--sp-2);margin-top:var(--sp-2)"><button class="sm" id="pcTest">${L("Test igen")}</button><button class="sm del" id="pcOut">${L("Log ud")}</button></div>`
      : r.otp ? `<form id="pcOtp" class="row" style="gap:var(--sp-2);flex-wrap:nowrap;margin-top:var(--sp-2)" autocomplete="off"><label class="f" style="flex:0 0 11rem">${L("6-cifret kode fra din authenticator")}<input name="otp" inputmode="numeric" autocomplete="one-time-code" maxlength="8" required></label><button class="pri ctl" style="align-self:flex-end">${L("Forbind")}</button><button type="button" class="ctl" id="pcBack" style="align-self:flex-end">${L("Fortryd")}</button></form>`
      : `<form id="pcForm" class="row" style="gap:var(--sp-2);margin-top:var(--sp-2);align-items:flex-end" autocomplete="off"><label class="f" style="flex:1 1 12rem;min-width:0">${L("E-mail til din Prusa-konto")}<input name="email" type="email" autocomplete="off" required></label><label class="f" style="flex:1 1 10rem;min-width:0">${L("Kodeord")}<input name="password" type="password" autocomplete="new-password" data-lpignore="true" data-1p-ignore data-bwignore required></label><button class="pri ctl">${L("Log ind hos Prusa")}</button></form>
        <div class="small muted" style="margin-top:var(--sp-1)">${L("Appen logger ind hos Prusa, som Prusa Connects egen side gør. Adgangskoden sendes kun videre til Prusa og gemmes ikke – appen gemmer kun et login, der fornyer sig selv, på serveren og aldrig i backup. Det er ikke en officiel Prusa-løsning og kan holde op med at virke.")}</div>`) + (fail ? `<div class="pcfail"><b>✕ ${L("Ikke logget ind")}</b> – ${esc(LS(fail))}</div>` : "");
    card.innerHTML = `<div class="row sp"><b>Prusa Connect</b>${on ? stPill(true, L("Forbundet")) : `<span class="pill none">${L("Ikke logget ind")}</span>`}</div><div class="small muted">${L("læser hvilket filament printerens NFC-læser har set – kun læsning")}</div>${body}`;
    const f = $("#pcForm"), fo = $("#pcOtp");
    const go = async (form, data) => { const bt = form.querySelector("button.pri"); bt.disabled = true; bt.textContent = L("Logger ind …");
      try { const x = await post("/api/connect/signin", data); if (x.need_otp) return draw({ set: false, otp: true }); toast(L("Prusa Connect forbundet")); draw(x); }
      catch (er) { draw({ set: false, otp: !!fo }, er.message); } };
    if (f) f.onsubmit = (e) => { e.preventDefault(); go(f, { email: f.email.value, password: f.password.value }); };
    if (fo) { fo.otp.focus(); fo.onsubmit = (e) => { e.preventDefault(); go(fo, { otp: fo.otp.value }); }; $("#pcBack").onclick = () => draw({ set: false }); }
    if ($("#pcTest")) $("#pcTest").onclick = () => test(r);
    if ($("#pcOut")) $("#pcOut").onclick = async () => { if (await confirmDlg(L("Log ud af Prusa Connect?"), L("Log ud"))) draw(await run(() => put("/api/connect", { clear: true }), L("Logget ud"))); };
  };
  const test = (r) => { draw(Object.assign({}, r, { printers: null, error: "" })); post("/api/connect/test", {}).then((x) => draw(Object.assign({}, r, x))).catch((e) => draw(Object.assign({}, r, { printers: [], error: e.message }))); };
  try { const r = await api("/api/connect"); r.set ? test(r) : draw(r); } catch { draw({ set: false }); }
}
async function brotherSettings() {
  quickLabel(); connectSettings();
  const f = $("#bForm"); if (!f) return;
  const show = (b) => {
    f.host.value = b.host || ""; f.flip.checked = !!b.flip; f.shift.value = b.shift ?? ""; f.margin.value = b.margin ?? 1; f.chain.checked = !!b.chain; f.half_cut.checked = !!b.half_cut;
    $("#bStat").innerHTML = !b.configured ? L`<span class="muted">Ikke sat op – labels printes via browserens print.</span>`
      : b.error ? `<div class="issue warn">${esc(b.error)}</div>`
      : b.note ? L`<span class="pill ok">Forbundet</span> <span class="muted">${esc(b.note)}</span>`
      : L`<span class="pill ${b.status.errors.length ? "err" : "ok"}">${b.status.errors.length ? esc(b.status.errors.map((e) => LS(e)).join(", ")) : L("Klar")}</span> Tape i printeren nu: <b>${b.status.tape_mm} mm</b> ${esc(LS(b.status.media_name || ""))}${tapeCol(b.status, true)}`;
    const cf = $("[data-colorfix]", $("#bStat"));
    if (cf) cf.onclick = (e) => {
      e.preventDefault();
      const st = b.status, COMMON = [0x01, 0x03, 0x08, 0x06, 0x04, 0x05, 0x07, 0x0A];   // white, clear, black, yellow, red, blue, green, gold first
      const one = ([code, name]) => `<option value="${code}" ${LS(name) === LS(sel0 || "") ? "selected" : ""}>${esc(LS(name))}</option>`;   // value = Brother's colour code
      let sel0 = "";
      const opt = (list, sel) => { sel0 = sel; const c = COMMON.map((k) => list.find((x) => x[0] === k)).filter(Boolean), r = list.filter((x) => !COMMON.includes(x[0]));
        return `<optgroup label="${esc(L("Almindelige"))}">${c.map(one).join("")}</optgroup>` + (r.length ? `<optgroup label="${esc(L("Særlige"))}">${r.map(one).join("")}</optgroup>` : ""); };
      dialog(L`<h2>Kassettens rigtige farve</h2><p class="small muted">Kassetten melder <b>${esc(LS(st.reported_text || st.text_color))} på ${esc(LS(st.reported_tape || st.tape_color))}</b>. Uoriginale kassetter melder tit forkert. Vælg hvad den faktisk er – det huskes for kassetter, der melder det samme.</p>
        <div class="row"><label class="f">Tekst<select name="text">${opt(st.colors.text, st.text_color)}</select></label><label class="f">Tape<select name="tape">${opt(st.colors.tape, st.tape_color)}</select></label></div>
        <div class="row" style="margin-top:var(--sp-3)"><button class="pri">Gem</button>${st.color_fixed ? L`<button type="button" id="cfClear">Brug det printeren melder</button>` : ""}</div>`,
      async (form) => { show(BROTHER = await run(() => post("/api/brother/colorfix", { tape_code: +form.elements.tape.value, text_code: +form.elements.text.value }), L("Gemt"))); });
      if ($("#cfClear")) $("#cfClear").onclick = async () => { $("#dlg").close(); show(BROTHER = await run(() => post("/api/brother/colorfix", { clear: true }), L("Gemt"))); };
    };
    if (b.probe && b.probe.length) $("#bStat").insertAdjacentHTML("beforeend", `<details class="small muted" style="margin-top:var(--sp-1)"><summary>${L("Diagnose: sådan svarede printeren")}</summary><ul style="margin:.2rem 0 0 1rem;padding:0">${b.probe.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></details>`);
  };
  show(await brotherInfo(true));
  f.onsubmit = async (e) => { e.preventDefault(); $("#bStat").textContent = L("Tester…"); BROTHER = await run(() => put("/api/brother", { host: f.host.value, flip: f.flip.checked, shift: f.shift.value, margin: f.margin.value, chain: f.chain.checked, half_cut: f.half_cut.checked })); show(BROTHER); };
}
route("settings", async (...a) => (VERSION.demo ? demoSettings(...a) : settingsPage(...a)));
route("status", async () => (VERSION.demo ? demoStatus() : go("#/settings?tab=system")));
// the demo can look at the settings page: the same page, every field and button switched off, nothing private filled in
async function demoSettings(...a) {
  await settingsPage(...a).catch(() => {});
  const lock = () => {
    $$("#app input, #app select, #app textarea").forEach((e) => { if (e.closest("#spSeg")) return; e.disabled = true; if (e.type === "password") e.value = ""; });
    $$("#app button").forEach((b) => { if (!b.matches("[data-stab]")) b.disabled = true; });
    $$("#app form").forEach((f) => (f.onsubmit = (e) => e.preventDefault()));
    // cards whose content comes from a private source stay empty in the demo – say so instead of "…"
    $$("#app .card, #app .srow > div, #app dd").forEach((c) => { if (c.textContent.trim() === "…") c.innerHTML = `<div class="small muted">${L("Vises ikke i demoen")}</div>`; });
  };
  const h1 = $("#app h1");
  if (h1) h1.insertAdjacentHTML("afterend", `<div class="issue" style="margin-bottom:var(--sp-3)">${L("Kun visning: sådan ser indstillingerne ud. I demoen er alle felter slået fra, og nøgler, adresser og andre private oplysninger vises ikke.")}</div>`);
  lock();
  const mo = new MutationObserver(lock); mo.observe(app, { childList: true, subtree: true });
  window.addEventListener("hashchange", () => mo.disconnect(), { once: true });
}
// the demo's "Settings": what can be read – label printer, OpenRouter credit, 3D printers – nothing to change
async function demoStatus() {
  const [b, cr, ps] = await Promise.all([api("/api/brother").catch(() => ({})), api("/api/ai/credit").catch(() => ({})), api("/api/printers/status").catch(() => [])]);
  const cash = (v) => "$" + (+v || 0).toLocaleString(LOCALE, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const st = b.status || {};
  const tape = !b.configured ? L("Ingen labelprinter sat op") : b.error ? `<span class="pill down">${L("Slukket eller offline")}</span>`
    : st.width_mm ? `<span class="pill ${st.errors && st.errors.length ? "err" : "ok"}">${st.errors && st.errors.length ? esc(st.errors.map((e) => LS(e)).join(", ")) : L("Klar")}</span> ${L("Tape i printeren nu:")} <b>${st.tape_mm || st.width_mm} mm</b> ${esc(LS(st.media_name || ""))}${tapeCol(st, false)}` : esc(LS(b.note || ""));
  const acc = cr.account;
  app.innerHTML = `<div class="row sp"><h1>${L("Status")}</h1></div>
    <p class="small muted" style="margin-top:-.3rem">${L("Det, der kan aflæses lige nu. Indstillingerne kan ses (men ikke ændres) under Indstillinger.")}</p>
    <div class="grid2" style="gap:.8rem">
      <div class="card"><h3 class="chead">${L("Labelprinter")}</h3><div class="small">${b.configured ? "Brother PT-P900W · " : ""}${tape}</div>
        <div class="small muted" style="margin-top:var(--sp-2)">${L("Labels printes ikke i demoen – du ser, hvordan de ville se ud.")}</div></div>
      <div class="card"><h3 class="chead">OpenRouter</h3>${acc ? `<div class="small muted">${L("Kredit tilbage")}</div><div class="orbig">${cash(acc.left)}</div><div class="small muted">${L`af ${cash(acc.credits)} på kontoen`}</div>` : `<div class="small muted">${L("Kreditten kan ikke aflæses lige nu.")}</div>`}
        <div class="small muted" style="margin-top:var(--sp-2)">${L("AI-opslag er slået fra i demoen, fordi hvert opslag koster.")}</div></div>
    </div>
    <div id="demoPdb"></div>
    <h2>${L("3D-printere")}</h2><div class="grid wide">${ps.map((p) => `<div class="card"><div class="row sp"><b>${esc(p.name)}</b>${p.ok ? `<span class="pill ok">${esc(LS(p.state || L("Klar")))}</span>` : `<span class="pill down">${L("Slukket eller offline")}</span>`}</div><div class="small muted">${esc(p.model || "")}${p.tools > 1 ? ` · ${p.tools} ${L("værktøjer")}` : ""}</div></div>`).join("") || `<div class="card muted">${L("Ingen printere.")}</div>`}</div>`;
  api("/api/demo/partdb").then((r) => {
    if (!r.on || !r.items.length || !$("#demoPdb")) return;
    $("#demoPdb").innerHTML = `<h2>${L("Fra Part-DB")}${r.category ? ` <span class="pill">${esc(r.category)}</span>` : ""}</h2><p class="small muted" style="margin-top:-.3rem">${L("Appen kan læse filamenter fra Part-DB og importere dem med katalogdata. Her er et lille udsnit – i demoen kan intet importeres.")}</p>
      <div class="list">${r.items.map((it) => `<div class="row" style="align-items:center;gap:.6rem;padding:.3rem 0">${it.photo ? `<img src="${esc(it.photo)}" alt="" style="width:40px;height:40px;object-fit:cover;border-radius:6px">` : `<span class="nopic" title="${esc(L("Intet billede i kataloget"))}">🧵</span>`}<span><b>${esc(it.brand)}</b> ${esc(it.name)}</span>${it.type ? `<span class="pill">${esc(it.type)}</span>` : ""}${it.in_catalog ? `<span class="pill ok">${L("fundet i kataloget")}</span>` : ""}</div>`).join("")}</div>`;
  }).catch(() => {});
}
const settingsPage = async () => {
  const [ps, pairs, live, com, fwr, cpl] = await Promise.all([printers(true), api("/api/pairs"), api("/api/printers/status").catch(() => []), api("/api/community/setting").catch(() => ({ on: true })),
    VERSION.demo ? { items: [] } : api("/api/firmware/releases").catch(() => ({ items: [] })), VERSION.demo ? { set: false } : api("/api/connect/printers").catch(() => ({ set: false }))]);
  FWREL = fwr.items || []; CONNECT_P = cpl.set ? cpl.items || [] : null;
  LOADED = cpl.set ? (await api("/api/printers/loaded").catch(() => ({ items: [] }))).items || [] : [];
  const now = (id) => {
    const l = live.find((x) => x.id === id);
    if (!l || !l.ok) return l && l.linked ? (/nøgle|adgangskode|401|403/i.test(l.error || "") ? `<span class="pill down">${IC.bad} ${esc(LS(l.error))}</span>` : L`<span class="pill down" title="PrusaLink svarer ikke – printeren er sandsynligvis slukket eller uden netværk">Slukket eller offline</span>`) : "–";
    const t = (v) => (v == null || v <= 0 ? null : Math.round(v) + " °C");
    return [`<span class="pill ${l.state === "PRINTING" ? "acc" : "ok"}">${esc(l.state_da || l.state)}</span>`,
      t(l.temp_nozzle) && L("dyse ") + t(l.temp_nozzle), t(l.temp_bed) && L("plade ") + t(l.temp_bed), t(l.temp_chamber) && L("kammer ") + t(l.temp_chamber)].filter(Boolean).join(" · ");
  };
  const STABS = [["printere", L("Printere og udstyr")], ["kilder", L("Kilder og AI")], ["deling", L("Deling")], ["system", L("System")]];
  const qtab = new URLSearchParams((location.hash.split("?")[1] || "")).get("tab");
  if (qtab === "materialer") { location.replace("#/pairs?edit=1"); return; }   // the material pairs live on their own page now
  const tab = STABS.some(([k]) => k === qtab) ? qtab : (STABS.some(([k]) => k === lsGet("settingsTab")) ? lsGet("settingsTab") : "printere");
  // a printer card: states first, each as a ✓/✕ badge with its detail in one column; plain facts after; the same
  // columns on every card (the badge column has a fixed width) so the cards line up side by side
  const fwCmp = (cur) => {   // "9.2.1-ALPHA+17502" against Prusa's releases: newest, or the newer one (pre-releases only when the printer runs one)
    const pv = (v) => { const m = String(v || "").match(/(\d+)\.(\d+)\.(\d+)(?:[-_]?(alpha|beta|rc)(\d*))?/i); if (!m) return null;
      const st = { alpha: 0, beta: 1, rc: 2 }[(m[4] || "").toLowerCase()] ?? 3; return [+m[1], +m[2], +m[3], st, +(m[5] || 0)]; };
    const c = pv(cur); if (!c || !FWREL.length) return null;
    const gt = (a, b) => { for (let i = 0; i < 5; i++) if (a[i] !== b[i]) return a[i] > b[i]; return false; };
    let best = null;
    for (const r of FWREL) { const v = pv(r.tag); if (!v || (r.pre && c[3] === 3)) continue; if (gt(v, c) && (!best || gt(v, best.v))) best = { v, r }; }
    return best ? { newer: best.r } : { newest: true };
  };
  // Prusa Connect tells the newest firmware for each printer (stable, or pre-release when the printer runs one)
  const fwConnect = (cn, cur) => {
    const fw = cn && cn.fw; if (!fw || !fw.latest) return null;
    const base = (v) => String(v || "").toLowerCase().replace(/^v/, "").replace(/\+.*$/, "");
    return base(fw.latest) === base(cur) ? { newest: true } : { newer: { tag: fw.latest, url: fw.release_url || "https://github.com/prusa3d/Prusa-Firmware-Buddy/releases" } };
  };
  // "In the printer": each tool's filament as Prusa Connect reports it (from the spool's NFC tag, or chosen on the printer),
  // tied to a spool here – confirmed, a choice between alike spools, or "choose spool"; empty tools on one line
  const loadedBlock = (p) => {
    const ld = LOADED.find((x) => x.printer_id === p.id); if (!ld || (!ld.tools.length && !ld.empty.length)) return "";
    const multi = (p.tools || 1) > 1, tn = (i) => `T${i + 1}`;
    const rowH = (t) => {
      const head = `<span class="tn">${tn(t.tool)}</span><span class="nm">${t.nfc ? sw(t.color) : ""}<b>${esc(t.name || t.type || "?")}</b>${t.nfc && t.brand ? ` <span class="muted br">${esc(t.brand)}</span>` : ""}${t.nfc ? "" : ` <span class="pill none">${L("uden NFC")}</span>`}</span>`;
      if (!t.nfc) return `<div class="pfr small">${head}${t.confirmed ? `<button type="button" class="sm" data-lpick="${p.id}" data-tool="${t.tool}" title="${esc(L("Skift rullen i dette værktøj"))}">${kcode(t.confirmed.code, "sm")}${t.confirmed.remaining_g != null ? " " + Math.round(t.confirmed.remaining_g) + " g" : ""}</button>` : `<button type="button" class="sm" data-lpick="${p.id}" data-tool="${t.tool}">${L("Vælg rulle")}</button>`}</div>`;
      const gr = t.grams != null ? `<span class="g">${t.grams} g</span>` : `<span class="g"></span>`;
      const sub = t.confirmed ? `${stPill(true, L("NFC-tag"))} ${kcode(t.confirmed.code, "sm")} ${stPill(true, L("bekræftet"))} <a href="#" class="small" data-lchg="${p.id}" data-tool="${t.tool}">${L("skift")}</a>`
        : t.candidates.length ? `${stPill(true, L("NFC-tag"))} <span class="small muted">${t.candidates.length > 1 ? L("Hvilken rulle?") : L("Er det denne?")}</span> ${t.candidates.map((x) => `<button type="button" class="sm" data-lset="${p.id}" data-tool="${t.tool}" data-sid="${x.id}">${kcode(x.code, "sm")} ${x.remaining_g != null ? Math.round(x.remaining_g) + " g" : ""}</button>`).join(" ")} <a href="#" class="small" data-lchg="${p.id}" data-tool="${t.tool}">${L("en anden")}</a>`
        : `${stPill(true, L("NFC-tag"))} <span class="small muted">${L("ikke på lageret")}</span> <button type="button" class="sm" data-lchg="${p.id}" data-tool="${t.tool}">${L("Vælg rulle")}</button>`;
      return `<div class="pfr small" data-inst="${esc(t.instance || "")}">${head}${gr}<div class="sub">${sub}</div></div>`;
    };
    const e = ld.empty, run1 = e.every((x, i) => !i || x === e[i - 1] + 1);       // T4–T8 when they follow each other, else T2, T5
    const emp = e.length && multi ? `<div class="small muted pfe">${e.length === 1 ? tn(e[0]) : run1 ? tn(e[0]) + "–" + tn(e[e.length - 1]) : e.map(tn).join(", ")} ${e.length === 1 ? L("tomt") : L("tomme")}</div>` : "";
    return `<div class="pfil"><h4>${L("I printeren")}</h4>${ld.tools.map(rowH).join("")}${!ld.tools.length && !multi ? `<div class="small muted">${L("Ingen filament lagt i")}</div>` : ""}${emp}</div>`;
  };
  const pcard = (p) => {
    const l = live.find((x) => x.id === p.id), sm = (p.link_info || {}).summary || {};
    const t = (v) => (v == null || v <= 0 ? null : Math.round(v) + " °C");
    const row = (k, badge, detail = "", tip = "") => `<span class="pk">${k}</span>${badge}<span class="pd" title="${esc(tip || detail.replace(/<[^>]+>/g, ""))}">${detail}</span>`;
    const keyErr = l && !l.ok && /nøgle|adgangskode|401|403/i.test(l.error || "");
    const rows = [];
    if (p.link_url) {
      rows.push(row(L("Nu"), l && l.ok ? stPill(true, LS(l.state_da || l.state)) : stPill(false, keyErr ? L("forkert nøgle") : L("slukket eller offline")),
        l && l.ok ? [t(l.temp_nozzle) ? L("dyse ") + t(l.temp_nozzle) : p.tools > 1 ? L("intet værktøj taget") : null, t(l.temp_bed) && L("plade ") + t(l.temp_bed), t(l.temp_chamber) && L("kammer ") + t(l.temp_chamber)].filter(Boolean).join(" · ") : ""));
      rows.push(row("PrusaLink", !p.link_secret_set ? stPill(false, L("mangler nøgle")) : keyErr ? stPill(false, L("afviser nøglen")) : l && l.ok ? stPill(true, L("forbundet")) : stPill(false, L("svarer ikke")), `<a href="${esc(p.link_url)}" target="_blank" rel="noopener" title="${esc(L("Åbn printerens egen PrusaLink-side (virker på dit eget netværk)"))}">${esc(p.link_url.replace(/^https?:\/\//, ""))} ↗</a>`));
    }
    const cn = CONNECT_P && sm.serial ? CONNECT_P.find((x) => x.sn === String(sm.serial)) : null;
    if (CONNECT_P) rows.push(row("Connect", cn ? stPill(true, L("koblet")) : `<span class="pill none">${L("ikke fundet")}</span>`, "", cn ? cn.name : L("Printeren findes ikke i Prusa Connect med samme serienummer")));
    if (sm.firmware) { const f = fwConnect(cn, sm.firmware) || fwCmp(sm.firmware);
      rows.push(row("Firmware", !f ? `<span class="pill none">${L("ukendt")}</span>` : f.newest ? stPill(true, L("nyeste")) : `<a class="pill up" href="${esc(f.newer.url)}" target="_blank" rel="noopener" title="${esc(L("Prusa har en nyere firmware – se hvad der er nyt"))}">↑ ${esc(f.newer.tag.replace(/^v/, ""))} ${L("klar")}</a>`, esc(sm.firmware))); }
    rows.push(row(L("Værktøjer"), `<span class="pv">${p.tools}</span>`), row(L("Dyse"), `<span class="pv">${p.nozzle_d} mm${p.hardened ? L(" · hærdet") : ""}</span>`),
      row(L("Kabinet"), `<span class="pv">${p.enclosed ? L("lukket") : L("åben")}${p.filter ? L(" · filter") : ""}</span>`));
    const facts = [L`Maks.: dyse ${p.max_nozzle} °C · plade ${p.max_bed} °C` + (p.max_chamber ? L` · kammer ${p.max_chamber} °C` : ""),
      sm.serial ? L("Serienr.") + " " + esc(sm.serial) + (sm.read ? " · " + L("læst") + " " + esc(String(sm.read).slice(11, 16) || sm.read) : "") : ""].filter(Boolean);
    return `<div class="card" data-pcard="${p.id}"><div class="row sp"><b>${esc(p.name)}</b><button class="sm" data-ep="${p.id}">${L("Ret")}</button></div>
      <div class="pgrid small">${rows.join("")}</div>${loadedBlock(p)}
      <div class="small muted pinfo" style="margin-top:var(--sp-2)">${facts.map((x) => `<div title="${esc(x.replace(/<[^>]+>/g, ""))}">${x}</div>`).join("")}</div>
      ${p.link_url ? `<div class="row" style="margin-top:var(--sp-2)"><button class="sm" data-sync="${p.id}">${L("⟳ Hent fra printeren")}</button></div>` : ""}${p.notes ? `<div class="small muted">${esc(p.notes)}</div>` : ""}</div>`;
  };
  app.innerHTML = L`<h1>Indstillinger</h1>
  <div class="tabbar stabs" role="tablist">${STABS.map(([k, t]) => `<button class="tab ${k === tab ? "on" : ""}" data-stab="${k}" role="tab">${t}</button>`).join("")}</div>
  <section class="stab" data-tab="printere">
  <h2>3D-printere</h2><div class="grid wide pcards">${ps.map(pcard).join("")}</div>
  <div class="row" style="margin-top:var(--sp-2)"><button id="addP">+ 3D-printer</button></div>
  <h2 class="row" style="gap:var(--sp-2)">KOCH Spool-station <span id="stVer"></span></h2><div class="card" id="stCard"><p class="small muted" style="margin:0 0 var(--sp-2)">En Raspberry Pi med DYMO-vægt og NFC-læser – stil den, hvor det passer dig · <a href="https://koch-engineering.github.io/koch-spool/docs/install/#koch-spool-station-scale-nfc-tags" target="_blank" rel="noopener">sådan sættes den op ↗</a></p>
    <div class="small stsetup" id="stSetup" hidden></div>
    <form id="stForm" class="row"><label class="f" style="width:13.2rem;max-width:100%">Stationens adresse<input id="stUrl" name="url" placeholder="fx http://192.168.1.60:8765"></label>
      <label class="f" style="width:13.2rem;max-width:100%">Stationens nøgle<input id="stKey" name="key" type="password" autocomplete="off" placeholder="indsæt nøglen, installationen viste"></label>
      <button class="pri ctl">Gem og test</button></form>
      <div class="small" id="stInfo" style="margin-top:var(--sp-2)"></div>
      <div class="stdevs" id="stDevs" hidden></div></div>
  <h2>Labelprinter (Brother P-touch)</h2><div class="card" id="bCard"><p class="small muted" style="margin:0 0 var(--sp-2)">Med Brother PT-P900W på netværket printer serveren selv – uden driver, PC eller printvindue – og bruger automatisk den tape, der sidder i printeren.</p>
    <form id="bForm" class="row"><label class="f" style="flex:1;min-width:12rem">Printerens IP-adresse<input name="host" placeholder="fx 10.0.0.150"></label>
      <label class="f" style="width:9.5rem" title="Sidder printet for højt på tapen, så skriv et større tal; for lavt, et mindre (kan være negativt)">Topmargen (mm)<input name="shift" inputmode="decimal"></label>
      <label class="f" style="width:9.5rem" title="Tape før og efter labelen. Printeren kan ikke gå under 1 mm">Margen i enderne (mm)<input name="margin" inputmode="decimal"></label>
      <label class="row small ctl" style="gap:.35rem" title="Sidste label bliver i printeren og klippes af, når du printer næste gang – sparer tapen, der ellers føres ud"><input type="checkbox" name="chain"> Spar tape (kædeprint)</label>
      <label class="row small ctl" style="gap:.35rem" title="Flere labels i ét print kommer ud som én strimmel med perforering imellem – klippes kun efter den sidste"><input type="checkbox" name="half_cut"> Perforering mellem labels</label>
      <label class="row small ctl" style="gap:.35rem"><input type="checkbox" name="flip"> Vend labelen</label><button class="pri ctl">Gem og test</button></form>
    <div id="bStat" class="small" style="margin-top:var(--sp-2)"></div></div>
  <div class="card" id="pcCard"><div class="small muted">…</div></div>
  <div class="card" id="qlCard"><div class="row sp"><b>${L("Hurtig label")}</b><span class="small muted">${L("din egen tekst – op til tre linjer")}</span></div>
    <div class="row" style="gap:var(--sp-2);align-items:flex-start;margin-top:var(--sp-2);flex-wrap:nowrap"><textarea id="qlTxt" rows="1" aria-label="${esc(L("Din egen tekst – op til tre linjer"))}" style="flex:1;min-width:0;font:inherit;border:1px solid var(--line);border-radius:8px;padding:.45rem .6rem;resize:none;overflow:hidden"></textarea>
      <button class="pri" id="qlGo" type="button">${L("Print")}</button></div>
    <div id="qlPrev" style="margin-top:var(--sp-2)"></div></div>
  </section>
  <section class="stab" data-tab="kilder">
  <h2>OpenRouter</h2><div class="card orcard" id="orBox"><div class="small muted">…</div></div>
  <h2>AI-opslag</h2><div class="card" id="aiBox"><div class="small muted">…</div></div>
  <h2>Butikker</h2><div class="card"><div><label class="f">Butikker hvis filamenter kommer med i kataloget – adressen på en filament-side, én pr. linje<textarea id="shopUrls" rows="2" style="font-family:inherit;width:100%;box-sizing:border-box;font-size:.85rem"></textarea></label>
    <div class="row" style="margin-top:var(--sp-1)"><button class="sm" id="shopSave">Gem og læs alle</button><span class="small muted" id="shopInfo"></span><a class="small" href="#/log?area=shops">📋 Log</a></div>
    <div id="shopList" class="small" style="margin-top:var(--sp-1)"></div>
    <p class="small muted" style="margin:.3rem 0 0">Fx 3D Eksperten's egne mærker (3DE Premium, 3DE MAX, 3DSUPREME). Shopify-butikker læses via deres produktliste, andre butikker via produktsidernes data (med EAN, når siden har den). Det fundne gemmes i en tabel, der kun vokser – genlæs for at få nye med. Læses igen hver uge – og efter 3 timer, hvis en læsning fejlede.</p></div></div>
  <h2>Import fra Part-DB</h2><div class="card"><p class="small muted" style="margin-top:0">Henter dine filamenter fra Part-DB – skriv adressen og et API-token herunder.</p>
    <form id="pdbUrlF"><label class="small muted" for="pdbUrl">Part-DB's adresse</label>
      <div class="row" style="flex-wrap:nowrap;margin-top:var(--sp-1)"><input id="pdbUrl" name="url" placeholder="fx http://192.168.1.10:80" style="flex:1;min-width:0"><span style="min-width:6.5rem"></span></div>
      <div class="small muted" id="pdbUrlInfo" style="margin-top:var(--sp-1)"></div>
      <label class="small muted" for="pdbHost" style="display:block;margin-top:var(--sp-2)">Navn Part-DB svarer på (valgfrit)</label>
      <div class="row" style="flex-wrap:nowrap;margin-top:var(--sp-1)"><input id="pdbHost" name="host" placeholder="fx partdb.example.com" style="flex:1;min-width:0"><span style="min-width:6.5rem"></span></div>
      <div class="small muted" style="margin-top:var(--sp-1)">Kun hvis Part-DB svarer "400 Bad Request" – så svarer den kun på sit navn.</div>
      <label class="small muted" for="pdbTok" style="display:block;margin-top:var(--sp-2)">API-token fra Part-DB</label>
      <div class="row" style="flex-wrap:nowrap;margin-top:var(--sp-1)"><input id="pdbTok" name="token" type="password" autocomplete="off" placeholder="indsæt et nyt token" style="flex:1;min-width:0"><button style="min-width:6.5rem;justify-content:center">Gem</button></div>
      <div class="small muted" id="pdbTokInfo" style="margin-top:var(--sp-1)"></div><button type="button" class="sm" id="pdbTokClr" style="margin-top:var(--sp-1)" hidden>Fjern token</button></form>
    <div style="margin-top:var(--sp-3)"><label class="small muted" for="pdbCat">Kategori</label>
      <div class="row" style="flex-wrap:nowrap;margin-top:var(--sp-1)"><input id="pdbCat" placeholder="fx Filament – navn, nummer eller link fra Part-DB" style="flex:1;min-width:0"><button id="pdbGo" style="min-width:6.5rem;justify-content:center">Hent liste</button></div></div><div id="pdbRes"></div></div>
  </section>
  <section class="stab" data-tab="deling">
  <h2>Deling og adgang</h2>
  <div class="card"><form id="puF"><label class="small muted" for="puUrl">Appens adresse udefra</label>
    <div class="row" style="flex-wrap:nowrap;margin-top:var(--sp-1)"><input id="puUrl" name="url" placeholder="fx https://spool.example.com" style="flex:1;min-width:0"><button style="min-width:6.5rem;justify-content:center">Gem</button></div>
    <div class="small muted" id="puInfo" style="margin-top:var(--sp-1)"></div></form></div>
  <div id="shareSetup"></div>
  <h2>Fællesskab og AI</h2>
  <div class="card settings-rows"><div class="srow"><b>Fællesskabet</b><div><label class="row small"><input type="checkbox" id="comOn" ${com.on ? "checked" : ""}> Vis hvad der virkede for andre med samme filament og printer (hentes fra GitHub: koch-spool-profiles)</label><p class="small muted" style="margin:.3rem 0 0">Dine egne print deles kun, når du selv trykker 🌍 Del på et print-resultat.</p></div></div><div class="srow"><b>AI (MCP)</b><div id="mcpBox" class="small muted">…</div></div></div>
  <h2>Demo</h2><div class="card" id="demoStats"><div class="small muted">…</div></div><div class="card" id="demoLoad"><div class="small muted">…</div></div><div class="card" id="demoBox"><div class="small muted">…</div></div>
  </section>
  <section class="stab" data-tab="system">
  <h2>Generelt</h2><div class="card settings-rows"><div class="srow"><b>${L("Afstand")}</b><div class="row" style="align-items:center;gap:var(--sp-2)"><div class="tabs seg" id="spSeg">${[["0.65", L("Tæt")], ["0.8", L("Normal")], ["1", L("Luftig")]].map(([v, n]) => `<a href="#" data-sp="${v}">${n}</a>`).join("")}</div><span class="small muted">${L("Luften mellem kort, rækker og overskrifter i hele appen")}</span></div></div><div class="srow"><b>Sprog · Language</b><div><label class="f" style="max-width:20rem">Sprog for appen, labels og PDF'er<select id="lang"><option value="en" ${LANG === "en" ? "selected" : ""}>English</option><option value="da" ${LANG === "da" ? "selected" : ""}>Dansk</option></select></label></div></div><div class="srow"><b>Log</b><div class="small"><a class="btn sm" href="#/log">📋 Se log</a> <span class="muted">Hvad Part-DB, butikkerne, printerne, Brother og stregkode-opslag gjorde – og hvorfor noget ikke blev fundet.</span></div></div><div class="srow"><b>Sikkerhedskopi</b><div><a class="btn" href="/api/export">⬇️ Hent alle data (JSON)</a> <span class="small muted">Billeder ligger i containerens /data-volume.</span></div></div></div>
  <h2>Rapporter</h2><div class="card" id="repCard"><div class="small muted">…</div></div>
  <h2>Opdatering</h2><div class="card" id="ptCard"><div class="small muted">…</div></div>
  <h2>Server og version</h2><div class="grid2 sysgrid"><div id="sysCards"><div class="card small muted">…</div></div><div class="card small about"><div class="row" style="gap:.8rem;align-items:center;margin-bottom:.4rem"><img src="/static/logo.svg?v=${encodeURIComponent(CODE_SHA)}" alt="KOCH Spool Tracker" style="height:2.6rem"><div>Forbrug, indkøb og placering af dine ruller</div></div>
    <dl class="kv"><dt>Version</dt><dd>${esc(VERSION.short || "")} (build ${esc(VERSION.build || "")}) ${esc(VERSION.date || "")}</dd><dt>Status</dt><dd>${VERSION.update ? L`ny version ${esc(VERSION.latest)} klar` : VERSION.building ? L`ny ændring ${esc(VERSION.pending)} bygges` : VERSION.checked ? L("nyeste") : "–"}</dd><dt>Katalog</dt><dd>${VERSION.catalog ? VERSION.catalog.count.toLocaleString(LOCALE) + L(" filamenter · ") + esc(VERSION.catalog.built) : ""} – <a href="https://github.com/OpenPrintTag/openprinttag-database" target="_blank" rel="noopener">OpenPrintTag-databasen</a></dd>
    <dt>Lavet af</dt><dd><a href="https://www.linkedin.com/in/henrikjkoch/" target="_blank" rel="noopener">KOCH Engineering, Henrik J. Koch, Denmark</a></dd></dl></div></div>
  ${VERSION.demo ? "" : L`<h2>Fejlsøgning (udvikler)</h2><div class="card" id="devCard"><div class="small muted">…</div></div>`}
  </section>`;
  // developer links: what the printers and Prusa Connect answer, raw and read-only – e.g. to see whether new firmware
  // sends what the NFC reader read from the spool (not in the demo)
  if (!VERSION.demo) printers().then((ps) => {
    const el = $("#devCard"); if (!el) return;
    const a = (href, t) => `<a href="${href}" target="_blank" rel="noopener">${t} ↗</a>`;
    el.innerHTML = `<div class="small muted" style="margin-bottom:var(--sp-2)">${L("Rå svar, kun læsning. Står der material_name, color eller uuid, sender printeren NFC-data.")}</div>
      <div class="devlinks">${ps.filter((p) => p.link_url).map((p) => a(`/api/diag/link/probe?id=${p.id}`, `PrusaLink – ${esc(p.name)}`)).join("")}${a("/api/diag/connect", "Prusa Connect")}${a("/api/diag/connect/get?path=/slicer/v2/printers", L("Prusa Connect – printerliste (NFC)"))}</div>`;
  }).catch(() => {});
  // install new versions at once: the app asks Portainer to pull and redeploy (polling every 5 min stays as fallback)
  const ptShow = async (msg) => {
    const p = await api("/api/portainer").catch(() => null), el = $("#ptCard"); if (!p || !el) return;
    el.innerHTML = L`<p class="small muted" style="margin-top:0">Portainer henter selv nye versioner hvert 5. minut. Med adressen og en adgangsnøgle beder appen Portainer installere med det samme, når en ny version er klar – også når du trykker F5.</p>
      <form id="ptForm" class="form"><label class="f full">Portainers adresse<input name="url" value="${esc(p.url)}" placeholder="${esc(L("tom = appen finder selv Portainer på din Pi (anbefalet)"))}" autocomplete="off"></label>
      <label class="f">Stakkens navn<input name="stack" value="${esc(p.stack)}" placeholder="fx koch-spool"></label>
      <label class="f full">Adgangsnøgle (Access token)<input name="token" type="password" autocomplete="new-password" data-lpignore="true" data-1p-ignore placeholder="${p.token_set ? L("gemt – skriv en ny for at skifte") : "ptr_…"}"></label>
      <label class="row small full"><input type="checkbox" name="auto" ${p.auto ? "checked" : ""}> Installer straks, når en ny version er klar</label>
      <div class="row full"><button class="pri">Gem og test</button>${p.token_set && !p.from_env ? L`<button type="button" class="del" id="ptClr">Fjern nøglen</button>` : ""}${VERSION.update && p.token_set ? L`<button type="button" id="ptNow">⬇️ Installer ${esc(VERSION.latest)} nu</button>` : ""}</div></form>
      <div id="ptMsg" class="small" style="margin-top:var(--sp-2)">${msg || ""}</div>
      <details class="small muted" style="margin-top:var(--sp-2)"><summary>Sådan får du en adgangsnøgle</summary><ol style="margin:.3rem 0 0 1.1rem;padding:0">
        <li>Åbn Portainer → klik på dit brugernavn øverst til højre → <b>My account</b>.</li>
        <li>Under <b>Access tokens</b>: <b>Add access token</b>, skriv fx "KOCH Spool", tryk <b>Add access token</b>.</li>
        <li>Kopiér nøglen (ptr_…) – den vises kun én gang – og sæt den ind her.</li></ol></details>`;
    $("#ptForm").onsubmit = async (e) => {
      e.preventDefault(); const f = e.target;
      const b = { url: f.url.value, stack: f.stack.value, auto: f.auto.checked, test: true }; if (f.token.value) b.token = f.token.value;
      try { const r = await put("/api/portainer", b); ptShow(`<span class="pill ok">${L("Forbundet")}</span> ${L`stakken ${esc(r.test.stack)} er fundet`} · ${esc(r.url)}`); }
      catch (err) { ptShow(`<div class="issue warn">${esc(LS(err.message))}</div>`); }
    };
    if ($("#ptClr")) $("#ptClr").onclick = async () => { await put("/api/portainer", { clear_token: true }); ptShow(); };
    if ($("#ptNow")) $("#ptNow").onclick = async () => { try { await post("/api/update/install", {}); ptShow(L`<span class="pill ok">Sendt</span> Portainer installerer nu – siden genindlæser selv om et øjeblik.`); } catch (err) { ptShow(`<div class="issue warn">${esc(err.message)}</div>`); } };
  };
  ptShow();
  // demo: your real app with your filaments, read-only, on its own address – no password
  const demoShow = async (msg) => {
    const d = await api("/api/demo").catch(() => null), el = $("#demoBox"); if (!d || !el) return;
    if (d.on && !d.host) msg = msg || `<div class="issue warn">${L("Demoen er slået til, men har ingen adresse – skriv demo-adressen og tryk Gem.")}</div>`;
    el.innerHTML = `<p class="small muted" style="margin-top:0">${L("Vis andre, hvad appen kan – med dine egne filamenter, ruller og placeringer, som de er lige nu. Uden adgangskode, kun visning: intet kan ændres, og priser, værdier, noter, udlån, nøgler, indstillinger og printeradresser vises ikke.")}</p>
      <form id="demoForm">
        <div class="dsec"><h4>${L("Adresse og adgang")}</h4>
          <div class="form"><label class="f">${L("Demo-adresse")}<input name="host" value="${esc(d.host || (d.seen || []).map((x) => x.host).find((h) => /^demo\./.test(h)) || "")}" placeholder="${esc(L("skriv adressen, fx demo.ditdomæne.dk"))}" autocomplete="off" ${d.from_env ? "disabled" : ""}></label>
          <label class="f">${L("Plads til ad gangen")}<input name="max" type="number" min="1" max="100" value="${esc(d.max)}"></label></div>
          <div class="small muted" style="margin-top:var(--sp-1)">${L("Resten står i kø. Sæt fx 1 og åbn demoen i to vinduer for at se køen.")} <a href="/api/demo/queue-preview?pos=3" target="_blank" rel="noopener">${L("Se køsiden ↗")}</a></div>
          <label class="row small" style="margin-top:var(--sp-2)"><input type="checkbox" name="on" ${d.on ? "checked" : ""}> ${L("Demoen er slået til")}</label>
          <div class="row" style="margin-top:var(--sp-2)">${d.on && d.url ? `<a class="btn" href="${esc(d.url)}" target="_blank" rel="noopener">${L("Åbn demoen ↗")}</a><button type="button" id="demoCopy">${L("📋 Kopiér link")}</button>` : ""}</div>
          ${d.seen && d.seen.length ? `<div class="small muted" style="margin-top:var(--sp-1)">${L("Appen er kaldt på:")} ${d.seen.map((x) => `<b class="${x.host === d.host ? "ok" : ""}">${esc(x.host)}</b> <span>(${x.ago < 60 ? L("lige nu") : L`${Math.round(x.ago / 60)} min siden`})</span>`).join(" · ")}${d.host && !d.seen.some((x) => x.host === d.host) ? ` – <span class="warn">${L`${esc(d.host)} er ikke set endnu: tjek ruten i Cloudflare, og at "HTTP Host Header" er tom`}</span>` : ""}</div>` : ""}</div>
        ${d.partdb_ready ? `<div class="dsec"><h4>${L("Part-DB i demoen")}</h4><div class="form"><label class="f full">${L("Kategori")}<select name="pcat"><option value="">${L("Vises ikke")}</option>${d.partdb_cat ? `<option value="${esc(d.partdb_cat)}" selected>${esc(d.partdb_cat_name || L`Kategori ${d.partdb_cat}`)}</option>` : ""}</select><span class="small muted">${L("Højst 5 filamenter fra den valgte kategori – kun navn, mærke, materiale og katalogbillede, og de kan ikke importeres.")}</span></label></div></div>` : ""}
        <div class="dsec row" style="align-items:center"><button class="pri">${L("Gem")}</button><span class="small">${msg || ""}</span></div>
      </form>
      <div class="dsec">      <details class="small muted"><summary>${L("Sådan sætter du demo-adressen op i Cloudflare")}</summary><ol style="margin:.3rem 0 0 1.1rem;padding:0">
        <li>${L("Cloudflare → Zero Trust → Networks → Tunnels → din tunnel → Public hostnames → Add a public hostname.")}</li>
        <li>${L("Subdomain: demo, Domain: dit domæne, Service: samme adresse som appens egen adresse bruger (fx http://koch-spool:8000).")}</li>
        <li>${L("Beskyt Pi'en (valgfrit – appen har sit eget loft): Cloudflare → dit domæne → Security → Security rules → Create rule → Rate limiting rules: URI Path starts with /api/, samme IP, 100 requests per 10 seconds, Block (korteste varighed). På Free-planen kan reglen ikke vælge Hostname, så den gælder alle adresser under domænet.")}</li>
        <li>${L("Skriv demo-adressen (fx demo.ditdomæne.dk) her, sæt flueben og tryk Gem.")}</li></ol></details></div>`;
    $("#demoForm").onsubmit = async (e) => { e.preventDefault(); const f = e.target;
      try { const r = await put("/api/demo", { on: f.on.checked, ...(d.from_env ? {} : { host: f.host.value }), ...(f.pcat ? { partdb_cat: f.pcat.value, partdb_cat_name: !f.pcat.value ? "" : f.pcat.dataset.loaded ? f.pcat.selectedOptions[0].textContent : (String(f.pcat.value) === String(d.partdb_cat) ? d.partdb_cat_name || "" : "") } : {}), max: +f.max.value || 10 }); demoShow(r.on && r.url ? `<span class="pill ok">${L("Slået til")}</span> ${esc(r.url)}` : `<span class="pill">${L("Slået fra")}</span>`); }
      catch (err) { demoShow(`<div class="issue warn">${esc(LS(err.message))}</div>`); } };
    if ($("#demoCopy")) $("#demoCopy").onclick = () => copyText(d.url);
    const pc = $("#demoForm [name=pcat]");
    if (pc) api("/api/import/partdb/categories").then((r) => {
      pc.dataset.loaded = "1";
      pc.innerHTML = `<option value="">${L("Vises ikke")}</option>` + (r.items || []).map((k) => `<option value="${esc(k.id)}" ${String(k.id) === String(d.partdb_cat) ? "selected" : ""}>${esc(k.path)}</option>`).join("");
    }).catch((e) => {          // Part-DB could not be reached: say so instead of leaving a bare number
      pc.insertAdjacentHTML("afterend", `<span class="small" style="color:#b91c1c;display:block">${esc(L("Part-DB kunne ikke nås:"))} ${esc(LS(e.message))}</span>`);
    });
  };
  demoShow();
  // who looks at the demo: now, per period, countries (from Cloudflare) and a log – no IP addresses are kept
  let cname = (cc) => cc; try { const dn = new Intl.DisplayNames([LOCALE], { type: "region" }); cname = (cc) => (/^[A-Z]{2}$/.test(cc) ? dn.of(cc) : L("Ukendt land")); } catch {}
  const statsShow = async () => {
    const el = $("#demoStats"); if (!el || !document.body.contains(el)) return clearInterval(statsT);
    const st = await api("/api/demo/stats").catch(() => null); if (!st) return;
    const cc = (c) => `<span class="cc">${/^[A-Z]{2}$/.test(c) ? c : "?"}</span>`;        // a country code badge – emoji flags show as plain letters on Windows
    const tile = (n, t) => `<div class="dstile"><b>${n}</b><span class="small muted">${t}</span></div>`;
    const days = Array.from({ length: 30 }, (_, i) => { const t = new Date(Date.now() - (29 - i) * 864e5);
      const k = `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, "0")}-${String(t.getDate()).padStart(2, "0")}`;
      return { k, t, n: (st.days.find((d) => d.day === k) || {}).n || 0 }; });
    const maxd = Math.max(1, ...days.map((d) => d.n)), dfmt = (t) => t.toLocaleDateString(LOCALE, { day: "numeric", month: "short" });
    const mini = (title, list, label) => `<div><div class="small muted dsh">${title}</div>${list.length ? `<table class="dsmini">${list.map((x) => `<tr><td>${label(x)}</td><td class="num">${x.n}</td></tr>`).join("")}</table>` : `<div class="small muted">–</div>`}</div>`;
    const wasOpen = !!$("details", el)?.open, showBots = !!$("#dlBots", el)?.checked;   // keep the log open (and robots shown) over the 30 s refresh
    el.innerHTML = `<div class="row sp"><h3 class="chead" style="margin:0">${L("Besøg på demoen")}</h3><span class="row small" style="gap:var(--sp-1)"><span class="pill ${st.now.inside ? "ok" : ""}">${L`${st.now.inside} kigger nu`}</span><span class="pill ${st.now.waiting ? "warn" : ""}">${L`${st.now.waiting} i kø`}</span><span class="muted">${L`plads til ${st.now.max} ad gangen`}</span></span></div>
      <div class="dsgrid">
        <div>
          <div class="dstiles">${tile(st.visitors.today, L("i dag"))}${tile(st.visitors.week, L("7 dage"))}${tile(st.visitors.month, L("30 dage"))}${tile(st.visitors.all, L("i alt"))}</div>
          <div class="small muted dsh" style="margin-top:var(--sp-3)">${L("Besøgende pr. dag – de sidste 30 dage")}</div>
          <div class="dschart">${days.map((d) => `<div class="dscol" title="${esc(dfmt(d.t))}: ${d.n}"><span class="dsv">${d.n || ""}</span><i class="${d.n ? "" : "z"}" style="height:${d.n ? Math.max(12, Math.round(100 * d.n / maxd)) : 3}%"></i></div>`).join("")}</div>
          <div class="dsaxis small muted"><span>${esc(dfmt(days[0].t))}</span><span>${esc(dfmt(days[15].t))}</span><span>${L("i dag")}</span></div>
        </div>
        ${mini(L("Lande – 30 dage"), st.countries, (c) => `${cc(c.country)} ${esc(cname(c.country))}`)}
        ${mini(L("Byer – 30 dage"), st.cities || [], (c) => `${cc(c.country)} ${esc(c.city)}<span class="muted">, ${esc(cname(c.country))}</span>`)}
      </div>
      ${st.visitors.robots ? `<div class="small muted" style="margin-top:var(--sp-2)">${L`🤖 Link-robotter de sidste 30 dage: ${st.visitors.robots} – fx Facebook, der henter preview-billedet. De tælles ikke med som besøgende og frigiver deres plads efter få sekunder.`}</div>` : ""}
      ${st.log.length ? (() => {
        // newest first by arrival time, one heading per day (local time), robots hidden unless asked for
        const lg = st.log.slice().sort((x, y) => y.first - x.first), nb = lg.filter((v) => v.bot).length;
        const dk = (t) => { const d = new Date(t * 1000), t0 = new Date(); t0.setHours(0, 0, 0, 0); const n = Math.round((t0 - new Date(d).setHours(0, 0, 0, 0)) / 864e5);
          return n === 0 ? L("I dag") : n === 1 ? L("I går") : d.toLocaleDateString(LOCALE, { weekday: "short", day: "numeric", month: "short" }); };
        let last = "";
        const rowsH = lg.map((v) => { const h = dk(v.first), head = h !== last ? `<tr class="dlday"><th colspan="4">${esc(h)}</th></tr>` : ""; last = h;
          return head + `<tr${v.bot ? ' class="dlbot"' : ""}><td class="num">${new Date(v.first * 1000).toLocaleTimeString(LOCALE, { hour: "2-digit", minute: "2-digit" })}</td>
            <td class="dlplace" title="${esc((v.city ? v.city + ", " : "") + cname(v.country))}">${cc(v.country)} ${v.city ? esc(v.city) : `<span class="muted">${esc(cname(v.country))}</span>`}${v.bot ? ` <span class="pill" title="${esc(L("Link-robot"))}">🤖</span>` : ""}${v.live && !v.bot ? ` <span class="pill ok">${L("nu")}</span>` : ""}</td>
            <td class="num">${v.minutes} min</td><td class="num muted">${v.pages} · ${v.hits}</td></tr>`; }).join("");
        return `<details class="small" style="margin-top:var(--sp-3)"><summary>${L`Besøgslog (seneste ${st.log.length})`}</summary>
          ${nb ? `<label class="row small" style="margin-top:var(--sp-1)"><input type="checkbox" id="dlBots"> ${L`Vis link-robotter (${nb})`}</label>` : ""}
          <table class="dslog hidebots"><tr><th>${L("Tid")}</th><th>${L("Sted")}</th><th class="num">${L("Tid inde")}</th><th class="num" title="${esc(L("Sider · klik"))}">${L("Sider")}<br>${L("klik")}</th></tr>${rowsH}</table></details>`;
      })() : ""}
      ${st.log.length && st.log.every((v) => v.country === "??") ? `<div class="issue warn small" style="margin-top:var(--sp-2)">${L("Cloudflare sender ikke landet med endnu. Slå det til: Cloudflare → dit domæne → Network → IP Geolocation: On (eller Rules → Settings → Managed Transforms → Add visitor location headers). Nye besøg får derefter et land.")}</div>` : ""}
      ${st.log.some((v) => v.country !== "??") && !st.log.some((v) => v.city) ? `<div class="issue small" style="margin-top:var(--sp-2)">${L("Vil du også se byen? Slå det til: Cloudflare → dit domæne → Rules → Settings → Managed Transforms → Add visitor location headers. Nye besøg får derefter en by.")}</div>` : ""}
      <div class="small muted" style="margin-top:var(--sp-2)">${L("Land og by kommer fra Cloudflare. Der gemmes ingen IP-adresser – kun en tilfældig besøgs-id pr. dag.")}</div>`;
    const dt0 = $("details", el), cb = $("#dlBots", el), tb = $(".dslog", el);
    if (dt0) dt0.open = wasOpen;
    if (cb && tb) { cb.checked = showBots; tb.classList.toggle("hidebots", !showBots); cb.onchange = () => tb.classList.toggle("hidebots", !cb.checked); }
  };
  statsShow(); const statsT = setInterval(statsShow, 30000);
  // one day hour by hour: how many were inside at once, the cap, and when people had to wait
  const loadShow = async (day) => {
    const el = $("#demoLoad"); if (!el) return;
    const r = await api(`/api/demo/load?day=${encodeURIComponent(day || "")}`).catch(() => null); if (!r) return;
    const top = Math.max(r.cap, ...r.hours.map((h) => h.inside + h.waiting), 1) * 1.12;
    const dfmt = (d) => new Date(d + "T12:00").toLocaleDateString(LOCALE, { weekday: "short", day: "numeric", month: "short" });
    const tm = (t) => new Date(t * 1000).toLocaleTimeString(LOCALE, { hour: "2-digit", minute: "2-digit" });
    const capPct = 100 * r.cap / top;
    el.innerHTML = `<div class="row sp"><h3 class="chead" style="margin:0">${L("Belastning time for time")}</h3>
        <select id="dlDay" style="width:auto">${r.days.map((d) => `<option value="${d}" ${d === r.day ? "selected" : ""}>${esc(dfmt(d))}</option>`).join("")}</select></div>
      <div class="small muted dsh" style="margin-top:var(--sp-2)">${L`Flest inde på samme tid – stregen er loftet (${r.cap} pladser), rødt betyder at nogen stod i kø`}</div>
      <div class="dlchart"><div class="dlcap" style="bottom:${capPct}%"><span>${L`loft ${r.cap}`}</span></div>
        ${r.hours.map((h) => { const hi = h.inside ? Math.max(6, 100 * h.inside / top) : 2, hq = h.waiting ? 100 * h.waiting / top : 0;
          return `<div class="dscol" style="--h:${hi + hq}%" title="${String(h.h).padStart(2, "0")}:00–${String(h.h + 1).padStart(2, "0")}:00 · ${h.inside} ${L("inde")}${h.waiting ? ` · ${h.waiting} ${L("i kø")}` : ""}"><span class="dsv">${h.waiting ? `<b class="bad">+${h.waiting}</b>` : (h.inside || "")}</span>${h.waiting ? `<i class="q" style="height:${hq}%"></i>` : ""}<i class="${h.inside ? (h.inside >= h.cap ? "full" : "") : "z"}" style="height:${hi}%"></i></div>`; }).join("")}</div>
      <div class="dsaxis small muted"><span>00</span><span>06</span><span>12</span><span>18</span><span>24</span></div>
      <div class="small muted dsh" style="margin-top:var(--sp-3)">${L("Dage hvor loftet blev ramt – de sidste 30 dage")}</div>
      ${r.hit.length ? `<table class="dsmini">${r.hit.map((x) => `<tr class="dlrow" data-day="${x.day}"><td>${esc(dfmt(x.day))}</td><td class="muted">${tm(x.first)}–${tm(x.last + 600)}</td><td>${x.waiting ? L`op til ${x.waiting} i kø` : L("fuldt, ingen kø")}</td></tr>`).join("")}</table>
        <div class="issue small" style="margin-top:var(--sp-2)">${L("Står folk tit i kø, kan du hæve Plads til ad gangen herunder – hold øje med Pi'ens CPU nederst på siden, når du gør det.")}</div>`
        : `<div class="small ok">${L("Loftet er ikke blevet ramt – der har altid været plads.")}</div>`}`;
    $("#dlDay").onchange = (e) => loadShow(e.target.value);
    $$("#demoLoad .dlrow").forEach((tr) => (tr.onclick = () => loadShow(tr.dataset.day)));
  };
  loadShow();
  sharingSetup($("#shareSetup"));
  reportsCard($("#repCard"));
  const spNow = () => { try { return localStorage.getItem("space") || "0.8"; } catch { return "0.8"; } };
  const spMark = () => $$("#spSeg a").forEach((a) => a.classList.toggle("on", a.dataset.sp === spNow()));
  $$("#spSeg a").forEach((a) => (a.onclick = (e) => { e.preventDefault(); try { localStorage.setItem("space", a.dataset.sp); } catch {} document.documentElement.style.setProperty("--space", a.dataset.sp); spMark(); }));
  spMark();
  const showTab = (k) => {
    $$(".stab").forEach((x) => (x.hidden = x.dataset.tab !== k));
    $$("[data-stab]").forEach((b) => b.classList.toggle("on", b.dataset.stab === k));
    try { localStorage.setItem("settingsTab", k); } catch {}
    history.replaceState(null, "", "#/settings?tab=" + k);
  };
  $$("[data-stab]").forEach((b) => (b.onclick = () => showTab(b.dataset.stab)));
  showTab(tab);
  api("/api/system").then((x) => { if ($("#sysCards")) $("#sysCards").outerHTML = serverCard(x) || ""; }).catch(() => { if ($("#sysCards")) $("#sysCards").innerHTML = ""; });
  $("#comOn").onchange = (e) => run(() => put("/api/community/setting", { on: e.target.checked }), L("Gemt"));
  const mcpDraw = (m) => {
    $("#mcpBox").innerHTML = m.on
      ? L`<div>Spørg din egen AI (fx Claude) om lageret: tilføj denne adresse som <i>connector</i>. Kun læsning – AI'en kan ikke ændre noget.</div>
        <div class="row" style="margin-top:var(--sp-1)"><code id="mcpUrl" class="mcpurl" title="${esc(L("Tryk for at vise hele adressen"))}">${esc(m.url.replace(/\/mcp\/.*/, "/mcp/") + "••••••••")}</code><button class="sm" id="mcpCopy">📋 Kopiér</button><button class="sm" id="mcpNew">Ny adresse</button><button class="sm del" id="mcpOff">Slå fra</button></div>
        <div style="margin-top:var(--sp-1)">Adressen er en nøgle – del den ikke. "Ny adresse" eller "Slå fra" stopper den gamle med det samme.</div>`
      : L`<div>Lad din egen AI (fx Claude) læse dit lager, dine printere og hvad der virkede – via MCP.</div><button class="sm" id="mcpOn" style="margin-top:var(--sp-1)">Slå til</button>`;
    const set = async (on) => mcpDraw(await run(() => put("/api/mcp", { on })));
    if ($("#mcpOn")) $("#mcpOn").onclick = () => set(true);
    if ($("#mcpCopy")) $("#mcpCopy").onclick = () => copyText(m.url);
    // the key is hidden until asked for – screenshots of the settings page don't give it away – and wraps when shown
    if ($("#mcpUrl")) $("#mcpUrl").onclick = (e) => { const c = e.currentTarget; c.classList.toggle("shown"); c.textContent = c.classList.contains("shown") ? m.url : m.url.replace(/\/mcp\/.*/, "/mcp/") + "••••••••"; };
    if ($("#mcpNew")) $("#mcpNew").onclick = () => set(true);
    if ($("#mcpOff")) $("#mcpOff").onclick = () => set(false);
  };
  api("/api/mcp").then(mcpDraw).catch(() => {});
  const usd = (v) => v < 0.001 ? "< $0,001".replace(",", LANG === "da" ? "," : ".") : "$" + v.toLocaleString(LOCALE, { maximumFractionDigits: v < 0.01 ? 4 : 3 });
  const aiOpt = (m, sel, def) => `<option value="${esc(m.id)}" ${m.id === sel ? "selected" : ""}>${esc(m.name)}${m.tier === "cheap" ? L(" – billig") : m.tier === "best" ? L(" – nyeste") : ""} · ≈ ${usd(m.cost)}${m.id === def ? L(" (standard)") : ""}</option>`;
  const cash = (v) => "$" + (+v || 0).toLocaleString(LOCALE, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  // OpenRouter: the credit first (big, with the top-up button), then the two keys in the same layout
  const orDraw = (a, c) => {
    const el = $("#orBox"); if (!el) return;
    c = c || {}; const k = c.key || {}, acc = c.account;
    const keyRow = (id, label, help, set, fromEnv, ph) => `<div class="orkey"><div><b>${label}</b><div class="small muted">${help}</div></div>
      <input type="password" id="${id}" autocomplete="new-password" spellcheck="false" data-lpignore="true" data-1p-ignore placeholder="${esc(set ? (fromEnv ? L("sat i Portainer") : L("•••••••• gemt")) : ph)}" title="${esc(set ? L("Skriv en ny nøgle for at skifte") : "")}">
      <span class="orbtns"><button type="button" class="sm" id="${id}Save">${L("Gem")}</button>${set && !fromEnv ? `<button type="button" class="sm del" id="${id}Del">${L("Fjern")}</button>` : ""}</span></div>`;
    el.innerHTML = `<div class="orcredit">
        <div class="ortile">${acc ? `<div class="small muted">${L("Kredit tilbage")}</div><div class="orbig${acc.left < 1 ? " low" : ""}">${cash(acc.left)}</div><div class="small muted">${L`af ${cash(acc.credits)} på kontoen`}</div>`
          : `<div class="small muted">${L("Kredit tilbage")}</div><div class="orbig muted">–</div><div class="small muted">${c.account_error ? esc(LS(c.account_error)) : a.key_set ? L("kræver en management key – se nedenfor") : L("sæt en nøgle ind nedenfor")}</div>`}</div>
        <div class="oruse small">${c.key ? `<div>${L`Brugt af KOCH Spool: ${cash(k.usage)} i alt · ${cash(k.usage_daily)} i dag`}</div>${k.limit_remaining != null ? `<div class="muted">${L`Grænse på nøglen: ${cash(k.limit_remaining)} tilbage`}</div>` : ""}` : c.key_error ? `<div class="warn">${esc(c.key_error)}</div>` : ""}
          <a class="btn pri sm" href="https://openrouter.ai/settings/credits" target="_blank" rel="noopener">${L("Fyld kredit på ↗")}</a></div></div>
      <div class="orkeys">${keyRow("aiKey", L("API key"), `${L("til AI-opslag")} · <a href="https://openrouter.ai/settings/keys" target="_blank" rel="noopener">${L("lav en ↗")}</a>`, a.key_set, a.key_from_env, "sk-or-v1-…")}
        ${keyRow("aiMgmt", L("Management key"), `${L("valgfri – viser kreditten")} · <a href="https://openrouter.ai/settings/management-keys" target="_blank" rel="noopener">${L("lav en ↗")}</a>`, a.mgmt_set, false, "sk-or-v1-…")}</div>
      <div class="small muted">${L("En almindelig nøgle kan kun se sit eget forbrug. Kreditten på hele kontoen – som Part-DB og andre også bruger af – kræver en management key.")}</div>
      <div class="small muted">${L("Nøglerne bliver på serveren: de vises aldrig igen og kommer ikke med i backup.")}</div>`;
    const save = async (b, msg) => { await run(() => put("/api/ai", b), msg); load(true); };
    $("#aiKeySave").onclick = () => { const v = $("#aiKey").value.trim(); if (v) save({ key: v }, L("Nøgle gemt")); };
    if ($("#aiKeyDel")) $("#aiKeyDel").onclick = async () => { if (await confirmDlg(L("Fjern OpenRouter-nøglen?"))) save({ clear_key: true }, L("Fjernet")); };
    $("#aiMgmtSave").onclick = () => { const v = $("#aiMgmt").value.trim(); if (v) save({ mgmt_key: v }, L("Nøgle gemt")); };
    if ($("#aiMgmtDel")) $("#aiMgmtDel").onclick = () => save({ clear_mgmt: true }, L("Fjernet"));
  };
  const aiDraw = (a) => {
    const known = [...a.recommended, ...a.all].some((m) => m.id === a.model);
    const sel = (id, cur, def) => `<select id="${id}">${[...a.recommended, ...a.all].some((m) => m.id === cur) ? "" : `<option selected>${esc(cur)}</option>`}
        ${a.recommended.length ? `<optgroup label="${esc(L("Anbefalet"))}">${a.recommended.map((m) => aiOpt(m, cur, def)).join("")}</optgroup>` : ""}
        ${a.all.length ? `<optgroup label="${esc(L`Alle modeller (${a.all.length})`)}">${a.all.map((m) => aiOpt(m, cur, def)).join("")}</optgroup>` : ""}</select>`;
    $("#aiBox").innerHTML = `<div class="small muted" style="margin-bottom:.5rem">${L("Udfylder et filament ud fra en produktside, en EAN eller et navn – under Ret filament → 🔎 Hent oplysninger. Du ser kilden til hvert forslag og vælger selv.")}</div>
      <div class="grid2 aimodels"><label class="f">${L("Opslag med link (læser siden)")}${sel("aiModel", a.model, a.default)}</label>
        <label class="f">${L("Websøgning (EAN eller navn)")}${sel("aiModelWeb", a.model_web, a.default_web)}</label></div>
      <div class="small muted" style="margin-top:var(--sp-1)">${a.recommended.length ? L`Websøgning skal skelne mellem lignende produkter og bruger derfor en stærkere model. Pris pr. opslag ved ca. ${a.est_tokens[0].toLocaleString(LOCALE)} tokens ind og ${a.est_tokens[1].toLocaleString(LOCALE)} ud; websøgning koster ca. $0,005–0,02 ekstra.` : L("Modellisten kunne ikke hentes fra OpenRouter lige nu.")}</div>`;
    // favourite shops: searched on every look-up (only their pages), listed first in "Found at"
    $("#aiBox").insertAdjacentHTML("beforeend", `<div class="favbox" style="margin-top:var(--sp-3)"><b>${L("Foretrukne butikker")}</b>
      <div class="small muted" style="margin:.1rem 0 .4rem">${L("Søges altid med, når AI'en slår et filament op – og står øverst i Fundet hos")}</div>
      <div class="favshops" id="favList"></div>
      <form class="row" id="favAdd" style="margin-top:var(--sp-2);flex-wrap:nowrap"><input id="favIn" aria-label="${esc(L("Butikkens adresse"))}" style="max-width:18rem"><button class="sm">${L("+ Tilføj butik")}</button></form>
      <div class="small muted" style="margin-top:.2rem">${L("Skriv butikkens adresse, fx prusa3d.com")}</div></div>`);
    let favs = a.fav_shops || [];
    const favDraw = () => {
      const rd = (a.read_shops || []).map((d) => `<span class="chip" title="${esc(L("Står under Butikker herunder – appen læser den, så den søges også altid med"))}">★ ${esc(d)} <span class="muted small">${L("fra Butikker")}</span></span>`).join("");
      $("#favList").innerHTML = favs.length || rd ? favs.map((d, i) => `<span class="chip">★ ${esc(d)}<button type="button" data-fdel="${i}" title="${esc(L("Fjern"))}" aria-label="${esc(L("Fjern"))}">✕</button></span>`).join("") + rd
        : `<span class="small muted">${L("Ingen endnu")}</span>`;
      $$("[data-fdel]").forEach((b) => (b.onclick = async () => { const r = await run(() => put("/api/ai", { fav_shops: favs.filter((_, j) => j !== +b.dataset.fdel) }), L("Gemt")); if (r) { favs = r.fav_shops; favDraw(); } }));
    };
    favDraw();
    $("#favAdd").onsubmit = async (e) => { e.preventDefault(); const v = $("#favIn").value.trim(); if (!v) return;
      const r = await run(() => put("/api/ai", { fav_shops: [...favs, v] }), L("Gemt")); if (r) { favs = r.fav_shops; $("#favIn").value = ""; favDraw(); } };
    api("/api/ai/stats").then((st) => {
      if (!st.items.length || !$("#aiBox")) return;
      const pct = (v) => v == null ? "–" : v + " %";
      $("#aiBox").insertAdjacentHTML("beforeend", `<details class="aistats" style="margin-top:var(--sp-2)"><summary>${L`Træfsikkerhed pr. model (${st.items.reduce((a, r) => a + r.n, 0)} opslag)`}</summary>
        <table class="aitab"><tr><th>${L("Model")}</th><th>${L("Slags")}</th><th>${L("Opslag")}</th><th>${L("Fejl")}</th><th title="${esc(L("Andel af forslagene, du tog i brug med Brug valgte"))}">${L("Taget i brug")}</th><th>${L("EAN-advarsler")}</th><th>${L("Pris i alt")}</th><th>${L("Tid")}</th></tr>
        ${st.items.map((r) => `<tr><td>${esc(r.model)}</td><td>${r.how === "web" ? L("websøgning") : L("link")}</td><td>${r.n}</td><td>${r.errors || 0}</td><td>${pct(r.taken_pct)}${r.rated ? ` <span class="muted">(${r.used}/${r.offered_rated})</span>` : ""}</td><td>${r.warned || 0}</td><td>${r.cost != null ? usd(r.cost) : "–"}</td><td>${r.secs != null ? Math.round(r.secs) + " s" : "–"}</td></tr>`).join("")}</table>
        <div class="small muted" style="margin-top:var(--sp-1)">${L("Taget i brug = hvor mange af forslagene du valgte med Brug valgte. Bruges til at vælge modeller ud fra erfaring.")}</div></details>`);
    }).catch(() => {});
    $("#aiModel").onchange = async (e) => { await run(() => put("/api/ai", { model: e.target.value }), L("Gemt")); };
    $("#aiModelWeb").onchange = async (e) => { await run(() => put("/api/ai", { model_web: e.target.value }), L("Gemt")); };
  };
  const load = async (fresh) => {
    const a = await api("/api/ai").catch(() => null); if (!a) return;
    orDraw(a, null); aiDraw(a);
    if (a.key_set || a.mgmt_set) orDraw(a, await api("/api/ai/credit" + (fresh ? "?fresh=1" : "")).catch(() => ({})));
  };
  load();

  const shopRead = async (url) => {
    $("#shopInfo").textContent = L("Læser … (første gang op til nogle minutter)");
    const r = await run(() => post("/api/shops/refresh", url ? { url } : {}));
    if (r) toast(L`${r.new} nye filamenter · ${r.count} i alt`);
    if (r && r.errors && r.errors.length) toast(L("Kunne ikke læse: ") + r.errors.join("; "), true);
    VERSION = await api("/api/version"); shopDraw();
  };
  const shopDraw = async () => { const r = await api("/api/shops"); $("#shopUrls").value = r.urls;
    $("#shopInfo").textContent = r.built ? L`${r.count} filamenter gemt` : L("Ikke læst endnu");
    $("#shopList").innerHTML = r.sources.map((x) => L`<div class="shoprow"><div class="row" style="gap:.4rem;flex-wrap:nowrap"><span class="grow" style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(x.url.replace(/^https:\/\//, ""))}</span>
      <button class="sm" data-sread="${esc(x.url)}">Genlæs</button>${x.learned ? `<button class="sm del" data-sforget="${esc(x.url)}" title="${L("Glem")}">✕</button>` : ""}</div>
      <div class="muted">${x.read ? L`${x.stored} gemt · læst ${esc(x.read)}${x.new ? L` · ${x.new} nye` : ""}` : L("ikke læst")}</div>${x.error ? `<div class="shoperr">⚠️ ${esc(LS(x.error))}${/429/.test(x.error) ? " " + L("– butikken bad os vente; der prøves automatisk igen om 3 timer.") : ""}</div>` : ""}</div>${x.learned ? L`<div class="muted" style="margin:-.15rem 0 .25rem">Lært fra ${esc(x.learned.from || x.learned.brand || "")}</div>` : ""}`).join("");
    $$("[data-sforget]").forEach((b) => (b.onclick = async () => { await run(() => del(`/api/shops/learned?url=${encodeURIComponent(b.dataset.sforget)}`)); shopDraw(); }));
    $$("[data-sread]").forEach((b) => (b.onclick = () => shopRead(b.dataset.sread))); };
  shopDraw();
  $("#shopSave").onclick = async () => { await run(() => put("/api/shops", { urls: $("#shopUrls").value })); shopRead(); };
  $("#lang").onchange = async (e) => {
    const l = e.target.value;
    await run(() => put("/api/lang", { lang: l }));
    setLang(l); sessionStorage.setItem("ks-lang-sync", l); location.reload();
  };
  const editP = (p) => {
    p = p || { tools: 1, nozzle_d: 0.4, max_nozzle: 290, max_bed: 120, enclosed: 1, diameter: 1.75 };
    dialog(L`<h2>${p.id ? L("Ret printer") : L("Ny printer")}</h2><div class="form"><label class="f full">Navn<input name="name" required value="${esc(p.name || "")}"></label>
      <label class="f">Model<input name="model" value="${esc(p.model || "")}"></label><label class="f">Værktøjer<input name="tools" type="number" min="1" value="${p.tools}"></label>
      <label class="f">Dyse (mm)<input name="nozzle_d" value="${p.nozzle_d}"></label><label class="f">Maks dyse °C<input name="max_nozzle" value="${p.max_nozzle}"></label>
      <label class="f">Maks plade °C<input name="max_bed" value="${p.max_bed}"></label><label class="f">Maks kammer °C<input name="max_chamber" value="${p.max_chamber ?? ""}"></label>${diaSelect(p.diameter).replace("Diameter (mm)", L("Filament (mm)"))}
      <label class="row small"><input type="checkbox" name="hardened" ${p.hardened ? "checked" : ""}> Hærdet dyse</label>
      <label class="row small"><input type="checkbox" name="enclosed" ${p.enclosed ? "checked" : ""}> Lukket kabinet</label>
      <label class="row small"><input type="checkbox" name="filter" ${p.filter ? "checked" : ""}> Luftfilter</label>
      <label class="f full">Noter<input name="notes" value="${esc(p.notes || "")}"></label>
      <div class="full psec"><h3>PrusaLink <span class="muted">· ${L("live status på netværket")}</span></h3><span id="plStat"></span></div>
      <label class="f full">Adresse<input name="link_url" value="${esc(p.link_url || "")}"></label>
      <div class="full plrow"><label class="f">Login<select name="link_auth"><option value="apikey" ${p.link_auth !== "digest" ? "selected" : ""}>API-nøgle</option><option value="digest" ${p.link_auth === "digest" ? "selected" : ""}>${L("Kodeord")}</option></select></label>
        <label class="f" id="plUser">Brugernavn<input name="link_user" value="${esc(p.link_user || "maker")}"></label>
        <label class="f grow"><span id="plSecL">${p.link_auth === "digest" ? L("Kodeord") : L("API-nøgle")}</span><input name="link_secret" type="password" autocomplete="new-password"></label></div>
      ${p.link_secret_set ? `<div class="full small muted" style="margin-top:-.3rem">${L("Gemt – lad feltet stå tomt for at beholde den")}</div>` : ""}
      <label class="row small full" style="flex-wrap:nowrap;align-items:flex-start"><input type="checkbox" name="auto_config" ${p.auto_config !== 0 ? "checked" : ""}> Hent dyse, model og værktøjer fra printeren automatisk</label>
      <div class="full psec"><h3>Prusa Connect <span class="muted">· ${L("hvad NFC-læseren har set")}</span></h3><span id="pcLink"></span></div>
      <div class="full" id="pcPick"><span class="small muted">…</span></div>
</div>
      <div class="row" style="margin-top:var(--sp-3)"><button class="pri">Gem</button>${p.id && p.link_url ? L`<button type="button" id="testP">Test forbindelse</button><a class="small" style="align-self:center" href="/api/printers/${p.id}/raw" target="_blank" rel="noopener">Printerens rå svar ↗</a>` : ""}${p.id ? L`<button type="button" class="del" id="delP">Slet</button>` : ""}</div><div id="testRes" class="small" style="margin-top:var(--sp-2)"></div>`,
    async (f) => {
      const b = { name: f.name.value, model: f.model.value, tools: +f.tools.value || 1, nozzle_d: +f.nozzle_d.value || 0.4, max_nozzle: +f.max_nozzle.value, max_bed: +f.max_bed.value, max_chamber: f.max_chamber.value ? +f.max_chamber.value : null, diameter: +f.diameter.value || 1.75, hardened: f.hardened.checked ? 1 : 0, enclosed: f.enclosed.checked ? 1 : 0, filter: f.filter.checked ? 1 : 0, notes: f.notes.value,
        link_url: f.link_url.value, link_auth: f.link_auth.value, link_user: f.link_user.value, link_secret: f.link_secret.value, auto_config: f.auto_config.checked ? 1 : 0 };
      if (f.connect_uuid) b.connect_uuid = f.connect_uuid.value;
      await run(() => (p.id ? put(`/api/printers/${p.id}`, b) : post("/api/printers", b)), L("Gemt")); render();
    });
    { const fm = $("#dlg form") || document, au = fm.querySelector("[name=link_auth]");
      const flip = () => { const d = au.value === "digest"; $("#plUser").hidden = !d; $("#plSecL").textContent = d ? L("Kodeord") : L("API-nøgle"); };
      au.onchange = flip; flip();
      if (p.id && p.link_url) api("/api/printers/status").then((all) => { const st = all.find((x) => x.id === p.id); $("#plStat").innerHTML = st && st.ok ? stPill(true, L("Svarer")) : `<span class="pill none">${L("Svarer ikke lige nu")}</span>`; }).catch(() => {});
      api("/api/connect/printers").then((r) => {
        if (!r.set) { $("#pcLink").innerHTML = `<span class="pill none">${L("Ikke logget ind")}</span>`; $("#pcPick").innerHTML = `<div class="small muted">${L("Log ind hos Prusa én gang under Indstillinger → Printere og enheder – så vælger du printeren her.")}</div>`; return; }
        if (!r.items.length) { $("#pcLink").innerHTML = `<span class="pill none">${L("Ikke forbundet")}</span>`; $("#pcPick").innerHTML = `<div class="small muted">${esc(LS(r.error || L("Prusa Connect viste ingen printere.")))}</div>`; return; }
        const sn = ((p.link_info || {}).summary || {}).serial || "";
        const auto = !p.connect_uuid && (r.items.find((x) => sn && x.sn === sn) || (r.items.length === 1 ? r.items[0] : null));
        const cur = p.connect_uuid || (auto ? auto.uuid : "");
        $("#pcPick").innerHTML = `<label class="f">${L("Printeren i Prusa Connect")}<select name="connect_uuid"><option value="">${L("– ikke valgt –")}</option>${r.items.map((x) => `<option value="${esc(x.uuid)}" ${x.uuid === cur ? "selected" : ""}>${esc(x.name)}</option>`).join("")}</select></label>
          <div class="small muted" style="margin-top:var(--sp-1)">${auto ? L("Fundet ud fra serienummeret – tryk Gem for at beholde det.") : L("Prusa-login gælder for alle printere og ligger under Indstillinger → Printere og enheder.")}</div>`;
        const sel = $("#pcPick select"); const pill = () => ($("#pcLink").innerHTML = sel.value ? stPill(true, L("Koblet")) : `<span class="pill none">${L("Ikke valgt")}</span>`); sel.onchange = pill; pill();
      }).catch(() => { $("#pcPick").innerHTML = ""; });
    }
    if ($("#testP")) $("#testP").onclick = async () => { $("#testRes").textContent = L("Tester…"); try { const r = await post(`/api/printers/${p.id}/test`); $("#testRes").innerHTML = L`<span class="issue ok">Forbundet: ${esc(r.state_da || r.state)} · plade ${Math.round(r.temp_bed ?? 0)} °C</span>`; } catch (e) { $("#testRes").innerHTML = `<span class="issue error">${esc(e.message)}</span>`; } };
    if (p.id) $("#delP").onclick = async () => { $("#dlg").close(); if (await confirmDlg(L`Slet ${esc(p.name)}?`)) { await run(() => del(`/api/printers/${p.id}`)); render(); } };
  };
  const bindP = (root) => { $$("[data-ep]", root).forEach((b) => (b.onclick = () => editP(ps.find((p) => p.id === +b.dataset.ep))));
    // "In the printer": pick one of the alike spools, choose another, or choose a spool for a tool without NFC
    $$("[data-lset]", root).forEach((b) => (b.onclick = () => run(() => post(`/api/printers/${b.dataset.lset}/tool`, { tool: +b.dataset.tool, spool_id: +b.dataset.sid, instance: b.closest(".pfr").dataset.inst || "" }), L("Rullen er sat i")).then(() => render())));
    $$("[data-lchg]", root).forEach((b) => (b.onclick = (e) => { e.preventDefault(); const pr = ps.find((p) => p.id === +b.dataset.lchg); mountDialog(pr.id, +b.dataset.tool + 1, pr.tools || 1, b.closest(".pfr").dataset.inst || ""); }));
    $$("[data-lpick]", root).forEach((b) => (b.onclick = () => { const pr = ps.find((p) => p.id === +b.dataset.lpick); mountDialog(pr.id, +b.dataset.tool + 1, pr.tools || 1); }));
  $$("[data-sync]", root).forEach((b) => (b.onclick = async () => {
    b.disabled = true; b.textContent = L("Henter…");
    try { const r = await post(`/api/printers/${b.dataset.sync}/sync`); const n = Object.keys(r.changed).length; toast(n ? L`Opdateret: ${Object.keys(r.changed).join(", ")}` : L("Allerede opdateret – intet ændret"));
      // only this printer's card is redrawn – the rest of the page (station, label printer, Prusa Connect) stays as it is
      const id = +b.dataset.sync, [np, nl] = await Promise.all([printers(true), api("/api/printers/status").catch(() => live)]);
      live.splice(0, live.length, ...nl); const pp = np.find((x) => x.id === id), el = $(`[data-pcard="${id}"]`);
      if (pp && el) { const i = ps.findIndex((x) => x.id === id); if (i >= 0) ps[i] = pp; el.outerHTML = pcard(pp); bindP($(`[data-pcard="${id}"]`)); } else render(); }
    catch (e) { toast(e.message, true); b.disabled = false; b.textContent = L("⟳ Hent fra printeren"); }
  })); };
  bindP(document);
  $("#addP").onclick = () => editP(null);
  // Part-DB's address can be set here – it wins over PARTDB_URL in the stack (use the internal address, not one behind a login)
  const pdbU = $("#pdbUrlF");
  if (pdbU) {
    const showU = (u) => { pdbU.url.value = u.own || ""; pdbU.host.value = u.host || ""; pdbU.token.value = "";
      $("#pdbTokInfo").innerHTML = u.token_from === "app" ? L`✓ Gemt i appen – vises aldrig igen. Lav det i Part-DB under dit brugernavn → API tokens (kun læse-adgang er nok).`
        : u.token_from === "stack" ? L("✓ Fra stakkens PARTDB_TOKEN. Indsæt et nyt her for at skifte det.") : L("Lav et i Part-DB: klik dit brugernavn → API tokens → nyt token med læse-adgang, og indsæt det her.");
      $("#pdbTokClr").hidden = u.token_from !== "app"; $("#pdbUrlInfo").innerHTML = u.own ? L`Bruger adressen herover.` + (u.stack ? " " + L`Stakken har ${esc(u.stack)} – den bruges ikke.` : "")
      : u.stack ? L`Bruger stakkens PARTDB_URL: ${esc(u.stack)}` : L("Ingen adresse endnu.");  };
    api("/api/partdb/url").then(showU).catch(() => {});
    $("#pdbTokClr").onclick = async () => { const u = await run(() => put("/api/partdb/url", { url: pdbU.url.value, host: pdbU.host.value, clear_token: true }), L("Fjernet")); if (u) { showU(u); render(); } };
    pdbU.onsubmit = async (e) => { e.preventDefault(); const u = await run(() => put("/api/partdb/url", { url: pdbU.url.value, host: pdbU.host.value, token: pdbU.token.value }), L("Gemt")); if (u) { showU(u); render(); } };
  }
  // the app's own address from outside: used in QR codes on labels and in invitation links
  const puF = $("#puF");
  if (puF) {
    // an address from the stack's PUBLIC_URL is shown in the field itself – an empty field looked like something was missing
    const showP = (u) => { puF.url.value = u.own || u.stack || "";
      const here = u.here && !/\/\/(\d+\.|localhost)/.test(u.here) && u.here !== u.url ? ` <a href="#" id="puHere">${L`Brug ${esc(u.here)}`}</a>` : "";
      $("#puInfo").innerHTML = (u.url ? L`QR-koder og links bruger <b>${esc(u.url)}</b>.` : L`Ingen adresse endnu – QR-koder bruger den adresse, siden er åbnet på, og virker måske ikke uden for dit netværk.`)
        + (u.own && u.stack ? " " + L`Stakken har ${esc(u.stack)} – den bruges ikke.` : !u.own && u.stack ? " " + L("Den kommer fra stakkens PUBLIC_URL – skriv en anden her, hvis du vil skifte.") : "") + here;
      const h = $("#puHere"); if (h) h.onclick = (e) => { e.preventDefault(); puF.url.value = u.here; puF.requestSubmit(); }; };
    api("/api/public-url").then(showP).catch(() => {});
    puF.onsubmit = async (e) => { e.preventDefault(); const u = await run(() => put("/api/public-url", { url: puF.url.value }), L("Gemt")); if (u) showP(u); };
  }
  // choose the Part-DB category from a list (falls back to the text field when Part-DB isn't set up)
  api("/api/import/partdb/categories").then((r) => {
    const inp = $("#pdbCat"); if (!inp || !r.items.length) return;
    const sel = document.createElement("select"); sel.id = "pdbCat"; sel.style.cssText = "flex:1;min-width:0";
    sel.innerHTML = L`<option value="">– vælg kategorien med dine filamenter –</option>` + r.items.map((c) => `<option value="${esc(c.id)}" ${String(r.last) === String(c.id) ? "selected" : ""}>${esc(c.path)}</option>`).join("");
    inp.replaceWith(sel);
  }).catch(() => {});
  $("#pdbGo").onclick = async () => {
    $("#pdbRes").innerHTML = L`<p class="muted">Henter…</p>`;
    let r; try { r = await api("/api/import/partdb?category=" + encodeURIComponent($("#pdbCat").value)); } catch (e) { $("#pdbRes").innerHTML = L`<p class="issue error">${esc(e.message)} · <a href="#/log?area=partdb">📋 Se log</a></p>`; return; }
    if (!r.count) { $("#pdbRes").innerHTML = L`<p class="issue warn">Ingen dele fundet i den kategori. <a href="#/log?area=partdb">📋 Se log</a> – den viser, hvad Part-DB sendte, og hvorfor dele blev sorteret fra.</p>`; return; }
    // only what is new is shown: parts already imported are hidden (a tick shows them again, with a link to the filament)
    const done = r.items.filter((it) => it.imported).length, fresh = r.count - done;
    const other = r.items.filter((it) => !it.filament_like && !it.imported).length;
    const freshFl = fresh - other;            // new and looks like filament: what the list shows at first
    const head = freshFl ? L`${freshFl} nye filamenter fundet. Vælg dem, der skal importeres.`
      : fresh ? L`Ingen nye filamenter – ${other} nye dele ligner ikke filament.`
      : L`Intet nyt i Part-DB – alle ${r.count} er allerede importeret.`;
    $("#pdbRes").innerHTML = `<p class="small muted">${head} <a href="#/log?area=partdb">📋 ${L("Log")}</a></p>`
      + (other ? `<label class="row small"><input type="checkbox" id="pdbOnly" checked> ${L`Vis kun det, der ligner filament (${other} andre skjult)`}</label>` : "")
      + (done ? `<label class="row small"><input type="checkbox" id="pdbDone"> ${L`Vis også de ${done} allerede importerede`}</label>` : "")
      + L`<table><tr><th></th><th>Part-DB</th><th>Type</th><th>Match i katalog</th><th>Lots</th></tr>
      ${r.items.map((it, i) => `<tr data-fl="${it.filament_like ? 1 : 0}" data-imp="${it.imported ? 1 : 0}"><td><input type="checkbox" data-pi="${i}" ${it.imported || !it.filament_like ? "" : "checked"}></td><td><b>${esc(it.brand)} ${esc(it.name)}</b><div class="small muted">${esc(it.category)}${it.imported ? L` · <a href="#/filament/${it.imported}">allerede importeret</a>` : ""}</div></td><td>${mt(it.type)}</td>
        <td class="small${it.catalog ? "" : " nocat"}">${it.catalog ? `${sw(it.catalog.color)} ${esc(it.catalog.brand)} ${esc(it.catalog.name)}` : `<span class="muted">${L("intet")}</span>`}</td><td class="small">${it.lots.map((l) => `${esc(l.amount)}${it.unit ? " " + esc(it.unit) : ""} ${esc(l.location)}`).join("<br>")}</td></tr>`).join("")}</table>
      <label class="row small pdbopt" style="margin-top:var(--sp-2)"><input type="checkbox" id="pdbCatUse" checked> Brug data fra kataloget, når der er et match</label>
      <label class="row small pdbopt"><input type="checkbox" id="pdbSp" checked> Opret ruller ud fra lots</label>
      <div class="row pdbopt" style="margin-top:var(--sp-2)"><button class="pri" id="pdbImp">Importér valgte</button></div>`;
    // a row shows when it is new (or "show imported" is ticked) and looks like filament (or "only filament" is off);
    // a row that is hidden is never imported
    const showRows = () => {
      const onlyFl = $("#pdbOnly") ? $("#pdbOnly").checked : false, withDone = $("#pdbDone") ? $("#pdbDone").checked : false;
      $$("#pdbRes tr[data-fl]").forEach((tr) => {
        const hide = (tr.dataset.imp === "1" && !withDone) || (tr.dataset.fl === "0" && onlyFl);
        tr.hidden = hide; if (hide) $("input", tr).checked = false;
      });
      const any = $$("#pdbRes tr[data-fl]").some((tr) => !tr.hidden);
      $("#pdbRes table").hidden = !any;
      $$("#pdbRes .pdbopt").forEach((x) => { x.hidden = !any; });      // nothing to import: no import options either
    };
    if ($("#pdbOnly")) $("#pdbOnly").onchange = showRows;
    if ($("#pdbDone")) $("#pdbDone").onchange = showRows;
    showRows();
    $("#pdbImp").onclick = async () => {
      const items = $$("[data-pi]").filter((c) => c.checked && !c.closest("tr").hidden).map((c) => r.items[+c.dataset.pi]);
      if (!items.length) { toast(L("Vælg mindst én del"), true); return; }
      const res = await run(() => post("/api/import/partdb", { items, use_catalog: $("#pdbCatUse").checked, spools: $("#pdbSp").checked }));
      toast(L`${res.ids.length} filamenter importeret`); go("#/filaments");
    };
  };
  brotherSettings();
  stationSettings();
};
// the station (a Raspberry Pi with the scale and the NFC reader): address, key (kept on the server, never shown again) and what it sees now
// what is (or will be) on an OpenPrintTag tag: compact cells in a fixed-size box, the standard's fields with plain names
// OpenPrintTag content as small boxes in four groups – the value large, the field's name in the box's top edge.
// kind: "tag" = what is on the NFC tag (read or written by the app) · "guess" = what the app expects is on it (dotted)
// code: the K-number and whether it is on the NFC tag (own field in the free area); cmp: expected values to check a read against
const OPT_GROUPS = [
  ["id", IC.id || "", L("Identitet"), ["brand_name", "material_name", "material_type", "gtin"]],
  ["col", IC.palette || "", L("Farve"), ["primary_color", "density", "filament_diameter"]],
  ["tmp", IC.temp || "", L("Temperatur"), ["print_temperature", "bed_temperature", "chamber_temperature", "preheat_temperature"]],
  ["wt", IC.scale || "", L("Vægt"), ["nominal_netto_full_weight", "actual_netto_full_weight", "empty_container_weight", "consumed_weight", "manufactured_date"]],
];
function optVal(a, k) {
  const has = (x) => a[x] != null && a[x] !== "";
  const num = (v) => Number(v).toLocaleString(LOCALE, { maximumFractionDigits: 2 });
  const rng = (lo, hi) => has(lo) || has(hi) ? `${has(lo) ? num(a[lo]) : "?"}${has(hi) && a[hi] !== a[lo] ? "–" + num(a[hi]) : ""} °C` : "";
  switch (k) {
    case "print_temperature": return rng("min_print_temperature", "max_print_temperature");
    case "bed_temperature": return rng("min_bed_temperature", "max_bed_temperature");
    case "chamber_temperature": return has(k) ? num(a[k]) + " °C" : rng("min_chamber_temperature", "max_chamber_temperature");
    case "preheat_temperature": return has(k) ? num(a[k]) + " °C" : "";
    case "material_type": return has(k) ? String(a[k]) : "";
    case "primary_color": return has(k) ? `${sw(a[k])} ${esc(colourName(a[k]) || a[k])}` : "";
    case "density": return has(k) ? num(a[k]) + " g/cm³" : "";
    case "filament_diameter": return has(k) ? num(a[k]) + " mm" : "";
    case "manufactured_date": {
      if (!has(k)) return "";
      const d = typeof a[k] === "number" ? new Date(a[k] * 1000) : new Date(a[k]);
      return isNaN(d) ? esc(a[k]) : d.toLocaleDateString(LOCALE);
    }
    default: return has(k) ? (/weight$/.test(k) ? num(a[k]) + " g" : esc(a[k])) : "";
  }
}
const OPT_KEY = { print_temperature: "print_temperature", bed_temperature: "bed_temperature" };
function tagBoxes(r, { kind = "tag", code = "", codeOn = false, cmp = null } = {}) {
  const a = { ...(r.main || {}), ...(r.aux || {}) };
  const c = cmp ? { ...(cmp.main || {}), ...(cmp.aux || {}) } : null;
  const box = (k) => {
    const v = optVal(a, k); if (!v) return "";
    const e = c ? optVal(c, k) : "";
    const off = c && e && e.replace(/<[^>]+>/g, "") !== v.replace(/<[^>]+>/g, "");
    return `<span class="ob ${kind === "guess" ? "guess" : ""} ${off ? "off" : ""}"${off ? ` title="${esc(L("NFC-tagget og appen er uenige"))}"` : ""}><i class="f">${esc(OPT_KEY[k] || k)}</i><span class="v">${off ? `⚠ ${v} <span class="muted">· ${L("forventet")} ${e}</span>` : v}</span></span>`;
  };
  // expected (tag not read yet): the K-number as plain bold text, grey like the other expected values – no box in a box.
  // read: the K-box when the tag carries it, otherwise "✕ missing on the NFC tag" (only then is that true)
  const kLbl = `<i class="f">${L("KOCH Spool · eget felt")}</i>`;
  const kBox = !code ? "" : kind === "guess"
    ? `<span class="ob guess kown">${kLbl}<span class="v kplain">${esc(code)}</span></span>`
    : codeOn
      ? `<span class="ob own">${kLbl}<span class="v">${kcode(code, "sm")}</span></span>`
      : `<span class="ob miss">${kLbl}<span class="v">✕ ${L("mangler på NFC-tagget")}</span></span>`;
  const rowsH = OPT_GROUPS.map(([id, ic, t, keys]) => {
    const inner = (id === "id" ? kBox : "") + keys.map(box).join("");
    return inner ? `<div class="og"><div class="ogt">${ic}${t}</div><div class="obs">${inner}</div></div>` : "";
  }).join("");
  const errs = (r.errors || []).length ? `<div class="warn small tagerr">${(r.errors || []).map((x) => esc(LS(x))).join("<br>")}</div>` : "";
  return `<div class="opt">${rowsH}</div>${errs}`;
}
// spools matching what is typed: the K-number first, then names – at most a handful
const spoolHits = (list, q) => {
  q = q.trim().toLowerCase(); if (!q) return [];
  const n = /^k?0*(\d+)$/.exec(q);
  const name = (x) => [x.filament?.brand, x.filament?.name, x.filament?.type].filter(Boolean).join(" ").toLowerCase();
  const hits = list.filter((x) => (n && String(x.id).startsWith(n[1])) || name(x).includes(q) || x.code.toLowerCase().includes(q));
  return hits.sort((x, y) => (n ? (x.id === +n[1] ? -1 : y.id === +n[1] ? 1 : 0) : 0)).slice(0, 7);
};
// the weigh buttons use the scale icon
const I_SCALE = IC.scale;

// station icons: from the one icon set (IC, top of the file)
const I_NFC = IC.nfc;
const I_PEN = IC.pen;

// weigh a spool: the station's scale live on the same digital display as in Settings, what changes (before → after),
// and a second "are you sure" when the new amount is far from what the spool had
async function weighSpool(s, after) {
  const pk = await api("/api/packaging");
  const last = lsGet("weighPack") || "";
  const live = await stationOn();
  let sure = false;
  dialog(L`<h2>Vej ${esc(s.code)}</h2><p class="muted small">Læg rullen på vægten${live ? "" : L(" og skriv bruttovægten (med spole)")}. Tom spole: ${gr(s.empty_eff)}.</p>
    ${live ? `<div class="stscale wlcd"><div class="small">${L("Stationens vægt")}</div><div class="lcd"><span class="digs"><span class="ghost">8888</span><span class="dig" id="wW">----</span></span><span class="u" id="wU">g</span></div><div class="small" id="wS">${L("Læser stationens vægt …")}</div></div>` : ""}
    <label class="f">${live ? L("Bruttovægt (g) – fyldes ud af vægten") : L("Bruttovægt (g)")}<input name="g" inputmode="decimal" ${live ? "" : "autofocus"} required></label>
    <div style="margin-top:var(--sp-3)"><div class="small muted" style="margin-bottom:.3rem">${L("Ligger rullen stadig i emballagen?")}</div>
      <label class="row small" style="gap:.4rem"><input type="checkbox" name="bag" ${last.includes("bag") ? "checked" : ""}> ${L("I plastikpose – trækkes fra:")} <input name="bag_g" inputmode="decimal" value="${pk.bag_g}" style="width:4.5rem"> g</label>
      <label class="row small" style="gap:.4rem;margin-top:var(--sp-1)"><input type="checkbox" name="box" ${last.includes("box") ? "checked" : ""}> ${L("I papæske – trækkes fra:")} <input name="box_g" inputmode="decimal" value="${pk.box_g}" style="width:4.5rem"> g
      ${!pk.bag_set || !pk.box_set ? `<div class="small muted" style="margin-top:var(--sp-1)">${L("Vægtene er anslået – vej en tom pose og en tom æske én gang og ret tallene. De huskes til næste gang.")}</div>` : ""}</div>
    <div class="wchange" id="wNet"></div>
    <div class="row" style="margin-top:var(--sp-3)"><button class="pri" id="wSave">${I_SCALE} ${L`Gem på ${esc(s.code)}`}</button></div>`,
    async (form) => {
      const n = netOf();
      if (!sure && n != null && bigJump(n)) {
        sure = true;
        $("#wNet").insertAdjacentHTML("beforeend", `<div class="issue warn small" style="margin-top:var(--sp-1)">${L`Det er langt fra de ${gr(s.remaining_g)}, rullen havde. Er det den rigtige rulle, og ligger den alene på vægten? Tryk Gem igen for at gemme alligevel.`}</div>`);
        $("#wSave").innerHTML = `${I_SCALE} ${L("Gem alligevel")}`;
        return false;
      }
      if (+form.bag_g.value !== pk.bag_g || +form.box_g.value !== pk.box_g) await put("/api/packaging", { bag_g: form.bag_g.value, box_g: form.box_g.value });
      lsSet("weighPack", (form.bag.checked ? "bag " : "") + (form.box.checked ? "box" : ""));
      await run(() => post(`/api/spools/${s.id}/weigh`, { gross_g: form.g.value, bag: form.bag.checked, box: form.box.checked }), L`Vejet – ${esc(s.code)} har nu ${gr(n)}`);
      if (after) after();
    });
  const f = $("#dlgForm");
  const num = (v) => +String(v).replace(",", ".") || 0;
  const netOf = () => { const g = parseFloat(String(f.g.value).replace(",", ".")); if (!g || s.empty_eff == null) return null;
    return Math.max(0, g - s.empty_eff - (f.bag.checked ? num(f.bag_g.value) : 0) - (f.box.checked ? num(f.box_g.value) : 0)); };
  const bigJump = (n) => s.remaining_g != null && Math.abs(n - s.remaining_g) > Math.max(50, 0.3 * Math.max(s.remaining_g, n));
  const net = () => { sure = false; $("#wSave").innerHTML = `${I_SCALE} ${L`Gem på ${esc(s.code)}`}`;
    const n = netOf();
    $("#wNet").innerHTML = n == null ? (s.empty_eff == null && f.g.value ? `<span class="small warn">${L("Den tomme spoles vægt mangler – sæt den på filamentet, så kan filamentet regnes ud.")}</span>` : "")
      : L`${kcode(s.code, "sm")}: ${s.remaining_g != null ? `${gr(s.remaining_g)} → ` : ""}<b>${gr(n)}</b> filament tilbage`; };
  ["g", "bag", "box", "bag_g", "box_g"].forEach((k) => (f[k].oninput = f[k].onchange = net));
  if (live) {   // the station's scale: fill in the weight by itself while the spool lies on it (until the field is typed in)
    let typed = false; f.g.addEventListener("input", (e) => { if (e.isTrusted) typed = true; });
    const tick = async () => { if (!$("#dlg").open || !$("#wW")) return;
      try { const r = await api("/api/station/scale");
        if (!r.ok || r.stable) { $("#wW").textContent = lcdG(r); $("#wU").textContent = lcdU(r); }
        lcdMsg($("#wS"), r);
        if (r.ok && r.stable && !typed && r.grams > 0 && String(f.g.value) !== String(r.grams)) { f.g.value = r.grams; net(); } }
      catch (e) { lcdMsg($("#wS"), { ok: false, error: e.message }); }
      setTimeout(tick, 1200); };
    tick();
  }
}

// the station's weight as a seven-segment display: whole grams, right-aligned over faint "8888" segments
// shown in the unit the scale itself is set to (g, kg, oz or lb) – the app still stores grams
const lcdG = (r) => {
  if (!r || !r.ok || r.grams == null) return "----";
  const u = r.grams ? (r.unit || "g") : lcdU(r), v = r.grams ? (r.value != null ? r.value : r.grams) : 0;
  // grams up to 999 g, then kg with all three decimals (1.582 kg) – clearer than the DYMO's own "1 58" with both kg and g lit
  if (u === "g" && Math.abs(v) >= 1000) return (v / 1000).toFixed(3);
  return u === "g" ? String(Math.round(v)) : u === "kg" ? Number(v).toFixed(3) : Number(v).toFixed(u === "lb" ? 2 : 1);
};
// the unit: what the scale reports while something lies on it; at zero keep the last one (the scale may say oz at zero)
const lcdU = (r) => {
  let u = (r && r.unit) || "g";
  if (r && r.ok && r.grams) { lsSet("scaleUnit", u); if (u === "g" && Math.abs(r.value != null ? r.value : r.grams) >= 1000) u = "kg"; return u; }
  return lsGet("scaleUnit") || "g";
};
// a device's state: a pill with a check or a cross and words – readable without seeing colour
const stPill = (ok, txt, tip = "") => `<span class="pill ${ok ? "ok" : "bad"} stp" title="${esc(tip)}">${ok ? IC.ok : IC.bad} ${esc(txt)}</span>`;
// the NFC reader's state, in the spool box next to Read tag / Write tag
const rdLine = (rd) => stPill(rd?.ok, rd?.ok ? L("tilsluttet") : L("ikke fundet"), rd?.ok ? (rd.readers || [])[0] || "" : LS(rd?.error || ""));
// the line under the display: one or two words; the station's full message is in the tooltip
const lcdMsg = (el, r) => {
  const e = r.ok ? "" : String(r.error || "");
  el.classList.toggle("off", !r.ok);
  el.textContent = r.ok ? (r.stable ? L("stabil") : L("bevæger sig …"))
    : /DYMO|fundet|found/i.test(e) ? L("vægten er slukket") : /sender ikke|sends nothing/i.test(e) ? L("tryk på vægtens tænd-knap")
    : /capacity|kapacitet/i.test(e) ? L("for tungt") : L("ingen vægt");
  el.title = r.ok ? "" : LS(e);
};
let STRD = null;   // the station's NFC reader, as last reported – shown in the spool box, which uses it
async function stationSettings() {
  const f = $("#stForm"); if (!f) return;
  const show = (d) => {
    f.url.value = d.url || ""; f.key.value = "";
    f.key.placeholder = d.key_set ? L("•••••• gemt") : L("indsæt nøglen, installationen viste");
    f.key.title = d.key_set ? L("Nøglen er gemt og vises aldrig igen. Lad feltet stå tomt for at beholde den.") : "";
    const sc = d.status?.scale, rd = d.status?.reader;
    // under the fields: only what concerns the settings themselves (not set up, can't be reached, key missing);
    // that the station answers goes by its name, and what the NFC reader does goes in the box that uses it
    $("#stInfo").innerHTML = !d.configured ? L`<span class="muted">Ikke sat op.</span>`
      : d.error ? `<div class="issue warn">${esc(LS(d.error))}</div>`
      : d.key_set ? "" : `<span class="warn">${L("nøglen mangler")}</span>`;
    $("#stInfo").hidden = !$("#stInfo").innerHTML;
    // once the station answers, the address and key fold into one line – the form is only needed to change them
    const ok = d.configured && d.status && d.key_set;
    f.hidden = !!ok;
    $("#stSetup").hidden = !ok;
    $("#stSetup").innerHTML = ok ? L`<span class="muted">Adresse</span> ${/^https?:\/\//.test(d.url || "") ? `<a href="${esc(d.url)}" target="_blank" rel="noopener" title="${esc(L("Åbn stationens egen side (virker på dit eget netværk)"))}">${esc(d.url.replace(/^https?:\/\//, ""))} ↗</a>` : esc(d.url)} · <span class="muted">nøgle gemt</span> · <a href="#" id="stEdit">Ret</a>` : "";
    // what is plugged into the station – each device by its own name, with its own state
    $("#stDevs").hidden = !d.status;
    if (d.status) {
      // one small box per device inside the station's box – like the block diagram: the station holds the scale and the reader
      const dev = (ic, ok, name, txt, sub) => `<div class="stdev"><div class="row sp" style="gap:.4rem;flex-wrap:nowrap"><span class="row" style="gap:.4rem;flex-wrap:nowrap">${ic}<b>${esc(name)}</b></span>${stPill(ok, txt)}</div><div class="small muted">${esc(sub || "–")}</div></div>`;
      setHtml($("#stDevs"), dev(IC.scale, sc?.ok, L("DYMO-vægt"), sc?.ok ? L("tilsluttet") : L("vægten er slukket"), sc?.ok ? (sc.grams != null ? L`på vægten nu: ${gr(sc.grams)}` : L("klar")) : LS(sc?.error || L("Tænd vægten på knappen")))
        + dev(IC.nfc, rd?.ok, L("NFC-læser"), rd?.ok ? L("tilsluttet") : L("ikke fundet"), rd?.ok ? (rd.readers || [])[0] || "" : LS(rd?.error || L("Sæt læseren i stationens USB"))));
    }
    if ($("#stEdit")) $("#stEdit").onclick = (e) => { e.preventDefault(); f.hidden = false; $("#stSetup").hidden = true; f.url.focus(); };
    STRD = rd;
    // the station's own version sits by its name: a clear badge, and an update button when a newer one is ready
    const newer = d.status && d.latest && (parseFloat(d.latest) || 0) > (parseFloat(d.status.version) || 0);
    const verChanged = setHtml($("#stVer"), (!d.configured ? "" : d.status ? stPill(true, L("forbundet")) + " " : stPill(false, L("svarer ikke")) + " ")
      + (!d.status ? "" : `<span class="verbadge${newer ? " old" : ""}">v${esc(d.status.version || "?")}</span>`)
      + (newer ? ` <span class="pill warn">${L`ny version ${esc(d.latest)} klar`}</span> <button type="button" class="sm" id="stUpd">${L("⟳ Opdatér stationen")}</button>`
        : d.latest ? ` ${stPill(true, L("nyeste version"))}` : ""));
    const ub = $("#stUpd");
    if (ub && verChanged) ub.onclick = async () => {
      ub.disabled = true; ub.textContent = L("Opdaterer …");
      try { await post("/api/station/update", {}); } catch (e) { toast(LS(e.message).includes("404") || LS(e.message).includes("ukendt") ? L("Denne station er for gammel til at opdatere fra appen – kør installationslinjen på den én gang") : LS(e.message), true); ub.disabled = false; ub.textContent = L("⟳ Opdatér stationen"); return; }
      const was = d.status?.version;
      setTimeout(async () => {
        const n = await api("/api/station?fresh=1").catch(() => null); if (!n) return;
        show(n);
        if (n.status && n.status.version === was)    // stations installed before 31 Dec 2026 had a broken updater: one manual run fixes it
          $("#stInfo").insertAdjacentHTML("beforeend", `<div class="issue warn small" style="margin-top:var(--sp-2)">${L("Stationen opdaterede sig ikke. Kør installationslinjen på stationen én gang (ssh ind på den) – så opdaterer den sig selv fremover:")}<br><code>curl -fsSL https://koch-engineering.github.io/koch-spool/docs/station.sh | sh</code></div>`);
      }, 20000);
    };
  };
  const d0 = await api("/api/station?fresh=1").catch((e) => ({ configured: true, error: e.message }));   // the page (re)loaded: ask GitHub now
  show(d0);
  const again = async () => { if (!document.body.contains(f) || !f.hidden) return;   // stop when the page is left or the form is open
    const d = await api("/api/station").catch(() => null); if (d && f.hidden) show(d); setTimeout(again, 5000); };
  if (d0.status) setTimeout(again, 5000);
  f.onsubmit = async (e) => { e.preventDefault(); $("#stInfo").textContent = L("Tester…"); const d = await run(() => put("/api/station", { url: f.url.value, key: f.key.value })); if (d) { show(d); STN = d.configured ? d : null; navStation(); } };
}

function navStation() {}
let FWREL = [], CONNECT_P = null, LOADED = [];   // LOADED: what Prusa Connect says is in each tool (from the NFC tag or chosen on the printer)   // Prusa's firmware releases and the Connect printers that are ours – for the printer cards
// the station card refreshes every few seconds: only touch the page when something changed, so a button isn't replaced under the finger
function setHtml(el, html) { if (!el || el._h === html) return false; el._h = html; el.innerHTML = html; return true; }

let STATION = null;   // {configured} – fetched once per page view where it matters
const stationOn = async () => { if (VERSION.demo) return false; try { STATION = STATION || await api("/api/station"); } catch { STATION = { configured: false }; } return !!STATION.configured; };

// ------------------------------------------------------------------ label print queue
async function labelBadge() {
  try {
    const q = await api("/api/labels/queue");
    const a = $('nav a[href="#/labels"]'); if (!a) return;
    const n = q.items.length;
    a.innerHTML = `🔖 Labels${n ? ` <span class="nbadge" title="${esc(L`${n} labels venter på at blive printet`)}">${n}</span>` : ""}`;
  } catch {}
}
route("labels", async () => {
  let q = await api("/api/labels/queue");
  const draw = () => {
    const sel = q.items.filter((x) => x.sel);
    const tape = lsGet("tape") || "24";
    app.innerHTML = L`<div class="row sp"><h1>🔖 Label-kø</h1><label class="row small" style="gap:.4rem"><input type="checkbox" id="qAuto" ${q.auto ? "checked" : ""}> Nye ruller kommer selv i køen</label></div>
    <div class="card">${q.items.length ? L`<div class="row sp" style="margin-bottom:.5rem"><div class="row small"><button class="sm" id="qAll">Vælg alle</button><button class="sm" id="qNone">Fravælg alle</button></div>
        <div class="row"><select id="qTape">${[12, 18, 24, 36].map((t) => `<option ${String(t) === tape ? "selected" : ""}>${t}</option>`).join("")}</select> mm</div></div>
      <div class="list qgrid">${q.items.map((x) => L`<label class="item"><input type="checkbox" data-q="${x.id}" ${x.sel ? "checked" : ""}><div class="grow"><img class="lprev sm" loading="lazy" alt="${esc(`${x.code} ${x.brand} ${x.name}`)}" title="${esc(`${x.code} ${x.brand} ${x.name}`)}" src="/label/preview.png?src=${encodeURIComponent(`/label/spool/${x.id}.pdf?tape=${tape}`)}">${x.location ? `<div class="small muted">📍 ${esc(x.location)}</div>` : ""}</div><button type="button" class="sm" data-rm="${x.id}" title="Fjern fra køen">✕</button></label>`).join("")}</div>
      <div class="row" style="margin-top:var(--sp-3)"><a class="btn pri ${sel.length ? "" : "disabled"}" id="qPrint" data-print target="_blank" href="/label/queue.pdf?tape=${tape}&ids=${sel.map((x) => x.id).join(",")}">🖨️ Print ${sel.length} valgte</a>
        <button id="qDone" ${sel.length ? "" : "disabled"}>✓ Printet – fjern dem fra køen</button></div>
      <p class="small muted" style="margin:.6rem 0 0">${BROTHER && BROTHER.configured ? L("Kun de valgte printes. Når Brother har taget dem, fjernes de fra køen af sig selv – de andre bliver stående.") : L`Kun de valgte printes. Print åbner én PDF med én label pr. side (tapebredde ${tape} mm) – tryk ✓ Printet bagefter, så fjernes netop de valgte fra køen.`}</p>`
      : L`<span class="muted">Køen er tom. Nye ruller lægges her${q.auto ? L(" automatisk") : L(", når du trykker “Læg i label-køen” på rullen")}.</span>`}</div>`;
    const save = async (b) => { q = await post("/api/labels/queue", b); draw(); labelBadge(); };
    $("#qAuto").onchange = (e) => save({ auto: e.target.checked });
    if (!q.items.length) return;
    // all labels at the same scale (64 px high): a long label takes two columns where there is room (computer);
    // only on a one-column phone does it shrink to the width
    const fitWide = (img) => { const it = img.closest(".item"), g = img.closest(".grow"); if (!img.naturalHeight || !it || !g) return;
      it.classList.remove("wide"); if (img.naturalWidth / img.naturalHeight * 64 > g.clientWidth + 1) it.classList.add("wide"); };
    $$(".qgrid img.lprev").forEach((img) => { if (img.complete) fitWide(img); else img.addEventListener("load", () => fitWide(img), { once: true }); });
    $$("[data-rm]").forEach((b) => (b.onclick = (e) => { e.preventDefault(); save({ remove: [+b.dataset.rm] }); }));
    $("#qAll").onclick = () => save({ sel: Object.fromEntries(q.items.map((x) => [x.id, true])) });
    $("#qNone").onclick = () => save({ sel: Object.fromEntries(q.items.map((x) => [x.id, false])) });
    $("#qTape").onchange = (e) => { lsSet("tape", e.target.value); draw(); };
    // the tape loaded in the Brother decides – like on the other label pages
    const before = tape; tapeFromPrinter($("#qTape"), () => { if (String(lsGet("tape")) !== String(before)) draw(); });
    $("#qPrint").addEventListener("click", (e) => { if (!sel.length) { e.preventDefault(); e.stopImmediatePropagation(); } }, true);
    $("#qDone").onclick = () => save({ remove: sel.map((x) => x.id) });
  };
  draw();
});

// ------------------------------------------------------------------ practice sheet for hand-written K-numbers
const loadOCR = () => window.KochOCR ? Promise.resolve() : new Promise((ok, no) => { const sc = document.createElement("script"); sc.src = "/static/ocr.js?v=" + (VERSION.short || ""); sc.onload = ok; sc.onerror = no; document.head.append(sc); });
let BROTHER = null;   // {configured, status:{tape_mm,…}} when the Brother printer is set up on the network
async function brotherInfo(force) { if (!BROTHER || force) { try { BROTHER = await api("/api/brother"); } catch { BROTHER = { configured: false }; } } return BROTHER; }
document.addEventListener("click", async (e) => {
  const a = e.target.closest && e.target.closest("a[data-print]");
  if (!a || e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
  e.preventDefault();
  const src = a.getAttribute("href");
  const old = a.innerHTML;
  if (BROTHER && BROTHER.configured) a.innerHTML = L("Tjekker printeren…");
  const b = await brotherInfo(true);   // always ask the printer first – it switches itself off after a while
  if (b.configured && b.error) {
    a.innerHTML = old; a.classList.add("offline");
    toast(L("Labelprinteren er slukket eller ikke på netværket – tænd den på knappen og prøv igen."), true);
    return;
  }
  if (b.configured) {        // straight from the server to the Brother – it picks the tape that is loaded
    a.classList.remove("offline"); a.innerHTML = L("🖨️ Printer…");
    try {
      const r = await post("/api/brother/print", { src });
      if (r.demo) { toast(r.labels === 1 ? L`✓ Demo: labelen ville nu blive printet på Brother-printeren (${r.tape_mm} mm tape) – der printes ikke i demoen` : L`✓ Demo: ${r.labels} labels ville nu blive printet på Brother-printeren (${r.tape_mm} mm tape) – der printes ikke i demoen`); a.innerHTML = old; return; }
      toast(r.labels === 1 ? L`1 label sendt til Brother (${r.tape_mm} mm)` : L`${r.labels} labels sendt til Brother (${r.tape_mm} mm)`);
      // the queue: the labels the printer took are done – only those leave the queue
      const qm = src.match(/^\/label\/queue\.pdf\?.*\bids=([\d,]+)/);
      if (qm) { await post("/api/labels/queue", { remove: qm[1].split(",").map(Number) }); labelBadge(); if (location.hash.startsWith("#/labels")) render(); }
    }
    catch (err) { toast(err.message, true); }
    a.innerHTML = old; brotherInfo(true);
  } else { a.innerHTML = old; printPdf(src); }
});
// with the Brother on the network: preview and tape size follow the tape that is in the printer
async function tapeFromPrinter(sel, after) {
  const b = await brotherInfo(true);
  const w = b.status && b.status.width_mm;
  let note = sel.parentElement.querySelector(".tapenote");
  if (!note) { note = Object.assign(document.createElement("div"), { className: "small muted tapenote", hidden: true }); note.style.flexBasis = "100%"; sel.parentElement.append(note); }
  if (b.configured && [12, 18, 24, 36].includes(w)) {
    // the printer says which tape is loaded: show it as a fact instead of a locked dropdown
    sel.value = String(w); sel.disabled = true; sel.hidden = true; note.textContent = ""; note.hidden = true;
    const lab = sel.closest("label"); if (lab) [...lab.childNodes].forEach((n) => { if (n.nodeType === 3) n.textContent = ""; });
    [...sel.parentElement.childNodes].forEach((n) => { if (/^\s*mm\s*$/.test(n.textContent || "") && n !== sel) { if (n.nodeType === 3) n.textContent = ""; else n.hidden = true; } });
    let chip = sel.parentElement.querySelector(".tapechip");
    if (!chip) { chip = Object.assign(document.createElement("span"), { className: "tapechip" }); sel.after(chip); }
    chip.textContent = L`🖨️ Labelprinter: ${w} mm tape`; chip.title = L("Labels på denne side printes til den tape, der sidder i Brother-printeren nu – skift tapen, så følger appen med");
    lsSet("tape", String(w)); after && after();
  }
  else if (b.configured && b.error) {
    // the printer is off (it switches itself off after a while) or off the network: say so plainly, and don't look ready
    note.hidden = false; note.className = "small tapenote offline";
    note.innerHTML = `🔌 ${L("Labelprinteren er slukket eller ikke på netværket – tænd den på knappen (den slukker selv efter et stykke tid).")} <a href="#" class="retry">${L("Tjek igen")}</a>`;
    note.querySelector(".retry").onclick = (e) => { e.preventDefault(); note.textContent = L("Tjekker…"); tapeFromPrinter(sel, after); };
    const box = sel.closest(".card") || document;
    box.querySelectorAll("a[data-print]").forEach((a) => { a.classList.add("offline"); a.title = L("Printeren svarer ikke lige nu"); });
  }
  else if (b.configured) {
    // "choose the tape that is loaded" is a hint, not news: a tooltip on the dropdown, so nothing jumps 1–2 s after the page has drawn
    const errs = b.status && b.status.errors.length ? " – " + b.status.errors.join(", ") : "";
    note.textContent = errs; note.hidden = !errs;
    if (b.note) sel.title = L("Vælg tapen, der sidder i");
    const box = sel.closest(".card") || document;
    box.querySelectorAll("a[data-print].offline").forEach((a) => { a.classList.remove("offline"); a.title = ""; });
  }
}
function printPdf(url) {
  // print through the browser's own print dialog (default printer pre-selected, any other can be chosen).
  // Label PDFs go through a print page with one page per label of exactly the label's size – no blank extra label.
  const f = document.createElement("iframe");
  f.style.cssText = "position:fixed;right:0;bottom:0;width:1px;height:1px;border:0;opacity:0";
  f.src = url.startsWith("/label/") ? "/label/print?src=" + encodeURIComponent(url) : url;
  f.onload = () => { setTimeout(() => { try { f.contentWindow.focus(); f.contentWindow.print(); } catch { window.open(url, "_blank"); } setTimeout(() => f.remove(), 60000); }, 400); };
  document.body.append(f);
}
route("ocr", async () => {
  const st = await api("/api/ocr/samples").catch(() => ({ items: [] }));
  const per = {}; (st.items || []).forEach((x) => (per[x.ch] = (per[x.ch] || 0) + 1));
  app.innerHTML = L`<p class="small"><a href="#/scan">← Scan</a></p><h1>✍️ Øveark til håndskrift</h1>
  <div class="card"><b>1. Print arket</b><p class="small muted">A4 med små felter – skriv hvert tegn i samme størrelse og med samme tusch, som når du skriver K-numre på ruller.</p>
    <div class="row"><button class="pri" id="oPrint">🖨️ Print øveark</button><a class="btn" href="/ocr/sheet.pdf" target="_blank">Åbn som PDF</a></div></div>
  <div class="card" style="margin-top:var(--sp-3)"><b>2. Tag et billede af det udfyldte ark</b><p class="small muted">Lige oppefra, i godt lys, med alle fire sorte hjørner i billedet.</p>
    <div class="row"><label class="btn pri">📷 Tag billede / vælg fil<input type="file" id="oFile" accept="image/*" capture="environment" hidden></label></div>
    <div id="oRes" style="margin-top:var(--sp-3)"></div></div>
  <div class="card" style="margin-top:var(--sp-3)"><b>Lært indtil nu</b><div class="row" style="margin-top:var(--sp-2);gap:.35rem">${"K0123456789".split("").map((c) => `<span class="pill ${per[c] ? "ok" : ""}" style="font-size:.9rem">${c}: ${per[c] || 0}</span>`).join("")}</div>
    <p class="small muted" style="margin:.5rem 0 0">${st.items.length} eksempler i alt${st.recent ? L` · rigtig læst ${st.recent_ok} af de sidste ${st.recent} gange på Scan-siden` : ""}.</p></div>`;
  $("#oPrint").onclick = () => printPdf("/ocr/sheet.pdf");
  $("#oFile").onchange = async (e) => {
    const file = e.target.files[0]; if (!file) return;
    const res = $("#oRes"); res.innerHTML = L`<div class="muted">Læser arket…</div>`;
    try {
      await loadOCR();
      const g = await api("/api/ocr/sheet");
      const img = await createImageBitmap(file, { imageOrientation: "from-image" });
      const items = await KochOCR.readSheet(img, g);
      if (!items.length) { res.innerHTML = L`<div class="issue warn">Fandt ingen skrevne tegn i felterne.</div>`; return; }
      res.innerHTML = L`<p class="small">Fandt <b>${items.length}</b> tegn. Klik på et tegn, der er forkert eller grimt, for at springe det over.</p>
        <div style="display:flex;flex-wrap:wrap;gap:4px">${items.map((x, i) => `<button type="button" class="ocrcell" data-oi="${i}" title="${x.ch}"><img src="${x.url}" alt=""><span>${x.ch}</span></button>`).join("")}</div>
        <div class="row" style="margin-top:var(--sp-3)"><button class="pri" id="oSave">✓ Gem ${items.length} eksempler</button></div>`;
      const skip = new Set();
      $$("[data-oi]").forEach((b) => (b.onclick = () => { const i = +b.dataset.oi; skip.has(i) ? skip.delete(i) : skip.add(i); b.classList.toggle("off", skip.has(i)); $("#oSave").textContent = L`✓ Gem ${items.length - skip.size} eksempler`; }));
      $("#oSave").onclick = async () => { const n = await run(() => KochOCR.saveSamples(items.filter((_, i) => !skip.has(i)))); toast(L`${n} eksempler gemt – læseren kender nu din håndskrift bedre`); render(); };
    } catch (err) { res.innerHTML = `<div class="issue error">${esc(err.message || err)}</div>`; }
    e.target.value = "";
  };
});

// ------------------------------------------------------------------ materials and abbreviations explained
// typical nozzle/bed range for a material, read from the glossary's "Dyse ca. 230–250 °C · plade 70–90 °C"
function typTemps(type, name) {
  const i = bestMaterial(type, name), x = (i && i.main && i.main.x) || "";
  const grab = (re) => { const m = x.match(re); return m ? [+m[1], +(m[2] || m[1])] : null; };
  return { k: i && i.main ? i.main.k : "", nozzle: grab(/(?:dyse|nozzle)\D*?(\d{3})(?:\s*[–-]\s*(\d{3}))?/i), bed: grab(/(?:plade|bed)\D*?(\d{2,3})(?:\s*[–-]\s*(\d{2,3}))?/i) };
}
// a value that isn't given: say so, and show what is typical for the material
function rangeOr(a, b, typ, k) {
  if (a || b) return range(a, b);
  return `<span class="miss" title="${esc(L("Ikke angivet for dette filament – tryk Ret for at angive det"))}">${L("ikke angivet")}</span>${typ ? ` <span class="muted small">${L`typisk ${typ[0] === typ[1] ? typ[0] : typ[0] + "–" + typ[1]} °C`}${k ? ` (${esc(k)})` : ""}</span>` : ""}`;
}
function bestMaterial(type, name) {
  // the name can be more precise than the type ("PC" + name "PC Blend Light Grey" -> PC Blend)
  const a = window.materialInfo && materialInfo(type), b = name && window.materialInfo && materialInfo(name);
  if (b && b.main && (!a || !a.main || (b.main.k.length > a.main.k.length && b.main.k.toUpperCase().startsWith(a.main.k.toUpperCase().split(" ")[0])))) return { main: b.main, fibre: (a && a.fibre) || b.fibre };
  return a;
}
function matLine(type, name) {
  const i = bestMaterial(type, name);
  if (!i) return "";
  const m = i.main;
  return L`<div class="card small" style="margin:-.3rem 0 .9rem;padding:.6rem .8rem;background:#fafbfc">${m ? `<b>${esc(m.k)}</b> – ${esc(m.n)}: ${esc(m.t)}` : ""}${i.fibre ? `${m ? "<br>" : ""}<b>${esc(i.fibre.k)}</b>: ${esc(i.fibre.t)}` : ""} <a href="#/glossary">Ordliste →</a>${[m, i.fibre].filter((x) => x && guideUrl(x)).map((x) => ` · <a href="${guideUrl(x)}" target="_blank" rel="noopener">${L`Prusas guide til ${esc(x.k)}`} ↗</a>`).join("")}</div>`;
}
route("glossary", async (_, q) => {
  const want = (q.m || "").toUpperCase();
  const i = want && window.materialInfo ? materialInfo(want) : null;
  const mark = (m) => i && (i.main === m || i.fibre === m);
  app.innerHTML = L`<h1>Ordliste</h1><p class="muted small">Materialer og forkortelser, kort forklaret. Temperaturer er typiske – det, der står på din rulle, gælder.</p>
    <h2>Materialer</h2><div class="list">${MATERIALS.map((m) => `<div class="card${mark(m) ? " hl" : ""}" id="m-${esc(m.k.replace(/\W+/g, ""))}" style="padding:.7rem .9rem"><b>${esc(m.k)}</b> <span class="muted">– ${esc(m.n)}</span><div style="margin-top:var(--sp-1)">${esc(m.t)}</div>${m.x || guideUrl(m) ? `<div class="small muted" style="margin-top:var(--sp-1)">${esc(m.x || "")}${guideUrl(m) ? `${m.x ? " · " : ""}<a href="${guideUrl(m)}" target="_blank" rel="noopener">${L("Prusas materialeguide")} ↗</a>` : ""}</div>` : ""}</div>`).join("")}</div>
    <h2>Forkortelser og ord</h2><div class="card"><dl class="kv">${ABBREVIATIONS.map((a) => `<dt><b>${esc(a.k)}</b></dt><dd>${esc(a.t)}</dd>`).join("")}</dl></div>`;
  const h = $(".card.hl"); if (h) h.scrollIntoView({ block: "center" });
});

// ------------------------------------------------------------------ start
// banner at the top of every page while a new version is on its way
function updBanner() {
  const el = $("#updBar"); if (!el) return;
  const list = (VERSION.coming || []).map((c) => `• ${c.msg}`).join("\n");
  if (VERSION.update) {
    el.className = "updbar ready";
    el.innerHTML = (VERSION.installing ? L`⬇️ Ny version <b>${esc(VERSION.latest)}</b> installeres nu – siden genindlæser selv om et øjeblik`
      : VERSION.install_error ? L`⬇️ Ny version <b>${esc(VERSION.latest)}</b> klar – Portainer kunne ikke installere den nu (${esc(VERSION.install_error)}); den kommer inden for 5 min`
      : VERSION.auto_update === "hourly" ? L`⬇️ Ny version <b>${esc(VERSION.latest)}</b> klar – installeres automatisk inden for en time · siden genindlæser selv`
      // no Portainer key and no hourly timer: the app can't tell how it was installed – after 20 minutes of waiting it says
      // plainly that this installation doesn't fetch new versions by itself, with the way to update
      : (VERSION.waiting_min || 0) >= 20 ? L`⬇️ Ny version <b>${esc(VERSION.latest)}</b> klar – denne installation henter ikke nye versioner af sig selv · <a href="https://koch-engineering.github.io/koch-spool/docs/install/#updating" target="_blank" rel="noopener">Sådan opdaterer du ↗</a>`
      : L`⬇️ Ny version <b>${esc(VERSION.latest)}</b> klar – siden genindlæser selv, når den er installeret`)
      + (!VERSION.installing && VERSION.can_install ? ` <button type="button" class="sm" id="updNow">${L("Installer nu")}</button>` : "")
      + ((VERSION.coming || [])[0] ? ` · <span class="msg">${esc(VERSION.coming[0].msg)}</span>` : "");
    const b = $("#updNow"); if (b) b.onclick = async (e) => { e.stopPropagation(); b.disabled = true; try { await post("/api/update/install", {}); VERSION.installing = true; updBanner(); } catch (err) { toast(err.message); b.disabled = false; } };
  } else if (VERSION.building) {
    el.className = "updbar building";
    el.innerHTML = L`⏳ Ny version <b>${esc(VERSION.pending)}</b> bygges på GitHub – ca. 3–4 min` + (VERSION.pending_msg ? ` · <span class="msg">${esc(VERSION.pending_msg)}</span>` : "");
  } else { el.hidden = true; updPlace(); return; }
  // the change itself is in the tooltip, so the bar stays one short line
  el.title = (VERSION.building && VERSION.pending_msg ? VERSION.pending_msg + "\n\n" : "") + (list ? L("På vej:\n") + list : "") + (VERSION.update ? "\n\n" + L("Eller tryk Pull and redeploy på stakken i Portainer.") : "");
  el.hidden = false;
  updPlace();
}
function updPlace() {
  // the bar sits at the bottom of the screen, the same on every screen size: it never covers a page's title or buttons and never
  // pushes anything – the page only gets room at the very end, so the footer is not hidden behind it
  const el = $("#updBar"); if (!el) return;
  el.classList.toggle("atbottom", !el.hidden);
  document.body.style.paddingBottom = el.hidden ? "" : el.offsetHeight + 16 + "px";
}
addEventListener("resize", updPlace);
// ------------------------------------------------------------------ "Report a problem": a picture of the page with arrows, rings and text,
// the person's own words and the technical facts – saved as one PNG to send on. Nothing leaves the browser by itself.
function loadH2C() {
  if (window.html2canvas) return Promise.resolve();
  return new Promise((ok, bad) => { const sc = document.createElement("script"); sc.src = "/static/vendor/html2canvas.min.js"; sc.onload = ok; sc.onerror = bad; document.head.append(sc); });
}
function repDescribe(el) {
  // what was pointed at, in words a developer can find: the nearest heading, the field's label, the element's own text
  if (!el || el === document.body) return "";
  const first = (x) => (x.innerText || x.textContent || "").trim().split("\n")[0].replace(/\s+/g, " ");
  const head = (x) => [...x.childNodes].filter((c) => c.nodeType === 3).map((c) => c.textContent).join(" ").trim() || first(x);   // the heading's own words, not its badges
  const own = (el.getAttribute("aria-label") || el.title || el.placeholder || first(el) || "").trim().slice(0, 60);
  const lab = el.closest("label")?.childNodes[0]?.textContent?.trim() || "";
  let h = "", n = el;
  while (n && n !== document.body && !h) { let p = n.previousElementSibling; while (p && !h) { if (/^H[1-4]$/.test(p.tagName)) h = head(p); p = p.previousElementSibling; } const hh = n.querySelector?.(":scope > h1,:scope > h2,:scope > h3,:scope > .row h3"); if (!h && hh && n !== el) h = head(hh); n = n.parentElement; }
  const id = el.id ? "#" + el.id : el.className && typeof el.className === "string" ? "." + el.className.trim().split(/\s+/).slice(0, 2).join(".") : "";
  return [h && `«${h.slice(0, 50)}»`, lab && `${L("felt")} «${lab.slice(0, 40)}»`, `${el.tagName.toLowerCase()}${id}`, own && `"${own}"`].filter(Boolean).join(" › ");
}
async function reportProblem() {
  toast(L("Tager et billede af siden …"));
  try { await loadH2C(); } catch { toast(L("Kunne ikke hente værktøjet til skærmbilleder"), true); return; }
  const vw = innerWidth, vh = innerHeight;
  let shot;
  try {
    shot = await html2canvas(document.body, { x: scrollX, y: scrollY, width: vw, height: vh, windowWidth: document.documentElement.clientWidth, scale: Math.min(2, devicePixelRatio || 1), logging: false, useCORS: true,
      ignoreElements: (e) => e.id === "toast" || e.id === "repBox" || (e.tagName === "INPUT" && e.type === "password") || (e.tagName === "IMG" && /\.svg/.test(e.src || "")),
      // the picture tool draws an example text (placeholder) like a typed value – leave empty fields empty, so nothing looks filled in
      onclone: (d) => d.querySelectorAll("input,textarea").forEach((i) => { if (!i.value) i.placeholder = ""; }) });
  } catch (e) { toast(L("Kunne ikke tage billedet") + ": " + e.message, true); return; }
  const k = shot.width / vw;     // picture pixels per page pixel
  const pinfo = VERSION.demo ? null : await api("/api/pool").catch(() => null);
  const sendTo = pinfo && pinfo.member ? (pinfo.joined_title || L("værten")) : "";
  const shapes = []; let tool = "arrow", drag = null;
  const box = document.createElement("div"); box.id = "repBox";
  box.innerHTML = L`<div class="reptools"><b>Rapportér et problem</b><div class="tabs seg">${[["arrow", L("➚ Pil")], ["ring", L("◯ Ring")], ["text", L("T Tekst")]].map(([t, n]) => `<a href="#" data-rt="${t}" class="${t === tool ? "on" : ""}">${n}</a>`).join("")}</div>
      <button type="button" class="sm" id="repUndo">↶ Fortryd</button><button type="button" class="sm" id="repClr">Ryd</button><span class="small muted">Tegn en pil eller ring om det, det handler om – og skriv kort, hvad der er galt.</span></div>
    <div class="repstage"><canvas id="repCv"></canvas></div>
    <div class="repfoot"><textarea id="repTxt" rows="2" placeholder="${esc(L("Hvad er galt? Hvad forventede du?"))}"></textarea>
      <div class="row" style="gap:.4rem">${VERSION.demo ? "" : `<button type="button" class="pri" id="repSend">${sendTo ? L`Send til ${esc(sendTo)}` : L("Send rapporten")}</button>`}<button type="button" ${VERSION.demo ? 'class="pri"' : ""} id="repSave">Gem som billede</button>${navigator.clipboard && window.ClipboardItem ? `<button type="button" id="repCopy">${L("Kopiér billedet")}</button>` : ""}<button type="button" id="repNo">Annullér</button></div></div>`;
  document.body.append(box);
  const cv = $("#repCv"), cx = cv.getContext("2d");
  cv.width = shot.width; cv.height = shot.height;
  const RED = "#e03131", LW = Math.max(3, 4 * k);
  const arrow = (c, a, b, w) => {
    const ang = Math.atan2(b.y - a.y, b.x - a.x), hl = w * 5;
    c.strokeStyle = c.fillStyle = RED; c.lineWidth = w; c.lineCap = "round";
    c.beginPath(); c.moveTo(a.x, a.y); c.lineTo(b.x - Math.cos(ang) * hl * .6, b.y - Math.sin(ang) * hl * .6); c.stroke();
    c.beginPath(); c.moveTo(b.x, b.y); c.lineTo(b.x - hl * Math.cos(ang - .45), b.y - hl * Math.sin(ang - .45)); c.lineTo(b.x - hl * Math.cos(ang + .45), b.y - hl * Math.sin(ang + .45)); c.closePath(); c.fill();
  };
  const label = (c, p, t, w) => {
    c.font = `600 ${Math.round(w * 4.5)}px system-ui, sans-serif`; const m = c.measureText(t), pad = w * 1.5;
    c.fillStyle = RED; c.fillRect(p.x, p.y - w * 5.5, m.width + pad * 2, w * 7); c.fillStyle = "#fff"; c.fillText(t, p.x + pad, p.y);
  };
  const draw1 = (c, sh) => {
    if (sh.t === "arrow") arrow(c, sh.a, sh.b, LW);
    else if (sh.t === "ring") { c.strokeStyle = RED; c.lineWidth = LW; c.beginPath(); c.ellipse((sh.a.x + sh.b.x) / 2, (sh.a.y + sh.b.y) / 2, Math.abs(sh.b.x - sh.a.x) / 2 + 1, Math.abs(sh.b.y - sh.a.y) / 2 + 1, 0, 0, Math.PI * 2); c.stroke(); }
    else if (sh.t === "text") label(c, sh.a, sh.text, LW);
  };
  const redraw = () => { cx.drawImage(shot, 0, 0); shapes.forEach((sh) => draw1(cx, sh)); if (drag) draw1(cx, drag); };
  redraw();
  const pt = (e) => { const r = cv.getBoundingClientRect(); return { x: (e.clientX - r.left) * cv.width / r.width, y: (e.clientY - r.top) * cv.height / r.height }; };
  cv.onpointerdown = (e) => {
    e.preventDefault(); const p = pt(e);
    if (tool === "text") { const t = prompt(L("Tekst ved pilen:")); if (t) { shapes.push({ t: "text", a: p, text: t.slice(0, 80) }); redraw(); } return; }
    drag = { t: tool, a: p, b: p }; cv.setPointerCapture(e.pointerId);
  };
  cv.onpointermove = (e) => { if (!drag) return; drag.b = pt(e); redraw(); };
  cv.onpointerup = () => { if (!drag) return; if (Math.hypot(drag.b.x - drag.a.x, drag.b.y - drag.a.y) > 8) shapes.push(drag); drag = null; redraw(); };
  $$("[data-rt]", box).forEach((a) => (a.onclick = (e) => { e.preventDefault(); tool = a.dataset.rt; $$("[data-rt]", box).forEach((x) => x.classList.toggle("on", x === a)); }));
  $("#repUndo").onclick = () => { shapes.pop(); redraw(); };
  $("#repClr").onclick = () => { shapes.length = 0; redraw(); };
  const close = () => box.remove();
  $("#repNo").onclick = close;
  // what was pointed at: the element under the arrow head (or the ring's centre) on the page itself
  const pointed = () => {
    box.style.visibility = "hidden";
    const out = shapes.filter((sh) => sh.t !== "text").map((sh) => { const p = sh.t === "arrow" ? sh.b : { x: (sh.a.x + sh.b.x) / 2, y: (sh.a.y + sh.b.y) / 2 }; return repDescribe(document.elementFromPoint(p.x / k, p.y / k)); }).filter(Boolean);
    box.style.visibility = ""; return [...new Set(out)];
  };
  const build = () => {
    const words = $("#repTxt").value.trim();
    // the page, with only harmless parts of the query (an invitation link or a key must never end up in a picture that is sent on)
    const hq = new URLSearchParams(location.hash.split("?")[1] || ""), safe = ["tab", "who", "view", "sort"].filter((x) => hq.get(x)).map((x) => `${x}=${hq.get(x)}`).join("&");
    const page = (location.hash.split("?")[0] || "#/") + (safe ? "?" + safe : "");
    const facts = [`KOCH Spool Tracker ${VERSION.short || "?"} (${VERSION.sha ? VERSION.sha.slice(0, 7) : "dev"})`, `${L("Side")}: ${page} · ${L("sprog")} ${LANG} · ${vw}×${vh} · ${new Date().toLocaleString(LOCALE)}`,
      `${L("Browser")}: ${(navigator.userAgent.match(/(Chrome|Firefox|Safari|Edg)\/[\d.]+/g) || [navigator.userAgent.slice(0, 60)]).join(" ")} · ${/iPad|iPhone|Android|Mobile/.test(navigator.userAgent) ? L("telefon/tablet") : L("computer")}`];
    const pts = pointed();
    const lines = [...(words ? [words] : [L("(ingen tekst skrevet)")]), "", ...pts.map((p, i) => `➚ ${i + 1}: ${p}`), ...(pts.length ? [""] : []), ...facts, ...(REP_ERRS.length ? ["", L("Seneste fejl:"), ...REP_ERRS] : [])];
    // the picture, then a panel with the text below it
    const W = cv.width, fs = Math.round(13 * k), lh = Math.round(fs * 1.45), pad = Math.round(14 * k);
    const m = document.createElement("canvas").getContext("2d"); m.font = `${fs}px system-ui, sans-serif`;
    const wrap = []; lines.forEach((ln) => { if (!ln) { wrap.push(""); return; } let cur = ""; ln.split(" ").forEach((w) => { const t = cur ? cur + " " + w : w; if (m.measureText(t).width > W - pad * 2 && cur) { wrap.push(cur); cur = w; } else cur = t; }); wrap.push(cur); });
    const out = document.createElement("canvas"); out.width = W; out.height = cv.height + pad * 2 + wrap.length * lh;
    const o = out.getContext("2d"); o.fillStyle = "#fff"; o.fillRect(0, 0, out.width, out.height); o.drawImage(cv, 0, 0);
    o.fillStyle = "#e8590c"; o.fillRect(0, cv.height, W, Math.max(2, 2 * k));
    o.font = `${fs}px system-ui, sans-serif`; o.fillStyle = "#1f2933";
    wrap.forEach((ln, i) => { if (i === 0 && words) o.font = `600 ${fs}px system-ui, sans-serif`; else o.font = `${fs}px system-ui, sans-serif`; o.fillText(ln, pad, cv.height + pad + (i + 0.8) * lh); });
    return out;
  };
  const fname = () => `koch-spool-rapport-${new Date().toISOString().slice(0, 16).replace(/[-:T]/g, "").replace(/^(\d{8})/, "$1-")}.png`;
  $("#repSave").onclick = () => build().toBlob((b) => {
    const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(b), download: fname() }); document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 4000); close(); toast(L("Rapporten er gemt som billede – send den til den, der hjælper dig"));
  }, "image/png");
  const sb = $("#repSend");
  if (sb) sb.onclick = () => build().toBlob((bl) => {
    const fr = new FileReader();
    fr.onload = async () => {
      sb.disabled = true; sb.textContent = L("Sender …");
      try {
        const r = await post("/api/report", { png: fr.result, text: $("#repTxt").value.trim() });
        close();
        toast(r.where === "host" ? L`Rapporten er sendt til ${r.to}` : r.mailed ? L("Rapporten er gemt under Indstillinger → System → Rapporter og mailet til dig") : L("Rapporten er gemt under Indstillinger → System → Rapporter"));
      } catch (e) { sb.disabled = false; sb.textContent = L("Prøv igen"); toast(LS(e.message), true); }
    };
    fr.readAsDataURL(bl);
  }, "image/png");
  const cp = $("#repCopy");
  if (cp) cp.onclick = () => build().toBlob(async (b) => { try { await navigator.clipboard.write([new ClipboardItem({ "image/png": b })]); close(); toast(L("Billedet er kopieret – sæt det ind i en mail eller chat")); } catch (e) { toast(L("Kunne ikke kopiere – brug Gem rapport"), true); } }, "image/png");
}

// Settings → System: the reports that came in – from people who share with you, and your own
async function reportsCard(el) {
  if (!el) return;
  const r = await api("/api/reports").catch(() => ({ items: [] }));
  el.innerHTML = r.items.length ? r.items.map((x) => `<div class="row sp repitem" style="gap:var(--sp-2);flex-wrap:nowrap;padding:var(--sp-1) 0;border-top:1px solid var(--line)">
      <a href="/api/reports/${x.id}.png" target="_blank" rel="noopener"><img src="/api/reports/${x.id}.png" alt="" loading="lazy" style="width:7rem;height:4.5rem;object-fit:cover;object-position:top;border:1px solid var(--line);border-radius:6px"></a>
      <div style="flex:1;min-width:0"><b>${esc(x.who || L("Fra denne app"))}</b> <span class="small muted">${dt(x.created)}</span>${x.seen ? "" : ` <span class="pill warn">${L("ny")}</span>`}
        <div class="small" style="white-space:pre-line;overflow:hidden;max-height:3.2em">${esc((x.text || "").split("\n")[0] || L("(ingen tekst)"))}</div></div>
      <div class="row" style="gap:.3rem;flex-wrap:nowrap"><a class="btn sm" href="/api/reports/${x.id}.png" download="koch-spool-rapport-${x.id}.png">${L("Hent")}</a><button class="sm" data-rdel="${x.id}" title="${esc(L("Slet rapporten"))}">✕</button></div></div>`).join("")
    : `<p class="small muted" style="margin:0">${L("Ingen rapporter endnu. Når nogen, der deler med dig, trykker »✎ Rapportér« og »Send«, lander rapporten her – og i din mail, hvis afsendermailen er sat op.")}</p>`;
  $$("[data-rdel]", el).forEach((b) => (b.onclick = async () => { await run(() => del(`/api/reports/${b.dataset.rdel}`), L("Slettet")); reportsCard(el); }));
}
function footer() {
  updBanner();
  $("#foot").innerHTML = `<span class="fl"><span class="fv">` + L`<span class="fcredit">KOCH Spool Tracker · KOCH Engineering, Henrik J. Koch, Denmark · </span>version <a href="https://github.com/${esc(VERSION.repo || "")}/commit/${esc(VERSION.sha || "")}" target="_blank" rel="noopener" title="${esc((VERSION.msg ? L("Denne version: ") + VERSION.msg : "") + ((VERSION.coming || []).length ? L("\n\nPå vej:\n") + VERSION.coming.map((c) => "• " + c.sha + " " + c.msg).join("\n") : ""))}">${esc(VERSION.short || "?")}</a>${VERSION.update ? "" : VERSION.building ? "" : VERSION.checked ? L(" · ✓ nyeste") : VERSION.check_failed ? L` · <span title="GitHub svarer ikke på opdateringstjekket lige nu (fx for mange opslag fra samme internetforbindelse)">? kan ikke tjekke GitHub lige nu</span>` : ""}</span>` + (SYS ? ` <span class="fs"><a href="#/settings?tab=system" class="sysline">${serverLine(SYS)}</a></span>` : "") + `</span><a href="#" class="replink frep">${L("✎ Rapportér et problem")}</a>`;
  // the footer may wrap, but never with a "·" at the start of a line: the dot stays with the word before it
  $("#foot").innerHTML = $("#foot").innerHTML.replace(/ · /g, "\u00a0· ").replace(/ %/g, "\u00a0%");
  // the version part and the server part are two groups with space between them and no dot: a line never starts or ends with "·"
}
// one listener for every "Report" link (footer, error cards)
document.addEventListener("click", (e) => { const a = e.target.closest && e.target.closest(".replink"); if (a) { e.preventDefault(); reportProblem(); } });
async function boot() {
  try { VERSION = await api("/api/version?fresh=1"); } catch { VERSION = {}; }
  // the page is older than the server (a cached page, or a tab opened before an update): load the new one once, past any cache
  if (CODE_SHA && !CODE_SHA.startsWith("__") && VERSION.sha && VERSION.sha !== CODE_SHA && sessionStorage.getItem("ksReload") !== VERSION.sha) {
    sessionStorage.setItem("ksReload", VERSION.sha); location.replace("/?v=" + VERSION.sha.slice(0, 7) + location.hash); return;
  }
  if (CODE_SHA && !CODE_SHA.startsWith("__")) VERSION = { ...VERSION, running: CODE_SHA };
  // on the demo address: tell the server so (a cookie), even if the tunnel does not pass the address on
  if (VERSION.demo_host && location.hostname.toLowerCase() === VERSION.demo_host && !VERSION.demo) {
    if (!sessionStorage.getItem("ksdemo-tried")) { sessionStorage.setItem("ksdemo-tried", "1"); document.cookie = "ksdemoview=1; path=/; max-age=86400; samesite=lax" + (location.protocol === "https:" ? "; secure" : ""); location.reload(); return; }
  }
  // the language is a server setting (the same on the phone and the PC); the browser keeps a copy so the page starts in it
  if (VERSION.lang && VERSION.lang !== LANG && sessionStorage.getItem("ks-lang-sync") !== VERSION.lang) { sessionStorage.setItem("ks-lang-sync", VERSION.lang); setLang(VERSION.lang); location.reload(); return; }
  document.documentElement.lang = LANG;
  if (VERSION.demo) {          // demo address: a band at the top, no settings, nothing to install
    document.documentElement.classList.add("demo");   // on <html>: the router sets <body> class per page
    // the demo menu: Status (what can be read live) and Settings (the real page, view only)
    $$('#nav a[href="#/settings"]').forEach((a) => { if (!$('#nav a[href="#/status"]')) a.insertAdjacentHTML("beforebegin", `<a href="#/status">${L("Status")}</a>`); });
    document.body.insertAdjacentHTML("afterbegin", `<div class="demobar">${L("DEMO – KOCH Spool Tracker med et rigtigt filamentlager. Klik rundt i alt; ændringer gemmes ikke.")} <a href="https://koch-engineering.github.io/koch-spool/docs/brochure/" target="_blank" rel="noopener">${L("Om appen (brochure) ↗")}</a> · <a href="https://koch-engineering.github.io/koch-spool/docs/install/" target="_blank" rel="noopener">${L("Installér den selv ↗")}</a> · <a href="https://github.com/KOCH-Engineering/koch-spool" target="_blank" rel="noopener">GitHub ↗</a></div>`);
    // closing the tab gives the place to the next in the queue (a reload comes back within 10 s and keeps it)
    addEventListener("pagehide", () => { try { navigator.sendBeacon("/api/demo/leave"); } catch (e) { /* old browser */ } });
  }
  $$("#nav a").forEach((a) => (a.innerHTML = L(a.innerHTML)));
  $("#scanIn").placeholder = L($("#scanIn").placeholder); $("#scanIn").title = L($("#scanIn").title);
  // the ? menu: glossary, guide, brochure and "Report a problem" – help in one place, not in the footer
  const hb = $("#helpBtn"), hm = $("#helpMenu");
  if (hb && hm) {
    hb.innerHTML = IC.help; hb.title = L("Hjælp"); hb.setAttribute("aria-label", L("Hjælp"));
    $$("a", hm).forEach((a) => (a.innerHTML = L(a.innerHTML)));
    const shut = () => { hm.hidden = true; hb.setAttribute("aria-expanded", "false"); };
    hb.onclick = (e) => { e.stopPropagation(); hm.hidden = !hm.hidden; hb.setAttribute("aria-expanded", String(!hm.hidden)); };
    document.addEventListener("click", (e) => { if (!hm.hidden && !hm.contains(e.target)) shut(); });
    hm.addEventListener("click", () => setTimeout(shut, 0));
    addEventListener("keydown", (e) => { if (e.key === "Escape") shut(); });
    if (VERSION.demo) $$(".replink", hm).forEach((a) => a.remove());
  }
  try { SYS = await api("/api/system"); } catch { SYS = null; }
  const stn = async () => { if (VERSION.demo) return; try { const d = await api("/api/station"); STN = d.configured ? d : null; } catch { STN = null; } };
  await stn();
  navStation();
  footer();
  render();
  labelBadge();
  // keep an eye on new versions while the page is open; reload by itself once the new version is running
  setInterval(async () => {
    try {
      const v = await api("/api/version");
      // a new version is running on the server: reload – but not in the middle of something (an open dialog, the camera on, a scan result open)
      const busy = document.querySelector("dialog[open]") || (location.hash.startsWith("#/scan") && (scanner || document.querySelector("#sRes.sheet")));
      if (VERSION.sha && v.sha && v.sha !== VERSION.sha) { if (!busy) { location.replace("/?v=" + v.sha.slice(0, 7) + location.hash); return; } }
      else VERSION = { ...v, running: VERSION.running }; try { SYS = await api("/api/system"); } catch {}
      await stn();
      footer();
      // the bar changes by itself (footer → updBanner); the page is not drawn again, so nothing moves and nothing typed is lost
    } catch {}
  }, 30000);
}
boot();

// Touch screens have no hover: a tap on a material name (or anything else that only explains itself on hover) shows the text in a small box
// under it; a tap anywhere else, scrolling or Escape closes it. Mouse users keep the ordinary hover text.
(() => {
  const touch = () => matchMedia("(hover: none)").matches;
  let box = null, owner = null;
  const close = () => { if (box) { box.remove(); box = null; } if (owner) { if (owner.dataset.tt != null) { owner.title = owner.dataset.tt; delete owner.dataset.tt; } owner = null; } };
  const show = (el) => {
    const txt = el.title || el.dataset.tt || ""; if (!txt) return;
    close(); owner = el; el.dataset.tt = txt; el.removeAttribute("title");      // no native bubble on top of ours
    box = document.createElement("div"); box.className = "ttip"; box.setAttribute("role", "tooltip"); box.textContent = txt;
    document.body.appendChild(box);
    const r = el.getBoundingClientRect(), w = box.offsetWidth, h = box.offsetHeight, vw = document.documentElement.clientWidth;
    const left = Math.max(8, Math.min(r.left + r.width / 2 - w / 2, vw - w - 8));
    const below = r.bottom + 6 + h < innerHeight - 8;
    box.style.left = left + scrollX + "px"; box.style.top = (below ? r.bottom + 6 : r.top - h - 6) + scrollY + "px";
  };
  document.addEventListener("click", (e) => {
    if (!touch()) return;
    const el = e.target.closest && e.target.closest(".mt, [title], [data-tt]");
    const self = el && (el === owner);
    const act = e.target.closest("a, button, input, select, textarea, label, summary, [role=button], [data-lg], [tabindex], #dlg, .ttip");
    // a material name always explains itself; other hover texts only where the tap doesn't already do something (a link, a button, a field)
    if (el && (el.classList.contains("mt") || !act)) {
      e.preventDefault(); e.stopPropagation();
      if (self) close(); else show(el);
      return;
    }
    if (box && !(e.target.closest && e.target.closest(".ttip"))) close();
  }, true);
  addEventListener("scroll", close, { passive: true }); addEventListener("hashchange", close);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") close(); });
})();
