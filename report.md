# Project Report — QuickLink: Smart URL Shortener

**Student Name:** ___________________________  
**Guide / Supervisor:** ___________________________  
**Submission Date:** March 4, 2026  
**Technology:** Python · Flask · SQLAlchemy · SQLite / PostgreSQL  

---

## 1. Introduction

Long URLs are difficult to share, unattractive, and hard to manage. **QuickLink** is a full-featured URL shortening web application that converts lengthy URLs into short, shareable links. It includes real-time click analytics, user authentication, QR code generation, link management, and a JWT-authenticated REST API. The application is containerised with Docker and ready for production deployment.

---

## 2. Objectives

- Convert any valid HTTP/HTTPS URL into a short link (random or custom alias).
- Track every click with geographic, device, browser, and referrer information.
- Provide authenticated users a personal dashboard to manage their links.
- Expose all core functionality through a REST API secured with JWT tokens.
- Enforce security via CSRF protection, rate limiting, and bcrypt password hashing.

---

## 3. Technology Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11, Flask 3.0 |
| ORM / Database | SQLAlchemy 2.0 — SQLite (dev), PostgreSQL (prod) |
| Authentication | Flask-Login (sessions) · PyJWT (API tokens) |
| Forms & Security | Flask-WTF (CSRF), Flask-Limiter, Flask-CORS |
| DB Migrations | Flask-Migrate (Alembic) |
| QR Codes | qrcode + Pillow |
| Analytics | user-agents (UA parsing), ip-api.com (geo-IP) |
| Frontend | Jinja2, Bootstrap 5.3, Chart.js |
| Deployment | Gunicorn, Docker |
| Testing | pytest, pytest-flask |

---

## 4. System Architecture

The application uses the **MVC pattern** through Flask's Blueprint system:

```
User Request
     │
     ▼
Flask Application (app factory)
  ├── main Blueprint   →  Home, Redirect, Dashboard, Admin
  ├── auth Blueprint   →  Register, Login, Logout
  └── api  Blueprint   →  REST API  (/api/*)
          │
          ▼
  SQLAlchemy ORM
  ├── users  table
  ├── urls   table
  └── clicks table
```

---

## 5. Key Features Implemented

### 5.1 URL Shortening
- Accepts any valid HTTP/HTTPS URL and generates a 6-character random **base-62** short code (a–z, A–Z, 0–9), guaranteed unique.
- Users may optionally provide a **custom alias** (3–32 characters).

### 5.2 Link Management
- **Expiry dates** — links become inactive after a configurable datetime.
- **Password protection** — a bcrypt-hashed password can be set; visitors must enter it to be redirected.
- **Enable / Disable** — soft-disable a link (HTTP 410) without deleting it.
- **Edit / Delete** — owners and admins can update or remove any link.

### 5.3 Analytics
Each redirect records: timestamp, IP, country, device type, browser, OS, and referrer. These are visualised as:
- 30-day daily click trend chart.
- Breakdowns by country, device, browser, OS, and referrer.
- Dashboard: total links/clicks, 7-day trend, top-5 links.

### 5.4 QR Code Generation
A QR code PNG is auto-generated for every shortened URL and stored server-side. It is downloadable via both the web interface and the API.

### 5.5 REST API

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| POST | `/api/auth/token` | None | Obtain JWT token |
| POST | `/api/shorten` | Optional JWT | Create short URL |
| GET | `/api/<code>` | None | Redirect |
| GET | `/api/stats/<code>` | JWT required | Analytics JSON |
| DELETE | `/api/delete/<code>` | JWT required | Delete link |
| GET | `/api/qr/<code>` | None | QR code PNG |

### 5.6 Admin Panel
Admins can view platform-wide statistics, browse all links, and activate or deactivate user accounts.

---

## 6. Security

| Measure | Implementation |
|---|---|
| Password hashing | bcrypt via passlib |
| CSRF protection | Flask-WTF tokens on all web forms |
| API authentication | JWT HS256 (24-hour expiry) |
| Rate limiting | 200 req/day · 50 req/hr globally; stricter per endpoint |
| SQL injection prevention | SQLAlchemy ORM (parameterised queries) |
| Input validation | WTForms + `validators` library |
| Admin guard | Custom `@admin_required` decorator |

---

## 7. Database Design

Three relational tables back the application:

- **users** — account credentials, admin flag, active flag.
- **urls** — original URL, short code, owner (nullable for anonymous links), expiry, click counter, optional password.
- **clicks** — per-visit record with full analytics payload (IP, country, device, browser, OS, referrer).

---

## 8. Testing

Tests are written using **pytest** and **pytest-flask**, with an in-memory SQLite database and CSRF disabled per test run.

```bash
pytest tests/ -v
```

Test classes cover: home page load, URL shortening (POST), redirect behaviour, auth pages, and login-protected routes.

---

## 9. Deployment

The project ships with a **Dockerfile** (`python:3.11-slim` base, Gunicorn WSGI server, 2 workers, port 5000).

```bash
docker build -t quicklink .
docker run -p 5000:5000 -e SECRET_KEY=... -e DATABASE_URL=... quicklink
```

All sensitive settings are supplied via environment variables (`SECRET_KEY`, `DATABASE_URL`, `BASE_URL`, `REDIS_URL`, etc.).

---

## 10. Future Scope

- Email verification and password-reset flow.
- Background geo-IP resolution (Celery / RQ) to eliminate HTTP latency from the redirect path.
- Bulk URL shortening via CSV upload.
- Custom domain support per user.
- Chrome extension for one-click shortening.
- AI-based malicious URL detection.

---

## 11. Conclusion

QuickLink demonstrates the design and implementation of a production-grade web application covering full-stack development, relational database modelling, REST API design, security best practices, click analytics, and containerised deployment. All phases of the planned MVP — URL shortening, user authentication, analytics, QR generation, REST API, and an admin panel — have been fully implemented and are operational.

---

*Submitted by: ___________________________*  
*Guide / Supervisor: ___________________________*  
*Date: March 4, 2026*
