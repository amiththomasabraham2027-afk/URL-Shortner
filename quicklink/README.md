# QuickLink – Smart URL Shortener

A full-featured URL shortening web application built with **Python / Flask**, featuring real-time analytics, user authentication, QR code generation, REST API, and a beautiful responsive dashboard.

---

## Features

| Category | Details |
|---|---|
| **URL Shortening** | Random (base-62) or custom alias, URL validation, duplicate prevention |
| **Analytics** | Clicks, country, device, browser, OS, referrer — daily chart (30 days) |
| **Authentication** | Register / Login / Logout, bcrypt password hashing, Remember Me |
| **Link Management** | Edit, delete, enable/disable, set expiry date, password protection |
| **QR Codes** | Auto-generated PNG for every link; downloadable |
| **REST API** | JWT-authenticated endpoints for all core operations |
| **Admin Panel** | User management, global stats, URL oversight |
| **Security** | CSRF protection, rate limiting, SQL injection prevention via ORM, HTTPS-ready |
| **Dark Mode** | One-click theme toggle, preference persisted in `localStorage` |

---

## Tech Stack

- **Backend**: Python 3.11+, Flask 3, SQLAlchemy 2, Flask-Login, Flask-WTF, Flask-Limiter
- **Database**: SQLite (dev) → PostgreSQL (prod)
- **Frontend**: Bootstrap 5.3, Bootstrap Icons, Chart.js 4, Jinja2
- **Libraries**: passlib (bcrypt), qrcode, user-agents, PyJWT, validators

---

## Quick Start

### 1 — Clone & create virtual environment

```bash
git clone https://github.com/yourname/quicklink.git
cd quicklink
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate
```

### 2 — Install dependencies

```bash
pip install -r requirements.txt
```

### 3 — Configure environment

```bash
cp .env.example .env
# Edit .env — set SECRET_KEY and BASE_URL at minimum
```

### 4 — Run

```bash
python run.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000)

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `SECRET_KEY` | (required) | Flask secret key |
| `JWT_SECRET_KEY` | same as SECRET_KEY | JWT signing key |
| `DATABASE_URL` | SQLite | PostgreSQL URL for production |
| `BASE_URL` | `http://127.0.0.1:5000` | Public base URL of your app |
| `SHORT_CODE_LENGTH` | `6` | Length of auto-generated codes |
| `FLASK_ENV` | `development` | `development` / `production` |
| `PORT` | `5000` | Server port |

---

## REST API

All write endpoints require a `Bearer` JWT token in the `Authorization` header.

### Get a token
```
POST /api/auth/token
Content-Type: application/json

{ "email": "user@example.com", "password": "secret" }
```

### Endpoints

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `POST` | `/api/shorten` | Optional | Create a short URL |
| `GET` | `/api/<code>` | — | Redirect to original URL |
| `GET` | `/api/stats/<code>` | Required | Get analytics JSON |
| `DELETE` | `/api/delete/<code>` | Required | Delete a short URL |
| `GET` | `/api/qr/<code>` | — | Download QR code PNG |

#### POST /api/shorten – request body

```json
{
  "url": "https://example.com/very/long/path",
  "alias": "my-link",
  "title": "My Campaign",
  "expires_at": "2026-12-31T23:59:00",
  "password": "optional-password"
}
```

---

## Project Structure

```
quicklink/
├── app/
│   ├── __init__.py          # App factory
│   ├── models.py            # SQLAlchemy models (User, URL, Click)
│   ├── routes.py            # Main blueprint (home, redirect, dashboard, etc.)
│   ├── auth.py              # Auth blueprint (register, login, logout)
│   ├── api.py               # REST API blueprint
│   ├── utils.py             # Short-code gen, QR, password helpers
│   ├── analytics.py         # Click recording & stats aggregation
│   └── templates/           # Jinja2 HTML templates
│       ├── base.html
│       ├── index.html
│       ├── login.html
│       ├── register.html
│       ├── dashboard.html
│       ├── analytics.html
│       ├── admin.html
│       ├── edit_link.html
│       ├── protected.html
│       ├── 404.html / 403.html / 410.html / 429.html
├── static/
│   ├── css/main.css
│   ├── js/main.js
│   └── qrcodes/             # Auto-generated QR PNGs
├── migrations/
├── config.py                # DevelopmentConfig / ProductionConfig
├── run.py                   # Entry point
├── requirements.txt
├── Dockerfile
└── .env.example
```

---

## Database Schema

```
users         – id, username, email, password_hash, is_admin, is_active, created_at
urls          – id, original_url, short_code, title, user_id, created_at,
               expires_at, click_count, is_active, password_hash
clicks        – id, url_id, timestamp, ip_address, country, city,
               device, browser, os, referrer
```

---

## Creating an Admin Account

After registering normally, open a Flask shell:

```bash
flask shell
```

```python
from app import db
from app.models import User
u = User.query.filter_by(email="you@example.com").first()
u.is_admin = True
db.session.commit()
```

---

## Docker Deployment

```bash
docker build -t quicklink .
docker run -p 5000:5000 \
  -e SECRET_KEY=your-secret \
  -e BASE_URL=https://yourapp.com \
  quicklink
```

---

## Testing

```bash
pip install pytest pytest-flask
pytest tests/
```

---

## Roadmap

- [ ] Bulk CSV URL shortening
- [ ] Custom domain support
- [ ] Expiry reminder emails
- [ ] AI-based malicious URL detection
- [ ] Browser extension
- [ ] Mobile app

---

## License

MIT © 2026 QuickLink
