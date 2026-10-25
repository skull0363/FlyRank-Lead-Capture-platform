# Embeddable Widget & Lead Capture Platform

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.141-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-D71F00?logo=sqlalchemy&logoColor=white)
![Tests](https://img.shields.io/badge/tests-7%20passing-brightgreen)

A platform that lets a customer define a widget (a signup form, CTA or popover) and embed it on **any website with a single `<script>` tag**.

```html
<script src="http://localhost:8000/widget.js?id=<widget-id>"></script>
```

When a visitor on that external site submits the form, the request is validated, rate-limited, spam-filtered with a honeypot, enriched with IP geolocation through a two-provider fallback chain, stored, and shown to the widget's owner in an authenticated dashboard. Throughout, the service treats every request as coming from a browser it doesn't control and can't trust.

Built for the **FlyRank Internship – Backend Track** capstone.

---

## Table of Contents

- [Features](#features)
- [Architecture](#architecture)
- [Request Flows](#request-flows)
- [Defense in Depth](#defense-in-depth)
- [Data Model](#data-model)
- [API Reference](#api-reference)
- [Getting Started](#getting-started)
- [Usage Examples](#usage-examples)
- [Testing](#testing)
- [Project Structure](#project-structure)
- [Known Limitations](#known-limitations)
- [Further Reading](#further-reading)

---

## Features

| | Feature | Details |
|---|---|---|
| 🧩 | **One-line embed** | Creating a widget returns a ready-to-paste `<script>` snippet. The script fetches the widget's config and renders the form on the host page. |
| 🌐 | **Real cross-origin delivery** | The API and the demo customer site run on different origins. A CORS allow-list decides which sites the browser lets talk to the API. |
| 🛡️ | **Untrusted-input handling** | Body-size cap, schema validation, per-widget required-field checks and per-IP rate limiting, all before anything is stored. |
| 🍯 | **Honeypot spam filter** | A hidden field that humans never fill. Bot submissions are stored and flagged as spam, while the bot still receives a normal `200`. |
| 🔁 | **Idempotent submissions** | An optional `Idempotency-Key` header, unique per widget, means a retried submission is stored exactly once. |
| 🌍 | **Geo enrichment that degrades** | Two IP-geolocation providers with 2-second timeouts. If both fail, the submission is still saved, just without location. |
| 📨 | **Non-critical side effects** | Confirmation emails run after the commit. If the email step fails, the visitor still gets `200` and the lead is still saved. |
| 🔐 | **Tenant isolation** | Email + bcrypt + JWT auth. Every widget and dashboard query is scoped to the caller, and other tenants' widgets return `404` rather than `403`. |
| 📊 | **Owner dashboard** | Totals, spam blocked, and breakdowns by widget and by country. |

---

## Architecture

```mermaid
flowchart LR
    Owner(["Widget owner<br/>(curl / Swagger UI)"])

    subgraph Customer["Customer site · other origin"]
        Page["Host page with<br/>&lt;script src=widget.js&gt;"]
    end

    subgraph API["FastAPI app · :8000"]
        direction TB
        MW["CORS allow-list<br/>+ slowapi rate limiter"]
        subgraph HTTP["HTTP layer · app/api"]
            Auth["auth.py"]
            Widgets["widgets.py"]
            Delivery["delivery.py"]
            Subs["submissions.py"]
            Dash["dashboard.py"]
        end
        subgraph SVC["Service layer · app/services"]
            AuthSvc["auth.py<br/>bcrypt + JWT"]
            Geo["geo.py<br/>provider fallback"]
            Notify["notify.py<br/>confirmation email"]
        end
    end

    DB[("PostgreSQL 16")]
    GeoA(["Geo provider A<br/>ip-api.com"])
    GeoB(["Geo provider B<br/>ipapi.co"])

    Owner -- "register · login<br/>manage widgets · dashboard" --> MW
    Page -- "GET widget.js · config<br/>POST /submissions" --> MW
    MW --> HTTP
    Auth --> AuthSvc
    Subs --> Geo
    Subs --> Notify
    Geo --> GeoA
    Geo -. "fallback" .-> GeoB
    HTTP --> DB
```

**Design principles**

- **Routes never call external dependencies directly.** HTTP calls, password hashing and notifications go through the service layer, so a geo provider, email provider or database can be swapped without touching route logic.
- **Assume the browser is hostile.** Nothing in a submission is trusted until it has been size-checked, validated against the widget's own field definitions and rate-limited.
- **Degrade, never fail.** Enrichment and notifications are best-effort; the core path of storing the lead succeeds regardless.

---

## Request Flows

### Embedding and submitting a widget

```mermaid
sequenceDiagram
    autonumber
    participant V as Visitor's browser<br/>(customer site)
    participant A as API
    participant G as Geo providers
    participant D as Database
    participant N as Notifier

    V->>A: GET /widget.js?id=W
    A-->>V: Script (Cache-Control: 1 year, immutable)
    V->>A: GET /widgets/W/config
    A-->>V: Fields, title, button text (Cache-Control: 60s)
    V->>V: Render form + hidden honeypot field
    V->>A: POST /submissions (cross-origin)
    A->>A: CORS check · rate limit (5/min per IP)
    A->>A: Body > 10 KB? → 413
    A->>D: Look up widget (404 if unknown)
    opt Idempotency-Key supplied
        A->>D: Key already used for this widget?
        D-->>A: Existing submission → return its id
    end
    A->>A: Required fields missing? → 400
    A->>A: Honeypot filled? → flag as spam
    alt Not spam
        A->>G: Enrich IP (A, then B)
        G-->>A: country, city (or null, null)
    end
    A->>D: INSERT submission + COMMIT
    opt Not spam
        A->>N: Send confirmation (failures swallowed)
    end
    A-->>V: 200 { status: ok, id }
```

### Geo enrichment fallback chain

```mermaid
flowchart TD
    Start(["enrich_ip(ip)"]) --> Local{"Local / test IP?"}
    Local -- yes --> Null["Return (null, null)"]
    Local -- no --> A["Provider A · ip-api.com<br/>timeout 2s"]
    A -- success --> Done(["Return (country, city)"])
    A -- "error / timeout" --> B["Provider B · ipapi.co<br/>timeout 2s"]
    B -- success --> Done
    B -- "error / timeout" --> Null
    Null --> Save(["Submission still saved"])
    Done --> Save
```

---

## Defense in Depth

Every public submission passes these checks, in order:

| # | Layer | Where | Result on failure |
|---|---|---|---|
| 1 | **CORS allow-list** | `CORSMiddleware` in `main.py` | Browser blocks the request before app code runs |
| 2 | **Rate limit** — 5 req/min per IP | `slowapi` on `POST /submissions` | `429 Too Many Requests` |
| 3 | **Schema validation** | Pydantic `SubmissionCreate` | `422 Unprocessable Entity` |
| 4 | **Body-size cap** — 10,000 bytes | `submissions.py` | `413 payload_too_large` |
| 5 | **Widget exists** | `submissions.py` | `404 widget_not_found` |
| 6 | **Idempotency** | `(widget_id, idempotency_key)` unique constraint | Returns the original submission |
| 7 | **Required fields** | Checked against the widget's own field config | `400 missing_required_fields` |
| 8 | **Honeypot** | Hidden `honeypot` field | Stored with `is_spam = true`, no enrichment or email |

Authenticated routes add JWT verification and tenant scoping on every query.

---

## Data Model

```mermaid
erDiagram
    TENANTS ||--o{ WIDGETS : owns
    TENANTS ||--o{ SUBMISSIONS : receives
    WIDGETS ||--o{ SUBMISSIONS : collects

    TENANTS {
        string id PK
        string name
        string email UK
        string password_hash "bcrypt"
        datetime created_at
    }

    WIDGETS {
        string id PK
        string tenant_id FK
        string type "signup_form | cta | popover"
        string title
        string description
        json fields "name, type, required"
        string button_text
        json display_options
        int version "bumped on update"
        datetime created_at
    }

    SUBMISSIONS {
        string id PK
        string widget_id FK
        string tenant_id FK
        json payload
        string ip_address
        string country "nullable"
        string city "nullable"
        bool is_spam
        string idempotency_key "UNIQUE with widget_id"
        datetime created_at
    }
```

---

## API Reference

Interactive docs are available at **`http://localhost:8000/docs`** once the server is running.

### Public (called by the embedded widget)

| Method | Endpoint | Description | Caching |
|---|---|---|---|
| `GET` | `/widget.js?id=` | The embeddable script | `max-age=31536000, immutable` |
| `GET` | `/widgets/{id}/config` | Widget fields, title and button text | `max-age=60` |
| `POST` | `/submissions` | Submit a lead. Optional `Idempotency-Key` header. Rate-limited. | — |

### Authenticated (`Authorization: Bearer <token>`)

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/auth/register` | Create a tenant account, returns a JWT |
| `POST` | `/auth/login` | Log in, returns a JWT (valid for 7 days) |
| `POST` | `/widgets` | Create a widget, returns it with its embed snippet |
| `GET` | `/widgets` | List your widgets |
| `GET` | `/widgets/{id}` | Get one widget with its embed snippet |
| `PUT` | `/widgets/{id}` | Replace a widget and bump its `version` |
| `DELETE` | `/widgets/{id}` | Delete a widget |
| `GET` | `/dashboard/submissions` | All submissions for your widgets |
| `GET` | `/dashboard/stats` | Totals and breakdowns |

<details>
<summary><b>Request & response examples</b></summary>

**`POST /widgets`**

```json
{
  "type": "signup_form",
  "title": "Newsletter",
  "fields": [{ "name": "email", "type": "email", "required": true }],
  "button_text": "Subscribe"
}
```

```json
{
  "widget": { "id": "8f2a91cd-...", "type": "signup_form", "title": "Newsletter", "version": 1, "...": "..." },
  "embed_snippet": "<script src=\"http://localhost:8000/widget.js?id=8f2a91cd-...\"></script>"
}
```

**`POST /submissions`** — missing required field → `400`

```json
{
  "detail": { "error": "missing_required_fields", "fields": ["email"] }
}
```

**`GET /dashboard/stats`**

```json
{
  "total": 42,
  "spam_blocked": 3,
  "by_widget": { "8f2a91cd-...": 39 },
  "by_country": { "United Kingdom": 21, "Germany": 12, "null": 6 }
}
```

`total` includes spam; `by_widget` and `by_country` count only non-spam submissions.

</details>

---

## Getting Started

### Prerequisites

- Python 3.10+
- [Docker](https://docs.docker.com/get-docker/) for the Postgres container

### Installation

```bash
git clone <this-repo-url>
cd FlyRank-Lead-Capture-platform

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt
cp .env.example .env

docker compose up -d             # starts Postgres 16 on :5432
```

### Configuration

| Variable | Description | Default in `.env.example` |
|---|---|---|
| `DATABASE_URL` | SQLAlchemy connection string. Falls back to a local SQLite file if unset. | `postgresql://widget_user:widget_pass@localhost:5432/widget_db` |
| `JWT_SECRET` | Secret for signing tokens. **Required**; the app won't start without it. | `changeme` |
| `CORS_ALLOWED_ORIGINS` | Comma-separated origins allowed to call the API from a browser | `http://localhost:5500,file://` |
| `GEO_PROVIDER_A_URL` | Primary geolocation provider | `http://ip-api.com/json/` |
| `GEO_PROVIDER_B_URL` | Fallback geolocation provider | `https://ipapi.co` |
| `FORCE_EMAIL_FAILURE` | Set to `true` to simulate the email step failing | *(unset)* |

### Run

```bash
# Terminal 1: the API on :8000
uvicorn app.main:app --reload

# Terminal 2: the "customer site" on a different origin (:5500)
cd customer_site && python -m http.server 5500
```

---

## Usage Examples

```bash
# 1. Register and grab the access_token
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"name":"Cafe Owner","email":"owner@example.com","password":"correct-horse-battery-staple"}'

# 2. Create a widget; the response includes the embed snippet
curl -X POST http://localhost:8000/widgets \
  -H "Authorization: Bearer <token>" -H "Content-Type: application/json" \
  -d '{"type":"signup_form","title":"Newsletter","fields":[{"name":"email","type":"email","required":true}],"button_text":"Subscribe"}'

# 3. Submit as a visitor (cross-origin in practice; curl here for simplicity)
curl -X POST http://localhost:8000/submissions \
  -H "Content-Type: application/json" -H "Idempotency-Key: visit-001" \
  -d '{"widget_id":"<widget-id>","data":{"email":"visitor@example.com"}}'

# 4. View the dashboard
curl http://localhost:8000/dashboard/stats -H "Authorization: Bearer <token>"
```

To see it in a real browser, paste the `embed_snippet` into [`customer_site/index.html`](customer_site/index.html) in place of the placeholder and open `http://localhost:5500`.

---

## Testing

```bash
pytest -v
```

Tests run against a local SQLite database, so Docker isn't needed. All 7 pass (see [`EVIDENCE.md`](EVIDENCE.md)):

| Test | What it proves |
|---|---|
| `test_oversized_payload_rejected` | Bodies over the size cap are refused |
| `test_missing_required_field` | Missing required fields return a clean `400` |
| `test_honeypot_blocks_spam` | A filled honeypot is stored and flagged `is_spam` |
| `test_duplicate_idempotency_key_does_not_double_store` | A retried submission returns the same ID |
| `test_geo_fallback_to_provider_b` | Provider A down → provider B is used |
| `test_all_providers_down_degrades` | Both providers down → no exception, location is `null` |
| `test_rate_limit_returns_429_on_burst` | A burst of submissions trips the `429` |

---

## Project Structure

```
.
├── app/
│   ├── main.py              # App, CORS, rate limiter, router mounting
│   ├── db.py                # Engine, session, .env loading
│   ├── api/
│   │   ├── auth.py          # /auth/register, /auth/login
│   │   ├── widgets.py       # Tenant-scoped widget CRUD + embed snippet
│   │   ├── delivery.py      # Public widget.js and widget config
│   │   ├── submissions.py   # Public, rate-limited submission pipeline
│   │   ├── dashboard.py     # Stats and submission list
│   │   ├── deps.py          # get_current_tenant (JWT → tenant)
│   │   └── schemas.py       # Pydantic request models
│   ├── models/
│   │   └── models.py        # Tenant, Widget, Submission
│   └── services/
│       ├── auth.py          # bcrypt hashing, JWT encode/decode
│       ├── geo.py           # Two-provider IP geolocation fallback
│       └── notify.py        # Confirmation email (logged locally)
├── customer_site/
│   └── index.html           # Third-party test page on another origin
├── tests/
│   ├── conftest.py          # Test client, tenants, seeded widget
│   └── test_submissions.py
├── docker-compose.yml       # Postgres 16
├── capstone.yaml
├── requirements.txt
└── .env.example
```

---

## Known Limitations

- **Emails are simulated.** `notify.py` logs the confirmation instead of sending it; a real SMTP or Mailpit integration is a drop-in replacement in the service layer.
- **The API base URL is hard-coded** to `http://localhost:8000` in the widget script and the embed snippet.
- **The rate limiter is in-memory**, so limits are per process and reset on restart.
- **No widget-builder UI.** Widgets are created through the API.
- **No real CDN or hosting.** The customer site is a local HTML file served on a second port.

---

## Further Reading

- [`DESIGN.md`](DESIGN.md) — problem statement, data model and layering
- [`DEMO.md`](DEMO.md) — step-by-step demo script, including the live failure drills
- [`BUILDLOG.md`](BUILDLOG.md) — how AI was used during the build, and where it was wrong
- [`EVIDENCE.md`](EVIDENCE.md) — test run output
