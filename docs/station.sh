#!/bin/sh
# KOCH Spool station – install on a Raspberry Pi next to the printers (Raspberry Pi OS Lite):
#
#   curl -fsSL https://koch-engineering.github.io/koch-spool/docs/station.sh | sh
#
# It installs the station program, the NFC reader support (pcscd + pyscard for the ACS ACR1552U) and a service that
# starts by itself. At the end it shows the address and the key to type in KOCH Spool → Settings → Printers → KOCH Spool station.
# Run it again at any time: it keeps the key and updates the program. It also looks for a newer program once a day.
# KOCH Spool Tracker – PolyForm Noncommercial 1.0.0 – Copyright (c) 2026 Henrik J. Koch, KOCH Engineering, Denmark
set -eu
PORT="${STATION_PORT:-8765}"
SRC="https://raw.githubusercontent.com/KOCH-Engineering/koch-spool/main/station/koch_station.py"
say() { printf '\033[1;33m▶\033[0m %s\n' "$*"; }
ok()  { printf '\033[1;32m✔\033[0m %s\n' "$*"; }
die() { printf '\033[1;31m✖ %s\033[0m\n' "$*" >&2; exit 1; }
if [ "$(id -u)" -eq 0 ]; then SUDO=""; else command -v sudo >/dev/null 2>&1 || die "Run as root or install sudo"; SUDO="sudo"; fi

say "Installing NFC reader support (pcscd, pyscard) …"
$SUDO apt-get update -qq
$SUDO DEBIAN_FRONTEND=noninteractive apt-get install -y -qq pcscd libccid python3-pyscard pcsc-tools curl >/dev/null
$SUDO systemctl enable --now pcscd >/dev/null 2>&1 || true
ok "NFC reader support installed"

say "Fetching the station program …"
$SUDO mkdir -p /opt/koch-station
$SUDO curl -fsSL "$SRC" -o /opt/koch-station/koch_station.py.new
python3 -c "import ast,sys;ast.parse(open('/opt/koch-station/koch_station.py.new').read())" || die "The downloaded program is damaged – try again"
$SUDO mv /opt/koch-station/koch_station.py.new /opt/koch-station/koch_station.py

if [ ! -s /etc/koch-station.key ]; then
  LC_ALL=C tr -dc 'a-km-z2-9' </dev/urandom | head -c 24 | $SUDO tee /etc/koch-station.key >/dev/null
  $SUDO chmod 600 /etc/koch-station.key
fi

$SUDO tee /etc/systemd/system/koch-station.service >/dev/null <<EOF
[Unit]
Description=KOCH Spool station (DYMO scale + NFC tags)
After=network-online.target pcscd.service
Wants=network-online.target

[Service]
Environment=STATION_PORT=$PORT
ExecStart=/usr/bin/python3 /opt/koch-station/koch_station.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
# a newer station program: looked for every hour (and when the app asks). The steps live in a small script
# (inline in the unit, systemd ate the quotes and the update never ran)
# (the station program keeps this script up to date itself; this is the first copy)
$SUDO tee /opt/koch-station/update.sh >/dev/null <<'EOF'
#!/bin/sh
cd /opt/koch-station || exit 1
REPO=KOCH-Engineering/koch-spool
SHA=$(curl -fsS -H "Accept: application/vnd.github.sha" "https://api.github.com/repos/$REPO/commits/main" 2>/dev/null)
case "$SHA" in *[!0-9a-f]*|"") SHA=main ;; esac
curl -fsSL "https://raw.githubusercontent.com/$REPO/$SHA/station/koch_station.py" -o new.py || { echo "download failed"; exit 1; }
python3 -c 'import ast, sys; ast.parse(open(sys.argv[1]).read())' new.py || { rm -f new.py; echo "damaged download"; exit 1; }
if cmp -s new.py koch_station.py; then rm -f new.py; echo "already the newest ($SHA)"; exit 0; fi
mv new.py koch_station.py
systemctl restart koch-station
echo "updated ($SHA)"
EOF
$SUDO chmod 755 /opt/koch-station/update.sh
$SUDO tee /etc/systemd/system/koch-station-update.service >/dev/null <<EOF
[Unit]
Description=KOCH Spool station – fetch a newer program
After=network-online.target
[Service]
Type=oneshot
ExecStart=/bin/sh /opt/koch-station/update.sh
EOF
$SUDO tee /etc/systemd/system/koch-station-update.timer >/dev/null <<EOF
[Unit]
Description=KOCH Spool station – look for a newer program every hour
[Timer]
OnBootSec=5min
OnUnitActiveSec=1h
RandomizedDelaySec=5min
Persistent=true
[Install]
WantedBy=timers.target
EOF
$SUDO systemctl daemon-reload
$SUDO systemctl enable --now koch-station.service koch-station-update.timer >/dev/null
$SUDO systemctl restart koch-station.service
sleep 2
$SUDO systemctl is-active --quiet koch-station.service || die "The station did not start – see: sudo journalctl -u koch-station -n 30"
ok "The station is running"

IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
echo
ok "Type this in KOCH Spool → Settings → Printers → KOCH Spool station:"
echo "     Address:  http://$IP:$PORT"
echo "     Key:      $($SUDO cat /etc/koch-station.key)"
echo
command -v pcsc_scan >/dev/null && { timeout 3 pcsc_scan -r 2>/dev/null | grep -i 'ACR\|Reader' | head -3 || true; }
if grep -qs '00000922' /sys/class/hidraw/hidraw*/device/uevent; then echo "   DYMO scale found."; else echo "   No DYMO scale seen yet – plug it in and switch it on (it switches itself off after 3 minutes)."; fi
