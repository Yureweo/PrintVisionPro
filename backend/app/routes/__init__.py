from .health import bp as health
from .printers import bp as printers
from .cartridges import bp as cartridges
from .dashboard import bp as dashboard
from .users import bp as users
from .monitoring import bp as monitoring
from .notifications import bp as notifications
from .integrations import bp as integrations
from .warehouse import bp as warehouse
from .settings import bp as settings
from .audit import bp as audit

def register_blueprints(app):
    app.register_blueprint(health, url_prefix="/api/v1")
    app.register_blueprint(printers, url_prefix="/api/v1/printers")
    app.register_blueprint(cartridges, url_prefix="/api/v1/cartridges")
    app.register_blueprint(dashboard, url_prefix="/api/v1/dashboard")
    app.register_blueprint(users, url_prefix="/api/v1/users")
    app.register_blueprint(monitoring, url_prefix="/api/v1/printers")
    app.register_blueprint(notifications, url_prefix="/api/v1/notifications")
    app.register_blueprint(integrations, url_prefix="/api/v1/integrations")
    app.register_blueprint(warehouse, url_prefix="/api/v1/warehouse")
    app.register_blueprint(settings, url_prefix="/api/v1/settings")
    app.register_blueprint(audit, url_prefix="/api/v1/activity")
