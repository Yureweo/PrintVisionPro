"""Employee directory, invitations, granular permissions and printer assignments."""
from datetime import datetime,timedelta,timezone
import hashlib,secrets
from argon2 import PasswordHasher
from flask import Blueprint,jsonify,request
from sqlalchemy import or_
from ..extensions import db
from ..models import ActivityLog,InvitationToken,Permission,Printer,PrinterAssignment,Role,User
from ..security import current_user,is_admin
bp=Blueprint("users",__name__)
hasher=PasswordHasher()
PERMISSIONS=[
("dashboard.view","View dashboard"),("printers.view","View printers"),("printers.create","Create printers"),
("printers.update","Update printers"),("printers.delete","Deactivate printers"),("printers.configure","Configure printers"),
("cartridges.view","View cartridges"),("cartridges.create","Create cartridges"),("cartridges.update","Update cartridges"),
("cartridges.install","Install cartridges"),("cartridges.remove","Remove cartridges"),("cartridges.refill","Manage refill"),
("warehouse.view","View warehouse"),("warehouse.manage","Manage warehouse"),("notifications.view","View notifications"),
("activity.view","View audit log"),("settings.view","View settings"),("settings.manage","Manage settings")]
def admin():
 u=current_user()
 if not u:return None,(jsonify({"error":{"code":"AUTHENTICATION_REQUIRED","message":"Sign in required"}}),401)
 if not is_admin(u):return None,(jsonify({"error":{"code":"FORBIDDEN","message":"Administrator access required"}}),403)
 return u,None
def audit(actor,action,entity,eid,details=None):
 db.session.add(ActivityLog(user_id=actor.id,action=action,entity_type=entity,entity_id=str(eid),details=details or {}))
def pack(u):
 return {"id":u.id,"username":u.username,"email":u.email,"full_name":u.full_name,"department":u.department,
 "slack_username":u.slack_username,"is_active":u.is_active,"totp_enabled":u.totp_enabled,
 "roles":[r.name for r in u.roles],"permissions":sorted({p.code for p in u.permissions}|{p.code for r in u.roles for p in r.permissions}),
 "assigned_printers":[a.printer_id for a in u.printer_assignments],"created_at":u.created_at.isoformat(),
 "last_login_at":u.last_login_at.isoformat() if u.last_login_at else None}
@bp.get("")
def listing():
 actor,error=admin()
 if error:return error
 page=max(request.args.get("page",1,type=int),1);size=min(max(request.args.get("per_page",25,type=int),1),100)
 q=User.query.filter(User.deleted_at.is_(None));term=request.args.get("q","").strip()
 if term:
  like=f"%{term}%";q=q.filter(or_(User.username.ilike(like),User.email.ilike(like),User.full_name.ilike(like),User.department.ilike(like)))
 status=request.args.get("status")
 if status=="active":q=q.filter_by(is_active=True)
 elif status=="disabled":q=q.filter_by(is_active=False)
 total=q.count();rows=q.order_by(User.full_name).offset((page-1)*size).limit(size).all()
 return jsonify({"data":[pack(u) for u in rows],"pagination":{"page":page,"per_page":size,"total":total,"pages":(total+size-1)//size}})
@bp.get("/permissions")
def list_permissions():
 actor,error=admin()
 if error:return error
 for code,desc in PERMISSIONS:
  if not Permission.query.filter_by(code=code).first():db.session.add(Permission(code=code,description=desc))
 db.session.commit()
 return jsonify({"data":[{"code":p.code,"description":p.description} for p in Permission.query.order_by(Permission.code).all()]})
@bp.post("")
def create():
 actor,error=admin()
 if error:return error
 d=request.get_json(silent=True) or {};username=str(d.get("username") or "").strip();email=str(d.get("email") or "").strip().lower();name=str(d.get("full_name") or "").strip()
 if not username or not name or "@" not in email:return jsonify({"error":{"code":"validation_error","message":"username, full_name and valid email required"}}),422
 if User.query.filter(or_(User.username==username,User.email==email)).first():return jsonify({"error":{"code":"conflict","message":"Username or email already exists"}}),409
 role=Role.query.filter_by(name="USER").first()
 if not role:role=Role(name="USER");db.session.add(role)
 u=User(username=username,email=email,full_name=name,password_hash=hasher.hash(secrets.token_urlsafe(32)),is_active=False,department=d.get("department"),slack_username=d.get("slack_username"))
 u.roles.append(role);db.session.add(u);db.session.flush();audit(actor,"user.created","user",u.id);db.session.commit()
 return jsonify({"data":pack(u)}),201
@bp.post("/<int:user_id>/invite")
def invite(user_id):
 actor,error=admin()
 if error:return error
 u=db.session.get(User,user_id)
 if not u or u.deleted_at:return jsonify({"error":{"code":"not_found","message":"User not found"}}),404
 token=secrets.token_urlsafe(32);row=InvitationToken(user_id=u.id,token_hash=hashlib.sha256(token.encode()).hexdigest(),expires_at=datetime.now(timezone.utc)+timedelta(hours=72))
 db.session.add(row);audit(actor,"user.invitation_created","user",u.id);db.session.commit()
 return jsonify({"data":{"token":token,"expires_at":row.expires_at.isoformat(),"accept_endpoint":"/api/v1/auth/invitations/accept"}}),201
@bp.put("/<int:user_id>")
def update(user_id):
 actor,error=admin()
 if error:return error
 u=db.session.get(User,user_id)
 if not u or u.deleted_at:return jsonify({"error":{"code":"not_found","message":"User not found"}}),404
 d=request.get_json(silent=True) or {}
 for f in ("full_name","department","slack_username"):
  if f in d:setattr(u,f,d[f])
 if "permissions" in d:
  if not isinstance(d["permissions"],list):return jsonify({"error":{"code":"validation_error","message":"permissions must be an array"}}),422
  rows=Permission.query.filter(Permission.code.in_(d["permissions"])).all()
  if len(rows)!=len(set(d["permissions"])):return jsonify({"error":{"code":"validation_error","message":"Unknown permission code"}}),422
  u.permissions=rows
 if "role" in d:
  role=Role.query.filter_by(name=str(d["role"]).upper()).first()
  if not role:return jsonify({"error":{"code":"validation_error","message":"Unknown role"}}),422
  u.roles=[role]
 audit(actor,"user.updated","user",u.id,{"fields":list(d.keys())});db.session.commit()
 return jsonify({"data":pack(u)})
@bp.post("/<int:user_id>/status")
def status(user_id):
 actor,error=admin()
 if error:return error
 u=db.session.get(User,user_id);d=request.get_json(silent=True) or {}
 if not u or u.deleted_at:return jsonify({"error":{"code":"not_found","message":"User not found"}}),404
 if u.id==actor.id and d.get("is_active") is False:return jsonify({"error":{"code":"conflict","message":"Cannot disable your own account"}}),409
 u.is_active=bool(d.get("is_active"));audit(actor,"user.status_changed","user",u.id,{"is_active":u.is_active});db.session.commit()
 return jsonify({"data":pack(u)})
@bp.put("/<int:user_id>/printers/<int:printer_id>")
def assign(user_id,printer_id):
 actor,error=admin()
 if error:return error
 u=db.session.get(User,user_id);p=db.session.get(Printer,printer_id)
 if not u or not p:return jsonify({"error":{"code":"not_found","message":"User or printer not found"}}),404
 if not PrinterAssignment.query.filter_by(user_id=user_id,printer_id=printer_id).first():db.session.add(PrinterAssignment(user_id=user_id,printer_id=printer_id,assigned_by=actor.id))
 audit(actor,"printer.assigned","user",u.id,{"printer_id":printer_id});db.session.commit()
 return jsonify({"data":pack(u)})
@bp.delete("/<int:user_id>/printers/<int:printer_id>")
def unassign(user_id,printer_id):
 actor,error=admin()
 if error:return error
 u=db.session.get(User,user_id)
 if not u:return jsonify({"error":{"code":"not_found","message":"User not found"}}),404
 row=PrinterAssignment.query.filter_by(user_id=user_id,printer_id=printer_id).first()
 if row:db.session.delete(row)
 audit(actor,"printer.unassigned","user",u.id,{"printer_id":printer_id});db.session.commit()
 return jsonify({"data":pack(u)})


@bp.delete("/<int:user_id>")
def soft_delete(user_id):
    actor,error=admin()
    if error:return error
    u=db.session.get(User,user_id)
    if not u or u.deleted_at:return jsonify({"error":{"code":"not_found","message":"User not found"}}),404
    if u.id==actor.id:return jsonify({"error":{"code":"conflict","message":"Cannot delete your own account"}}),409
    u.is_active=False;u.deleted_at=datetime.now(timezone.utc)
    InvitationToken.query.filter_by(user_id=u.id,used_at=None,revoked_at=None).update({"revoked_at":datetime.now(timezone.utc)})
    audit(actor,"user.soft_deleted","user",u.id);db.session.commit()
    return "",204

@bp.post("/<int:user_id>/reset-2fa")
def reset_2fa(user_id):
    actor,error=admin()
    if error:return error
    u=db.session.get(User,user_id)
    if not u or u.deleted_at:return jsonify({"error":{"code":"not_found","message":"User not found"}}),404
    from ..models import RecoveryCode
    u.totp_enabled=False;u.totp_secret_encrypted=None
    RecoveryCode.query.filter_by(user_id=u.id).delete()
    audit(actor,"user.2fa_reset","user",u.id);db.session.commit()
    return jsonify({"data":{"user_id":u.id,"totp_enabled":False,"recovery_codes_invalidated":True}})

@bp.delete("/<int:user_id>/invitations")
def revoke_invitations(user_id):
    actor,error=admin()
    if error:return error
    u=db.session.get(User,user_id)
    if not u:return jsonify({"error":{"code":"not_found","message":"User not found"}}),404
    now=datetime.now(timezone.utc)
    count=InvitationToken.query.filter_by(user_id=u.id,used_at=None,revoked_at=None).update({"revoked_at":now})
    audit(actor,"user.invitations_revoked","user",u.id,{"count":count});db.session.commit()
    return jsonify({"data":{"revoked":count}})
