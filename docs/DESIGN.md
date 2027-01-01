# KOCH Spool Tracker – designregler

Faste regler for alle sider, så layoutet er ens og roligt. Gælder også nye sider og kort.

## Afstande – én skala

Brug altid variablerne i `app/static/app.css` (`:root`), aldrig tilfældige tal – heller ikke i `style="…"` inde i siderne.

**Én global parameter, `--space`,** skalerer hele skalaen (standard 0,8; 1 = luftigere). Den kan ændres i appen under **Indstillinger → System → Generelt → Afstand** (Tæt 0,65 · Normal 0,8 · Luftig 1) og huskes i browseren. Størrelserne nedenfor er grundværdier, der ganges med `--space`:

| Variabel | Størrelse | Bruges til |
|---|---|---|
| `--sp-1` | 0,25 rem (4 px) | inde i et element: mellem ikon og tekst, chips i en række |
| `--sp-row` | 0,35 rem (≈ 6 px) | mellem rækker i en liste (ruller, filamenter) – rækkerne må ikke røre hinanden, men heller ikke svæve |
| `--sp-2` | 0,5 rem (8 px) | mellem felt og hjælpetekst, mellem knapper i en gruppe |
| `--sp-3` | 0,8 rem (13 px) | mellem kort – også kort, der står over hinanden (CSS-reglen `.card + .card` sørger for det) – og mellem et filterkort og listen under det |
| `--sp-sec` | 1,1 rem (18 px) | luft over en sektionsoverskrift (h2), fx “Seneste” under et kort |
| `--sp-4` | 2 rem (32 px) | mellem kolonnegrupper side om side (fx materialer på lagersiden) |

- Et kort, en liste eller en tabel lige under faner, knapper eller en filterrække får altid `--sp-3` over sig – aldrig noget, der rører hinanden (fælles CSS-regel, ikke pr. side).
- Afstande *mellem* ting (`gap`) og luften inde i kort følger også `--space`.

## Placering

- **Hver oplysning står ved det, den handler om, og hedder det, den er.** Spørg: giver det mening at sætte det lige her – hvad tror man, det hører til? (Fejlen der lærte os det: stationens version stod efter "NFC-læser: …" og lignede læserens.)
- Det vigtigste først; handlinger står ved det, de virker på.
- Bokse holder deres størrelse, når der kommer indhold; kun den boks, der skal stå fast, får fast højde – de andre slutter under deres eget indhold. Intet må stikke ud over sin boks.

## K-numre

- K-numre er et brand: **samme runde skrift overalt** – Varela Round (SIL OFL, en gratis VAG Rounded-lignende skrift, som logoet) i appen, på labels og i K001-ikonet, gjort lidt kraftigere med en tynd kontur.
- **Udseendet er låst:** et K-nummer vises altid i sin sorte ramme med samme lille margen hele vejen rundt, som på labelen – aldrig som løs tekst, aldrig i en anden skrift, farve eller ramme. I appen laves det kun med `kcode(code, size)` (størrelser `sm`, `lg`, `xl`), som giver `.kbox`. Overskrift/forklaring står uden for rammen, ikke inde i den. **Eneste undtagelse** (aftalt 1. jan. 2027): inde i et forventet datafelt på NFC-kortet står K-nummeret som fed tekst i K-nummerets skrift (`.kplain`) uden ramme – feltet har allerede en ramme, og en kasse i en kasse skal undgås. **Gæsters K-numre** (aftalt 1. jan. 2027): en vens rulle har samme ramme, skrift og størrelse, men lyseblå baggrund (`.kbox.guest`, samme blå som 👤-navneskiltet) – dine egne har altid hvid baggrund. Labels ændres ikke.

- **Samme størrelse på alle labels** for samme tapebredde: K-nummer, navn og materiale har faste størrelser – altid **mærket på første linje og filamentets navn på anden** (fx "Prusament" / "PETG Mango Yellow"), så alle labels er bygget ens.

## Tilstande

- **Aldrig kun farve** til en tilstand (farveblinde): ord og en form – et mærke med ✓/✕ og tekst, fx "tilsluttet" / "ikke fundet" – ikke små røde og grønne prikker.

## Ikoner

- Ét ikonsæt: **Tabler Icons** (MIT), samlet i `IC` øverst i `app/static/app.js`. Labels har vores eget **K001-ikon** (K-nummer i ramme, som på labelen), 3D-printere vores egen **printer i kasse** – tegnet i samme stregstil. Aldrig manillamærker til labels, aldrig emoji blandet med streg-ikoner.

## Linjer og justering

- Alt i en række står **i samme højde**: tekst, mærker (pills), farveprikker og bjælker centreres lodret.
- Tekst i en tabelrække har **samme skriftstørrelse** – mindre tekst ved siden af større ser ud til at sidde for højt. Brug farve (grå) til at nedtone, ikke mindre skrift.
- Tal og "x ruller · y kr" brydes aldrig over to linjer (`white-space: nowrap`); giv kolonnen plads i stedet.
- Overskrifter flugter med det, der står ved siden af dem.

## Felter

- Eksempeltekst (placeholder) er **lysegrå kursiv og starter med "fx"** – den må aldrig ligne en udfyldt værdi.
- Kan en værdi findes automatisk, udfyldes feltet med den rigtige værdi i stedet for et eksempel.

## Plads og rækkefølge

- Kompakt: ingen tomme felter eller overstore kasser; hjælpetekst står lille under det, den forklarer.
- Det vigtigste øverst (rulle → filament → label), og handlinger står ved det, de virker på.
- Siden må aldrig hoppe sidelæns ved faneskift (`scrollbar-gutter: stable`, `[hidden]` skjuler altid).

## Før en ændring afleveres

Tag et skærmbillede af siden (bred og smal), og tjek afstande og lodret justering efter reglerne ovenfor.

## Rækker med knapper

- **Én opbygning for alle rækker og kort med handlinger:** navn og status (✓/✕-mærke) til venstre, knapperne til højre **på samme linje**, alle i samme størrelse (`sm`). Svar, fejl og hjælpetekst står på linjen **under** – aldrig en knap alene på sin egen linje under rækken.
- Rækker over hinanden har samme højde og samme afstand (`--sp-*`), så knapperne står lige under hinanden.

## Ny version-baren

- Baren (blå: bygges · gul: klar) **svæver nederst på skærmen** – ens på alle skærme. Bundlinjen gentager den ikke. Den dækker aldrig en sides overskrift eller knapper, den skubber aldrig siden, når den kommer, skifter eller går, og siden tegnes ikke om, når den skifter (det, man skriver, bliver stående). Siden får kun luft i bunden, så bundlinjen ikke skjules.

## Tabeller

- **Totalen nederst** (antal, gram, værdi) står i samme størrelse som rækkerne og med fed skrift – aldrig i den lille grå skrift, som kolonneoverskrifterne bruger. Totalen er den linje, man leder efter.

## Scanning på telefon

- Når en kode er læst, kommer resultatet som et **panel nederst på skærmen** over kameraet, med knapperne under tommelfingeren. Kameraet holder pause, mens panelet er åbent; ✕ eller en handling lukker det. På computer og iPad står resultatet under kameraet som før.


## Lange navne (filnavne)
Printfilnavne vises altid på én linje med klassen `.fname`: de skæres af med … og det fulde navn står i tooltip. De brydes aldrig midt i navnet over flere linjer.

## Søgning
Et filament og dets ruller er én ting: søgeresultatet viser "I dit lager" med én række pr. filament og rullerne som K-bokse i rækken – aldrig rullerne som et særskilt fund. Kataloget viser kun filamenter, man ikke allerede har. Et K-nummer, en stregkode eller et NFC-tag springer direkte til rullen.

## NFC-tagget på rullen
Indholdet vises som små kasser i fire grupper (Identitet, Farve, Temperatur, Vægt). Værdien står stort, og OpenPrintTag-feltnavnet står i kassens øverste kant. En kasse er mindst lige så bred som sit feltnavn.
- Fast ramme: det står på NFC-tagget (læst, eller skrevet af appen).
- Prikket ramme (1,5 px) og dæmpet tekst: forventet indhold, som appen gætter. Mærket øverst siger "Forventet indhold – NFC-tagget er ikke læst endnu".
- Forventet (tagget ikke læst): alle felter grå tekst på grå baggrund med prikket ramme – også K-nummeret, som fed tekst uden K-boks.
- Læst, og K-nummeret er på tagget: orange ramme med K-boksen. Læst, men uden K-nummer: orange stiplet ramme med "✕ mangler på NFC-tagget" – kun da, fordi det først da er sandt.
- ⚠ og begge værdier, når et læst NFC-tag og appen er uenige.
- Knapperne står nederst i én række, aldrig mellem kasserne. Teksterne siger altid "NFC-tag" eller "NFC-tagget", aldrig bare "tag".
