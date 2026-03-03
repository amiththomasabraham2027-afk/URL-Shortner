"""
QuickLink – REST API Blueprint  (/api/*)
Endpoints:
  POST   /api/shorten        – Create short URL
  GET    /api/<code>         – Redirect (same as web)
  GET    /api/stats/<code>   – Analytics JSON
  DELETE /api/delete/<code>  – Delete (JWT or session)
  GET    /api/qr/<code>      – QR code PNG
  POST   /api/auth/token     – Get JWT token
"""
from __future__ import annotations

import jwt as pyjwt
from datetime import datetime, timezone, timedelta
from functools import wraps

from flask import Blueprint, request, jsonify, redirect, current_app, send_file
import io

from app import db, csrf, limiter
from app.models import URL, User
from app.utils import (
    generate_short_code, is_valid_url, build_short_url,
    hash_password, verify_password, generate_qr_bytes,
)
from app.analytics import record_click, get_link_stats

api_bp = Blueprint("api", __name__)

# Exempt API from CSRF (uses JWT instead)
csrf.exempt(api_bp)


# ── JWT helpers ───────────────────────────────────────────────────────────────

def _make_token(user: User) -> str:
    payload = {
        "sub": user.id,
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(
            hours=current_app.config.get("JWT_EXPIRY_HOURS", 24)
        ),
    }
    return pyjwt.encode(payload, current_app.config["JWT_SECRET_KEY"], algorithm="HS256")


def _decode_token(token: str) -> dict | None:
    try:
        return pyjwt.decode(
            token, current_app.config["JWT_SECRET_KEY"], algorithms=["HS256"]
        )
    except pyjwt.PyJWTError:
        return None


def jwt_required(f):
    """Decorator that injects `g.api_user` if a valid Bearer token is provided."""
    from flask import g

    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return jsonify({"error": "Missing or invalid Authorization header."}), 401
        payload = _decode_token(auth_header[7:])
        if not payload:
            return jsonify({"error": "Invalid or expired token."}), 401
        user = db.session.get(User, payload["sub"])
        if not user or not user.is_active:
            return jsonify({"error": "User not found or disabled."}), 401
        g.api_user = user
        return f(*args, **kwargs)

    return decorated


def optional_jwt(f):
    """Inject g.api_user if a valid token is present; else g.api_user = None."""
    from flask import g

    @wraps(f)
    def decorated(*args, **kwargs):
        g.api_user = None
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            payload = _decode_token(auth_header[7:])
            if payload:
                user = db.session.get(User, payload["sub"])
                if user and user.is_active:
                    g.api_user = user
        return f(*args, **kwargs)

    return decorated


# ── Auth endpoint ─────────────────────────────────────────────────────────────

@api_bp.post("/auth/token")
@limiter.limit("10 per minute")
def get_token():
    """POST /api/auth/token  { email, password } → { token }"""
    data = request.get_json(silent=True) or {}
    email    = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not email or not password:
        return jsonify({"error": "email and password are required."}), 400

    user = User.query.filter_by(email=email).first()
    if not user or not verify_password(password, user.password_hash):
        return jsonify({"error": "Invalid credentials."}), 401

    return jsonify({"token": _make_token(user), "expires_in_hours": current_app.config.get("JWT_EXPIRY_HOURS", 24)})


# ── Shorten endpoint ──────────────────────────────────────────────────────────

@api_bp.post("/shorten")
@limiter.limit("30 per hour")
@optional_jwt
def shorten():
    """
    POST /api/shorten
    Body (JSON): { url, alias?, title?, expires_at?, password? }
    """
    from flask import g

    data = request.get_json(silent=True) or {}
    long_url = data.get("url", "").strip()

    if not long_url:
        return jsonify({"error": "url is required."}), 400
    if not is_valid_url(long_url):
        return jsonify({"error": "Invalid URL format."}), 422

    alias = data.get("alias", "").strip() or None
    if alias:
        if URL.query.filter_by(short_code=alias).first():
            return jsonify({"error": "Alias already taken."}), 409
        short_code = alias
    else:
        short_code = generate_short_code()

    expires_raw = data.get("expires_at")
    expires_at  = None
    if expires_raw:
        try:
            expires_at = datetime.fromisoformat(expires_raw)
        except ValueError:
            return jsonify({"error": "Invalid expires_at format. Use ISO 8601."}), 422

    url_obj = URL(
        original_url=long_url,
        short_code=short_code,
        title=data.get("title", "").strip() or None,
        user_id=g.api_user.id if g.api_user else None,
        expires_at=expires_at,
    )
    if data.get("password"):
        url_obj.password_hash = hash_password(data["password"])

    db.session.add(url_obj)
    db.session.commit()

    return jsonify({
        "short_code": short_code,
        "short_url":  build_short_url(short_code),
        "original_url": long_url,
        "created_at": url_obj.created_at.isoformat(),
    }), 201


# ── Redirect endpoint ─────────────────────────────────────────────────────────

@api_bp.get("/<string:code>")
@limiter.limit("600 per minute")
def api_redirect(code: str):
    """GET /api/<code>  → 302 redirect (mirrors web)"""
    url_obj = URL.query.filter_by(short_code=code).first()
    if not url_obj or not url_obj.is_active or url_obj.is_expired:
        return jsonify({"error": "Short URL not found or inactive."}), 404

    record_click(
        url=url_obj,
        ip=request.remote_addr,
        user_agent_string=request.headers.get("User-Agent"),
        referrer=request.referrer,
    )
    return redirect(url_obj.original_url, code=302)


# ── Stats endpoint ────────────────────────────────────────────────────────────

@api_bp.get("/stats/<string:code>")
@jwt_required
def stats(code: str):
    """GET /api/stats/<code>  → analytics JSON (auth required)"""
    from flask import g

    url_obj = URL.query.filter_by(short_code=code).first()
    if not url_obj:
        return jsonify({"error": "Short URL not found."}), 404
    if url_obj.user_id != g.api_user.id and not g.api_user.is_admin:
        return jsonify({"error": "Forbidden."}), 403

    s = get_link_stats(url_obj)
    return jsonify({
        "short_code":    code,
        "original_url":  url_obj.original_url,
        "total_clicks":  s["total_clicks"],
        "daily_labels":  s["daily_labels"],
        "daily_data":    s["daily_data"],
        "countries":     s["countries"],
        "devices":       s["devices"],
        "browsers":      s["browsers"],
        "last_click":    s["last_click"].isoformat() if s["last_click"] else None,
    })


# ── Delete endpoint ───────────────────────────────────────────────────────────

@api_bp.delete("/delete/<string:code>")
@jwt_required
def delete(code: str):
    """DELETE /api/delete/<code>  (auth required)"""
    from flask import g

    url_obj = URL.query.filter_by(short_code=code).first()
    if not url_obj:
        return jsonify({"error": "Short URL not found."}), 404
    if url_obj.user_id != g.api_user.id and not g.api_user.is_admin:
        return jsonify({"error": "Forbidden."}), 403

    db.session.delete(url_obj)
    db.session.commit()
    return jsonify({"message": f"Short URL '{code}' deleted."}), 200


# ── QR endpoint ───────────────────────────────────────────────────────────────

@api_bp.get("/qr/<string:code>")
def qr_code(code: str):
    """GET /api/qr/<code>  → PNG image"""
    url_obj = URL.query.filter_by(short_code=code).first()
    if not url_obj:
        return jsonify({"error": "Short URL not found."}), 404

    png = generate_qr_bytes(build_short_url(code))
    return send_file(io.BytesIO(png), mimetype="image/png",
                     download_name=f"{code}-qr.png")
