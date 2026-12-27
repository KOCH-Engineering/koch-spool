<p align="center"><img src="app/static/logo-white.svg" width="340" alt="KOCH Spool Tracker"></p>

<h1 align="center">KOCH Spool Tracker</h1>

<p align="center"><a href="docs/KOCH-Spool-Tracker-brochure.pdf"><b>📄 Brochure (PDF)</b></a> · <a href="https://koch-engineering.github.io/koch-spool/docs/brochure/">brochure as a web page</a> · <a href="https://koch-engineering.github.io/koch-spool/docs/install/">installation guide</a></p>

Filamentlager til 3D-print, der holder styr på forbrug, indkøb og hvor rullerne ligger – kører som Docker-container (fx på en Raspberry Pi 5 i Portainer).

- **Filamenter** (produkter) med temperaturer, tørring, densitet, egenskaber, billeder (upload, URL eller hentet automatisk fra producentens side), produkt- og købslinks med pris
- **Ruller** (fysiske spoler) har et kort ID – **K001, K002 …** – som kan skrives på rullen med tusch som alternativ til en label (søg/scan `K7`, `K007` eller ældre `S-0007`). Næste ledige nummer vises på forsiden, på Scan-siden og når man tilføjer ruller, og et nummer genbruges aldrig – heller ikke hvis den nyeste rulle slettes. Prusament-ruller har deres egen QR-kode og kommer derfor ikke i label-køen. Ruller har restvægt, placering og plads, NFC-tag, historik – vej rullen, og restvægten regnes ud fra spolens tomvægt. Forkert filament på en rulle rettes med **Skift filament**
- **Rum og placeringer** (fx Kontor · Reol A · hylde 2) – tidligere navne foreslås, mens man skriver
- **📷 Scan med mobilen eller PC'ens webcam** (PWA): QR-koden på Prusament-ruller, EAN på æsken eller en KOCH-label – rullen lægges på det valgte rum/placering. En Prusament-QR slås op på prusament.com og giver præcis det rigtige filament og billede; samme rulle to gange bliver flyttet, ikke dubleret
- **Lagerstatus** med samlet værdi ud fra købspris eller listepris: fuld liste over alle ruller på tværs af rum med farveikon, filter pr. rum, sortering og CSV til Excel
- **Katalog** med 16.000+ filamenter fra [OpenPrintTag-databasen](https://github.com/OpenPrintTag/openprinttag-database) – opret et filament med et klik, eller scan EAN-koden fra æsken. Kataloget opdateres automatisk hver mandag
- **Server-status**: én kort linje på forsiden (temperatur, CPU, RAM, disk); klik for siden **System** med detaljer om Raspberry Pi'en (blæser, belastning, oppetid, advarsler ved varme, lav spænding eller fuld disk), labelprinteren og versionen
- **Printere via PrusaLink**: live status, aktuelle temperaturer og job på forsiden; printerens model, dyse og værktøjer læses automatisk. Når et print er færdigt, foreslås forbruget trukket fra rullerne
- **Rullen i printeren → automatisk forbrug**: på printerkortet vælges, hvilken rulle der sidder i (pr. værktøj på INDX). Når et print slutter, trækkes forbruget fra slicerens metadata automatisk fra de rigtige ruller (et stoppet print efter hvor langt det nåede) og logges – med *Fortryd*. Spool-/tagdata, som PrusaLink melder (OpenPrintTag-læseren), opsamles på printerens status
- **Sprog – engelsk eller dansk**: vælges under Indstillinger → *Sprog · Language* (engelsk er standard). Gælder menuer, knapper, dialoger, beskeder fra serveren, ordlisten og de PDF'er/CSV-filer, serveren laver – og er det samme på alle enheder. Teknik: kildeteksten er dansk; `app/static/i18n.js` oversætter al tekst i `` L`…` ``-skabeloner og `L("…")` via ordbogen `app/static/i18n-en.js` (brugerdata oversættes aldrig). Ny tekst i appen: kør `node tools/i18n_tool.mjs extract app/static/app.js` for at finde nøgler, der mangler i ordbogen
- **Print-resultater – lær af dine egne print**: når en printer med PrusaLink er færdig (eller stoppet), gemmes printet automatisk med slicer-indstillingerne fra print-filen (dyse- og pladetemperatur, lagtykkelse, dyse, fyld, støtte, brim, materiale – læst fra PrusaSlicers metadata og filnavnet) og de ruller, der sad i. På printerkortet svarer man 👍/👎; ved 👎 vælger man, hvad der gik galt (tråde, slår sig, hæftning, lagforskydning …), og kan rette indstillingerne, skrive en note og tage et foto. Filamentets side viser *Dine print med dette filament*: pr. printer og dyse medianen af indstillingerne fra de gode print (”Det virkede: Dyse 245 °C · Plade 85 °C …”) og de hyppigste problemer. Alle resultater: Print → ⭐ Print-resultater. Grundlaget for deling med andre (planlagt: offentligt repo `koch-spool-profiles`)
- **Del med andre (åbent data)**: på et bedømt print-resultat trykker man **🌍 Del** – appen viser præcis, hvad der deles (filament, printermodel, dyse, indstillinger, godt/dårligt og problemer; aldrig filnavn, foto, note, K-numre eller adresser), og åbner en udfyldt formular i [koch-spool-profiles](https://github.com/KOCH-Engineering/koch-spool-profiles), hvor man selv trykker *Submit* (kræver en GitHub-konto). Filamentets side viser **🌍 Fællesskabet**: hvad der virkede for andre med samme filament, printermodel og dyse – medianer, kun når mindst 3 forskellige personer har haft gode print. Kan slås fra under Indstillinger → Fællesskabet
- **K-numre** vises med B612 Mono (lavet til flycockpits – læses hurtigt og uden fejl; SIL OFL, `app/static/fonts/`)
- **INDX (4 eller 8 værktøjer)**: printerkortet viser én plads pr. værktøj (T1–T8), og rullen til hver vælges fra lageret – indtil printeren selv kan læse rullerne. Antallet af værktøjer læses fra printeren eller sættes under Indstillinger
- **Filtre på Ruller**: søg (K-nummer, navn, brand), materiale, producent, placering, ny/brugt/næsten tom og sortering – og **farve** i brede familier: vælger man gul, kommer gul først og derefter nabofarverne på regnbuen (guld, lime, orange); grå viser også lysegrå, sølv, hvid og sort til sidst. Farveord i navnet tæller også (fx *Light Grey*, *Silver*, *Jet Black*, *grå*), så en rulle findes, selv om dens farvekode er upræcis. Valgene huskes
- **Ordliste**: materialer (PLA, PETG, ABS, ASA, PC, PC Blend, nylon, TPU, -CF/-GF …) og forkortelser (EAN, NFC, OpenPrintTag, TZe, INDX …) forklaret kort på dansk; filamentets side viser forklaringen på dets materiale, og materiale-mærket linker til ordlisten
- **Kompatibilitet**: filament mod printer (temperaturer, hærdet dyse til fiber, kabinet, filter) og **multi-filament-print** (fx INDX: fælles pladetemperatur, materialepar der hæfter / slip-lag / opløselig støtte, nok filament på hver rulle)
- **Print-log**: forbruget pr. værktøj trækkes fra de rigtige ruller
- **Labels** til Brother P-touch (TZe 12/18/24/36 mm): rullelabel (filament – brandet på sin egen linje, når navnet er langt –, K-nummeret med stor fed skrift i en ramme og materialet efter det med lille almindelig skrift – et langt materialenavn gør bare labelen lidt længere; labelen er aldrig længere end teksten kræver, og printindstillinger på engelsk – Nozzle, Bed, Chamber, Dry – én pr. linje) og placeringslabel (navn, rum og QR-kode – uden indholdsliste, så den passer, når ruller flyttes). Rullelabelen har ingen placering, så den passer altid. Valgfri stor hyldelabel med indholdsliste til Zebra 4×6"
- **🔤 Læs håndskrevne K-numre** med kameraet (OCR med [Tesseract.js](https://github.com/naptha/tesseract.js), Apache-2.0, kører i browseren): hold nummeret inden for rammen og tryk *Læs K-nummer*. Hver gang en læsning bekræftes eller rettes, gemmes billedet af hvert tegn som eksempel, og en lille lærende model (nærmeste nabo) bruger eksemplerne – så den bliver bedre til netop din håndskrift. Appen viser, hvor mange af de sidste læsninger der var rigtige. **K-scanner**: en tilstand på Scan-siden, der kun kigger efter K-numre i rammen (QR/stregkoder ignoreres imens); når samme nummer er læst to gange i træk, og rullen findes, vises den med *Flyt hertil* – og flytningen tæller som en bekræftelse, som læseren lærer af. *Forkert nummer?* retter og lærer. **Øveark**: print et A4-ark med små felter (K og 0–9, to gange), skriv tegnene med samme tusch og størrelse som på rullerne, og tag et billede – appen retter billedet op ud fra de fire sorte hjørner, klipper hvert felt ud og lærer op til 440 eksempler på én gang
- **Flyt ruller med scanning**: scan placeringens label for at vælge placeringen, og scan derefter rullerne, der ligger der
- **Brother direkte over netværket** (PT-P900W, Wi-Fi): skriv printerens IP-adresse under Indstillinger → Labelprinter. Så printer serveren selv med Brothers raster-kommandoer (TCP 9100) – uden driver, PC eller printvindue, også fra mobilen – og spørger printeren, hvilken tape der sidder i, så labelen altid laves til den tape. Fejl som åbent låg eller ingen tape vises i appen. Under Indstillinger kan printet justeres op/ned (*Flyt ned (mm)*, standard 1,8 mm – målt på første testprint) og vendes; margenen i enderne kan sættes ned til printerens minimum på 1 mm, *Perforering mellem labels* (halvskæring – flere labels kommer ud som én strimmel og klippes kun efter den sidste) og *Spar tape (kædeprint)* lader sidste label blive i printeren, til den klippes af ved næste print. Forhåndsvisningen markerer med orange de kanter af tapen, printeren ikke kan printe på. Uden IP-adresse printes via browseren som før
- **Forhåndsvisning**: rullens og placeringens side viser labelen præcis som den bliver printet (sort/hvid, i den valgte tapebredde), og label-køen viser en lille udgave af hver
- **Print med ét tryk**: *🖨️ Print label* sender labelen direkte til printeren via browserens print – via en printside med præcis én side pr. label, så der ikke kommer en tom label bagefter. Labels holder sig inden for det, P-touch kan printe på hver tapebredde (ingen farvefelt – printeren er sort/hvid). På kontor-PC'en kan Chrome sættes til at printe uden dialog: lav en genvej `"…\chrome.exe" --user-data-dir="C:\KOCH-Spool" --kiosk-printing https://spool.kocheng.dk` og lad Chrome-politikken `DefaultPrinterSelection` pege på Brother (`reg add "HKLM\SOFTWARE\Policies\Google\Chrome" /v DefaultPrinterSelection /t REG_SZ /d "{ \"kind\": \"local\", \"namePattern\": \"Brother PT-P900W.*\" }" /f`) – så bruger kun den nye profil Brother, og Windows-standardprinteren er uændret. Tapebredden sættes i Brother-driverens *Standardindstillinger for udskrivning* (fanen Avanceret)
- **Vej i emballage**: når en rulle vejes, kan man krydse af, at den stadig ligger i plastikpose og/eller papæske – vægten af dem trækkes fra (vej en tom pose og æske én gang; tallene huskes). Virker også fra vægt-stationen (`"bag": true, "box": true`)
- **Label-kø**: nye ruller lægges selv i køen (kan slås fra); flueben til/fra pr. label, og **Print valgte** giver én PDF med én label pr. side til Brother P-touch. Bagefter fjernes de printede fra køen
- **Import fra Part-DB**: indsæt kategoriens link eller nummer, se listen med katalog-match og vælg hvad der skal med
- **Station-API** til NFC-læser + vægt, LED-"Find" via WLED, sikkerhedskopi som JSON (uden printernes nøgler)

## Installation

Kører på alt med Docker: Raspberry Pi, NAS (Synology, QNAP, Unraid), Windows/Mac med Docker Desktop – eller direkte med Python. Trin-for-trin-vejledning (engelsk): **[som webside](https://koch-engineering.github.io/koch-spool/docs/install/)** · [PDF](https://koch-engineering.github.io/koch-spool/docs/KOCH-Spool-Tracker-install.pdf) · [docs/INSTALL.md](docs/INSTALL.md), og en færdig [docker-compose.example.yml](docs/docker-compose.example.yml) med `:latest`-imaget. Et almindeligt webhotel (PHP/MySQL) kan ikke bruges – appen skal køre hele tiden og kunne nå printerne på det lokale netværk. Kameraet på mobilen kræver HTTPS.

### Installation i Portainer

Stakken hentes direkte fra dette repo (Stacks → Add stack → Repository), med automatisk opdatering (polling) slået til. Øverst på alle sider vises en bjælke, mens en ny version bygges (blå) og når den er klar til at blive installeret (orange). Nederst i appen står versionen – med “⏳ ny ændring på GitHub … – bygges, ikke installeret endnu”, så snart der er en ny ændring i repoet, og “ny version klar”, når den er bygget, og siden genindlæser selv, når den nye version kører. Miljøvariabler ændres under Stacks → koch-spool → **Edit stack settings** – ikke ved at rette containeren.
GitHub Actions bygger imaget og skriver den nye tag ind i `docker-compose.yml`, så Portainer selv henter nye versioner.

Miljøvariabler (sættes i Portainer – aldrig i git):

| Variabel | Betydning |
|---|---|
| `ACCESS_CODE` | Adgangskode til appen |
| `PUBLIC_URL` | Fx `https://spool.kocheng.dk` – bruges i QR-koderne |
| `SPOOL_PORT` | Port på værten (standard 8095) |
| `PARTDB_URL`, `PARTDB_TOKEN` | Til import fra Part-DB (fx `https://partdb.kocheng.dk` og et read-only API-token) |
| `BROTHER_HOST` | (valgfri) Brother-printerens IP – kan også sættes i appen |
| `PRINTER_POLL` | Sekunder mellem status fra printerne (standard 10) |

Data (database og billeder) ligger i volumen `koch-spool-data`.

## Station-API

`POST /api/station/scan` med `{"nfc_uid": "E004…", "gross_g": 1123}` (header `X-Access-Code`) vejer rullen med det NFC-tag og returnerer rullen.
Ukendt tag giver `404` med `{"unknown_tag": true}`.

---
KOCH Engineering, Henrik J. Koch, Denmark – [LinkedIn](https://www.linkedin.com/in/henrikjkoch/)
