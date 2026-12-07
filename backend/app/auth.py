"""Argon2 authentication, server sessions, TOTP and recovery codes."""
from datetime import datetime, timedelta, timezone
import base64, io, secrets, hashlib
import pyotp, qrcode
from argon2 import PasswordHasher, exceptions as ae
from cryptography.fernet import Fernet, InvalidToken
from flask import Blueprint, current_app, jsonify, request, session
from sqlalchemy import or_
from .extensions import bcrypt, db, limiter
from .models import RecoveryCode, User, InvitationToken, ActivityLog

bp = Blueprint("auth", __name__)
hasher = PasswordHasher()

def err(code, message, status):
    return jsonify({"success": False, "error": {"code": code, "message": message}}), status

def user_from_session():
    uid = session.get("user_id")
    return db.session.get(User, uid) if uid else None

def fernet():
    key = current_app.config.get("TOTP_ENCRYPTION_KEY")
    if not key:
        raise RuntimeError("TOTP_ENCRYPTION_KEY must be configured.")
    try:
        return Fernet(key.encode() if isinstance(key, str) else key)
    except (ValueError, TypeError) as exc:
        raise RuntimeError("TOTP_ENCRYPTION_KEY is invalid.") from exc

def is_admin(user):
    return bool(user and any(role.name in {"Administrator", "ADMIN"} for role in user.roles))

def consume_recovery(user, code):
    if not code:
        return False
    for row in RecoveryCode.query.filter_by(user_id=user.id, used_at=None).all():
        try:
            if hasher.verify(row.code_hash, code.strip().upper()):
                row.used_at = datetime.now(timezone.utc)
                return True
        except ae.VerifyMismatchError:
            continue
    return False

def issue_recovery_codes(user):
    codes = [secrets.token_hex(5).upper() for _ in range(10)]
    for code in codes:
        db.session.add(RecoveryCode(user_id=user.id, code_hash=hasher.hash(code)))
    return codes

@bp.post("/login")
@limiter.limit("5 per minute")
def login():
    data = request.get_json(silent=True) or {}
    identity = str(data.get("email") or data.get("username") or "").strip().lower()
    user = User.query.filter(or_(User.email == identity, User.username == identity)).first()
    now = datetime.now(timezone.utc)
    if not user or not user.is_active or user.deleted_at:
        return err("INVALID_CREDENTIALS", "Email or password is incorrect.", 401)
    if user.locked_until and user.locked_until.replace(tzinfo=timezone.utc) > now:
        return err("ACCOUNT_LOCKED", "Account temporarily locked.", 423)
    password = str(data.get("password") or "")
    legacy_bcrypt = False
    try:
        valid = hasher.verify(user.password_hash, password)
    except ae.VerifyMismatchError:
        valid = False
    except ae.InvalidHashError:
        # Preserve administrator accounts created by the previous bcrypt bootstrap.
        valid = bcrypt.check_password_hash(user.password_hash, password)
        legacy_bcrypt = valid
    if not valid:
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= 5:
            user.failed_login_attempts = 0
            user.locked_until = now + timedelta(minutes=15)
        db.session.commit()
        return err("INVALID_CREDENTIALS", "Email or password is incorrect.", 401)
    if legacy_bcrypt or hasher.check_needs_rehash(user.password_hash):
        user.password_hash = hasher.hash(password)
    user.failed_login_attempts = 0
    user.locked_until = None
    db.session.commit()
    session.clear()
    current_app.session_interface.regenerate(session)
    if user.totp_enabled:
        session["pending_totp_user_id"] = user.id
        return jsonify({"success": True, "data": {"requires_totp": True}})
    if is_admin(user):
        session["pending_2fa_user_id"] = user.id
        return jsonify({"success": True, "data": {"requires_2fa_enrollment": True}})
    session["user_id"] = user.id
    user.last_login_at = now
    db.session.commit()
    return jsonify({"success": True, "data": {"user": {"id": user.id, "email": user.email, "name": user.full_name, "roles": [r.name for r in user.roles]}}})

@bp.post("/verify")
@limiter.limit("10 per minute")
def verify_login():
    uid = session.get("pending_totp_user_id")
    user = db.session.get(User, uid) if uid else None
    data = request.get_json(silent=True) or {}
    if not user or not user.totp_enabled:
        return err("INVALID_LOGIN_STATE", "Sign in again.", 401)
    try:
        secret = fernet().decrypt(user.totp_secret_encrypted.encode()).decode()
        valid = pyotp.TOTP(secret).verify(str(data.get("code", "")).strip(), valid_window=1)
    except (InvalidToken, AttributeError, ValueError):
        valid = False
    if not valid and not consume_recovery(user, str(data.get("recovery_code") or "")):
        db.session.commit()
        return err("INVALID_2FA_CODE", "Authenticator or recovery code is invalid.", 401)
    session.clear()
    current_app.session_interface.regenerate(session)
    session["user_id"] = user.id
    user.last_login_at = datetime.now(timezone.utc)
    db.session.commit()
    return jsonify({"success": True, "data": {"user": {"id": user.id, "email": user.email, "name": user.full_name, "roles": [r.name for r in user.roles]}}})

@bp.post("/2fa/setup")
def setup_2fa():
    uid = session.get("user_id") or session.get("pending_2fa_user_id")
    user = db.session.get(User, uid) if uid else None
    if not user or not user.is_active:
        return err("AUTHENTICATION_REQUIRED", "Sign in before enrolling 2FA.", 401)
    if user.totp_enabled:
        return err("2FA_ALREADY_ENABLED", "Contact an administrator to reset authenticator enrollment.", 409)
    secret = pyotp.random_base32()
    session["pending_totp_secret"] = secret
    uri = pyotp.TOTP(secret).provisioning_uri(name=user.email, issuer_name="PRINTMANAGER")
    image = qrcode.make(uri)
    stream = io.BytesIO()
    image.save(stream, format="PNG")
    qr = "data:image/png;base64," + base64.b64encode(stream.getvalue()).decode()
    return jsonify({"success": True, "data": {"secret": secret, "otpauth_uri": uri, "qr_code": qr}})

@bp.post("/2fa/confirm")
def confirm_2fa():
    uid = session.get("user_id") or session.get("pending_2fa_user_id")
    user = db.session.get(User, uid) if uid else None
    secret = session.get("pending_totp_secret")
    data = request.get_json(silent=True) or {}
    if not user or not secret or not pyotp.TOTP(secret).verify(str(data.get("code", "")).strip(), valid_window=1):
        return err("INVALID_2FA_CODE", "Invalid code or expired enrollment.", 422)
    user.totp_secret_encrypted = fernet().encrypt(secret.encode()).decode()
    user.totp_enabled = True
    codes = issue_recovery_codes(user)
    session.clear()
    current_app.session_interface.regenerate(session)
    session["user_id"] = user.id
    db.session.commit()
    return jsonify({"success": True, "data": {"recovery_codes": codes}, "message": "2FA enabled. Save these recovery codes now."})

@bp.post("/2fa/recovery-codes")
def regenerate_recovery_codes():
    user = user_from_session()
    if not user or not user.is_active:
        return err("AUTHENTICATION_REQUIRED", "Please sign in.", 401)
    if not user.totp_enabled:
        return err("2FA_NOT_ENABLED", "Enable 2FA first.", 409)
    RecoveryCode.query.filter_by(user_id=user.id).delete()
    codes = issue_recovery_codes(user)
    db.session.commit()
    return jsonify({"success": True, "data": {"recovery_codes": codes}})

@bp.get("/me")
def me():
    user = user_from_session()
    if not user or not user.is_active:
        return err("AUTHENTICATION_REQUIRED", "Please sign in.", 401)
    return jsonify({"success": True, "data": {"id": user.id, "email": user.email, "name": user.full_name, "roles": [r.name for r in user.roles], "totp_enabled": user.totp_enabled}})

@bp.post("/logout")
def logout():
    session.clear()
    return jsonify({"success": True, "data": None, "message": "Signed out."})

@bp.post("/change-password")
def change_password():
    user = user_from_session()
    if not user or not user.is_active:
        return err("AUTHENTICATION_REQUIRED", "Please sign in.", 401)
    data = request.get_json(silent=True) or {}
    try:
        valid = hasher.verify(user.password_hash, str(data.get("current_password") or ""))
    except (ae.VerifyMismatchError, ae.InvalidHashError):
        valid = False
    new_password = str(data.get("new_password") or "")
    if not valid:
        return err("INVALID_CREDENTIALS", "Current password is incorrect.", 401)
    if len(new_password) < 12:
        return err("WEAK_PASSWORD", "Password must contain at least 12 characters.", 422)
    user.password_hash = hasher.hash(new_password)
    db.session.commit()
    session.clear()
    return jsonify({"success": True, "data": None, "message": "Password changed; sign in again."})


@bp.post("/invitations/accept")
@limiter.limit("10 per minute")
def accept_invitation():
    data = request.get_json(silent=True) or {}
    token = str(data.get("token") or "")
    password = str(data.get("password") or "")
    if not token or len(password) < 12:
        return err("VALIDATION_ERROR", "Invitation token and password of at least 12 characters are required.", 422)
    digest = hashlib.sha256(token.encode()).hexdigest()
    row = InvitationToken.query.filter_by(token_hash=digest, used_at=None, revoked_at=None).with_for_update().first()
    now = datetime.now(timezone.utc)
    if not row or row.expires_at.replace(tzinfo=timezone.utc) <= now:
        return err("INVALID_INVITATION", "Invitation is invalid or expired.", 400)
    user = db.session.get(User, row.user_id)
    if not user or user.is_active or user.deleted_at:
        return err("INVALID_INVITATION", "Invitation is no longer valid.", 400)
    user.password_hash = hasher.hash(password)
    user.is_active = True
    row.used_at = now
    db.session.add(ActivityLog(user_id=user.id, action="user.invitation_accepted", entity_type="user", entity_id=str(user.id), details={}))
    db.session.commit()
    session.clear()
    current_app.session_interface.regenerate(session)
    session["pending_2fa_user_id"] = user.id
    return jsonify({"success": True, "data": {"requires_2fa_enrollment": True}})
