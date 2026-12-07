"""Persistent non-secret application settings and safe integration metadata."""
import os
from flask import Blueprint,jsonify,request,current_app
from ..extensions import db
from ..models import SystemSetting,ActivityLog
from ..security import current_user,is_admin
bp=Blueprint("settings",__name__)
ALLOWED={"company_name","timezone","language","date_format","monitoring_interval_seconds","connectivity_interval_seconds","snmp_timeout_seconds","monitoring_retry_count","monitoring_concurrency","approved_network_ranges","default_inventory_threshold","refill_deadline_days","maximum_refill_count","session_lifetime_seconds","login_lockout_attempts"}
def admin():
 u=current_user()
 if not u:return None,(jsonify({"error":{"code":"AUTHENTICATION_REQUIRED","message":"Sign in required"}}),401)
 if not is_admin(u):return None,(jsonify({"error":{"code":"FORBIDDEN","message":"Administrator access required"}}),403)
 return u,None
@bp.get("")
def get_settings():
 u,e=admin()
 if e:return e
 values={x.key:x.value_json for x in SystemSetting.query.all()}
 return jsonify({"data":{"values":values,"integrations":{"smtp":{"configured":bool(os.getenv("SMTP_HOST") and os.getenv("SMTP_FROM")),"enabled":bool(os.getenv("SMTP_HOST"))},"slack":{"configured":bool(os.getenv("SLACK_BOT_TOKEN") and os.getenv("SLACK_CHANNEL")),"enabled":bool(os.getenv("SLACK_BOT_TOKEN") and os.getenv("SLACK_CHANNEL"))}},"security":{"mandatory_admin_2fa":True,"session_lifetime_seconds":current_app.config.get("PERMANENT_SESSION_LIFETIME",1800)}}})
@bp.put("")
def update_settings():
 u,e=admin()
 if e:return e
 d=request.get_json(silent=True) or {}
 if not isinstance(d,dict) or set(d)-ALLOWED:return jsonify({"error":{"code":"validation_error","message":"Unknown or invalid setting key"}}),422
 for key,value in d.items():
  if key.endswith("_seconds") or key in {"minimum_stock","default_inventory_threshold","refill_deadline_days","maximum_refill_count","monitoring_retry_count","monitoring_concurrency","snmp_timeout_seconds","login_lockout_attempts"}:
   try:value=int(value)
   except (TypeError,ValueError):return jsonify({"error":{"code":"validation_error","message":key+" must be an integer"}}),422
   if value<0:return jsonify({"error":{"code":"validation_error","message":key+" cannot be negative"}}),422
  row=SystemSetting.query.filter_by(key=key).first()
  if not row:row=SystemSetting(key=key,value_json=value,updated_by=u.id);db.session.add(row)
  row.value_json=value;row.updated_by=u.id
 db.session.add(ActivityLog(user_id=u.id,action="settings.updated",entity_type="system_setting",entity_id="global",details={"keys":sorted(d.keys())}))
 db.session.commit()
 return get_settings()
