from flask import Flask
from .config import Config
from .extensions import db,migrate,limiter,bcrypt,csrf
from .routes import register_blueprints
from .middleware.errors import register_error_handlers
def create_app(config_class=Config):
 app=Flask(__name__); app.config.from_object(config_class)
 db.init_app(app); migrate.init_app(app,db); limiter.init_app(app); bcrypt.init_app(app); csrf.init_app(app)
 from . import models
 register_blueprints(app); register_error_handlers(app); return app
