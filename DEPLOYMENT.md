# PingPulse Linux VM Deployment Guide (Ubuntu 22.04 / 24.04)

Deploy PingPulse on a single Ubuntu VM with **Nginx + Gunicorn + systemd + SQLite + MongoDB Atlas** (one origin, zero CORS needed).

> **Deployment tools exception**: `gunicorn`, `nginx`, and `certbot` are server infrastructure only — they are NOT imported by the application code. `gunicorn` is listed separately in `deploy/requirements-deploy.txt`. Application packages remain strictly `django`, `djangorestframework`, `pymongo` and `react`, `react-dom`, `bootstrap`, `vite`, `@vitejs/plugin-react`.

---

## Step 1 — Create a MongoDB Atlas Free Cluster

1. Sign up or log in at [https://www.mongodb.com/atlas](https://www.mongodb.com/atlas).
2. Create a new **M0 Free** cluster in a region close to your VM.
3. Under **Security → Database Access**, create a database user (e.g. `pingpulse_app`) with a strong password and **Read and write to any database** permission.
4. Under **Security → Network Access**, add your VM's public IP address (`<VM_IP>/32`).
5. Click **Connect → Drivers → Python**, and copy the `mongodb+srv://...` connection string. Replace `<password>` with your database user's password.

> **Atlas free tier notes**: Storage is 512 MB and throughput is 100 ops/sec. PingPulse automatically creates a **90-day TTL index** on `ping_logs` and **batches scheduler inserts** once per tick to stay well under both limits.

---

## Step 2 — Provision the Ubuntu VM & Open Ports

1. Create an **Ubuntu 22.04 or 24.04** VM (e.g. Oracle Cloud Always Free `VM.Standard.E2.1.Micro` / `A1.Flex`, Hetzner, DigitalOcean, or AWS Lightsail).
2. Open TCP ports **22** (SSH), **80** (HTTP), and **443** (HTTPS) in your **cloud provider's firewall / security list / ingress rules**.
3. SSH into the VM and configure `ufw`:
   ```bash
   sudo ufw allow OpenSSH
   sudo ufw allow 80/tcp
   sudo ufw allow 443/tcp
   sudo ufw enable
   sudo ufw status
   ```

---

## Step 3 — Clone Repo, Fill `.env`, Run `setup_server.sh`

```bash
sudo mkdir -p /opt/pingpulse
sudo chown $USER:$USER /opt/pingpulse
git clone <YOUR_REPO_URL> /opt/pingpulse
cd /opt/pingpulse

# First run creates /etc/pingpulse/.env from deploy/.env.example and stops so you can edit it
sudo DOMAIN="pingpulse.yourdomain.com" bash deploy/setup_server.sh
```

Generate a strong Django secret key:
```bash
python3 -c "import secrets; print(secrets.token_urlsafe(50))"
```

Edit `/etc/pingpulse/.env`:
```bash
sudo nano /etc/pingpulse/.env
```
Set:
- `DJANGO_SECRET_KEY` (the generated string)
- `DJANGO_DEBUG=False`
- `DJANGO_ALLOWED_HOSTS=pingpulse.yourdomain.com,127.0.0.1,localhost`
- `CSRF_TRUSTED_ORIGINS=https://pingpulse.yourdomain.com` (use `http://<VM_IP>` if no domain yet)
- `USE_HTTPS=False` initially (set `True` after Step 4 enables certbot!)
- `ALLOW_PRIVATE_TARGETS=False` (SSRF protection on public VM)
- `SERVE_FRONTEND=0` (Nginx serves `frontend/dist`)
- `SQLITE_PATH=/var/lib/pingpulse/db.sqlite3`
- `MONGO_URI=mongodb+srv://...`

Now re-run `setup_server.sh`:
```bash
sudo DOMAIN="pingpulse.yourdomain.com" bash deploy/setup_server.sh
```
*(For bare-IP HTTP testing without a domain, pass `DOMAIN="_"` or `DOMAIN="<VM_IP>"`.)*

---

## Step 4 — Domain & HTTPS with Certbot

1. Create an **A record** pointing your domain (or free [DuckDNS](https://www.duckdns.org) subdomain) to `<VM_IP>`.
2. Issue and wire TLS automatically:
   ```bash
   sudo certbot --nginx -d pingpulse.yourdomain.com
   ```
3. Set `USE_HTTPS=True` in `/etc/pingpulse/.env` and restart the API:
   ```bash
   sudo systemctl restart pingpulse-api pingpulse-scheduler
   ```
4. Verify automatic renewal:
   ```bash
   sudo certbot renew --dry-run
   ```

---

## Step 5 — Create Admin / Demo User & Seed Data

```bash
cd /opt/pingpulse/backend
set -a && source /etc/pingpulse/.env && set +a

# Option A: Create your own superuser
.venv/bin/python manage.py createsuperuser

# Option B: Seed demo account (demo / demo12345) + 6 monitors + 7 days of MongoDB logs
.venv/bin/python manage.py seed_demo
```

> Change the `demo` password or remove the demo user on a real production instance.

---

## Step 6 — Schedule Nightly SQLite Backups (7-day retention)

```bash
sudo crontab -e
```
Add:
```cron
15 3 * * * SQLITE_PATH=/var/lib/pingpulse/db.sqlite3 /opt/pingpulse/deploy/backup_sqlite.sh >> /var/log/pingpulse-backup.log 2>&1
```
Test manually:
```bash
sudo /opt/pingpulse/deploy/backup_sqlite.sh
ls -la /var/backups/pingpulse/
```

---

## Verification Checklist

- [ ] `sudo systemctl status pingpulse-api` → `active (running)`
- [ ] `sudo systemctl status pingpulse-scheduler` → `active (running)`
- [ ] `curl -sS https://pingpulse.yourdomain.com/api/health/` → HTTP `200` with `"status": "ok"`, `"sqlite": "ok"`, `"mongodb": "ok"`
- [ ] Browser loads `https://pingpulse.yourdomain.com`, login works, dashboard renders live data
- [ ] Public status page `https://pingpulse.yourdomain.com/#/status/demo` works logged out
- [ ] `journalctl -u pingpulse-scheduler -n 30` shows checks running and no dropped logs

---

## Troubleshooting

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| `502 Bad Gateway` from Nginx | `pingpulse-api` stopped or crashed | `sudo systemctl status pingpulse-api` and `journalctl -u pingpulse-api -n 50` |
| `/api/health/` returns `503` with `mongodb: error` | Wrong `MONGO_URI` or VM IP not in Atlas Network Access | Whitelist `<VM_IP>/32` in MongoDB Atlas; verify URI credentials & URL-encode special password chars |
| Scheduler not recording checks | `pingpulse-scheduler` stopped or monitor paused | `sudo systemctl restart pingpulse-scheduler` and check `journalctl -u pingpulse-scheduler -f` |
| `DisallowedHost` (400) | Domain/IP missing from `DJANGO_ALLOWED_HOSTS` | Add host to `/etc/pingpulse/.env` and restart `pingpulse-api` |
| `CSRF verification failed` | Missing `https://domain` in `CSRF_TRUSTED_ORIGINS` | Update `CSRF_TRUSTED_ORIGINS` and restart `pingpulse-api` |
| SQLite `readonly database` | Permissions on `/var/lib/pingpulse` | `sudo chown -R ubuntu:www-data /var/lib/pingpulse && sudo chmod 775 /var/lib/pingpulse` |

---

## Updating & Rollback

**Normal update**:
```bash
sudo bash /opt/pingpulse/deploy/update.sh
```

**Rollback**:
```bash
cd /opt/pingpulse
git log --oneline -n 5
git checkout <PREVIOUS_COMMIT_HASH>
sudo systemctl restart pingpulse-api pingpulse-scheduler
# Restore SQLite backup if a migration needs reverting:
# sudo cp /var/backups/pingpulse/db-<TIMESTAMP>.sqlite3 /var/lib/pingpulse/db.sqlite3
```

---

## Alternative for Demo Only (Temporary Tunnel)

To share a local instance briefly without provisioning a VM, run Django locally and expose port `8000` temporarily with [ngrok](https://ngrok.com):
```bash
ngrok http 8000
```
Add the generated `https://*.ngrok-free.app` hostname to `DJANGO_ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`. Do not use ngrok free URLs for permanent uptime monitoring.
