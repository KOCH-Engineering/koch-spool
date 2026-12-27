/* KOCH Spool – language support (English / Danish).
 * The source text in app.js is Danish. Every template literal is tagged L`…` and every UI string literal is wrapped L("…").
 * With English chosen, L translates the text between HTML tags and the title/placeholder/alt/aria-label attributes
 * through the dictionary in i18n-en.js. Interpolated values (user data) are never translated.
 * Keys: the text with whitespace collapsed and each ${…} written as {}. Values may use {} (in order) or {0}, {1} … */
(function (g) {
  "use strict";
  const LS = "ks-lang";
  let lang = "en";
  try { lang = localStorage.getItem(LS) || "en"; } catch (e) { /* private mode */ }
  if (lang !== "da" && lang !== "en") lang = "en";
  const M = "\u0001";
  const ATTR = /(\s(?:title|placeholder|alt|aria-label|label|data-tip)=")([^"]*)(")/g;
  const hasLetter = /\p{L}/u;
  let DICT = null, PAT = null;

  function dict() {
    if (DICT) return DICT;
    DICT = (g.I18N_EN || {});
    PAT = [];
    for (const k of Object.keys(DICT)) {
      if (k.startsWith("~")) {          // pattern for text from the server: "~Flyttet fra {} til {}"
        const parts = k.slice(1).split("{}").map((p) => p.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
        PAT.push([new RegExp("^" + parts.join("(.+?)") + "$", "s"), DICT[k]]);
      }
    }
    return DICT;
  }

  // translate one piece of text; marks = the placeholder markers found in it, in order
  function trText(core, marks) {
    const d = dict();
    const key = core.replace(/\u0001\d+\u0001/g, "{}");
    if (g.__collect) g.__collect(key);
    let v = d[key];
    if (v == null) return null;
    let i = 0;
    return v.replace(/\{(\d*)\}/g, (m, n) => (n === "" ? marks[i++] : marks[+n]) ?? "");
  }

  function trPiece(t) {
    if (!hasLetter.test(t.replace(/\u0001\d+\u0001/g, ""))) return t;
    const m = t.match(/^(\s*)([\s\S]*?)(\s*)$/);
    const core = m[2].replace(/\s+/g, " ");
    const marks = core.match(/\u0001\d+\u0001/g) || [];
    const r = trText(core, marks);
    return r == null ? t : m[1] + r + m[3];
  }

  // translate a whole template (markers in place of values)
  function trTemplate(s) {
    let out = "", i = 0;
    while (i < s.length) {
      const lt = s.indexOf("<", i);
      if (lt < 0) { out += trPiece(s.slice(i)); break; }
      // a "<" only starts a tag when followed by a letter, "/" or "!"
      if (!/[A-Za-z\/!]/.test(s[lt + 1] || "")) { const nx = s.indexOf("<", lt + 1); const end = nx < 0 ? s.length : nx; out += trPiece(s.slice(i, end)); i = end; continue; }
      out += trPiece(s.slice(i, lt));
      let gt = s.indexOf(">", lt), q = null;
      for (let j = lt; j < s.length; j++) { const c = s[j]; if (q) { if (c === q) q = null; } else if (c === '"' || c === "'") q = c; else if (c === ">") { gt = j; break; } }
      if (gt < 0) gt = s.length - 1;
      out += s.slice(lt, gt + 1).replace(ATTR, (all, a, v, b) => a + trPiece(v) + b);
      i = gt + 1;
    }
    return out;
  }

  const cache = new WeakMap(), scache = new Map();
  function L(strings, ...vals) {
    if (typeof strings === "string" || strings == null) {
      if (lang === "da" || !strings) return strings;
      let r = scache.get(strings);
      if (r == null) { r = trTemplate(strings); scache.set(strings, r); }
      return r;
    }
    if (lang === "da") { let s = strings[0]; for (let i = 0; i < vals.length; i++) s += vals[i] + strings[i + 1]; return s; }
    let t = cache.get(strings);
    if (t == null) {
      let s = strings[0];
      for (let i = 1; i < strings.length; i++) s += M + (i - 1) + M + strings[i];
      t = trTemplate(s);
      cache.set(strings, t);
    }
    return t.replace(/\u0001(\d+)\u0001/g, (m, n) => String(vals[+n]));
  }

  // text that comes from the server (errors, history, messages): exact entry or a "~" pattern
  function LS_(s) {
    if (lang === "da" || typeof s !== "string" || !s) return s;
    const d = dict();
    const k = s.trim().replace(/\s+/g, " ");
    if (d[k] != null) return d[k];
    for (const [re, v] of PAT) {
      const m = k.match(re);
      if (m) { let i = 1; return v.replace(/\{(\d*)\}/g, (x, n) => LS_((n === "" ? m[i++] : m[+n + 1]) ?? "")); }
    }
    // a server message can be several sentences / parts joined with " – " or ": "
    for (const sep of [" – ", ": "]) {
      const at = k.indexOf(sep);
      if (at > 0) { const a = LS_(k.slice(0, at)), b = LS_(k.slice(at + sep.length)); if (a !== k.slice(0, at) || b !== k.slice(at + sep.length)) return a + sep + b; }
    }
    return s;
  }

  // translate the server's own texts inside an API answer (only these fields; user data is left alone)
  const FIELDS = new Set(["detail", "note", "text", "warnings", "errors", "state_da", "error", "media_name", "reason", "notes"]);
  function trData(d, key) {
    if (lang === "da" || d == null) return d;
    if (typeof d === "string") return key && FIELDS.has(key) ? LS_(d) : d;
    if (Array.isArray(d)) return d.map((x) => trData(x, key));
    if (typeof d === "object") { for (const k of Object.keys(d)) d[k] = trData(d[k], FIELDS.has(k) ? k : (FIELDS.has(key) && Array.isArray(d) ? key : null)); return d; }
    return d;
  }
  g.trData = trData;
  g.L = L;
  g.LS = LS_;
  g.LANG = lang;
  g.LOCALE = lang === "da" ? "da-DK" : "en-GB";
  g.setLang = (l) => { try { localStorage.setItem(LS, l); } catch (e) { /* ignore */ } };
  if (typeof module !== "undefined") module.exports = { trTemplate, setDict: (d) => { DICT = null; g.I18N_EN = d; }, force: (l) => { lang = l; } };
})(typeof window !== "undefined" ? window : globalThis);
