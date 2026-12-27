// Materials and abbreviations explained (shown on the "Ordliste" page and next to a filament's material).
// Short, practical descriptions for 3D printing; temperatures are typical ranges – the spool's own values win.
window.MATERIALS = [
  { k: "PLA", n: "Polylactic acid", t: "Den letteste at printe. Stiv og pæn overflade, men bliver blød ved ca. 55–60 °C og er sprød ved slag. God til prototyper, figurer og dele, der ikke bliver varme.", x: "Dyse ca. 200–220 °C · plade 50–60 °C · intet kabinet" },
  { k: "PLA+ / Tough PLA", n: "Modificeret PLA", t: "PLA tilsat slagfasthedsforbedrer – mindre sprød end almindelig PLA, ellers samme egenskaber.", x: "Som PLA, ofte lidt varmere" },
  { k: "PETG", n: "Polyethylenterephthalat-glykol", t: "Sejere og mere varmebestandig end PLA (ca. 70–80 °C), tåler fugt og mange kemikalier. Kan trække tråde. Godt allround-materiale til funktionelle dele.", x: "Dyse ca. 230–250 °C · plade 70–90 °C" },
  { k: "CPE", n: "Copolyester (fx colorFabb XT, Fillamentum CPE)", t: "PETG-lignende copolyester med egenskaber mellem PETG og ABS: god kemikaliebestandighed, styrke som ABS, god lagbinding og formstabilitet, tåler ca. 75 °C. Lugter ikke og slår sig ikke meget. Suger fugt – opbevar tørt. Print ikke direkte på glat PEI (hæfter for godt – brug limstift eller tekstur-plade). Findes også fiberfyldt (fx XT-CF20).", x: "Dyse ca. 260–275 °C · plade ca. 90 °C · tekstur-/satin-plade" },
  { k: "PCTG", n: "Polycyclohexylendimethylen-terephthalat-glykol", t: "Som PETG, men sejere og mere slagfast og ofte klarere – et godt valg til funktionelle, gennemsigtige dele.", x: "Dyse ca. 240–270 °C · plade 70–90 °C" },
  { k: "PET", n: "Polyethylenterephthalat", t: "Grundmaterialet bag PETG – stivt og kemikaliebestandigt, ofte fiberfyldt (PET-CF) til stive tekniske dele.", x: "Dyse ca. 250–280 °C · plade 70–90 °C" },
  { k: "PBT", n: "Polybutylenterephthalat", t: "Teknisk polyester: tåler fugt bedre end nylon, god kemikalie- og UV-bestandighed og varme op mod ca. 120 °C. Ofte fyldt og slidende for dysen.", x: "Dyse ca. 235–260 °C · plade 60–80 °C · hærdet dyse ved fyld" },
  { k: "PPS", n: "Polyphenylensulfid", t: "Højtemperaturplast med fremragende kemikaliebestandighed og selvslukkende – til krævende tekniske dele. Kræver varmt kammer.", x: "Dyse ca. 300–340 °C · plade 100–120 °C · varmt kabinet" },
  { k: "PPA", n: "Polyphthalamid (højtemperatur-nylon)", t: "En nylon til høje temperaturer (op mod ca. 150–200 °C med fiber), stiv og stærk. Skal tørres godt.", x: "Dyse ca. 290–320 °C · plade 100–120 °C · tørring" },
  { k: "PMMA", n: "Polymethylmethacrylat (akryl)", t: "Akryl – meget klart og stift, men sprødt. Til lysledere og klare dele.", x: "Dyse ca. 240–260 °C · plade 90–110 °C" },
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

// English texts (same entries, same keys for the materials)
const MATERIALS_EN = [
  { k: "PLA", n: "Polylactic acid", t: "The easiest to print. Stiff with a nice surface, but softens at about 55–60 °C and is brittle on impact. Good for prototypes, figures and parts that don't get hot.", x: "Nozzle about 200–220 °C · bed 50–60 °C · no enclosure" },
  { k: "PLA+ / Tough PLA", n: "Modified PLA", t: "PLA with an impact modifier – less brittle than ordinary PLA, otherwise the same properties.", x: "As PLA, often a little hotter" },
  { k: "PETG", n: "Polyethylene terephthalate glycol", t: "Tougher and more heat-resistant than PLA (about 70–80 °C), tolerates moisture and many chemicals. Can string. A good all-round material for functional parts.", x: "Nozzle about 230–250 °C · bed 70–90 °C" },
  { k: "CPE", n: "Copolyester (e.g. colorFabb XT, Fillamentum CPE)", t: "PETG-like copolyester with properties between PETG and ABS: good chemical resistance, strength like ABS, good layer adhesion and dimensional stability, withstands about 75 °C. No strong smell and little warping. Absorbs moisture – store dry. Don't print straight on smooth PEI (bonds too well – use glue stick or a textured sheet). Also comes fibre-filled (e.g. XT-CF20).", x: "Nozzle about 260–275 °C · bed about 90 °C · textured/satin sheet" },
  { k: "PCTG", n: "Polycyclohexylenedimethylene terephthalate glycol", t: "Like PETG, but tougher and more impact-resistant and often clearer – a good choice for functional, transparent parts.", x: "Nozzle about 240–270 °C · bed 70–90 °C" },
  { k: "PET", n: "Polyethylene terephthalate", t: "The base material behind PETG – stiff and chemical-resistant, often fibre-filled (PET-CF) for stiff technical parts.", x: "Nozzle about 250–280 °C · bed 70–90 °C" },
  { k: "PBT", n: "Polybutylene terephthalate", t: "Technical polyester: handles moisture better than nylon, good chemical and UV resistance and heat up to about 120 °C. Often filled and abrasive.", x: "Nozzle about 235–260 °C · bed 60–80 °C · hardened nozzle when filled" },
  { k: "PPS", n: "Polyphenylene sulfide", t: "High-temperature plastic with excellent chemical resistance, self-extinguishing – for demanding technical parts. Needs a hot chamber.", x: "Nozzle about 300–340 °C · bed 100–120 °C · hot enclosure" },
  { k: "PPA", n: "Polyphthalamide (high-temperature nylon)", t: "A nylon for high temperatures (up to about 150–200 °C with fibre), stiff and strong. Must be dried well.", x: "Nozzle about 290–320 °C · bed 100–120 °C · drying" },
  { k: "PMMA", n: "Polymethyl methacrylate (acrylic)", t: "Acrylic – very clear and stiff, but brittle. For light guides and clear parts.", x: "Nozzle about 240–260 °C · bed 90–110 °C" },
  { k: "ABS", n: "Acrylonitrile butadiene styrene", t: "Tough and heat-resistant (about 95–100 °C), can be sanded and smoothed with acetone. Shrinks and warps – needs a closed enclosure and gives off smell/particles, so use a filter.", x: "Nozzle about 240–260 °C · bed 100–110 °C · enclosure + filter" },
  { k: "ASA", n: "Acrylonitrile styrene acrylate", t: "Like ABS, but UV- and weather-resistant – good for outdoor parts. Also needs an enclosure and filtering.", x: "Nozzle about 240–270 °C · bed 100–110 °C · enclosure + filter" },
  { k: "PC", n: "Polycarbonate", t: "Very strong, impact-resistant and heat-resistant (over 110 °C). Hard to print cleanly: high temperature, a warm enclosure and dry filament.", x: "Nozzle about 270–300 °C · bed 100–120 °C · warm enclosure" },
  { k: "PC Blend", n: "Polycarbonate blend", t: "Polycarbonate blended with other plastics (e.g. Prusament PC Blend), so it is easier to print than pure PC but still very strong and heat-resistant (about 110 °C). Good for functional machine parts.", x: "Nozzle about 265–285 °C · bed 100–120 °C · enclosure" },
  { k: "PA / Nylon", n: "Polyamide (PA6, PA11, PA12 …)", t: "Very tough and wear-resistant with low friction – gears, hinges, clips. Absorbs a lot of moisture: dry it before printing and store it dry. The number gives the type: PA12 and PA11 absorb less moisture than PA6.", x: "Nozzle about 250–290 °C · bed 80–110 °C · dry filament" },
  { k: "TPU / TPE", n: "Thermoplastic polyurethane / elastomer", t: "Rubbery and flexible – gaskets, feet, protection. Hardness is given in Shore (e.g. 95A is firm-flexible, 85A softer). Printed slowly.", x: "Nozzle about 220–240 °C · bed 40–60 °C · slow" },
  { k: "PP", n: "Polypropylene", t: "Light, chemical-resistant and tough; can make \"living hinges\". Sticks poorly to most beds and warps.", x: "Nozzle about 220–250 °C · special bed/tape" },
  { k: "PVB", n: "Polyvinyl butyral", t: "Prints like PLA, but can be smoothed to a high gloss with isopropyl alcohol.", x: "Nozzle about 200–220 °C" },
  { k: "PVA / BVOH", n: "Water-soluble support", t: "Support material that dissolves in water – for multi-filament prints with e.g. PLA or PETG. Very sensitive to moisture.", x: "Used as support" },
  { k: "HIPS", n: "High-impact polystyrene", t: "Support material for ABS (dissolves in limonene) or a light, sandable material.", x: "As ABS" },
  { k: "PEEK / PEI / PEKK", n: "High-performance engineering plastics", t: "Extremely heat- and chemical-resistant. Need special printers with very high nozzle and enclosure temperatures.", x: "Nozzle over 360 °C" },
  { k: "-CF / -GF", n: "Carbon or glass fibre filled", t: "Suffix on a material (e.g. PETG-CF, PA11-CF): short carbon or glass fibres make the part stiffer and more dimensionally stable. The fibres wear brass nozzles – use a hardened nozzle.", x: "Hardened nozzle" },
  { k: "HT", n: "High temperature", t: "Suffix for a version that tolerates more heat than the base material.", x: "" },
  { k: "Silk / Matte / Galaxy", n: "Surface effects", t: "Silk gives a glossy, silky surface; Matte a matt one; Galaxy/Sparkle has glitter in it. Changes the look more than the strength.", x: "" },
];
const ABBREVIATIONS_EN = [
  { k: "K-number (K001)", t: "The spool's own number in KOCH Spool. Written on the spool or printed on the label, and used to find it again." },
  { k: "EAN / GTIN", t: "The barcode on the box – identifies the product (e.g. PETG Galaxy Black 1 kg), not the individual spool." },
  { k: "QR", t: "Square code. On Prusament spools it points to the spool's page on prusament.com; on KOCH labels it points to the spool in the app." },
  { k: "NFC / RFID", t: "Wireless tags that can be read at close range. OpenPrintTag uses NFC." },
  { k: "OpenPrintTag", t: "Open standard (from Prusa) for NFC tags on filament spools: material, colour, temperatures and amount left are stored on the tag." },
  { k: "Net / gross / empty spool", t: "Net is the filament alone; gross is what the scale shows (filament + spool, maybe bag and box); empty spool is the weight of the spool itself." },
  { k: "Nozzle / bed / chamber", t: "The temperature in the print head's nozzle, on the print bed and inside the printer's closed enclosure." },
  { k: "Hardened nozzle", t: "Nozzle of hardened steel or with a ruby/tungsten tip, which tolerates abrasive materials with carbon or glass fibre." },
  { k: "INDX", t: "Prusa's tool changer for the CORE One: up to 8 tools (T1–T8), each with its own spool." },
  { k: "PrusaLink", t: "The printer's local web API on the network – the app uses it for live status and usage." },
  { k: "TZe", t: "Brother's laminated label tape (e.g. 12 and 24 mm) for P-touch printers." },
  { k: "Shore A / D", t: "Hardness scale for flexible materials: the lower the number, the softer." },
  { k: "Drying", t: "Many materials absorb moisture, which causes bubbles, strings and weak prints. Dry them in a dry box at the temperature and time given for the filament." },
];
if (window.LANG !== "da") { window.MATERIALS = MATERIALS_EN; window.ABBREVIATIONS = ABBREVIATIONS_EN; }
// Prusa's material guide (help.prusa3d.com) – a longer article on each material, linked from the glossary and the filament page
window.PRUSA_GUIDE = { "PLA": "pla_2062", "PLA+ / Tough PLA": "pla_2062", "PETG": "petg_2059", "ASA": "asa_1809", "ABS": "abs_2058", "PC": "polycarbonate-pc_165812",
  "PC Blend": "polycarbonate-pc_165812", "CPE": "cpe_166877", "PVA / BVOH": "water-soluble-bvoh-pva_167012", "HIPS": "hips_167118", "PP": "polypropylene-pp_167126",
  "TPU / TPE": "flexible-materials_2057", "PA / Nylon": "polyamide-nylon_167188", "PVB": "pvb_196708", "PEEK / PEI / PEKK": "how-to-print-with-pei-1010_794930",
  "-CF / -GF": "composite-materials-filled-with-carbon-kevlar-or-glass_167387" };
window.guideUrl = (m) => m && PRUSA_GUIDE[m.k] ? "https://help.prusa3d.com/article/" + PRUSA_GUIDE[m.k] : "";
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
