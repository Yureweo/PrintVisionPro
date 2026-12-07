from pathlib import Path

from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_bcrypt import Bcrypt
from flask_wtf.csrf import CSRFProtect

MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "migrations"

db = SQLAlchemy()
migrate = Migrate(directory=str(MIGRATIONS_DIR))
limiter = Limiter(key_func=get_remote_address, default_limits=["300 per hour"])
bcrypt = Bcrypt()
csrf = CSRFProtect()
