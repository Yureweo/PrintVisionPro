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
        if not path.startswith("/api/v1/") or path in {"/api/v1/health", "/api/v1/csrf-token"} or path.startswith("/api/v1/auth/"):
            return None
        from .security import current_user, is_admin, has_permission, can_access_printer
        user = current_user()
        if not user:
            return jsonify({"success": False, "error": {"code": "AUTHENTICATION_REQUIRED", "message": "Please sign in."}}), 401
        if is_admin(user):
            return None
        method = request.method
        if path.startswith("/api/v1/users"): code = "users.manage"
        elif path.startswith("/api/v1/printers"):
            code = "printers.view" if method in {"GET", "HEAD"} else ("printers.delete" if method == "DELETE" else ("printers.create" if method == "POST" and path == "/api/v1/printers" else "printers.update"))
        elif path.startswith("/api/v1/cartridges"):
            code = "cartridges.view" if method in {"GET", "HEAD"} else ("cartridges.install" if path.endswith("/install") else ("cartridges.remove" if path.endswith("/remove") else ("cartridges.refill" if "refill" in path else ("cartridges.create" if method == "POST" and path == "/api/v1/cartridges" else "cartridges.update"))))
        elif path.startswith("/api/v1/integrations"): code = "settings.manage"
        elif path.startswith("/api/v1/warehouse"): code = "warehouse.view" if method in {"GET","HEAD"} else "warehouse.manage"
        elif path.startswith("/api/v1/activity"): code = "activity.view"
        elif path.startswith("/api/v1/settings"): code = "settings.view" if method in {"GET","HEAD"} else "settings.manage"
        elif path.startswith("/api/v1/notifications"): code = "notifications.view"
        elif path.startswith("/api/v1/dashboard/warehouse"): code = "warehouse.view"
        elif path.startswith("/api/v1/dashboard"): code = "dashboard.view"
        else: code = "__deny_unmapped_endpoint__"
        if not has_permission(user, code):
            return jsonify({"success": False, "error": {"code": "FORBIDDEN", "message": "Permission denied."}}), 403
        parts = path.strip("/").split("/")
        if parts[:3] == ["api", "v1", "printers"] and len(parts) > 3 and parts[3].isdigit() and not can_access_printer(user, int(parts[3])):
            return jsonify({"error": {"code": "not_found", "message": "Printer not found"}}), 404
        if parts[:3] == ["api", "v1", "cartridges"] and len(parts) > 3 and parts[3].isdigit():
            from .models import Cartridge
            cartridge = db.session.get(Cartridge, int(parts[3]))
            if cartridge and cartridge.printer_id and not can_access_printer(user, cartridge.printer_id):
                return jsonify({"error": {"code": "not_found", "message": "Cartridge not found"}}), 404
        return None

    register_error_handlers(app)

    @app.get("/")
    def frontend_index():
        return send_from_directory(frontend_dir, "index.html")

    return app
