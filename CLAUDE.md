# Working on KOCH Spool Tracker

Rules for anyone (people or AI assistants) changing this app. The layout rules are in [docs/DESIGN.md](docs/DESIGN.md) – read them before any UI change.

## Think before you place something

- **Every piece of information stands next to what it is about, and is named for what it is.** Ask: "Does it make sense to put it right here? What will a reader think it belongs to?" (Example of the mistake: the station's version put after "NFC reader: …" read as the reader's version.)
- Decide what matters most on each page and order cards and buttons by importance; group actions with what they act on.
- Compact: no empty space, no oversized or stretched boxes, help text small under what it explains, intro texts short (one line where possible – details go in the guide).
- Boxes keep their size when content appears; only the box that must stay steady gets a fixed height – the others end under their own content.
- Check it yourself before handing it over: render the page (PC and phone width), measure alignment and overflow (nothing may stick out of its box), read the text in both languages.
- Example text in a field must never look like a filled-in value.
- **Never colour alone** for a state (colour-blind users): words plus a shape – a pill with ✓/✕ icon and text such as "connected" / "not found" – not small red/green dots.
- **Icons: one set only** – Tabler Icons (MIT, `app/static/icons/LICENSE-tabler.txt`), in `IC` at the top of `app/static/app.js`; our own K001 label (lettered in Varela Round, a free VAG Rounded look) and 3D printer are drawn in the same line style. Never a manila/price-tag icon for labels, never hand-drawn one-offs, never emoji mixed with line icons (emoji written in texts are swapped for `IC` icons automatically).

## Other users' setups

Anything that only works for one setup must be settable in the app (with clear help and errors) – not only through environment variables or code. Help texts use neutral examples (`192.168.1.10`, `example.com`), never the owner's own addresses.

## Texts

- The app is Danish with an English translation in `app/static/i18n-en.js`: add a key for every new text piece (pieces between tags, trimmed; values as `{}`; server messages as `~` patterns).
- Commit messages are calm, user-facing release notes (they show in the update banner).
- Keep `README.md`, `docs/INSTALL.md` (+ `tools/make_install.py --pdf`) and the brochure (`docs/brochure/`, new pages rather than cramming, + PDF) up to date with new features.

## Safety

- The repository is public: never commit keys, tokens, passwords or personal addresses. Never `git add -A` at the root – add the files you changed.
- Secrets (API keys, tokens, the station key, printer passwords) are never sent to the browser and never put in backups.
- The demo must never allow writes, printing to real printers or reading keys; new endpoints are blocked in the demo unless added to its allowlist on purpose.
- Send nothing to the Brother printer's port 9100 except real prints. Never start a print on a 3D printer.

## Before you push

`python -m pytest -q tests` must pass (it also runs in GitHub Actions before every image build).

## K-numre er et låst brand

- Et K-nummer (K001 …) vises **altid** som den indrammede K001-boks (`kcode(code, size)` → `.kbox`), samme skrift, ramme og margen som på labelen. Aldrig løs tekst, egen skrifttype, farvet ramme eller en boks rundt om boksen. Henrik har sagt det mange gange – tjek hver ny side, der viser et K-nummer. Se docs/DESIGN.md › K-numre.

## Spørg før du ændrer en aftalt løsning

- Er noget aftalt med Henrik (placering, udseende, en regel i DESIGN.md), så **spørg ham først**, før du ændrer det – også når du mener, at din nye løsning er bedre. Fortæl kort, hvad du vil ændre og hvorfor, og vent på et ja. Han vil være med i beslutningerne.


## Når en rettelse "ikke virker" på Henriks enhed
Tjek først, at enheden kører den nye kode, før du ændrer mere. Passer hans billede ikke med den nye kode (gamle tekster, gammel datoformat, gamle mål), så er det den gamle kode, han ser. Versionsnummeret i bunden viser den kode, browseren kører (meta app-sha), ikke serverens. Ret aldrig videre i blinde: find årsagen først, og afprøv i den rigtige motor (WebKit for iPhone/Safari).
