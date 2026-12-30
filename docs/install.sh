#!/bin/sh
# KOCH Spool Tracker – installation with one command (Raspberry Pi OS, Debian, Ubuntu and other Linux with systemd)
#
#   curl -fsSL https://koch-engineering.github.io/koch-spool/docs/install.sh | sh
#
# What it does:
#   1. installs Docker if it is missing (Docker's own installer, get.docker.com)
#   2. puts KOCH Spool in /opt/koch-spool and starts it (port 8095)
#   3. makes a random access code for the app and shows it
#   4. turns on automatic updates: every hour new versions are fetched from GitHub
# Run it again at any time – it keeps your data, your access code and your settings.
#
# Options (environment variables):  PORT=8095  DIR=/opt/koch-spool  AUTO_UPDATE=1 (0 = off)
# KOCH Spool Tracker – PolyForm Noncommercial 1.0.0 – Copyright (c) 2026 Henrik J. Koch, KOCH Engineering, Denmark
set -eu

PORT="${PORT:-8095}"
DIR="${DIR:-/opt/koch-spool}"
AUTO_UPDATE="${AUTO_UPDATE:-1}"
IMAGE="ghcr.io/koch-engineering/koch-spool:latest"

say()  { printf '\033[1;33m▶\033[0m %s\n' "$*"; }
ok()   { printf '\033[1;32m✔\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31m✖ %s\033[0m\n' "$*" >&2; exit 1; }

# root rights: run the commands with sudo when not root
if [ "$(id -u)" -eq 0 ]; then SUDO=""; else
  command -v sudo >/dev/null 2>&1 || die "Run this as root, or install sudo first."
  SUDO="sudo"
fi

[ "$(uname -s)" = "Linux" ] || die "This installer is for Linux (Raspberry Pi, Debian, Ubuntu …). On Windows/Mac/NAS see https://koch-engineering.github.io/koch-spool/docs/install/"

# 1. Docker
if ! command -v docker >/dev/null 2>&1; then
  say "Docker is not installed – installing it with Docker's own installer (get.docker.com) …"
  command -v curl >/dev/null 2>&1 || die "curl is missing: sudo apt install curl"
  curl -fsSL https://get.docker.com | $SUDO sh
  ok "Docker installed"
fi
$SUDO docker compose version >/dev/null 2>&1 || die "Docker Compose is missing. Install the docker-compose-plugin package (sudo apt install docker-compose-plugin) and run this again."
$SUDO systemctl enable --now docker >/dev/null 2>&1 || true

# 2. folder, settings and compose file
$SUDO mkdir -p "$DIR"
if [ -f "$DIR/.env" ]; then
  say "Existing installation found in $DIR – keeping its access code and settings"
else
  CODE="$(LC_ALL=C tr -dc 'a-km-z2-9' </dev/urandom | head -c 10)"
  printf 'ACCESS_CODE=%s\nPUBLIC_URL=\nOPENROUTER_KEY=\n' "$CODE" | $SUDO tee "$DIR/.env" >/dev/null
  $SUDO chmod 600 "$DIR/.env"
fi

$SUDO tee "$DIR/docker-compose.yml" >/dev/null <<EOF
# KOCH Spool Tracker – made by install.sh. Settings are in .env next to this file.
services:
  koch-spool:
    image: $IMAGE
    container_name: koch-spool
    restart: unless-stopped
    ports:
      - "$PORT:8000"
    env_file: .env
    volumes:
      - koch-spool-data:/data          # database and pictures – survive updates

volumes:
  koch-spool-data:
EOF

# 3. fetch and start
say "Fetching KOCH Spool and starting it …"
cd "$DIR"
$SUDO docker compose pull -q
$SUDO docker compose up -d
ok "KOCH Spool is running"

# 4. automatic updates (systemd timer – checks every hour, restarts only when there is a new version)
if [ "$AUTO_UPDATE" = "1" ] && command -v systemctl >/dev/null 2>&1; then
  $SUDO tee /etc/systemd/system/koch-spool-update.service >/dev/null <<EOF
[Unit]
Description=KOCH Spool Tracker – fetch a new version from GitHub
After=docker.service network-online.target
Wants=network-online.target

[Service]
Type=oneshot
WorkingDirectory=$DIR
ExecStart=/bin/sh -c 'docker compose pull -q && docker compose up -d && docker image prune -f >/dev/null'
EOF
  $SUDO tee /etc/systemd/system/koch-spool-update.timer >/dev/null <<EOF
[Unit]
Description=KOCH Spool Tracker – look for a new version every hour

[Timer]
OnBootSec=5min
OnUnitActiveSec=1h
RandomizedDelaySec=10min
Persistent=true

[Install]
WantedBy=timers.target
EOF
  $SUDO systemctl daemon-reload
  $SUDO systemctl enable --now koch-spool-update.timer >/dev/null
  $SUDO grep -q '^AUTO_UPDATE=' "$DIR/.env" || echo 'AUTO_UPDATE=hourly' | $SUDO tee -a "$DIR/.env" >/dev/null
  ok "Automatic updates on (every hour)"
else
  # no timer: tell the app, so its update banner does not promise an automatic install
  $SUDO sed -i '/^AUTO_UPDATE=/d' "$DIR/.env"
  $SUDO systemctl disable --now koch-spool-update.timer >/dev/null 2>&1 || true
  say "Automatic updates are off – update by hand (see below)"
fi
$SUDO docker compose up -d >/dev/null 2>&1 || true   # pick up a changed .env

# done – show where it is and the access code
IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
[ -n "$IP" ] || IP="localhost"
CODE="$($SUDO sed -n 's/^ACCESS_CODE=//p' "$DIR/.env")"
echo
ok "Open KOCH Spool:  http://$IP:$PORT"
ok "Access code:      $CODE"
echo "   (change it in $DIR/.env and run: cd $DIR && sudo docker compose up -d)"
echo "   Update by hand:  cd $DIR && sudo docker compose pull && sudo docker compose up -d"
echo "   Remove:          cd $DIR && sudo docker compose down   (add -v to delete all data too)"
echo
echo "The camera on a phone needs HTTPS – see https://koch-engineering.github.io/koch-spool/docs/install/"
