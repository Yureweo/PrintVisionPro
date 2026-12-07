from flask import Flask
from flask_cors import CORS
from .config import Config
from .extensions import db,migrate,limiter,bcrypt,csrf
from .routes import register_blueprints
from .middleware.errors import register_error_handlers
def create_app(config_class=Config):
 app=Flask(__name__); app.config.from_object(config_class)
 db.init_app(app); migrate.init_app(app,db); limiter.init_app(app); bcrypt.init_app(app); csrf.init_app(app)
 from . import models
 CORS(app, resources={r'/api/*': {'origins': [x.strip() for x in __import__('os').getenv('CORS_ORIGINS','http://localhost:8080').split(',')]}}, supports_credentials=True, allow_headers=['Content-Type','X-CSRFToken'])
 register_blueprints(app); register_error_handlers(app); return app
