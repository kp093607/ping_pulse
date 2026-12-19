#!/usr/bin/env bash
# Idempotent Ubuntu 22.04/24.04 server setup script for PingPulse.
# Usage:
#   sudo DOMAIN="pingpulse.example.com" bash deploy/setup_server.sh

set -euo pipefail

DOMAIN="${DOMAIN:-_}"
APP_DIR="${APP_DIR:-/opt/pingpulse}"
APP_USER="${APP_USER:-ubuntu}"
DATA_DIR="${DATA_DIR:-/var/lib/pingpulse}"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/pingpulse}"
ENV_FILE="${ENV_FILE:-/etc/pingpulse/.env}"

if [[ "$EUID" -ne 0 ]]; then
  echo "Please run as root (use sudo)." >&2
  exit 1
fi

echo "==> Installing system packages (nginx, python3-venv, curl, certbot)..."
apt-get update -qq
apt-get install -y nginx python3-venv python3-pip curl certbot python3-certbot-nginx

if ! command -v node >/dev/null 2>&1; then
  echo "==> Installing Node.js 20 LTS..."
  curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
  apt-get install -y nodejs
fi

echo "==> Ensuring persistent directories exist..."
mkdir -p "$DATA_DIR" "$BACKUP_DIR" /etc/pingpulse
chown -R "$APP_USER":www-data "$DATA_DIR" "$BACKUP_DIR"
chmod 775 "$DATA_DIR"
chmod 750 "$BACKUP_DIR"

if [[ ! -f "$ENV_FILE" ]]; then
  cp "$APP_DIR/deploy/.env.example" "$ENV_FILE"
  chown root:"$APP_USER" "$ENV_FILE"
  chmod 640 "$ENV_FILE"
  echo "!!! Created template $ENV_FILE — edit it with real SECRET_KEY and MONGO_URI, then re-run this script!"
  exit 1
fi

echo "==> Creating Python virtualenv and installing dependencies..."
if [[ ! -d "$APP_DIR/backend/.venv" ]]; then
  sudo -u "$APP_USER" python3 -m venv "$APP_DIR/backend/.venv"
fi
sudo -u "$APP_USER" "$APP_DIR/backend/.venv/bin/pip" install --upgrade pip -q
sudo -u "$APP_USER" "$APP_DIR/backend/.venv/bin/pip" install -r "$APP_DIR/backend/requirements.txt" -q
sudo -u "$APP_USER" "$APP_DIR/backend/.venv/bin/pip" install -r "$APP_DIR/deploy/requirements-deploy.txt" -q

echo "==> Running Django migrations..."
set -a
source "$ENV_FILE"
set +a
sudo -u "$APP_USER" -E "$APP_DIR/backend/.venv/bin/python" "$APP_DIR/backend/manage.py" migrate --noinput

echo "==> Building React frontend..."
sudo -u "$APP_USER" bash -c "cd '$APP_DIR/frontend' && npm ci && npm run build"

echo "==> Installing systemd services..."
sed -e "s|__APP_USER__|$APP_USER|g" -e "s|__APP_DIR__|$APP_DIR|g" \
  "$APP_DIR/deploy/pingpulse-api.service" > /etc/systemd/system/pingpulse-api.service
sed -e "s|__APP_USER__|$APP_USER|g" -e "s|__APP_DIR__|$APP_DIR|g" \
  "$APP_DIR/deploy/pingpulse-scheduler.service" > /etc/systemd/system/pingpulse-scheduler.service

systemctl daemon-reload
systemctl enable --now pingpulse-api pingpulse-scheduler
systemctl restart pingpulse-api pingpulse-scheduler

echo "==> Configuring Nginx..."
sed -e "s|__DOMAIN__|$DOMAIN|g" -e "s|__APP_DIR__|$APP_DIR|g" \
  "$APP_DIR/deploy/nginx.conf" > /etc/nginx/sites-available/pingpulse
ln -sf /etc/nginx/sites-available/pingpulse /etc/nginx/sites-enabled/pingpulse
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl reload nginx

chmod +x "$APP_DIR/deploy/backup_sqlite.sh" "$APP_DIR/deploy/update.sh"

echo "==> Done! Check health with: curl -s http://127.0.0.1/api/health/"
echo "    Logs: journalctl -u pingpulse-api -u pingpulse-scheduler -f"
