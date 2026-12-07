from flask import session
from .extensions import db
from .models import User, PrinterAssignment

def current_user():
    uid=session.get("user_id")
    user=db.session.get(User,uid) if uid else None
    return user if user and user.is_active and not user.deleted_at else None

def is_admin(user):
    return bool(user and any(role.name.upper() in {"ADMIN","ADMINISTRATOR"} for role in user.roles))

def has_permission(user,code):
    if is_admin(user): return True
    return bool(user and (any(p.code==code for p in user.permissions) or any(p.code==code for role in user.roles for p in role.permissions)))

def can_access_printer(user,printer_id):
    return is_admin(user) or db.session.query(PrinterAssignment.id).filter_by(user_id=user.id,printer_id=printer_id).first() is not None
