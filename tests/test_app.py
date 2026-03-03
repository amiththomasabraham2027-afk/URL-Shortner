"""
QuickLink – pytest suite
Run: pytest tests/ -v
"""
import pytest
from app import create_app, db as _db
from app.models import User
from app.utils import hash_password


@pytest.fixture
def app():
    app = create_app("testing")
    with app.app_context():
        _db.create_all()
        yield app
        _db.session.remove()
        _db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def runner(app):
    return app.test_cli_runner()


# ── Helpers ───────────────────────────────────────────────────────────────────

def register(client, username="testuser", email="test@example.com", password="password123"):
    return client.post("/auth/register", data={
        "username": username,
        "email":    email,
        "password": password,
        "confirm":  password,
        "csrf_token": _get_csrf(client, "/auth/register"),
    }, follow_redirects=True)


def login(client, email="test@example.com", password="password123"):
    return client.post("/auth/login", data={
        "email":    email,
        "password": password,
        "csrf_token": _get_csrf(client, "/auth/login"),
    }, follow_redirects=True)


def _get_csrf(client, path):
    """Fetch a page and extract the CSRF token – simplified for testing."""
    # WTF_CSRF_ENABLED=False in test config so any value is accepted.
    return "ignored"


# ── Tests ────────────────────────────────────────────────────────────────────

class TestHome:
    def test_home_returns_200(self, client):
        r = client.get("/")
        assert r.status_code == 200
        assert b"QuickLink" in r.data

    def test_404_page(self, client):
        r = client.get("/nonexistent-route-xyz")
        assert r.status_code in (302, 404)


class TestShortener:
    def test_shorten_valid_url(self, client):
        r = client.post("/", data={
            "original_url": "https://example.com",
            "csrf_token": "ignored",
        }, follow_redirects=True)
        assert r.status_code == 200

    def test_redirect_short_url(self, client, app):
        from app.models import URL as URLModel
        from app.utils import generate_short_code
        with app.app_context():
            code = generate_short_code()
            url  = URLModel(original_url="https://example.com", short_code=code)
            _db.session.add(url)
            _db.session.commit()
        r = client.get(f"/{code}")
        assert r.status_code == 302
        assert r.location == "https://example.com"


class TestAuth:
    def test_register_page_loads(self, client):
        r = client.get("/auth/register")
        assert r.status_code == 200

    def test_login_page_loads(self, client):
        r = client.get("/auth/login")
        assert r.status_code == 200

    def test_dashboard_requires_login(self, client):
        r = client.get("/dashboard")
        assert r.status_code == 302
        assert "/auth/login" in r.location


class TestAPI:
    def test_api_shorten(self, client):
        r = client.post("/api/shorten",
                        json={"url": "https://openai.com"},
                        content_type="application/json")
        assert r.status_code == 201
        data = r.get_json()
        assert "short_code" in data
        assert "short_url"  in data

    def test_api_shorten_invalid_url(self, client):
        r = client.post("/api/shorten",
                        json={"url": "not-a-url"},
                        content_type="application/json")
        assert r.status_code == 422

    def test_api_token_invalid(self, client):
        r = client.post("/api/auth/token",
                        json={"email": "nobody@x.com", "password": "wrong"},
                        content_type="application/json")
        assert r.status_code == 401
