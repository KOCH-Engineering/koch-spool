# Installing KOCH Spool Tracker

[Web page](https://koch-engineering.github.io/koch-spool/docs/install/) · [PDF](https://koch-engineering.github.io/koch-spool/docs/KOCH-Spool-Tracker-install.pdf)

KOCH Spool Tracker runs on a small server **in your own workshop**: a Raspberry Pi, a NAS, a PC or any Linux box with Docker.
It has to be on the same network as your printers, so the server can reach the label printer (Brother) and your Prusa printers (PrusaLink).

> **Ordinary web hosting (PHP/MySQL) will not work.** The app is a Python program that keeps running and talks to the printers on your local network.
> It does not need a separate database: everything is stored in one SQLite file in its data folder.

The ready-made image `ghcr.io/koch-engineering/koch-spool:latest` is public and is built for both **arm64** (Raspberry Pi 4/5) and **amd64** (PC, most NAS).

How it fits together – only the server is needed; everything else is optional:

![How KOCH Spool Tracker fits together](brochure/img/diagram.svg)

- [One command (Raspberry Pi, Linux) – easiest](#one-command-raspberry-pi-linux)
- [Quick start (any machine with Docker)](#quick-start-any-machine-with-docker)
- [Docker Compose](#docker-compose)
- [Synology NAS](#synology-nas-container-manager)
- [QNAP, Unraid and other NAS](#qnap-unraid-and-other-nas)
- [Windows or Mac (Docker Desktop)](#windows-or-mac-docker-desktop)
- [Raspberry Pi with Portainer](#raspberry-pi-with-portainer)
- [Without Docker](#without-docker-python)
- [After installing: set it up in the app](#after-installing-set-it-up-in-the-app)
- [KOCH Spool station (scale + NFC tags)](#koch-spool-station-scale-nfc-tags)
- [Using it from the phone (HTTPS)](#using-it-from-the-phone-https)
- [Updating, backup and settings](#updating)

---

## One command (Raspberry Pi, Linux)

The easiest way – for a Raspberry Pi or any Debian/Ubuntu Linux machine.

**1. Open a terminal on the Pi.** Either sit at the Pi and open **Terminal**, or log in from your PC: on Windows press Start, type `cmd`, press Enter, and write `ssh pi@<the-pi's-ip>` (use your own user name instead of `pi` if it is different). On a Mac, open **Terminal** and write the same.

**2. Paste this one line and press Enter:**

```bash
curl -fsSL https://koch-engineering.github.io/koch-spool/docs/install.sh | sh
```

**3. Type the Pi's password if it asks** (it needs `sudo` to install). Then wait 2–5 minutes – the first time takes longest, because Docker is installed too.

**4. At the end it shows where to go**, for example:

```text
✔ Open KOCH Spool:  http://192.168.1.20:8095
✔ Access code:      k7m2x9pq4a
```

Open the address in your browser and log in with the access code. Keep the code somewhere safe.

The script does all of this for you:

1. installs Docker if it is missing,
2. fetches KOCH Spool into `/opt/koch-spool` and starts it,
3. makes a random access code and shows it,
4. turns on **automatic updates**: once an hour it looks for a new version on GitHub and installs it by itself (no Portainer needed),
5. finally shows the address, for example `http://192.168.1.20:8095`.

Run the same line again at any time: your data, access code and settings are kept.
Want another port, or no automatic updates? `curl -fsSL https://koch-engineering.github.io/koch-spool/docs/install.sh | PORT=8096 AUTO_UPDATE=0 sh`.
You can [read the script](install.sh) before you run it.

## Quick start (any machine with Docker)

```bash
docker run -d --name koch-spool --restart unless-stopped \
  -p 8095:8000 \
  -e ACCESS_CODE=change-me \
  -v koch-spool-data:/data \
  ghcr.io/koch-engineering/koch-spool:latest
```

Open `http://<server-ip>:8095` and log in with the access code you chose.

## Docker Compose

1. Download [`docker-compose.example.yml`](docker-compose.example.yml) and save it as `docker-compose.yml` in an empty folder.
2. Change `ACCESS_CODE` (and `PUBLIC_URL` if you have one, see [HTTPS](#using-it-from-the-phone-https)).
3. In that folder, run:

```bash
docker compose up -d
```

## Synology NAS (Container Manager)

1. Install **Container Manager** from the Package Center (DSM 7.2 or newer; on older DSM it is called **Docker**).
2. In **File Station**, create the folder `docker/koch-spool`.
3. In **Container Manager** → **Project** → **Create**:
   - Project name: `koch-spool`
   - Path: `docker/koch-spool`
   - Source: **Create docker-compose.yml**, and paste in the contents of [`docker-compose.example.yml`](docker-compose.example.yml)
4. Change `ACCESS_CODE`, click **Next** → **Done**. The project downloads the image and starts.
5. Open `http://<nas-ip>:8095`.

Port 8095 already in use? Change the left number in `"8095:8000"`.

## QNAP, Unraid and other NAS

- **QNAP (Container Station):** **Applications** → **Create** → paste [`docker-compose.example.yml`](docker-compose.example.yml) → change `ACCESS_CODE` → **Create**.
- **Unraid:** **Docker** → **Add Container**. Repository `ghcr.io/koch-engineering/koch-spool:latest`, port `8095` → container port `8000`, path `/mnt/user/appdata/koch-spool` → container path `/data`, variable `ACCESS_CODE`.
- **Others:** anything that can run a Docker image works. The image is `ghcr.io/koch-engineering/koch-spool:latest`. Map container port `8000` and mount a folder or volume at `/data`.

## Windows or Mac (Docker Desktop)

1. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) and start it.
2. Open **PowerShell** (Windows) or **Terminal** (Mac) and run:

```bash
docker run -d --name koch-spool --restart unless-stopped -p 8095:8000 -e ACCESS_CODE=change-me -v koch-spool-data:/data ghcr.io/koch-engineering/koch-spool:latest
```

3. Open `http://localhost:8095`. From the phone, use the PC's IP address instead of `localhost`.

The PC must be switched on for the app to work, so a Pi or a NAS is a better long-term home.

## Raspberry Pi with Portainer

This is how the original installation runs, with automatic updates.

1. Install Raspberry Pi OS (64-bit), then Docker and Portainer.
2. In Portainer: **Stacks** → **Add stack** → **Repository**:
   - Repository URL: `https://github.com/KOCH-Engineering/koch-spool`
   - Compose path: `docker-compose.yml`
   - Turn on **GitOps updates** → **Polling** (e.g. every 5 minutes) and **Re-pull image**.
3. Under **Environment variables**, add `ACCESS_CODE` (and `PUBLIC_URL` if you have one).
4. **Deploy the stack**. Every new version on GitHub is then installed automatically.

Change the variables later under **Stacks** → **koch-spool** → **Edit stack settings**, not by editing the container.

## Without Docker (Python)

Requires Python 3.12 or newer and git. Updates are then done by hand.

```bash
git clone https://github.com/KOCH-Engineering/koch-spool
cd koch-spool
pip install "fastapi>=0.110" "uvicorn[standard]>=0.29" python-multipart Pillow reportlab "qrcode>=7.4" pypdfium2 pyyaml

# build the filament catalogue (16,000+ filaments) from the OpenPrintTag database
git clone --depth 1 https://github.com/OpenPrintTag/openprinttag-database ../openprinttag-database
python tools/build_catalog.py ../openprinttag-database/data app/catalog.json.gz

# start the app – the database and pictures are kept in ./data
cd app
DATA_DIR=../data ACCESS_CODE=change-me python -m uvicorn server:app --host 0.0.0.0 --port 8095
```

On Windows (PowerShell), set the variables first: `$env:DATA_DIR="..\data"; $env:ACCESS_CODE="change-me"`, then run the `python -m uvicorn …` line.

## After installing: set it up in the app

Everything below is set in the app itself – no need to edit Docker or Portainer. All of it is optional; set up what you have.

| What | Where in the app | What to type |
|---|---|---|
| **The app's address from outside** | Settings → Sharing → *The app's address from outside* | The address people reach the app on, e.g. `https://spool.yourdomain.com`. Used in the QR codes on labels and in links for trusted people. Without it QR codes only work on your own network. |
| **Brother label printer** | Settings → Printers & devices → *Label printer* | The printer's IP address, e.g. `192.168.1.150`. Then *Save and test*. |
| **3D printers (PrusaLink)** | Settings → Printers & devices → *+ 3D printer* | The printer's IP address and its PrusaLink API key (shown in the printer's network / PrusaLink settings). |
| **AI look-ups (OpenRouter)** | Settings → Sources → *OpenRouter* | Your own OpenRouter key. It stays on the server and is never shown again. |
| **Part-DB** | Settings → Sources → *Import from Part-DB* | Part-DB's **internal** address (e.g. `http://192.168.1.10:80`, not an address behind a login) and an API token (in Part-DB: your user name → API tokens, read access). If Part-DB answers "400 Bad Request", also type the name it answers to, e.g. `partdb.yourdomain.com`. |
| **Install updates at once (Portainer)** | Settings → System → *Updates* | Only with Portainer: its address and an access token. With the one-command install, updates come by themselves every hour. |
| **Live demo** | Settings → Sharing → *Demo* | A second address for the demo, e.g. `demo.yourdomain.com`, then tick *The demo is on*. Off by default. |
| **Share with others** | Settings → Sharing → *Share with others* | Type a friend's name and e-mail and press *Send invitation*. They click the link and press *Yes, share* – then you both see each other's stock. See [Sharing stock with friends](#sharing-stock-with-friends). |

Only the **access code** (`ACCESS_CODE`) is set when installing – the one-command install makes one for you.

## Sharing stock with friends

Friends who also run KOCH Spool Tracker can see each other's filament: brand, name, material, colour and grams left – and, if you tick it, the number of spools and where they are. **Never prices, values, notes or K-numbers.** Sharing always goes **both ways**: one invitation, one *yes*, and you both see each other.

### How to share – step by step

**You (the one who invites):**

1. Open your app → **Settings → Sharing → Share with others**.
2. Type **your own name** in *My name, as the others see it* (e.g. `Henrik`). Optionally your e-mail, to get a copy of each invitation.
3. Tick what you share: *Share number of spools*, *Share locations* (off by default).
4. In the row below, type your friend's **name** (the short name you want in your lists, e.g. `Kim`) and **e-mail**, and press **✉️ Send invitation**.
5. A new tab opens with the mail **ready-written in Gmail** (or Outlook – switch with the small *Outlook?* link). Press **Send** there. Nothing to set up, no mail program. Or press *Copy invitation* and paste the text into a mail, a text message or Messenger. With a **sender mail** set up (optional, below), the app sends the mail itself and shows *✓ mail sent 13:30*.
6. Your friend now shows as *invited · waiting for a yes*. You can *Send again*, *Copy link* or delete the invitation with ✕.

**Sender mail – optional (so the app sends invitations itself).** Settings → Sharing → *Sender mail*: your mail provider's **SMTP server**, **port** (usually `587`, or `465`), **user name** (often your e-mail address) and the mail account's **password**, and optionally the *From* address. Press **Save and send a test mail** – a test mail goes to your own e-mail at once, so you know it works. The password stays on the server: it is never shown again and is not in backups. Choose your provider (Gmail, Outlook / Hotmail, Simply.com, iCloud or Other) – the server and port are filled in for you, and a link shows where to make the password. With **Gmail** you need an *app password*: https://myaccount.google.com/apppasswords (needs two-step verification). Outlook / Hotmail: https://account.live.com/proofs/AppPassword. iCloud: an app-specific password at https://account.apple.com.

**Your friend (the one who is invited):**

1. Click the link in the mail. A page opens: *Henrik would like to share filament stock with you*.
2. The first time, type the address of **your own** KOCH Spool Tracker – the one you usually open, e.g. `http://192.168.1.20:8000`. The browser remembers it for next time.
3. Press **Open my app and share**. Your own app opens with *Share filament stock with Henrik?*
4. Check your name (that is what Henrik sees) and press **Yes, share**.
5. Done. Within a few seconds you both see each other under **Stock** (tabs *My stock · Henrik · All*, with a *Who has …?* search).

### How it works

- The app that invites is the **host**. It is the shared store: every member's app **calls out** to it every 15 minutes with its own stock (as JSON) and gets everyone else's back in the same call.
- So **only the host must be reachable from outside** (e.g. through Cloudflare, an open port or a web host). The members need **no open ports, no fixed address and no Cloudflare** – a friend behind an ordinary home router can share.
- The address your friend types in step 2 is only used by **their own browser on their own network** to jump into their own app. It is never sent to you.
- Each invitation is a short code like `ABCD-EFGH` in the link. It works **once, for 7 days**. When your friend says yes, their app gets a long key of its own; the code is then used up.
- More people: invite each one the same way. Everyone in the group sees everyone.
- **The host can see everything in its group.** Pick a host you trust – there is no central server, every group has its own.

### Stopping

- **The host:** ✕ next to a person stops the sharing with them at once – their key stops working.
- **A member:** *Stop sharing* in Settings → Sharing. A new invitation sets it up again.

### If the host's app is behind a login (Cloudflare Access)

The members' apps reach the host on `https://<host address>/api/shared/…`. A login page in front of the app stops that. In Cloudflare: *Zero Trust → Access → Applications → Create new application → Self-hosted*, application name e.g. `KOCH Spool – sharing`, public hostname = your app's address, **path** = `api/shared/`, and a policy with action **Bypass** and include **Everyone**. Session duration doesn't matter. Only the addresses under `/api/shared/` go past the login, and each still needs a member's own key.

### When something doesn't work

| What you see | What it means |
|---|---|
| ✓ *sharing · updated 13:05* | All good – the last exchange was at that time. |
| ✕ *not heard from since …* (host) | The member's app hasn't called for over 3 hours – it may be switched off. |
| ✕ *not sharing right now* (member) with a message | The host couldn't be reached, or the member was removed. The message says which. |
| *The invitation no longer works* | Used, deleted or over 7 days old – ask for a new one. |
| *… is behind a login (e.g. Cloudflare Access)* | The host must let `/api/shared/` through – see above. |

### The older way: trusted people with direct links

Before invitations there were *trusted people*: one link each way, and both apps had to be reachable from outside. Links you already have keep working and are shown under Settings → Sharing → *Trusted people – direct links*.

## Reporting a problem

Something looks wrong? Press **✎ Report** at the bottom of any page (or next to an error message). The app takes a picture of the page you are on. Then:

1. Choose **➚ Arrow**, **◯ Ring** or **T Text**, and draw on the picture what it is about. **↶ Undo** and **Clear** fix mistakes.
2. Write briefly what is wrong and what you expected.
3. Press **Save report (PNG)** – or **Copy the picture** and paste it straight into a mail or chat.

The picture gets your text and the technical facts below it: version, page, language, browser, what the arrow points at, and the latest errors. Keys, passwords and invitation codes are never included, and empty fields stay empty.

**Send.** If you share stock with someone (you said *Yes, share* to their invitation), the button says **Send to Henrik** – the report goes to their app through the same connection as the stock, no mail needed on your side. Otherwise **Send the report** keeps it in your own app. Either way the receiving app lists it under **Settings → System → Reports** (picture, who, when, text), and mails it with the picture attached when a sender mail is set up. *Save as picture* and *Copy the picture* still work for anything else.

## KOCH Spool station (scale + NFC tags)

Optional: a small Raspberry Pi next to the printers with a **DYMO USB scale** (M5, M10 …) and an **ACS ACR1552U** NFC reader. Then the weigh dialog fills in the weight by itself, and the spool page gets **📶 Write NFC tag**, which writes an OpenPrintTag tag (Prusa's blank tags, ICODE SLIX2) that the printer can read – with the K-number on it.

### What to buy

| Part | What we use | Also works | Not suitable |
|---|---|---|---|
| **Raspberry Pi** | Raspberry Pi 4 Model B (2 GB is plenty) | Pi 5, Pi 3B+; Pi Zero 2 W with a small USB hub (scale + reader need two USB ports) | – |
| **microSD card** | 16 GB or more | any brand, class A1 or better | – |
| **Power supply** | the official Raspberry Pi USB-C supply (5 V / 3 A) – it also powers the scale and the reader | – | weak phone chargers (the Pi restarts when the reader writes) |
| **NFC reader/writer** | **ACS ACR1552U-M1** (USB, EAN 4897129310556) | other USB PC/SC readers that do **ISO 15693** (not tested) | **ACR122U** and **ACR1252U** – they cannot read or write ISO 15693 tags |
| **NFC tags** | Prusa's blank **OpenPrintTag** tags (NXP ICODE SLIX2) | other ICODE SLIX2 tags (320 bytes, ISO 15693) | NTAG213/215/216 and other ISO 14443 tags – the printer cannot read them as OpenPrintTag |
| **Scale** | **DYMO M5** (5 kg, 2 g steps, USB) | DYMO M10 (10 kg) and other DYMO USB postal scales – same USB protocol (not tested) | scales without USB; Bluetooth kitchen scales |

Tested so far: the DYMO M5 (grams, ounces and pounds) on a Raspberry Pi 4. The tag content is checked with Prusa's own reference code; first tests with the ACR1552U on real tags are under way.

The DYMO M5 switches itself off after 3 minutes – press its power button before weighing (the app says "the scale is off").


**1. Make the SD card:** Raspberry Pi Imager → your Pi → *Raspberry Pi OS (other)* → **Raspberry Pi OS Lite (64-bit)** → in *Customisation* set a hostname (e.g. `koch-station`), a user name and password (no æ/ø/å), Wi-Fi, and switch on **SSH**.

**2. Log in** from your PC: `ssh <user>@koch-station` (Windows: Start → `cmd`). Use the user name you chose in Imager – not `pi`.
If it says the password is wrong: open the Pi through Raspberry Pi Connect (or a screen and keyboard), type `whoami` to see the user name and `passwd` to set a new password (no æ/ø/å), and make sure SSH accepts passwords:
`echo "PasswordAuthentication yes" | sudo tee /etc/ssh/sshd_config.d/10-password.conf && sudo systemctl enable --now ssh && sudo systemctl restart ssh`.
If `koch-station` is not found, use the Pi's IP address (`hostname -I` on the Pi).

**3. Install with one line:**

```bash
curl -fsSL https://koch-engineering.github.io/koch-spool/docs/station.sh | sh
```

At the end it shows an **address** and a **key**.

**4. In KOCH Spool:** Settings → Printers & devices → **KOCH Spool station** → paste the address and the key → **Save and test**. It shows the scale's weight and the reader.

The station looks for a newer program by itself every hour, and Settings → Printers & devices shows its version with an "Update the station" button when a newer one is ready.

**The station's own page:** open `http://koch-station` (or its IP address) in a browser – no key needed. It shows the software version and whether the DYMO scale, the NFC reader and the app server are connected, updated live. It is in the language set in the app. Settings → Printers & devices → KOCH Spool station shows its version and whether the scale and the NFC reader are connected (✓/✕).

## Using it from the phone (HTTPS)

Phones and browsers only allow the **camera** (scanning) on pages served over **HTTPS**. On `http://<ip>:8095` everything else works, but scanning does not. Ways to get HTTPS:

- **Cloudflare Tunnel:** free, needs your own domain. Gives an address like `https://spool.example.com` without opening ports in the router.
- **Tailscale:** free for private use. `tailscale serve` gives an HTTPS address that works on your own devices.
- **Reverse proxy** (Nginx Proxy Manager, Caddy, Synology's built-in **Reverse Proxy**) with a Let's Encrypt certificate.

Type that address in the app under **Settings → Sharing → The app's address from outside** (or set `PUBLIC_URL`). It is used in the QR codes on the labels.

## Updating

- **Installed with the one command:** automatic, once an hour. Check: `systemctl list-timers koch-spool-update.timer`.
- **Portainer with GitOps polling:** automatic.
- **Docker / Compose / NAS:** `docker compose pull && docker compose up -d` (or pull the image again in the NAS app and recreate the container).
- **docker run:** `docker pull ghcr.io/koch-engineering/koch-spool:latest`, then remove the container and run the same `docker run` command again. The data is kept in the `koch-spool-data` volume.

The app shows a banner at the top when a new version is being built on GitHub and when it is ready.

## Backup

**Settings** → **Backup** downloads everything as one JSON file (printer keys are left out).
For a full copy including pictures, back up the `/data` volume or folder.

## Settings (environment variables)

| Variable | Meaning |
|---|---|
| `ACCESS_CODE` | Password for the app. Strongly recommended. |
| `PUBLIC_URL` | The address the app is reached at, e.g. `https://spool.example.com`. Used in the QR codes on labels. Easier in the app: Settings → Sharing (what is typed there wins). |
| `BROTHER_HOST` | (optional) IP address of a Brother PT-P900W label printer. Can also be set in the app. |
| `PRINTER_POLL` | Seconds between status updates from the printers (default 10). |
| `PARTDB_URL`, `PARTDB_TOKEN` | (optional) Import from Part-DB. Easier in the app: **Settings → Sources → Import from Part-DB** (what is typed there wins). |
| `DATA_DIR` | Where the database and pictures are kept (default `/data`). |

Printers (PrusaLink address and key) are added in the app under **Settings**. The app is in English or Danish (**Settings** → **Language**).
Never put passwords or keys in a file you share or commit to git.

---

KOCH Engineering · Henrik J. Koch · Denmark · [github.com/KOCH-Engineering/koch-spool](https://github.com/KOCH-Engineering/koch-spool)
