# PingPulse — Uptime & API Monitoring Platform

PingPulse is a calm, production-grade full-stack uptime and API monitoring platform built with a **strict, zero-bloat tech stack**: Django + DRF + SQLite + MongoDB (`pymongo`) on the backend, and React + Vite + Bootstrap 5 with hand-crafted SVG visualizations and CSS animations on the frontend.

---

## Tech Stack Compliance

Only the explicitly allowed technologies and packages are installed or imported:

| Layer | Allowed Technologies Used |
| --- | --- |
| **Backend** | Python 3, Django, Django REST Framework, `pymongo` (`requirements.txt` contains only `django`, `djangorestframework`, `pymongo`) |
| **Standard Library** | `urllib`, `ssl`, `socket`, `ipaddress`, `statistics`, `threading`, `concurrent.futures`, `datetime`, `json`, `time`, `calendar`, `xml.sax.saxutils`, Django `send_mail` |
| **Databases** | SQLite (Django ORM for users, monitors, incidents, alert channels, maintenance windows) + MongoDB (via `pymongo` for `ping_logs` & `alert_logs`) |
| **Frontend** | HTML5, CSS3, JavaScript (ES6+), React 18, Vite 6, Bootstrap 5 (`package.json` contains only `react`, `react-dom`, `bootstrap`, `vite`, `@vitejs/plugin-react`) |
| **Substitutions** | DRF `TokenAuthentication` (localStorage), native `fetch` wrapper, custom hash router (`useRoute`), inline SVG icons & charts (`LatencyChart`, `UptimeStrip`, `Sparkline`, `DonutChart`), Vite `/api` proxy instead of CORS packages, `run_scheduler` management command using `threading` + `ThreadPoolExecutor`, Google Fonts via `<link>` |

Zero forbidden packages (no Tailwind, Redux, Axios, React Router, Recharts, Chart.js, D3, Framer Motion, GSAP, icon libraries, TypeScript, Celery, Redis, SimpleJWT, `django-cors-headers`, or `requests`).

### Deployment Tools Exception
Infrastructure tools are kept strictly outside application imports and dependencies:
- **Linux VM deployment** ([DEPLOYMENT.md](DEPLOYMENT.md)): `gunicorn` (listed separately in `deploy/requirements-deploy.txt`), `nginx`, `certbot`, and `systemd`.
- **Windows deployment** ([WINDOWS_DEPLOYMENT.md](WINDOWS_DEPLOYMENT.md)): `waitress` (listed separately in `deploy/requirements-deploy.txt`), `cloudflared` / `ngrok`, and built-in Windows Task Scheduler.

---

## Deployment Guides
- **Linux VM (Ubuntu 22.04/24.04 + Nginx + Gunicorn + Certbot + MongoDB Atlas)**: see [DEPLOYMENT.md](DEPLOYMENT.md) and `deploy/`.
- **Windows 10/11 (PowerShell + Waitress + Task Scheduler + Cloudflare Tunnel/ngrok)**: see [WINDOWS_DEPLOYMENT.md](WINDOWS_DEPLOYMENT.md) and `deploy/windows/`.

---

## Architecture Diagram

```
+-----------------------------------------------------------------------+
|                         Browser (React + Vite)                        |
|  Hash Router (#/dashboard, #/monitors/:id, #/incidents, #/reports,    |
|  #/alerts, #/status/:username)  |  Native fetch -> /api proxy (:5173) |
+------------------------------------+----------------------------------+
                                     |
                                     v
+-----------------------------------------------------------------------+
|               Django + DRF API Server (:8000)                         |
|  - accounts/   : Token register, login, logout, me                    |
|  - monitors/   : CRUD, check-now, logs, stats, incidents, alerts,     |
|                  SLA reports, maintenance windows, status page, SVG   |
+-------------------+-----------------------------------+---------------+
                    |                                   |
                    v                                   v
      +--------------------------+        +-----------------------------+
      |   SQLite (Django ORM)    |        |    MongoDB (`pingpulse`)    |
      | - User / authtoken       |        | - ping_logs (90d TTL index) |
      | - Monitor                |        |   (monitor_id, checked_at)  |
      | - Incident               |        | - alert_logs                |
      | - AlertChannel           |        | - Aggregation pipelines for |
      | - MaintenanceWindow      |        |   uptime %, avg/min/max/p95 |
      +-------------+------------+        +--------------+--------------+
                    ^                                    ^
                    |                                    |
+-----------------------------------------------------------------------+
|           Background Scheduler (manage.py run_scheduler)              |
|  Tick loop (15s) -> ThreadPoolExecutor -> checker.py (urllib/ssl) ->  |
|  anomaly.py (z-score/slope) -> incidents.py (3-fail state machine) -> |
|  alerts.py (Email / Telegram / Discord)                               |
+-----------------------------------------------------------------------+
```

---

## Features

### Phase 1 — Core Monitoring
- **Authentication**: Register, login (by username or email), logout, and profile via DRF `TokenAuthentication`. Strict per-user data isolation.
- **Monitor CRUD**: Name, URL, HTTP method (`GET` / `HEAD` / `POST`), expected status code, check interval (`1, 2, 5, 10, 30 min`), timeout seconds, optional body keyword check, pause/resume, and manual **Check now**.
- **Ping Engine**: Measures latency with `time.perf_counter()`, validates HTTP status and optional keyword, classifies failures (timeout, DNS, SSL, connection refused), and enforces optional SSRF protection (`ALLOW_PRIVATE_TARGETS`).
- **Incident State Machine**: Single or double failures never open incidents. **3 consecutive failures** open an Incident and mark the monitor `DOWN`. The **first successful check** resolves it, computes duration, and triggers recovery alerts.
- **Dashboard**: Summary stat cards with count-up animations, fleet health SVG donut chart, incident attention banner, search/status filtering, sparklines, risk badges, and flicker-free 15-second polling.
- **Monitor Detail**: Interactive SVG latency area chart (`1h` / `24h` / `7d` / `30d`) with animated line draw, anomaly markers, crosshair, and tooltip; 90-check uptime strip; uptime %, avg/min/max/p95 stats; recent checks table; incident history; edit drawer & delete confirmation.
- **Incidents Page**: Sliding filter tabs (`All` / `Open` / `Resolved`), failure reason, duration, summary, and timeline.

### Phase 2 — Differentiators
- **Smart Anomaly Detection**: 7-day baseline via MongoDB aggregation (`$stdDevSamp`). Flags checks with z-score > 3 (requires >= 30 samples) and highlights them on charts plus an "Unusual slowness" insight.
- **Risk Scoring**: Classifies monitors as `Healthy`, `Warning`, or `At Risk` using 1-hour OLS latency slope and 1h vs 24h failure rates.
- **Alert Channels**: Email (Django `send_mail`, console backend in dev), Telegram Bot API (`urllib` POST), Discord webhooks (`urllib` POST). Add, toggle, test, delete, and inspect MongoDB `alert_logs`.
- **SSL Certificate Expiry Check**: Checks HTTPS peer certificate `notAfter` via `ssl` + `socket` and warns when `< 14` days remain.
- **Monthly SLA Report**: Month picker showing overall uptime %, total downtime minutes, incident count, MTTR, per-monitor breakdown, and print-friendly PDF export via `window.print()`.
- **Public Status Page**: Unauthenticated route `#/status/<username>` with overall status banner, per-monitor 90-day uptime bars, and recent incidents.
- **Embeddable SVG Status Badge**: `GET /api/badge/<monitor_id>.svg` rendered server-side.
- **Maintenance Windows**: Schedule windows where alerts are suppressed and checks do not count toward uptime or open incidents.

---

## Setup & Local Development

### 1. Prerequisites
- Python 3.11+
- Node.js 18+ and npm
- MongoDB 5.0+ (local daemon or Docker or Atlas URI)

**Installing / Starting MongoDB:**
- **Docker (fastest)**:
  ```bash
  docker run -d --name pingpulse-mongo -p 27017:27017 mongo:7
  ```
- **Windows**: Install MongoDB Community Server MSI and start the service (`net start MongoDB`), or run `mongod --dbpath C:\data\db`.
- **macOS (Homebrew)**: `brew tap mongodb/brew && brew install mongodb-community && brew services start mongodb-community`
- **Cloud / Custom URI**: Set `MONGO_URI` environment variable (defaults to `mongodb://localhost:27017`).

### 2. Backend Setup
```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
```

Run the API server (terminal 1):
```bash
python manage.py runserver
```

Run the background check scheduler (terminal 2):
```bash
python manage.py run_scheduler
# Or run a single tick:
python manage.py run_scheduler --once
```

### 3. Frontend Setup (terminal 3)
```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` and sign in with the seeded demo account:
- **Username**: `demo`
- **Password**: `demo12345`

### 4. Running Tests
```bash
cd backend
python manage.py test monitors
```

---

## API Reference (all under `/api/`)

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `health/` | Public | Health check for Django, SQLite, and MongoDB |
| `POST` | `auth/register/` | Public | Create user account, returns token (throttled) |
| `POST` | `auth/login/` | Public | Authenticate by username/email, returns token (throttled) |
| `POST` | `auth/logout/` | Token | Delete caller's token |
| `GET` | `auth/me/` | Token | Current user profile |
| `GET / POST` | `monitors/` | Token | List (paginated, filterable) or create monitor |
| `GET / PUT / DELETE` | `monitors/<id>/` | Token | Retrieve, update, or delete monitor |
| `POST` | `monitors/<id>/pause/` | Token | Pause monitor checks |
| `POST` | `monitors/<id>/resume/` | Token | Resume monitor checks |
| `POST` | `monitors/<id>/check-now/` | Token | Run an immediate check and return result |
| `GET` | `monitors/<id>/logs/?range=1h\|24h\|7d\|30d` | Token | Time-bucketed MongoDB chart series |
| `GET` | `monitors/<id>/stats/?days=30` | Token | Uptime %, avg/min/max/p95, anomaly count |
| `GET` | `monitors/<id>/recent-checks/?limit=90` | Token | Recent individual checks for strip & table |
| `GET` | `incidents/?status=&monitor=` | Token | Paginated incident list |
| `GET` | `dashboard/summary/` | Token | Fleet summary metrics & open incidents |
| `GET / POST` | `alert-channels/` | Token | List or create alert channel |
| `PUT / DELETE` | `alert-channels/<id>/` | Token | Update or delete alert channel |
| `POST` | `alert-channels/<id>/test/` | Token | Send a test notification & log to MongoDB |
| `GET` | `alert-logs/` | Token | Recent alert delivery logs from MongoDB |
| `GET` | `reports/sla/?month=YYYY-MM` | Token | Monthly SLA report & per-monitor breakdown |
| `GET / POST` | `maintenance/` | Token | List or schedule maintenance windows |
| `DELETE` | `maintenance/<id>/` | Token | Remove maintenance window |
| `GET` | `status/<username>/` | Public | Public status page JSON + 90-day uptime bars |
| `GET` | `badge/<monitor_id>.svg` | Public | Server-generated SVG uptime badge |

---

## Screenshots

> Add captured screenshots after running with a live MongoDB instance:
> - `docs/screenshots/dashboard-dark.png` — Overview dashboard (dark theme)
> - `docs/screenshots/monitor-detail.png` — Latency chart, anomaly markers & 90-check strip
> - `docs/screenshots/status-page.png` — Public status page (`#/status/demo`)
> - `docs/screenshots/sla-report.png` — Print-ready monthly SLA report

---

## Design & Engineering Decisions

1. **Dark-first calm palette**: Built around `#07090D` / `#0D1117` surfaces, a single indigo-violet accent (`#6E6AF2`), and semantic-only status colors (`#2BD576`, `#F5A623`, `#FF5C6C`), with a persisted light theme toggle honoring `prefers-color-scheme`.
2. **MongoDB Aggregation Compatibility**: Latency percentiles (p95) and time-bucketed chart points use `$sort` + `$group` + `$arrayElemAt` and epoch-modulo bucketing so queries work across MongoDB 4.0 through 8.x without loading raw logs into Python.
3. **SSRF Protection**: Controlled by `ALLOW_PRIVATE_TARGETS` (default `True` in development so localhost services can be monitored; set `ALLOW_PRIVATE_TARGETS=False` in production to block private, loopback, link-local, multicast, and reserved IP targets including redirects).
4. **Maintenance Windows**: Checks still run and log `in_maintenance: true`, while uptime aggregations and the incident state machine exclude them and alert dispatching is suppressed.
5. **Reduced Motion & Accessibility**: All motion respects `prefers-reduced-motion`, animates only `transform` and `opacity`, and includes visible keyboard focus states and ARIA labels.
6. **Phase 3 Multi-Step API Flow Monitor**: Intentionally omitted from this build so Phase 1 and Phase 2 remain lean, thoroughly tested, and strictly compliant with the package rules.

---

## Environment Variables (Backend)

| Variable | Default | Purpose |
| --- | --- | --- |
| `MONGO_URI` | `mongodb://localhost:27017` | MongoDB connection string |
| `MONGO_DB_NAME` | `pingpulse` | MongoDB database name |
| `ALLOW_PRIVATE_TARGETS` | `True` | Set `False` in production for SSRF blocking |
| `SCHEDULER_TICK_SECONDS` | `15` | Background scheduler poll interval |
| `SCHEDULER_MAX_WORKERS` | `8` | Thread pool worker count |
| `SSL_WARN_DAYS` | `14` | Days before TLS expiry to alert |
| `EMAIL_BACKEND` | console backend | Override for SMTP in production |
| `DJANGO_SECRET_KEY` | dev key | Override with strong secret in production |
| `DJANGO_DEBUG` | `True` | Set `False` in production |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1,[::1]` | Comma-separated allowed hosts |
