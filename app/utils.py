"""
QuickLink – Utility helpers
"""
import random
import string
import hashlib
import io
import os

import qrcode
import validators
from passlib.hash import bcrypt
from flask import current_app

from app import db
from app.models import URL


# ── Short-code generation ─────────────────────────────────────────────────────

BASE62_ALPHABET = string.ascii_letters + string.digits  # a-zA-Z0-9


def generate_short_code(length: int | None = None) -> str:
    """Return a random base-62 short code guaranteed to be unique in the DB."""
    length = length or current_app.config["SHORT_CODE_LENGTH"]
    while True:
        code = "".join(random.choices(BASE62_ALPHABET, k=length))
        if not URL.query.filter_by(short_code=code).first():
            return code


def hash_based_code(long_url: str, length: int = 7) -> str:
    """Deterministic short code derived from the URL's MD5 hash (base62)."""
    digest = hashlib.md5(long_url.encode()).hexdigest()
    num = int(digest, 16)
    result = []
    while num and len(result) < length:
        result.append(BASE62_ALPHABET[num % 62])
        num //= 62
    return "".join(reversed(result)).ljust(length, "a")


# ── URL validation ────────────────────────────────────────────────────────────

def is_valid_url(url: str) -> bool:
    """Return True if url is a valid HTTP/HTTPS URL."""
    return bool(validators.url(url))


# ── Password helpers ──────────────────────────────────────────────────────────

def hash_password(plain: str) -> str:
    return bcrypt.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.verify(plain, hashed)


# ── QR Code generation ────────────────────────────────────────────────────────

def generate_qr_code(data: str, short_code: str) -> str:
    """
    Generate a QR code PNG for *data*, save it to static/qrcodes/,
    and return the filename.
    """
    upload_folder = current_app.config["UPLOAD_FOLDER"]
    filename = f"{short_code}.png"
    filepath = os.path.join(upload_folder, filename)

    if not os.path.exists(filepath):
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(data)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        img.save(filepath)

    return filename


def generate_qr_bytes(data: str) -> bytes:
    """Return QR code PNG as raw bytes (useful for API responses)."""
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


# ── Short URL builder ─────────────────────────────────────────────────────────

def build_short_url(short_code: str) -> str:
    base = current_app.config.get("BASE_URL", "http://127.0.0.1:5000").rstrip("/")
    return f"{base}/{short_code}"
