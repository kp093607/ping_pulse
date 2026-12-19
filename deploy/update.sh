#!/usr/bin/env bash
# Zero-fuss update script for PingPulse on Ubuntu.
# Usage: sudo bash /opt/pingpulse/deploy/update.sh

set -euo pipefail

APP_DIR="${APP_DIR:-/opt/pingpulse}"
APP_USER="${APP_USER:-ubuntu}"
ENV_FILE="${ENV_FILE:-/etc/pingpulse/.env}"

echo "==> Pulling latest code..."
sudo -u "$APP_USER" git -C "$APP_DIR" pull --ff-only

echo "==> Updating Python dependencies..."
sudo -u "$APP_USER" "$APP_DIR/backend/.venv/bin/pip" install -r "$APP_DIR/backend/requirements.txt" -q
sudo -u "$APP_USER" "$APP_DIR/backend/.venv/bin/pip" install -r "$APP_DIR/deploy/requirements-deploy.txt" -q

echo "==> Running migrations..."
set -a
source "$ENV_FILE"
set +a
sudo -u "$APP_USER" -E "$APP_DIR/backend/.venv/bin/python" "$APP_DIR/backend/manage.py" migrate --noinput

echo "==> Rebuilding frontend..."
sudo -u "$APP_USER" bash -c "cd '$APP_DIR/frontend' && npm ci && npm run build"

echo "==> Restarting services..."
systemctl restart pingpulse-api pingpulse-scheduler
systemctl reload nginx

echo "==> Health check:"
curl -sS http://127.0.0.1/api/health/ || true
echo ""
