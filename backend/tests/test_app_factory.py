from backend.app import create_app
from backend.app.extensions import db


class TestConfig:
    TESTING = True
    SECRET_KEY = "test-only-secret"
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {}
    WTF_CSRF_ENABLED = False
    CORS_ORIGINS = []


def test_health_endpoint_with_test_database():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        response = app.test_client().get("/api/v1/health")
        assert response.status_code == 200
        assert response.get_json() == {"status": "ok", "database": "connected"}
        db.drop_all()


def test_flask_serves_frontend_index():
    app = create_app(TestConfig)
    response = app.test_client().get("/")
    assert response.status_code == 200
    assert b"PRINTMANAGER" in response.data
