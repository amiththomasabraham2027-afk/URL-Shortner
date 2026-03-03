"""
QuickLink – SQLAlchemy Models
Tables: User, URL, Click
"""
from datetime import datetime, timezone
from flask_login import UserMixin
from app import db


# ── Helpers ───────────────────────────────────────────────────────────────────

def utcnow():
    return datetime.now(timezone.utc)


# ── Models ────────────────────────────────────────────────────────────────────

class User(UserMixin, db.Model):
    """Registered user account."""
    __tablename__ = "users"

    id            = db.Column(db.Integer, primary_key=True)
    username      = db.Column(db.String(64),  unique=True, nullable=False, index=True)
    email         = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    is_admin      = db.Column(db.Boolean, default=False, nullable=False)
    is_active     = db.Column(db.Boolean, default=True,  nullable=False)
    created_at    = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    # Relationships
    urls = db.relationship("URL", back_populates="owner", lazy="dynamic",
                           cascade="all, delete-orphan")

    def __repr__(self):
        return f"<User {self.username}>"


class URL(db.Model):
    """Shortened URL record."""
    __tablename__ = "urls"

    id           = db.Column(db.Integer, primary_key=True)
    original_url = db.Column(db.Text,       nullable=False)
    short_code   = db.Column(db.String(32), unique=True, nullable=False, index=True)
    title        = db.Column(db.String(200), nullable=True)
    user_id      = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    created_at   = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at   = db.Column(db.DateTime(timezone=True), nullable=True)
    click_count  = db.Column(db.Integer, default=0, nullable=False)
    is_active    = db.Column(db.Boolean, default=True, nullable=False)

    # Optional protection
    password_hash = db.Column(db.String(256), nullable=True)

    # Relationships
    owner  = db.relationship("User", back_populates="urls")
    clicks = db.relationship("Click", back_populates="url",
                             lazy="dynamic", cascade="all, delete-orphan")

    # ── Convenience properties ─────────────────────────────────────────────────

    @property
    def is_expired(self) -> bool:
        if self.expires_at is None:
            return False
        return utcnow() > self.expires_at

    @property
    def is_password_protected(self) -> bool:
        return self.password_hash is not None

    def __repr__(self):
        return f"<URL {self.short_code} → {self.original_url[:40]}>"


class Click(db.Model):
    """Individual click / visit record."""
    __tablename__ = "clicks"

    id         = db.Column(db.Integer, primary_key=True)
    url_id     = db.Column(db.Integer, db.ForeignKey("urls.id"), nullable=False, index=True)
    timestamp  = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    ip_address = db.Column(db.String(45),  nullable=True)   # supports IPv6
    country    = db.Column(db.String(64),  nullable=True)
    city       = db.Column(db.String(64),  nullable=True)
    device     = db.Column(db.String(32),  nullable=True)   # desktop / mobile / tablet
    browser    = db.Column(db.String(64),  nullable=True)
    os         = db.Column(db.String(64),  nullable=True)
    referrer   = db.Column(db.String(512), nullable=True)

    # Relationship
    url = db.relationship("URL", back_populates="clicks")

    def __repr__(self):
        return f"<Click url_id={self.url_id} @ {self.timestamp}>"
