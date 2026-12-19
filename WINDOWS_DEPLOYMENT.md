# PingPulse Windows Deployment Guide (Windows 10 / 11 + PowerShell)

Run and host PingPulse reliably on a Windows 10/11 PC using **Waitress** (single-origin API + built React frontend at `http://127.0.0.1:8000`), **Windows Task Scheduler** for auto-start, and **Cloudflare Tunnel** or **ngrok** for public sharing.

> **Deployment tools exception**: `waitress`, `cloudflared`/`ngrok`, and Windows Task Scheduler are external deployment tools only — they are NOT imported by application code. `waitress` is listed separately in `deploy/requirements-deploy.txt`. Application packages remain strictly `django`, `djangorestframework`, `pymongo` and `react`, `react-dom`, `bootstrap`, `vite`, `@vitejs/plugin-react`.

All scripts work in **both Windows PowerShell 5.1 and PowerShell 7+**.

---

## Step 1 — Prerequisites

1. **Python 3.11+**: Install from [python.org/downloads/windows](https://www.python.org/downloads/windows/). Check **"Add python.exe to PATH"**.
2. **Node.js 18+ LTS**: Install from [nodejs.org](https://nodejs.org/).
3. **Git for Windows**: Install from [git-scm.com](https://git-scm.com/download/win).
4. **MongoDB** (choose one):
   - **Option A — Local MongoDB Community Server (Windows service)**:
     Download MSI from [mongodb.com/try/download/community](https://www.mongodb.com/try/download/community), choose **Complete**, and keep **"Install MongoDB as a Service"** checked. Verify:
     ```powershell
     Get-Service MongoDB
     ```
   - **Option B — MongoDB Atlas Free Cluster (cloud)**:
     Create an M0 cluster at [mongodb.com/atlas](https://www.mongodb.com/atlas), create a DB user, add your PC's public IP (or `0.0.0.0/0` only for temporary testing) under **Network Access**, and copy the `mongodb+srv://...` URI into `deploy\windows\.env`.

---

## Step 2 — First-Time Setup

If PowerShell blocks local scripts, allow them for the current terminal window first:
```powershell
Set-ExecutionPolicy -Scope Process Bypass
```

Run setup (creates `backend\.venv`, installs allowed Python & deploy packages, builds `frontend\dist`, generates `deploy\windows\.env` with a strong secret key, creates `data\`, `logs\`, `backups\`, runs migrations, and optionally seeds demo data):
```powershell
cd D:\GTA\ping_pulse
.\deploy\windows\setup.ps1 -SeedDemo
```

*(If using MongoDB Atlas, edit `deploy\windows\.env` to set `MONGO_URI=mongodb+srv://...`, then re-run `backend\.venv\Scripts\python.exe backend\manage.py seed_demo` after loading `.env` with `. .\deploy\windows\load-env.ps1`.)*

---

## Step 3 — Start, Check Status & Stop

```powershell
# Start Waitress (API + built React frontend) and Scheduler in background
.\deploy\windows\start.ps1

# Check running processes and query /api/health/
.\deploy\windows\status.ps1

# Stop both processes cleanly
.\deploy\windows\stop.ps1
```

Open **`http://127.0.0.1:8000`** in your browser.
- Demo login: `demo` / `demo12345`
- Public status page (no login required): `http://127.0.0.1:8000/#/status/demo`
- Health endpoint: `http://127.0.0.1:8000/api/health/`
- Logs: `logs\api.log`, `logs\api.err.log`, `logs\scheduler.log`, `logs\scheduler.err.log`

For local development with hot-reload (separate API, Scheduler, and Vite windows):
```powershell
.\deploy\windows\dev.ps1
```

---

## Step 4 — Keep It Running 24/7 (Auto-Start & Power Settings)

1. **Register Windows Task Scheduler auto-start tasks** (no third-party service wrapper needed):
   Create two basic tasks in Task Scheduler pointing to the foreground runner scripts (or run in PowerShell):
   ```powershell
   $trigger = New-ScheduledTaskTrigger -AtLogOn
   $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
   $user = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
   $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited

   Register-ScheduledTask -TaskName "PingPulse-API" -Action (New-ScheduledTaskAction -Execute "powershell.exe" -Argument '-NoProfile -File "D:\GTA\ping_pulse\deploy\windows\run-api.ps1"') -Trigger $trigger -Settings $settings -Principal $principal -Force
   Register-ScheduledTask -TaskName "PingPulse-Scheduler" -Action (New-ScheduledTaskAction -Execute "powershell.exe" -Argument '-NoProfile -File "D:\GTA\ping_pulse\deploy\windows\run-scheduler.ps1"') -Trigger $trigger -Settings $settings -Principal $principal -Force
   ```
   Verify:
   ```powershell
   Get-ScheduledTask -TaskName "PingPulse-*"
   ```
   Remove anytime:
   ```powershell
   .\deploy\windows\uninstall-autostart.ps1
   ```

2. **Prevent Windows from sleeping or hibernating** (run in elevated PowerShell):
   ```powershell
   powercfg /change standby-timeout-ac 0
   powercfg /change hibernate-timeout-ac 0
   powercfg /hibernate off
   ```
   - On laptops: set **"When I close the lid" → "Do nothing"** in Control Panel → Power Options.
   - Note: Closing the lid (if sleep enabled), shutting down, or **Windows Update automatic restarts** will pause monitoring until you log back in and Task Scheduler relaunches the tasks.

3. **SQLite backup** (uses Python stdlib `sqlite3` online backup API via `deploy\backup_sqlite.py`):
   ```powershell
   backend\.venv\Scripts\python.exe deploy\backup_sqlite.py data\db.sqlite3 "backups\db-$(Get-Date -Format yyyyMMdd-HHmmss).sqlite3"
   ```
   You can schedule that command nightly at 3:15 AM in Task Scheduler.

---

## Step 5 — Expose Publicly (Optional)

Run either Cloudflare Tunnel (recommended) or ngrok:
```powershell
# Cloudflare Tunnel
.\deploy\windows\expose.ps1 -Provider cloudflared

# OR ngrok
.\deploy\windows\expose.ps1 -Provider ngrok
```

Add the printed public hostname (e.g. `abc-xyz.trycloudflare.com`) to `DJANGO_ALLOWED_HOSTS` and `https://abc-xyz.trycloudflare.com` to `CSRF_TRUSTED_ORIGINS` in `deploy\windows\.env`, set `ALLOW_PRIVATE_TARGETS=False` (SSRF protection for public mode), then restart via `stop.ps1` and `start.ps1`.

> **Limitation**: Your PC must stay powered on and connected to the internet, and free quick-tunnel URLs change whenever the tunnel restarts.

---

## Windows Firewall Notes (LAN Access Only)

Not needed for `127.0.0.1` or Cloudflare Tunnel/ngrok. Only if you want other devices on your home/office LAN to reach port `8000` (with `start.ps1 -BindHost 0.0.0.0`):
```powershell
New-NetFirewallRule -DisplayName "PingPulse LAN 8000" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow -Profile Private
```

---

## Troubleshooting

| Problem | Cause | Fix |
| --- | --- | --- |
| `running scripts is disabled on this system` | PowerShell execution policy | Run `Set-ExecutionPolicy -Scope Process Bypass` before running `.ps1` scripts |
| `python` is not recognized | Python not added to PATH | Re-run Python installer with **"Add python.exe to PATH"** checked, then open a new terminal |
| Port `8000` already in use | Existing `waitress` / `runserver` process | Run `.\deploy\windows\stop.ps1` or inspect with `Get-NetTCPConnection -LocalPort 8000` |
| `/api/health/` reports `mongodb: error` | MongoDB service stopped or wrong URI | Start service (`Start-Service MongoDB` as Admin) or fix `MONGO_URI` in `deploy\windows\.env` |
| `npm run build` fails | Outdated Node or missing packages | Verify `node --version` (18+), delete `frontend\node_modules`, and re-run `setup.ps1` |
| Scheduler not writing logs | Process stopped or syntax/env error | Check `logs\scheduler.err.log` and run `.\deploy\windows\status.ps1` |
| Task Scheduler task didn't start | Wrong user logon type or missing `.env` | Check Task Scheduler → History tab, confirm `deploy\windows\.env` exists |

---

## Updating PingPulse on Windows

```powershell
.\deploy\windows\stop.ps1
git pull
.\deploy\windows\setup.ps1
.\deploy\windows\start.ps1
.\deploy\windows\status.ps1
```
