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

  // ---------------------------------------------------------------- practice sheet: photo -> one example per box
  // 4 black corner squares give the sheet's position; a homography maps sheet mm to photo pixels.
  function homography(src, dst) {          // src/dst: 4 points [x,y]; returns h such that dst ~ H*src
    const A = [], b = [];
    for (let i = 0; i < 4; i++) {
      const [x, y] = src[i], [u, v] = dst[i];
      A.push([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.push(u);
      A.push([0, 0, 0, x, y, 1, -v * x, -v * y]); b.push(v);
    }
    for (let c = 0; c < 8; c++) {           // Gaussian elimination
      let p = c; for (let r = c + 1; r < 8; r++) if (Math.abs(A[r][c]) > Math.abs(A[p][c])) p = r;
      [A[c], A[p]] = [A[p], A[c]]; [b[c], b[p]] = [b[p], b[c]];
      for (let r = 0; r < 8; r++) if (r !== c) { const f = A[r][c] / A[c][c]; for (let k = c; k < 8; k++) A[r][k] -= f * A[c][k]; b[r] -= f * b[c]; }
    }
    const h = b.map((v, i) => v / A[i][i]); h.push(1); return h;
  }
  const apply = (h, x, y) => { const w = h[6] * x + h[7] * y + 1; return [(h[0] * x + h[1] * y + h[2]) / w, (h[3] * x + h[4] * y + h[5]) / w]; };

  function binarize(img, maxW) {
    const sc = Math.min(1, maxW / img.width), W = Math.round(img.width * sc), H = Math.round(img.height * sc);
    const c = document.createElement("canvas"); c.width = W; c.height = H;
    const g = c.getContext("2d", { willReadFrequently: true }); g.drawImage(img, 0, 0, W, H);
    const d = g.getImageData(0, 0, W, H).data, grey = new Uint8Array(W * H);
    for (let i = 0, j = 0; i < d.length; i += 4, j++) grey[j] = (d[i] * 299 + d[i + 1] * 587 + d[i + 2] * 114) / 1000;
    // local threshold (paper brightness varies across a photo): compare with the mean of a large window, via an integral image
    const I = new Float64Array((W + 1) * (H + 1));
    for (let y = 0; y < H; y++) { let row = 0; for (let x = 0; x < W; x++) { row += grey[y * W + x]; I[(y + 1) * (W + 1) + x + 1] = I[y * (W + 1) + x + 1] + row; } }
    const r = Math.max(8, Math.round(W / 16)), ink = new Uint8Array(W * H);
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const x0 = Math.max(0, x - r), x1 = Math.min(W, x + r), y0 = Math.max(0, y - r), y1 = Math.min(H, y + r);
      const m = (I[y1 * (W + 1) + x1] - I[y0 * (W + 1) + x1] - I[y1 * (W + 1) + x0] + I[y0 * (W + 1) + x0]) / ((x1 - x0) * (y1 - y0));
      ink[y * W + x] = grey[y * W + x] < m * 0.72 ? 1 : 0;
    }
    return { W, H, ink, grey, scale: sc };
  }

  function findMarkers(B) {
    const { W, H, ink } = B, lab = new Int32Array(W * H), blobs = [];
    const minA = (W * 0.025) ** 2 * 0.5, maxA = (W * 0.09) ** 2;
    for (let i = 0; i < W * H; i++) {
      if (!ink[i] || lab[i]) continue;
      const id = blobs.length + 1, st = [i]; lab[i] = id;
      let n = 0, sx = 0, sy = 0, x0 = W, x1 = 0, y0 = H, y1 = 0;
      while (st.length) {
        const k = st.pop(), x = k % W, y = (k / W) | 0; n++; sx += x; sy += y;
        if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
        for (const q of [k - 1, k + 1, k - W, k + W]) if (q >= 0 && q < W * H && ink[q] && !lab[q] && Math.abs((q % W) - x) <= 1) { lab[q] = id; st.push(q); }
      }
      const bw = x1 - x0 + 1, bh = y1 - y0 + 1;
      blobs.push({ n, cx: sx / n, cy: sy / n, bw, bh, fill: n / (bw * bh) });
    }
    const sq = blobs.filter((b) => b.n > minA && b.n < maxA && b.fill > 0.7 && b.bw / b.bh > 0.6 && b.bw / b.bh < 1.6);
    const pick = (cx, cy) => sq.slice().sort((a, b) => Math.hypot(a.cx - cx, a.cy - cy) - Math.hypot(b.cx - cx, b.cy - cy))[0];
    const m = [pick(0, 0), pick(W, 0), pick(0, H), pick(W, H)];
    if (m.some((x) => !x) || new Set(m).size < 4) throw new Error("Kunne ikke finde de fire sorte hjørner – tag billedet lige oppefra med hele arket i billedet");
    return m.map((b) => [b.cx, b.cy]);
  }

  // photo of the sheet -> [{ ch, v (16x16 vector), url (preview) }]
  async function readSheet(img, g) {
    const B = binarize(img, 1800);
    const h = homography(g.markers, findMarkers(B));
    const out = [], S = 48;
    const cell = document.createElement("canvas"); cell.width = cell.height = S;
    const cg = cell.getContext("2d", { willReadFrequently: true });
    for (let r = 0; r < g.rows.length; r++) for (let col = 0; col < g.cols; col++) {
      const ins = g.inset || 2, x0 = g.x0 + col * g.cw + ins, y0 = g.y0 + r * g.ch + ins, w = g.cw - 2 * ins, hh = g.ch - 2 * ins;   // inside the printed box
      const im = cg.createImageData(S, S); let n = 0, bx0 = S, bx1 = -1, by0 = S, by1 = -1;
      for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
        const [u, v] = apply(h, x0 + ((x + 0.5) / S) * w, y0 + ((y + 0.5) / S) * hh);
        const px = Math.round(u), py = Math.round(v), on = px >= 0 && py >= 0 && px < B.W && py < B.H && B.ink[py * B.W + px];
        const o = (y * S + x) * 4; im.data[o] = im.data[o + 1] = im.data[o + 2] = on ? 0 : 255; im.data[o + 3] = 255;
        if (on) { n++; if (x < bx0) bx0 = x; if (x > bx1) bx1 = x; if (y < by0) by0 = y; if (y > by1) by1 = y; }
      }
      if (n < S * S * 0.012) continue;             // empty box
      cg.putImageData(im, 0, 0);
      const v = glyph(cell, { x0: bx0, y0: by0, x1: bx1 + 1, y1: by1 + 1 });
      if (v) out.push({ ch: g.rows[r], v, url: cell.toDataURL("image/png") });
    }
    return out;
  }
  async function saveSamples(items) {
    let saved = 0;
    for (let i = 0; i < items.length; i += 150) {
      const r = await fetch("/api/ocr/samples", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ items: items.slice(i, i + 150).map(({ ch, v }) => ({ ch, v })) }) });
      if (!r.ok) throw new Error("Kunne ikke gemme");
      saved += (await r.json()).saved;
    }
    samples = null;
    return saved;
  }

  window.KochOCR = { read, learn, readSheet, saveSamples, count: async () => (await getSamples()).length };
})();
