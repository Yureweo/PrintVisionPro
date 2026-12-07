from backend.app import create_app
from backend.app.extensions import db
from backend.app.models import ActivityLog, Cartridge, CartridgeHistory, InvitationToken, Printer, Role, User
from argon2 import PasswordHasher


class TestConfig:
    TESTING = True
    SECRET_KEY = "test-only-secret"
    TOTP_ENCRYPTION_KEY = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {}
    WTF_CSRF_ENABLED = False
    CORS_ORIGINS = []
    DEMO_MODE = False


def make_app():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        role = Role(name="Administrator")
        user = User(username="test-user", email="test@example.test", full_name="Test User", password_hash=PasswordHasher().hash("test-password-123"), is_active=True)
        user.roles.append(role)
        db.session.add(user)
        db.session.commit()
    return app


def login(client):
    with client.session_transaction() as sess:
        sess["user_id"] = 1


def test_health_endpoint_with_test_database():
    app = make_app()
    with app.app_context():
        response = app.test_client().get("/api/v1/health")
        assert response.status_code == 200
        assert response.get_json() == {"status": "ok", "database": "connected"}
        db.drop_all()


def test_flask_serves_frontend_index():
    app = make_app()
    response = app.test_client().get("/")
    assert response.status_code == 200
    assert b"PRINTMANAGER" in response.data
    with app.app_context():
        db.drop_all()


def test_printer_create_update_detail_and_deactivate():
    app = make_app()
    client = app.test_client()
    login(client)
    created = client.post("/api/v1/printers", json={
        "name": "Test device", "model": "Model X", "manufacturer": "Acme"
    })
    assert created.status_code == 201
    printer_id = created.get_json()["data"]["id"]
    assert client.get(f"/api/v1/printers/{printer_id}").status_code == 200
    updated = client.put(f"/api/v1/printers/{printer_id}", json={"location": "Floor 2"})
    assert updated.status_code == 200
    assert updated.get_json()["data"]["location"] == "Floor 2"
    assert client.delete(f"/api/v1/printers/{printer_id}").status_code == 204
    with app.app_context():
        assert ActivityLog.query.filter_by(entity_type="printer").count() == 3
        db.drop_all()


def test_cartridge_lifecycle_compatibility_history_and_audit():
    app = make_app()
    client = app.test_client()
    login(client)
    printer = client.post("/api/v1/printers", json={
        "name": "Office device", "model": "Laser 500", "manufacturer": "Acme"
    }).get_json()["data"]
    cartridge_response = client.post("/api/v1/cartridges", json={
        "serial_number": "CART-001", "model": "Toner X", "color": "black",
        "manufacturer": "Acme", "compatible_printer_models": ["Laser 500"]
    })
    assert cartridge_response.status_code == 201
    cartridge_id = cartridge_response.get_json()["data"]["id"]

    installed = client.post(f"/api/v1/cartridges/{cartridge_id}/install", json={
        "printer_id": printer["id"]
    })
    assert installed.status_code == 200
    assert installed.get_json()["data"]["status"] == "installed"
    removed = client.post(f"/api/v1/cartridges/{cartridge_id}/remove", json={})
    assert removed.status_code == 200
    sent = client.post(f"/api/v1/cartridges/{cartridge_id}/send-refill", json={})
    assert sent.status_code == 200
    returned = client.post(f"/api/v1/cartridges/{cartridge_id}/return-refill", json={})
    assert returned.status_code == 200
    assert returned.get_json()["data"]["refill_count"] == 1

    history = client.get(f"/api/v1/cartridges/{cartridge_id}/history")
    assert history.status_code == 200
    assert len(history.get_json()["data"]) == 5
    with app.app_context():
        assert CartridgeHistory.query.filter_by(cartridge_id=cartridge_id).count() == 5
        assert ActivityLog.query.filter_by(entity_type="cartridge").count() == 5
        db.drop_all()


def test_cartridge_refill_limit_is_enforced():
    app = make_app()
    client = app.test_client()
    login(client)
    created = client.post("/api/v1/cartridges", json={
        "serial_number": "CART-LIMIT", "model": "Toner Y", "color": "cyan"
    }).get_json()["data"]
    with app.app_context():
        cartridge = db.session.get(Cartridge, created["id"])
        cartridge.refill_count = 8
        cartridge.status = "sent_for_refill"
        db.session.commit()
    response = client.post(f"/api/v1/cartridges/{created['id']}/return-refill", json={})
    assert response.status_code == 409
    assert response.get_json()["error"]["code"] == "refill_limit"
    with app.app_context():
        db.drop_all()



def test_api_requires_authentication_and_admin_login_requires_2fa():
    app = make_app()
    client = app.test_client()
    denied = client.get("/api/v1/printers")
    assert denied.status_code == 401
    login_response = client.post("/api/v1/auth/login", json={
        "email": "test@example.test", "password": "test-password-123"
    })
    assert login_response.status_code == 200
    assert login_response.get_json()["data"]["requires_2fa_enrollment"] is True
    with app.app_context():
        db.drop_all()


def test_user_permission_and_printer_assignment_scope():
    app = make_app()
    with app.app_context():
        from backend.app.models import Permission, PrinterAssignment
        role = Role(name="USER")
        permission = Permission(code="printers.view", description="View assigned printers")
        user = User(username="employee", email="employee@example.test", full_name="Employee",
                    password_hash=PasswordHasher().hash("employee-password-123"), is_active=True)
        user.roles.append(role)
        user.permissions.append(permission)
        assigned = Printer(name="Assigned", model="M480", manufacturer="HP")
        unassigned = Printer(name="Private", model="M404", manufacturer="HP")
        db.session.add_all([user, assigned, unassigned])
        db.session.flush()
        db.session.add(PrinterAssignment(user_id=user.id, printer_id=assigned.id))
        db.session.commit()
        user_id, assigned_id, unassigned_id = user.id, assigned.id, unassigned.id
    client = app.test_client()
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
    listing = client.get("/api/v1/printers")
    assert listing.status_code == 200
    assert [row["id"] for row in listing.get_json()["data"]] == [assigned_id]
    assert client.get(f"/api/v1/printers/{unassigned_id}").status_code == 404
    assert client.get(f"/api/v1/printers/{assigned_id}").status_code == 200
    with app.app_context():
        db.drop_all()


def test_employee_invitation_requires_password_and_totp_onboarding():
    import pyotp
    app = make_app()
    client = app.test_client()
    login(client)
    created = client.post("/api/v1/users", json={
        "username": "new.employee", "email": "new.employee@example.test",
        "full_name": "New Employee", "department": "IT"
    })
    assert created.status_code == 201
    user_id = created.get_json()["data"]["id"]
    invitation = client.post(f"/api/v1/users/{user_id}/invite", json={})
    assert invitation.status_code == 201
    token = invitation.get_json()["data"]["token"]
    accepted = client.post("/api/v1/auth/invitations/accept", json={
        "token": token, "password": "new-employee-password-123"
    })
    assert accepted.status_code == 200
    assert accepted.get_json()["data"]["requires_2fa_enrollment"] is True
    setup = client.post("/api/v1/auth/2fa/setup", json={})
    assert setup.status_code == 200
    secret = setup.get_json()["data"]["secret"]
    confirmed = client.post("/api/v1/auth/2fa/confirm", json={"code": pyotp.TOTP(secret).now()})
    assert confirmed.status_code == 200
    with app.app_context():
        employee = db.session.get(User, user_id)
        assert employee.is_active is True
        assert employee.totp_enabled is True
        assert InvitationToken.query.filter_by(user_id=user_id).first().used_at is not None
        db.drop_all()


def test_notification_inbox_deduplicates_persisted_events(monkeypatch):
    monkeypatch.delenv("SMTP_HOST", raising=False)
    monkeypatch.delenv("SLACK_BOT_TOKEN", raising=False)
    monkeypatch.delenv("SLACK_CHANNEL", raising=False)
    app = make_app()
    with app.app_context():
        from backend.app.models import Notification, NotificationDelivery
        from backend.app.services.notification_service import enqueue
        enqueue([1], "Printer offline", "A printer is unavailable.", "warning", "printer", 5, "test-event")
        enqueue([1], "Printer offline", "A printer is unavailable.", "warning", "printer", 5, "test-event")
        assert Notification.query.filter_by(recipient_user_id=1).count() == 1
        assert NotificationDelivery.query.filter_by(channel="in_app", status="delivered").count() == 1
        db.drop_all()
