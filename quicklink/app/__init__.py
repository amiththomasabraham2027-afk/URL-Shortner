"""
QuickLink – Application Factory
"""
import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from flask_migrate import Migrate
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_cors import CORS

from config import config_map

# ── Extension singletons (initialised in create_app) ──────────────────────────
db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()
migrate = Migrate()
limiter = Limiter(key_func=get_remote_address)
cors = CORS()


def create_app(env: str | None = None) -> Flask:
    """Application factory."""
    env = env or os.getenv("FLASK_ENV", "development")
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="../static",
    )
    app.config.from_object(config_map.get(env, config_map["default"]))

    # Ensure QR code upload folder exists
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    # ── Initialise extensions ──────────────────────────────────────────────────
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    migrate.init_app(app, db)
    limiter.init_app(app)
    cors.init_app(app, resources={r"/api/*": {"origins": "*"}})

    login_manager.login_view = "auth.login"
    login_manager.login_message_category = "info"

    # ── Register blueprints ────────────────────────────────────────────────────
    from app.routes import main_bp
    from app.auth import auth_bp
    from app.api import api_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(api_bp, url_prefix="/api")

    # ── User loader ────────────────────────────────────────────────────────────
    from app.models import User

    @login_manager.user_loader
    def load_user(user_id: str):
        return db.session.get(User, int(user_id))

    # ── Jinja2 globals / context processors ───────────────────────────────────
    from datetime import datetime as _dt, timezone as _tz
    from markupsafe import Markup
    from flask_wtf.csrf import generate_csrf

    @app.context_processor
    def inject_globals():
        def now():
            return _dt.now(_tz.utc)

        def csrf_token_input():
            token = generate_csrf()
            return Markup(f'<input type="hidden" name="csrf_token" value="{token}"/>')

        return dict(now=now, csrf_token_input=csrf_token_input)

    # ── Create tables on first run ─────────────────────────────────────────────
    with app.app_context():
        db.create_all()

    return app
