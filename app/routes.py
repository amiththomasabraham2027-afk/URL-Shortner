"""
QuickLink – Main Blueprint
Handles: Home, Redirect, Dashboard, Link CRUD, Analytics, Admin, QR code
"""
from __future__ import annotations

from datetime import datetime, timezone

from flask import (
    Blueprint, render_template, redirect, url_for, flash, request,
    abort, send_file, jsonify, current_app,
)
from flask_login import login_required, current_user
from flask_wtf import FlaskForm
from wtforms import StringField, BooleanField, SubmitField, PasswordField
from wtforms.validators import DataRequired, Length, Optional, URL
from wtforms.fields import DateTimeLocalField

from app import db, limiter
from app.models import URL, Click, User
from app.utils import (
    generate_short_code, is_valid_url, build_short_url,
    generate_qr_code, generate_qr_bytes, hash_password, verify_password,
)
from app.analytics import record_click, get_link_stats, get_dashboard_stats, get_admin_stats

main_bp = Blueprint("main", __name__)


# ── Forms ─────────────────────────────────────────────────────────────────────

class ShortenForm(FlaskForm):
    original_url = StringField(
        "Long URL",
        validators=[DataRequired(), Length(max=2048)],
        render_kw={"placeholder": "https://example.com/very/long/url"},
    )
    custom_alias = StringField(
        "Custom Alias (optional)",
        validators=[Optional(), Length(3, 32)],
        render_kw={"placeholder": "my-link"},
    )
    title = StringField(
        "Title (optional)",
        validators=[Optional(), Length(max=200)],
    )
    expires_at = DateTimeLocalField(
        "Expiry Date (optional)",
        format="%Y-%m-%dT%H:%M",
        validators=[Optional()],
    )
    password = PasswordField(
        "Password-protect (optional)",
        validators=[Optional(), Length(max=128)],
    )
    submit = SubmitField("Shorten URL")


class EditForm(FlaskForm):
    title      = StringField("Title", validators=[Optional(), Length(max=200)])
    expires_at = DateTimeLocalField("Expiry Date", format="%Y-%m-%dT%H:%M",
                                    validators=[Optional()])
    is_active  = BooleanField("Active")
    submit     = SubmitField("Save Changes")


class PasswordForm(FlaskForm):
    password = PasswordField("Password", validators=[DataRequired()])
    submit   = SubmitField("Access Link")


# ── Home ──────────────────────────────────────────────────────────────────────

@main_bp.route("/", methods=["GET", "POST"])
@limiter.limit("60 per hour")
def index():
    form = ShortenForm()
    short_url = None

    if form.validate_on_submit():
        long_url = form.original_url.data.strip()
        if not is_valid_url(long_url):
            flash("Please enter a valid URL (must start with http:// or https://).", "danger")
            return render_template("index.html", form=form, title="QuickLink")

        # Determine short code
        alias = form.custom_alias.data.strip() if form.custom_alias.data else None
        if alias:
            if URL.query.filter_by(short_code=alias).first():
                flash("That alias is already taken. Choose another.", "warning")
                return render_template("index.html", form=form, title="QuickLink")
            short_code = alias
        else:
            short_code = generate_short_code()

        # Build record
        url_obj = URL(
            original_url=long_url,
            short_code=short_code,
            title=form.title.data.strip() if form.title.data else None,
            user_id=current_user.id if current_user.is_authenticated else None,
            expires_at=form.expires_at.data,
        )
        if form.password.data:
            url_obj.password_hash = hash_password(form.password.data)

        db.session.add(url_obj)
        db.session.commit()

        short_url = build_short_url(short_code)
        # Generate QR
        generate_qr_code(short_url, short_code)
        flash("Your short link is ready!", "success")

    return render_template("index.html", form=form, short_url=short_url, title="QuickLink")


# ── Redirect ──────────────────────────────────────────────────────────────────

@main_bp.route("/<string:code>")
@limiter.limit("300 per minute")
def redirect_url(code: str):
    url_obj = URL.query.filter_by(short_code=code).first_or_404()

    if not url_obj.is_active:
        abort(410)  # Gone

    if url_obj.is_expired:
        flash("This link has expired.", "warning")
        return redirect(url_for("main.index"))

    # Password-protected links
    if url_obj.is_password_protected:
        return redirect(url_for("main.protected_link", code=code))

    # Record analytics
    record_click(
        url=url_obj,
        ip=request.remote_addr,
        user_agent_string=request.headers.get("User-Agent"),
        referrer=request.referrer,
    )

    return redirect(url_obj.original_url, code=302)


@main_bp.route("/p/<string:code>", methods=["GET", "POST"])
def protected_link(code: str):
    url_obj = URL.query.filter_by(short_code=code).first_or_404()
    if not url_obj.is_password_protected:
        return redirect(url_for("main.redirect_url", code=code))

    form = PasswordForm()
    if form.validate_on_submit():
        if verify_password(form.password.data, url_obj.password_hash):
            record_click(
                url=url_obj,
                ip=request.remote_addr,
                user_agent_string=request.headers.get("User-Agent"),
                referrer=request.referrer,
            )
            return redirect(url_obj.original_url, code=302)
        flash("Incorrect password.", "danger")

    return render_template("protected.html", form=form, code=code, title="Protected Link")


# ── Dashboard ─────────────────────────────────────────────────────────────────

@main_bp.route("/dashboard")
@login_required
def dashboard():
    stats = get_dashboard_stats(current_user.id)
    urls  = (
        URL.query.filter_by(user_id=current_user.id)
        .order_by(URL.created_at.desc())
        .all()
    )
    return render_template("dashboard.html", urls=urls, stats=stats, title="Dashboard")


# ── Link Analytics ────────────────────────────────────────────────────────────

@main_bp.route("/analytics/<string:code>")
@login_required
def analytics(code: str):
    url_obj = URL.query.filter_by(short_code=code).first_or_404()
    if url_obj.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    stats     = get_link_stats(url_obj)
    short_url = build_short_url(code)
    return render_template(
        "analytics.html",
        url=url_obj,
        stats=stats,
        short_url=short_url,
        title=f"Analytics – {code}",
    )


# ── Edit Link ─────────────────────────────────────────────────────────────────

@main_bp.route("/edit/<string:code>", methods=["GET", "POST"])
@login_required
def edit_link(code: str):
    url_obj = URL.query.filter_by(short_code=code).first_or_404()
    if url_obj.user_id != current_user.id and not current_user.is_admin:
        abort(403)

    form = EditForm(obj=url_obj)
    if form.validate_on_submit():
        url_obj.title      = form.title.data.strip() if form.title.data else None
        url_obj.expires_at = form.expires_at.data
        url_obj.is_active  = form.is_active.data
        db.session.commit()
        flash("Link updated successfully.", "success")
        return redirect(url_for("main.dashboard"))

    form.is_active.data = url_obj.is_active
    return render_template("edit_link.html", form=form, url=url_obj, title="Edit Link")


# ── Delete Link ───────────────────────────────────────────────────────────────

@main_bp.route("/delete/<string:code>", methods=["POST"])
@login_required
def delete_link(code: str):
    url_obj = URL.query.filter_by(short_code=code).first_or_404()
    if url_obj.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    db.session.delete(url_obj)
    db.session.commit()
    flash("Link deleted.", "info")
    return redirect(url_for("main.dashboard"))


# ── Toggle Active Link ────────────────────────────────────────────────────────

@main_bp.route("/toggle/<string:code>", methods=["POST"])
@login_required
def toggle_link(code: str):
    url_obj = URL.query.filter_by(short_code=code).first_or_404()
    if url_obj.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    url_obj.is_active = not url_obj.is_active
    db.session.commit()
    status = "enabled" if url_obj.is_active else "disabled"
    flash(f"Link {status}.", "info")
    return redirect(url_for("main.dashboard"))


# ── QR Code ───────────────────────────────────────────────────────────────────

@main_bp.route("/qr/<string:code>")
def qr_code(code: str):
    url_obj = URL.query.filter_by(short_code=code).first_or_404()
    short_url = build_short_url(code)
    png_bytes = generate_qr_bytes(short_url)
    import io
    return send_file(io.BytesIO(png_bytes), mimetype="image/png",
                     download_name=f"{code}-qr.png")


# ── Admin Panel ───────────────────────────────────────────────────────────────

def admin_required(f):
    """Decorator: user must be logged in AND is_admin."""
    from functools import wraps

    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            abort(403)
        return f(*args, **kwargs)

    return login_required(decorated)


@main_bp.route("/admin")
@admin_required
def admin_panel():
    stats = get_admin_stats()
    users = User.query.order_by(User.created_at.desc()).all()
    urls  = URL.query.order_by(URL.created_at.desc()).limit(50).all()
    return render_template("admin.html", stats=stats, users=users, urls=urls, title="Admin Panel")


@main_bp.route("/admin/toggle-user/<int:user_id>", methods=["POST"])
@admin_required
def admin_toggle_user(user_id: int):
    user = db.session.get(User, user_id)
    if not user:
        abort(404)
    if user.id == current_user.id:
        flash("You cannot disable your own account.", "warning")
    else:
        user.is_active = not user.is_active
        db.session.commit()
        flash(f"User {'enabled' if user.is_active else 'disabled'}.", "info")
    return redirect(url_for("main.admin_panel"))


# ── Error Handlers ────────────────────────────────────────────────────────────

@main_bp.app_errorhandler(404)
def not_found(e):
    return render_template("404.html", title="Page Not Found"), 404


@main_bp.app_errorhandler(403)
def forbidden(e):
    return render_template("403.html", title="Access Denied"), 403


@main_bp.app_errorhandler(410)
def gone(e):
    return render_template("410.html", title="Link Disabled"), 410


@main_bp.app_errorhandler(429)
def too_many_requests(e):
    return render_template("429.html", title="Slow Down"), 429
