<p align="center"><img src="app/static/logo-white.svg" width="340" alt="KOCH Spool Tracker"></p>

<h1 align="center">KOCH Spool Tracker</h1>

Filamentlager til 3D-print, der holder styr på forbrug, indkøb og hvor rullerne ligger – kører som Docker-container (fx på en Raspberry Pi 5 i Portainer).

- **Filamenter** (produkter) med temperaturer, tørring, densitet, egenskaber, billeder (upload eller URL), produkt- og købslinks med pris
- **Ruller** (fysiske spoler) med restvægt, placering og plads, NFC-tag, historik – vej rullen, og restvægten regnes ud fra spolens tomvægt
- **Katalog** med 16.000+ filamenter fra [OpenPrintTag-databasen](https://github.com/OpenPrintTag/openprinttag-database) – opret et filament med et klik, eller scan EAN-koden fra æsken. Kataloget opdateres automatisk hver mandag
- **Kompatibilitet**: filament mod printer (temperaturer, hærdet dyse til fiber, kabinet, filter) og **multi-filament-print** (fælles pladetemperatur, materialepar der hæfter / slip-lag / opløselig støtte, nok filament på hver rulle)
- **Print-log**: forbruget pr. værktøj trækkes fra de rigtige ruller
- **Labels**: rullelabel til Brother P-touch (TZe 12/18/24/36 mm) og hyldelabel til Zebra 4×6" – med QR-kode til rullen/hylden
- **Import fra Part-DB**, **station-API** til NFC-læser + vægt, LED-"Find" via WLED, sikkerhedskopi som JSON

## Installation i Portainer

Stakken hentes direkte fra dette repo (Stacks → Add stack → Repository), med automatisk opdatering slået til.
GitHub Actions bygger imaget og skriver den nye tag ind i `docker-compose.yml`, så Portainer selv henter nye versioner.

Miljøvariabler (sættes i Portainer – aldrig i git):

| Variabel | Betydning |
|---|---|
| `ACCESS_CODE` | Adgangskode til appen |
| `PUBLIC_URL` | Fx `https://spool.kocheng.dk` – bruges i QR-koderne |
| `SPOOL_PORT` | Port på værten (standard 8095) |
| `PARTDB_URL`, `PARTDB_TOKEN` | Til import fra Part-DB |

Data (database og billeder) ligger i volumen `koch-spool-data`.

## Station-API

`POST /api/station/scan` med `{"nfc_uid": "E004…", "gross_g": 1123}` (header `X-Access-Code`) vejer rullen med det NFC-tag og returnerer rullen.
Ukendt tag giver `404` med `{"unknown_tag": true}`.

---
KOCH Engineering, Henrik J. Koch, Denmark – [LinkedIn](https://www.linkedin.com/in/henrikjkoch/)
