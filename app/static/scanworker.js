// Reads QR/barcodes from live camera frames off the page's main thread, so taps on the tabs still answer at once
// while the camera runs (on a phone the reader took the whole thread and the tabs did not react).
importScripts("/static/vendor/zxing-wasm/reader.js");
ZXingWASM.prepareZXingModule({ overrides: { locateFile: (p, pre) => (p.endsWith(".wasm") ? "/static/vendor/zxing-wasm/" + p : pre + p) }, fireImmediately: true });
const FORMATS = ["QRCode", "EAN13", "EAN8", "UPCA", "UPCE", "Code128", "Code39", "ITF", "DataMatrix"];
const read = async (img, binarizer) => (await ZXingWASM.readBarcodes(img, { formats: FORMATS, tryHarder: true, tryRotate: true, tryInvert: true, tryDownscale: true, maxNumberOfSymbols: 4, binarizer }))
  .filter((x) => x.isValid && x.text).map((x) => x.text.trim()).filter(Boolean);
function eanOk(t) {
  if (![8, 12, 13, 14].includes(t.length)) return false;
  const d = t.split("").map(Number), c = d.pop();
  const s = d.reverse().reduce((a, x, i) => a + x * (i % 2 ? 1 : 3), 0);
  return (10 - (s % 10)) % 10 === c;
}
// a word (QR) counts at once; a plain number must be read by both black-and-white methods, or carry a valid EAN check digit
onmessage = async (e) => {
  const { id, w, h, buf } = e.data;
  let text = null;
  try {
    const img = new ImageData(new Uint8ClampedArray(buf), w, h);
    const a = await read(img, "LocalAverage");
    text = a.find((t) => !/^\d+$/.test(t)) || null;
    if (!text && a.length) {
      const b = await read(img, "GlobalHistogram");
      text = a.find((t) => b.includes(t)) || (a.length === 1 && /^\d{8,14}$/.test(a[0]) && eanOk(a[0]) ? a[0] : null);
    }
  } catch { text = null; }
  postMessage({ id, text });
};
