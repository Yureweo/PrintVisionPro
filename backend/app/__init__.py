from flask import Flask, jsonify, request, session, send_from_directory
from flask_cors import CORS
from flask_session import Session
from cryptography.fernet import Fernet

from .config import Config, PROJECT_ROOT
from .extensions import bcrypt, csrf, db, limiter, migrate
from .middleware.errors import register_error_handlers
from .routes import register_blueprints


def create_app(config_class=Config):
    frontend_dir = PROJECT_ROOT / "frontend"
    app = Flask(__name__, static_folder=str(frontend_dir), static_url_path="")
    app.config.from_object(config_class)
    app.config.setdefault("SESSION_TYPE", "sqlalchemy")
    app.config.setdefault("SESSION_PERMANENT", True)
    app.config.setdefault("PERMANENT_SESSION_LIFETIME", 1800)
    app.config.setdefault("SESSION_COOKIE_HTTPONLY", True)
    app.config.setdefault("SESSION_COOKIE_SAMESITE", "Lax")

    secret = app.config.get("SECRET_KEY")
    database_url = app.config.get("SQLALCHEMY_DATABASE_URI")
    if not secret or str(secret).startswith("replace-with"):
        raise RuntimeError("SECRET_KEY is missing or still a placeholder. Set it in .env.")
    if not database_url:
        raise RuntimeError("DATABASE_URL is missing. Configure your local MySQL connection in .env.")

    totp_key = app.config.get("TOTP_ENCRYPTION_KEY")
    if not totp_key or str(totp_key).startswith("replace-with"):
        raise RuntimeError("TOTP_ENCRYPTION_KEY is missing. Generate a Fernet key and set it in .env.")
    try:
        Fernet(totp_key.encode() if isinstance(totp_key, str) else totp_key)
    except (ValueError, TypeError) as exc:
        raise RuntimeError("TOTP_ENCRYPTION_KEY must be a valid Fernet key.") from exc

    db.init_app(app)
    app.config["SESSION_SQLALCHEMY"] = db
    Session(app)
    migrate.init_app(app, db)
    limiter.init_app(app)
    bcrypt.init_app(app)
    csrf.init_app(app)

    from . import models  # noqa: F401
    origins = app.config.get("CORS_ORIGINS", [])
    if origins:
        CORS(app, resources={r"/api/*": {"origins": origins}},
             supports_credentials=True,
             allow_headers=["Content-Type", "X-CSRFToken"])

    register_blueprints(app)
    from .auth import bp as auth_bp
    app.register_blueprint(auth_bp, url_prefix="/api/v1/auth")

    @app.before_request
    def protect_api():
        path = request.path
        if not path.startswith("/api/v1/"):
            return None
        if path in {"/api/v1/health", "/api/v1/csrf-token"} or path.startswith("/api/v1/auth/"):
            return None
        from .models import User
        user_id = session.get("user_id")
        user = db.session.get(User, user_id) if user_id else None
        if not user or not user.is_active or user.deleted_at:
            return jsonify({"success": False, "error": {
                "code": "AUTHENTICATION_REQUIRED", "message": "Please sign in."
            }}), 401
        is_admin = any(role.name in {"Administrator", "ADMIN"} for role in user.roles)
        if not is_admin:
            return jsonify({"success": False, "error": {
                "code": "FORBIDDEN",
                "message": "User printer assignments and section permissions are not yet configured; access is denied by default."
            }}), 403
        return None

    register_error_handlers(app)

    @app.get("/")
    def frontend_index():
        return send_from_directory(frontend_dir, "index.html")

    return app
