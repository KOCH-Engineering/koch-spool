// Language helper for KOCH Spool (needs: npm i acorn acorn-walk)
// node tools/i18n_tool.mjs extract app/static/app.js   -> every text key, to find ones missing in i18n-en.js
// node tools/i18n_tool.mjs tag dict.json app/static/app.js -> wraps new UI strings in L`` / L("")
// node tool.mjs extract file.js...        -> prints JSON {key: [contexts]}
// node tool.mjs tag dict.json file.js     -> rewrites file.js with L`` / L("")
import fs from "fs";
import { createRequire } from "module";
import * as acorn from "acorn";
import * as walk from "acorn-walk";
const require = createRequire(import.meta.url);
const I = require(new URL("../app/static/i18n.js", import.meta.url).pathname);
I.setDict({});
const M = "\u0001";

function tplOf(node) { // TemplateLiteral -> string with markers
  let s = node.quasis[0].value.cooked;
  for (let i = 1; i < node.quasis.length; i++) s += M + (i - 1) + M + node.quasis[i].value.cooked;
  return s;
}
function keysOf(s) { const ks = []; globalThis.__collect = (k) => ks.push(k); I.trTemplate(s); globalThis.__collect = null; return ks; }

function parse(src) { return acorn.parse(src, { ecmaVersion: "latest", sourceType: "script", locations: true }); }

// string literals we must not touch
function skipLiteral(node, anc) {
  const p = anc[anc.length - 2];
  if (!p) return true;
  if ((p.type === "Property" || p.type === "MethodDefinition" || p.type === "PropertyDefinition") && p.key === node && !p.computed) return true;
  if (p.type === "BinaryExpression" && ["===", "!==", "==", "!=", "in"].includes(p.operator)) return true;
  if (p.type === "SwitchCase" && p.test === node) return true;
  if (p.type === "MemberExpression" && p.property === node) return true;
  if (p.type === "CallExpression" && p.callee.type === "Identifier" && p.callee.name === "L") return true;
  if (p.type === "CallExpression" && p.callee.type === "MemberExpression") {
    const n = p.callee.property.name;
    if (["includes", "startsWith", "endsWith", "indexOf", "querySelector", "querySelectorAll", "getItem", "setItem", "removeItem", "split", "join", "replace", "test", "match", "get", "set", "has", "add", "delete", "toLocaleString", "getElementById", "closest", "addEventListener", "setAttribute", "getAttribute"].includes(n)) return true;
  }
  if (p.type === "CallExpression" && p.callee.type === "Identifier" && ["$", "$$", "api", "post", "put", "del", "fetch", "lsGet", "lsSet", "route"].includes(p.callee.name) && p.arguments[0] === node) return true;
  return false;
}

const [mode, ...rest] = process.argv.slice(2);
if (mode === "extract") {
  const out = {};
  for (const f of rest) {
    const src = fs.readFileSync(f, "utf8");
    walk.ancestor(parse(src), {
      TemplateLiteral(n, anc) {
        const p = anc[anc.length - 2];
        if (p && p.type === "TaggedTemplateExpression" && p.tag.name !== "L") return;
        for (const k of keysOf(tplOf(n))) (out[k] ||= []).push(f.split("/").pop() + ":" + n.loc.start.line);
      },
      Literal(n, anc) {
        if (typeof n.value !== "string" || skipLiteral(n, anc)) return;
        for (const k of keysOf(n.value)) (out[k] ||= []).push(f.split("/").pop() + ":" + n.loc.start.line + "s");
      },
    });
  }
  console.log(JSON.stringify(out, null, 1));
} else if (mode === "tag") {
  const [dictFile, f] = rest;
  const D = JSON.parse(fs.readFileSync(dictFile, "utf8"));
  let src = fs.readFileSync(f, "utf8");
  const edits = [];
  walk.ancestor(parse(src), {
    TemplateLiteral(n, anc) {
      const p = anc[anc.length - 2];
      if (p && p.type === "TaggedTemplateExpression") return;
      if (keysOf(tplOf(n)).some((k) => D[k] != null)) edits.push([n.start, "L"]);
    },
    Literal(n, anc) {
      if (typeof n.value !== "string" || skipLiteral(n, anc)) return;
      if (keysOf(n.value).some((k) => D[k] != null)) { edits.push([n.start, "L("]); edits.push([n.end, ")"]); }
    },
  });
  edits.sort((a, b) => b[0] - a[0]);
  for (const [at, t] of edits) src = src.slice(0, at) + t + src.slice(at);
  fs.writeFileSync(f, src);
  console.error("edits", edits.length);
}
