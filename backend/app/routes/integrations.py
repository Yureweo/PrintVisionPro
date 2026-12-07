"""Administrator integration diagnostics; secrets are never returned."""
from types import SimpleNamespace
import os
from flask import Blueprint,jsonify,request
from ..security import current_user,is_admin
from ..services.notification_service import send_email,send_slack
bp=Blueprint("integrations",__name__)
def admin():
 u=current_user()
 if not u:return None,(jsonify({"error":{"code":"AUTHENTICATION_REQUIRED","message":"Sign in required"}}),401)
 if not is_admin(u):return None,(jsonify({"error":{"code":"FORBIDDEN","message":"Administrator access required"}}),403)
 return u,None
@bp.get("")
def status():
 u,error=admin()
 if error:return error
 return jsonify({"data":{
  "smtp":{"configured":bool(os.getenv("SMTP_HOST") and os.getenv("SMTP_FROM")),"enabled":bool(os.getenv("SMTP_HOST")),"last_test_status":"not_recorded"},
  "slack":{"configured":bool(os.getenv("SLACK_BOT_TOKEN") and os.getenv("SLACK_CHANNEL")),"enabled":bool(os.getenv("SLACK_BOT_TOKEN") and os.getenv("SLACK_CHANNEL")),"last_test_status":"not_recorded"}}})
@bp.post("/smtp/test")
def smtp_test():
 u,error=admin()
 if error:return error
 if not os.getenv("SMTP_HOST"):return jsonify({"error":{"code":"not_configured","message":"SMTP_HOST is not configured on the server"}}),409
 n=SimpleNamespace(title="PRINTMANAGER SMTP test",message="SMTP accepted a PRINTMANAGER integration test message.",severity="info")
 try:send_email(u,n)
 except Exception as exc:return jsonify({"data":{"accepted":False,"error_type":type(exc).__name__}})
 return jsonify({"data":{"accepted":True,"recipient":u.email,"message":"SMTP server accepted the message"}})
@bp.post("/slack/test")
def slack_test():
 u,error=admin()
 if error:return error
 if not os.getenv("SLACK_BOT_TOKEN") or not os.getenv("SLACK_CHANNEL"):return jsonify({"error":{"code":"not_configured","message":"SLACK_BOT_TOKEN and SLACK_CHANNEL must be configured on the server"}}),409
 n=SimpleNamespace(title="PRINTMANAGER integration test",message="Slack API test message.",severity="info")
 try:send_slack(u,n)
 except Exception as exc:return jsonify({"data":{"accepted":False,"error_type":type(exc).__name__}})
 return jsonify({"data":{"accepted":True,"message":"Slack API confirmed the message"}})
