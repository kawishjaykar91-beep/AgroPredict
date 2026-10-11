# Production Deployment Guide & Checklist
## Agricultural Intelligence Platform

This document outlines the step-by-step procedures, hosting provider settings, and security considerations required to deploy the Agricultural Intelligence Platform publicly.

---

### 1. Architecture Overview

The system consists of three distinct layers:
1. **Frontend (SPA):** React + Vite + TypeScript, served as static assets via Nginx, Vercel, Netlify, or Cloudflare Pages.
2. **Backend (API & WebSockets):** FastAPI + Uvicorn + SQLAlchemy, handling telemetry ingestion, authentication, agronomic risk analysis, and WebSocket broadcasts.
3. **Hardware / Telemetry Ingest:** ESP32 DevKit V1 (with BMP280, BH1750, rain, and water-level sensors) and/or the background telemetry simulator pushing readings via HTTP POST to `/api/readings`.

---

### 2. Database Persistence Requirements

> [!WARNING]
> **SQLite Ephemeral Filesystem Warning:**
> Many modern cloud platforms (Render Web Services, Heroku, standard Google Cloud Run, AWS Fargate) use an ephemeral filesystem. Any file stored in the local container directory (e.g., `./data/greenhouse.db`) will be **erased on container restart, redeploy, or scaling events**.

To ensure account credentials, sensor thresholds, and historical readings persist:

* **If using SQLite:**
  * You **must** mount a persistent volume to `/app/data` (e.g. Render Persistent Disk, Fly.io Volume, Railway Volume, or Docker named volume).
  * Set `DATABASE_URL=sqlite:////app/data/greenhouse.db`.
* **If persistent disks are unavailable:**
  * Configure a hosted PostgreSQL instance (e.g. Supabase, Neon, AWS RDS, Railway Postgres).
  * Set `DATABASE_URL=postgresql+psycopg2://user:password@hostname:5432/dbname`.

---

### 3. Hosting Environment Settings Checklist

Configure the following environment variables in your hosting provider's dashboard:

| Setting | Required? | Example / Default | Purpose |
| :--- | :---: | :--- | :--- |
| `PORT` or `BACKEND_PORT` | Required (on PaaS) | `8000` (or injected by PaaS) | Port FastAPI/Uvicorn listens on. Automatically bound. |
| `BACKEND_HOST` | Required | `0.0.0.0` | Bind interface. Must be `0.0.0.0` inside containers. |
| `DATABASE_URL` | **Critical** | `sqlite:////app/data/greenhouse.db` | Path to persistent SQLite database or PostgreSQL connection URL. |
| `JWT_SECRET_KEY` | **Critical** | `(random 64-char hex string)` | Used to sign user JWT access tokens. Generate via `openssl rand -hex 32`. |
| `GREENHOUSE_API_KEY` | **Critical** | `(random 32-char token)` | Shared token required on `POST /api/readings` via `X-API-Key` header. Prevents public spam on device ingest. |
| `CORS_ALLOWED_ORIGINS` | **Critical** | `https://your-frontend.com` | Comma-separated list of allowed frontend origins. Trailing slashes are automatically trimmed. |
| `SEED_OPERATOR_PASSWORD` | Recommended | `(strong password)` | Password for default operator account seeded at first initialization. |
| `SEED_VIEWER_PASSWORD` | Recommended | `(strong password)` | Password for default viewer account seeded at first initialization. |
| `LOG_LEVEL` | Optional | `INFO` | Logging level (`INFO`, `WARNING`, `ERROR`, `DEBUG`). |
| `LOG_FORMAT` | Optional | `json` | Structured JSON logs for production aggregators (Datadog, CloudWatch, Papertrail). |
| `VITE_API_BASE_URL` | Build-time | `https://api.yourdomain.com` | Frontend build arg: Public URL of the FastAPI backend. |
| `VITE_WS_URL` | Build-time | `wss://api.yourdomain.com/ws` | Frontend build arg: Public WebSocket URL for live updates. Auto-derived if left blank. |

---

### 4. ESP32 Firmware Configuration

Before deploying physical ESP32 nodes into the field:

1. Open `firmware/greenhouse_esp32/secrets.h` (copied from `secrets.h.example`).
2. Update Wi-Fi credentials (`WIFI_SSID` and `WIFI_PASSWORD`).
3. Set `BACKEND_URL` to your public backend HTTPS URL:
   ```cpp
   #define BACKEND_URL "https://api.yourdomain.com/api/readings"
   ```
4. Set `API_KEY` to match `GREENHOUSE_API_KEY` configured on the backend:
   ```cpp
   #define API_KEY "your-secure-device-api-key"
   ```
5. **Sensor Provenance Note:**
   * BMP280, BH1750, rain, and water level sensors transmit with `source="esp32"`, `is_simulated=false`.
   * The capacitive soil-moisture sensor is currently faulty on hardware; simulated soil moisture injected via the simulator service remains clearly marked with `source="simulator"`, `is_simulated=true` on the frontend.

---

### 5. Healthcheck & Monitoring Endpoints

The backend exposes multiple health routes for cloud load balancers and orchestrator probes:
* `GET /api/health` — Primary application health probe (returns `{"status": "ok", "version": "...", "uptime_seconds": ...}`).
* `GET /healthz` — Kubernetes / Docker standard liveness probe alias.
* `GET /health` — Generic cloud load balancer probe alias.

---

### 6. Pre-Flight Verification Checklist

Before opening the platform to public users:

- [ ] `JWT_SECRET_KEY` is overridden with a strong secret (not the default dev string).
- [ ] `GREENHOUSE_API_KEY` is configured and tested against `POST /api/readings` (requests without `X-API-Key` return `401 Unauthorized`).
- [ ] Database storage is persistent across container restarts.
- [ ] `CORS_ALLOWED_ORIGINS` contains the production frontend domain.
- [ ] Default operator and viewer passwords have been changed.
- [ ] Public user registration assigns the least-privilege `viewer` role and does not expose operator controls.
- [ ] Frontend build succeeded (`npm run build`) with target API and WebSocket URLs.
