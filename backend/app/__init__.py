from flask import Flask, send_from_directory
from flask_cors import CORS

from .config import Config, PROJECT_ROOT
from .extensions import bcrypt, csrf, db, limiter, migrate
from .middleware.errors import register_error_handlers
from .routes import register_blueprints


def create_app(config_class=Config):
    frontend_dir = PROJECT_ROOT / "frontend"
    app = Flask(__name__, static_folder=str(frontend_dir), static_url_path="")
    app.config.from_object(config_class)

    secret = app.config.get("SECRET_KEY")
    database_url = app.config.get("SQLALCHEMY_DATABASE_URI")
    if not secret or str(secret).startswith("replace-with"):
        raise RuntimeError("SECRET_KEY is missing or still a placeholder. Set it in .env.")
    if not database_url:
        raise RuntimeError("DATABASE_URL is missing. Configure your local MySQL connection in .env.")

    db.init_app(app)
    migrate.init_app(app, db)
    limiter.init_app(app)
    bcrypt.init_app(app)
    csrf.init_app(app)

    # Import model declarations so Flask-Migrate can discover all metadata.
    from . import models  # noqa: F401

    origins = app.config.get("CORS_ORIGINS", [])
    if origins:
        CORS(app, resources={r"/api/*": {"origins": origins}},
             supports_credentials=True,
             allow_headers=["Content-Type", "X-CSRFToken"])

    register_blueprints(app)
    register_error_handlers(app)

    @app.get("/")
    def frontend_index():
        return send_from_directory(frontend_dir, "index.html")

    return app
