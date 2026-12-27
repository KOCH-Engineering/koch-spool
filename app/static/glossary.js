// Materials and abbreviations explained (shown on the "Ordliste" page and next to a filament's material).
// Short, practical descriptions for 3D printing; temperatures are typical ranges – the spool's own values win.
window.MATERIALS = [
  { k: "PLA", n: "Polylactic acid", t: "Den letteste at printe. Stiv og pæn overflade, men bliver blød ved ca. 55–60 °C og er sprød ved slag. God til prototyper, figurer og dele, der ikke bliver varme.", x: "Dyse ca. 200–220 °C · plade 50–60 °C · intet kabinet" },
  { k: "PLA+ / Tough PLA", n: "Modificeret PLA", t: "PLA tilsat slagfasthedsforbedrer – mindre sprød end almindelig PLA, ellers samme egenskaber.", x: "Som PLA, ofte lidt varmere" },
  { k: "PETG", n: "Polyethylenterephthalat-glykol", t: "Sejere og mere varmebestandig end PLA (ca. 70–80 °C), tåler fugt og mange kemikalier. Kan trække tråde. Godt allround-materiale til funktionelle dele.", x: "Dyse ca. 230–250 °C · plade 70–90 °C" },
  { k: "ABS", n: "Acrylonitril-butadien-styren", t: "Sejt og varmebestandigt (ca. 95–100 °C), kan slibes og glattes med acetone. Krymper og slår sig – kræver lukket kabinet og afgiver lugt/partikler, så brug filter.", x: "Dyse ca. 240–260 °C · plade 100–110 °C · kabinet + filter" },
  { k: "ASA", n: "Acrylonitril-styren-acrylat", t: "Som ABS, men UV- og vejrbestandigt – godt til dele udendørs. Kræver også kabinet og filtrering.", x: "Dyse ca. 240–270 °C · plade 100–110 °C · kabinet + filter" },
  { k: "PC", n: "Polycarbonat", t: "Meget stærkt, slagfast og varmebestandigt (over 110 °C). Svært at printe rent: høj temperatur, varmt kabinet og tør filament.", x: "Dyse ca. 270–300 °C · plade 100–120 °C · varmt kabinet" },
  { k: "PC Blend", n: "Polycarbonat-blanding", t: "Polycarbonat blandet med andre plaster (fx Prusament PC Blend), så det er nemmere at printe end ren PC, men stadig meget stærkt og varmebestandigt (ca. 110 °C). Godt til funktionelle maskindele.", x: "Dyse ca. 265–285 °C · plade 100–120 °C · kabinet" },
  { k: "PA / Nylon", n: "Polyamid (PA6, PA11, PA12 …)", t: "Meget sejt og slidstærkt med lav friktion – tandhjul, hængsler, clips. Suger meget fugt og skal tørres før print og opbevares tørt. Tallet angiver typen: PA12 og PA11 suger mindre fugt end PA6.", x: "Dyse ca. 250–290 °C · plade 80–110 °C · tør filament" },
  { k: "TPU / TPE", n: "Termoplastisk polyuretan / elastomer", t: "Gummiagtigt og fleksibelt – pakninger, fødder, beskyttelse. Hårdheden angives i Shore (fx 95A er fast-fleksibel, 85A blødere). Printes langsomt.", x: "Dyse ca. 220–240 °C · plade 40–60 °C · langsomt" },
  { k: "PP", n: "Polypropylen", t: "Let, kemikalieresistent og sej; kan laves som \"filmhængsler\". Hæfter dårligt på de fleste plader og slår sig.", x: "Dyse ca. 220–250 °C · speciel plade/tape" },
  { k: "PVB", n: "Polyvinylbutyral", t: "Printer som PLA, men kan glattes til højglans med isopropylalkohol.", x: "Dyse ca. 200–220 °C" },
  { k: "PVA / BVOH", n: "Vandopløselig støtte", t: "Støttemateriale, der opløses i vand – til multi-filament-print med fx PLA eller PETG. Meget fugtfølsomt.", x: "Bruges som støtte" },
  { k: "HIPS", n: "High-impact polystyren", t: "Støttemateriale til ABS (opløses i limonen) eller let, slibbart materiale.", x: "Som ABS" },
  { k: "PEEK / PEI / PEKK", n: "Højtydende tekniske plaster", t: "Ekstremt varme- og kemikaliebestandige. Kræver specialprintere med meget høj dyse- og kabinettemperatur.", x: "Dyse over 360 °C" },
  { k: "-CF / -GF", n: "Carbon- eller glasfiberfyldt", t: "Endelse på et materiale (fx PETG-CF, PA11-CF): korte kul- eller glasfibre gør delen stivere og mere formstabil. Fibrene slider på messingdyser – brug en hærdet dyse.", x: "Hærdet dyse" },
  { k: "HT", n: "High temperature", t: "Endelse for en udgave, der tåler mere varme end grundmaterialet.", x: "" },
  { k: "Silk / Matte / Galaxy", n: "Overfladeeffekter", t: "Silk giver blank, silkeagtig overflade; Matte en mat; Galaxy/Sparkle har glimmer i. Ændrer udseendet mere end styrken.", x: "" },
];
window.ABBREVIATIONS = [
  { k: "K-nummer (K001)", t: "Rullens eget nummer i KOCH Spool. Skrives på rullen eller står på labelen, og bruges til at finde den igen." },
  { k: "EAN / GTIN", t: "Stregkoden på æsken – identificerer produktet (fx PETG Galaxy Black 1 kg), ikke den enkelte rulle." },
  { k: "QR", t: "Firkantet kode. På Prusament-ruller peger den på rullens side på prusament.com; på KOCH-labels peger den på rullen i appen." },
  { k: "NFC / RFID", t: "Trådløse tags, der kan læses tæt på. OpenPrintTag bruger NFC." },
  { k: "OpenPrintTag", t: "Åben standard (fra Prusa) for NFC-tags på filamentruller: materiale, farve, temperaturer og restmængde ligger på tagget." },
  { k: "Netto / brutto / tom spole", t: "Netto er filamentet alene; brutto er det, vægten viser (filament + spole, evt. pose og æske); tom spole er spolens egen vægt." },
  { k: "Dyse / plade / kammer", t: "Temperaturen i printhovedets dyse, på printpladen og i printerens lukkede kabinet." },
  { k: "Hærdet dyse", t: "Dyse af hærdet stål eller med rubin-/wolframspids, som tåler slibende materialer med kul- eller glasfiber." },
  { k: "INDX", t: "Prusas værktøjsskifter til CORE One: op til 8 værktøjer (T1–T8) med hver sin rulle." },
  { k: "PrusaLink", t: "Printerens lokale web-API på netværket – appen bruger det til live status og forbrug." },
  { k: "TZe", t: "Brothers laminerede labeltape (fx 12 og 24 mm) til P-touch-printere." },
  { k: "Shore A / D", t: "Hårdhedsskala for fleksible materialer: jo lavere tal, jo blødere." },
  { k: "Tørring", t: "Mange materialer suger fugt, som giver bobler, tråde og svage print. Tørres i tørreboks ved den temperatur og tid, der står på filamentet." },
];
// best explanation for a material name like "PETG", "PC Blend", "PA11-CF"
window.materialInfo = function (type) {
  const t = String(type || "").toUpperCase().trim();
  if (!t) return null;
  const parts = (k) => k.toUpperCase().split(/\s*\/\s*/);
  const hit = (p) => t === p || t.startsWith(p + " ") || t.startsWith(p + "-") || t.startsWith(p + "+");
  // longest name first, so "PC Blend" wins over "PC"
  const cands = MATERIALS.filter((m) => !m.k.startsWith("-")).flatMap((m) => parts(m.k).map((p) => [p, m])).sort((a, b) => b[0].length - a[0].length);
  let m = (cands.find(([p]) => hit(p)) || [])[1];
  if (!m && /^PA\d*/.test(t)) m = MATERIALS.find((x) => x.k.startsWith("PA"));
  const fibre = /(^|[-\s+])(CF|GF)\d*\b/.test(t) ? MATERIALS.find((x) => x.k.startsWith("-CF")) : null;
  return m || fibre ? { main: m, fibre } : null;
};
