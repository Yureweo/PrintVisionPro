"""Administrator-managed printer monitoring configuration and telemetry history."""
import os
from datetime import datetime,timezone
from cryptography.fernet import Fernet
from flask import Blueprint,jsonify,request,current_app
from ..extensions import db
from ..models import ActivityLog,Printer,PrinterMonitoringConfig,PrinterStatusHistory
from ..security import current_user,is_admin
from ..services.snmp_service import validate_target

bp=Blueprint("monitoring",__name__)
def denied():
 u=current_user()
 if not u:return (jsonify({"error":{"code":"AUTHENTICATION_REQUIRED","message":"Sign in required"}}),401)
 if not is_admin(u):return (jsonify({"error":{"code":"FORBIDDEN","message":"Administrator access required"}}),403)
 return None
def encrypt(value):
 key=current_app.config["TOTP_ENCRYPTION_KEY"]
 return Fernet(key.encode() if isinstance(key,str) else key).encrypt(value.encode()).decode()
@bp.get("/<int:printer_id>/monitoring")
def get_config(printer_id):
 error=denied()
 if error:return error
 p=db.session.get(Printer,printer_id)
 if not p:return jsonify({"error":{"code":"not_found","message":"Printer not found"}}),404
 c=PrinterMonitoringConfig.query.filter_by(printer_id=p.id).first()
 if not c:return jsonify({"data":{"configured":False,"enabled":False}})
 return jsonify({"data":{"configured":True,"enabled":c.enabled,"protocol":c.protocol,"port":c.port,
 "username":c.username,"timeout_seconds":c.timeout_seconds,"secret_configured":bool(c.auth_key_encrypted or c.community_encrypted),
 "last_status":p.status,"last_communication":p.last_communication.isoformat() if p.last_communication else None}})
@bp.put("/<int:printer_id>/monitoring")
def put_config(printer_id):
 error=denied()
 if error:return error
 p=db.session.get(Printer,printer_id)
 if not p:return jsonify({"error":{"code":"not_found","message":"Printer not found"}}),404
 d=request.get_json(silent=True) or {};protocol=d.get("protocol","snmpv3")
 if protocol not in {"snmpv3","snmpv2c"}:return jsonify({"error":{"code":"unsupported_protocol","message":"Only SNMPv3 and explicitly enabled SNMPv2c are currently supported"}}),422
 try:validate_target(p.ip_address or "")
 except ValueError as exc:return jsonify({"error":{"code":"network_policy","message":str(exc)}}),422
 if protocol=="snmpv2c" and os.getenv("ALLOW_SNMP_V2C","false").lower()!="true":
  return jsonify({"error":{"code":"protocol_disabled","message":"SNMPv2c is disabled by server policy"}}),403
 c=PrinterMonitoringConfig.query.filter_by(printer_id=p.id).first()
 if not c:c=PrinterMonitoringConfig(printer_id=p.id);db.session.add(c)
 try:
  port=int(d.get("port",161));timeout_seconds=int(d.get("timeout_seconds",3))
  if not 1<=port<=65535:raise ValueError()
 except (TypeError,ValueError):return jsonify({"error":{"code":"validation_error","message":"port must be 1..65535 and timeout_seconds must be an integer"}}),422
 c.protocol=protocol;c.port=port;c.timeout_seconds=min(max(timeout_seconds,1),10)
 c.enabled=bool(d.get("enabled",True))
 if protocol=="snmpv3":
  username=str(d.get("username") or "").strip();auth_key=str(d.get("auth_key") or "")
  if not username or (not auth_key and not c.auth_key_encrypted):
   return jsonify({"error":{"code":"validation_error","message":"SNMPv3 username and authentication key are required"}}),422
  c.username=username;c.auth_protocol=str(d.get("auth_protocol") or "SHA").upper()
  c.privacy_protocol=str(d.get("privacy_protocol") or "AES").upper()
  if c.auth_protocol not in {"SHA","SHA256"} or c.privacy_protocol not in {"AES","DES"}:
   return jsonify({"error":{"code":"validation_error","message":"Unsupported SNMPv3 security algorithm"}}),422
  if auth_key:c.auth_key_encrypted=encrypt(auth_key)
  privacy_key=str(d.get("privacy_key") or "")
  if privacy_key:c.privacy_key_encrypted=encrypt(privacy_key)
 else:
  community=str(d.get("community") or "")
  if not community and not c.community_encrypted:return jsonify({"error":{"code":"validation_error","message":"SNMPv2c community is required"}}),422
  if community:c.community_encrypted=encrypt(community)
 db.session.add(ActivityLog(user_id=current_user().id,action="monitoring.configuration_changed",entity_type="printer",entity_id=str(p.id),details={"protocol":protocol,"enabled":c.enabled}))
 db.session.commit()
 return jsonify({"data":{"configured":True,"enabled":c.enabled,"protocol":c.protocol,"secret_configured":True}})
@bp.get("/<int:printer_id>/monitoring/history")
def history(printer_id):
 error=denied()
 if error:return error
 p=db.session.get(Printer,printer_id)
 if not p:return jsonify({"error":{"code":"not_found","message":"Printer not found"}}),404
 page=max(request.args.get("page",1,type=int),1);size=min(max(request.args.get("per_page",50,type=int),1),200)
 q=PrinterStatusHistory.query.filter_by(printer_id=p.id).order_by(PrinterStatusHistory.collected_at.desc())
 total=q.count();rows=q.offset((page-1)*size).limit(size).all()
 return jsonify({"data":[{"id":x.id,"status":x.status,"metrics":x.metrics,"error_code":x.error_code,"error_description":x.error_description,"collected_at":x.collected_at.isoformat()} for x in rows],"pagination":{"page":page,"per_page":size,"total":total}})
