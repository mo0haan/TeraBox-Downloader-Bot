#!/usr/bin/env bash
# ============================================================
#  Downloader — one-command 24/7 VPS installer (Ubuntu/Debian)
#
#  Usage (on a fresh VPS as root or sudo user):
#     bash deploy/install.sh
#
#  What it does:
#   1. Installs python3, venv, redis, git
#   2. Copies the bot to /opt/downloader
#   3. Creates a virtualenv + installs requirements
#   4. Sets up a systemd service that:
#        - starts on boot
#        - auto-restarts on any crash (24/7)
# ============================================================
set -e

APP_DIR=/opt/downloader
REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"

echo "==> [1/6] Installing system packages..."
sudo apt update -y
sudo apt install -y python3 python3-pip python3-venv redis-server git

echo "==> [2/6] Enabling Redis (local only, safe default)..."
sudo systemctl enable --now redis-server

echo "==> [3/6] Copying bot to $APP_DIR ..."
sudo mkdir -p "$APP_DIR"
sudo cp -r "$REPO_DIR"/*.py "$REPO_DIR"/requirements.txt "$APP_DIR"/
if [ -f "$REPO_DIR/.env" ]; then
  sudo cp "$REPO_DIR/.env" "$APP_DIR/.env"
elif [ ! -f "$APP_DIR/.env" ]; then
  sudo cp "$REPO_DIR/.env.example" "$APP_DIR/.env"
  echo ""
  echo "!! IMPORTANT: edit $APP_DIR/.env with your real credentials !!"
fi
sudo chown -R "$USER":"$USER" "$APP_DIR"

echo "==> [4/6] Creating virtualenv + installing requirements..."
python3 -m venv "$APP_DIR/venv"
"$APP_DIR/venv/bin/pip" install --upgrade pip -q
"$APP_DIR/venv/bin/pip" install -r "$APP_DIR/requirements.txt" -q

echo "==> [5/6] Installing systemd service (auto-start + auto-restart)..."
sudo cp "$REPO_DIR/deploy/downloader.service" /etc/systemd/system/downloader.service
sudo sed -i "s/User=%i/User=$USER/" /etc/systemd/system/downloader.service
sudo systemctl daemon-reload
sudo systemctl enable downloader

echo "==> [6/6] Starting the bot..."
sudo systemctl restart downloader
sleep 2
sudo systemctl status downloader --no-pager || true

echo ""
echo "============================================================"
echo "  Downloader is now running 24/7!"
echo ""
echo "  Useful commands:"
echo "    sudo systemctl status  downloader   # check status"
echo "    sudo systemctl restart downloader   # restart"
echo "    sudo systemctl stop    downloader   # stop"
echo "    tail -f $APP_DIR/downloader.log     # live logs"
echo ""
echo "  Config file: $APP_DIR/.env"
echo "============================================================"
