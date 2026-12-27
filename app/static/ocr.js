// Reads a hand-written spool ID (K012) from the camera picture.
// Tesseract (open source OCR) reads the line with only "K" and digits allowed. On top of that sits a small
// classifier that learns Henrik's own handwriting: every time a reading is confirmed or corrected, the picture of
// each character is saved with the right answer, and later readings compare each character with those examples
// (nearest neighbours). The more readings are confirmed, the more it trusts its own examples over Tesseract.
(function () {
  const V = "/static/vendor/tesseract/";
  const N = 16;                       // characters are compared as 16x16 grey pictures
  let worker = null, samples = null;

  function loadScript(src) {
    return new Promise((res, rej) => { const s = document.createElement("script"); s.src = src; s.onload = res; s.onerror = rej; document.head.append(s); });
  }
  async function getWorker() {
    if (worker) return worker;
    if (!window.Tesseract) await loadScript(V + "tesseract.min.js");
    worker = await Tesseract.createWorker("eng", 1, { workerPath: V + "worker.min.js", corePath: V, langPath: V + "lang", gzip: true });
    await worker.setParameters({ tessedit_char_whitelist: "Kk0123456789", tessedit_pageseg_mode: "7" });
    return worker;
  }
  async function getSamples() {
    if (samples) return samples;
    try { samples = (await (await fetch("/api/ocr/samples", { credentials: "same-origin" })).json()).items || []; } catch { samples = []; }
    return samples;
  }

  // the middle of the camera picture, grey, contrast stretched and turned black-on-white
  function grab(video) {
    const vw = video.videoWidth, vh = video.videoHeight;
    if (!vw) throw new Error("Kameraet viser ikke noget endnu");
    const cw = Math.round(vw * 0.7), ch = Math.round(vh * 0.4);
    const sx = Math.round((vw - cw) / 2), sy = Math.round((vh - ch) / 2);
    const scale = Math.min(2, 1400 / cw);
    const c = document.createElement("canvas"); c.width = Math.round(cw * scale); c.height = Math.round(ch * scale);
    const g = c.getContext("2d", { willReadFrequently: true });
    g.drawImage(video, sx, sy, cw, ch, 0, 0, c.width, c.height);
    const im = g.getImageData(0, 0, c.width, c.height), d = im.data;
    const hist = new Array(256).fill(0), grey = new Uint8Array(c.width * c.height);
    for (let i = 0, j = 0; i < d.length; i += 4, j++) { const y = (d[i] * 299 + d[i + 1] * 587 + d[i + 2] * 114) / 1000 | 0; grey[j] = y; hist[y]++; }
    // Otsu threshold
    const total = grey.length; let sum = 0; for (let t = 0; t < 256; t++) sum += t * hist[t];
    let sB = 0, wB = 0, best = 0, thr = 128;
    for (let t = 0; t < 256; t++) { wB += hist[t]; if (!wB) continue; const wF = total - wB; if (!wF) break; sB += t * hist[t];
      const mB = sB / wB, mF = (sum - sB) / wF, v = wB * wF * (mB - mF) * (mB - mF); if (v > best) { best = v; thr = t; } }
    let dark = 0; for (let j = 0; j < grey.length; j++) if (grey[j] < thr) dark++;
    const invert = dark > total / 2;          // light writing on a dark spool: flip it
    for (let i = 0, j = 0; i < d.length; i += 4, j++) { let on = grey[j] < thr; if (invert) on = !on; const v = on ? 0 : 255; d[i] = d[i + 1] = d[i + 2] = v; d[i + 3] = 255; }
    g.putImageData(im, 0, 0);
    return c;
  }

  // one character's box -> 16x16 vector of ink (0..1)
  function glyph(canvas, b) {
    const w = b.x1 - b.x0, h = b.y1 - b.y0;
    if (w < 3 || h < 3) return null;
    const s = Math.max(w, h), c = document.createElement("canvas"); c.width = c.height = N;
    const g = c.getContext("2d", { willReadFrequently: true });
    g.fillStyle = "#fff"; g.fillRect(0, 0, N, N);
    const dw = (w / s) * (N - 2), dh = (h / s) * (N - 2);
    g.drawImage(canvas, b.x0, b.y0, w, h, (N - dw) / 2, (N - dh) / 2, dw, dh);
    const d = g.getImageData(0, 0, N, N).data, v = [];
    for (let i = 0; i < d.length; i += 4) v.push(+(1 - d[i] / 255).toFixed(2));
    return v;
  }
  function knn(vec, all) {
    if (!vec || all.length < 5) return null;
    const ds = all.map((s) => { let x = 0; for (let i = 0; i < vec.length; i++) { const e = vec[i] - s.v[i]; x += e * e; } return [Math.sqrt(x), s.ch]; }).sort((a, b) => a[0] - b[0]);
    const top = ds.slice(0, 3), votes = {};
    top.forEach(([dd, ch]) => (votes[ch] = (votes[ch] || 0) + 1 / (dd + 0.5)));
    const ch = Object.keys(votes).sort((a, b) => votes[b] - votes[a])[0];
    return { ch, dist: top[0][0] };
  }

  function symbolsOf(data) {
    const out = [];
    (data.blocks || []).forEach((b) => (b.paragraphs || []).forEach((p) => (p.lines || []).forEach((l) => (l.words || []).forEach((w) => (w.symbols || []).forEach((s) => out.push(s))))));
    if (!out.length && data.symbols) return data.symbols;
    return out;
  }

  // read the camera picture: returns { text, tess, glyphs, conf }
  async function read(video) {
    const canvas = grab(video);
    const [w, all] = await Promise.all([getWorker(), getSamples()]);
    const r = await w.recognize(canvas, {}, { blocks: true, text: true });
    const syms = symbolsOf(r.data).filter((s) => /[Kk0-9]/.test(s.text));
    const glyphs = syms.map((s) => glyph(canvas, s.bbox));
    let text = "", tess = "";
    syms.forEach((s, i) => {
      const t = s.text.toUpperCase(); tess += t;
      const k = knn(glyphs[i], all);
      // own examples win when they are close, or when Tesseract itself is unsure
      text += k && (k.dist < 2.2 || (s.confidence < 60 && k.dist < 3.2)) ? k.ch : t;
    });
    if (!text) { tess = (r.data.text || "").replace(/[^Kk0-9]/g, "").toUpperCase(); text = tess; }
    return { text, tess, glyphs, conf: Math.round(r.data.confidence || 0), preview: canvas.toDataURL("image/png") };
  }

  // the right answer is known (confirmed or typed in): learn from each character
  async function learn(res, answer) {
    const want = answer.toUpperCase().replace(/[^K0-9]/g, "");
    if (!res || !res.glyphs || res.glyphs.length !== want.length) return 0;   // can't tell which picture is which character
    const items = res.glyphs.map((v, i) => v && { ch: want[i], v }).filter(Boolean);
    if (!items.length) return 0;
    try {
      await fetch("/api/ocr/samples", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ items, read: res.tess, answer: want }) });
      (samples = samples || []).push(...items);
    } catch {}
    return items.length;
  }

  window.KochOCR = { read, learn, count: async () => (await getSamples()).length };
})();
