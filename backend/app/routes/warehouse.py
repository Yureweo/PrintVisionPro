"""Warehouse thresholds and open inventory alert administration."""
from flask import Blueprint,jsonify,request
from sqlalchemy import func
from ..extensions import db
from ..models import Cartridge,WarehouseThreshold,WarehouseAlert,ActivityLog
from ..security import current_user,is_admin
bp=Blueprint("warehouse",__name__)
def admin():
 u=current_user()
 if not u:return (jsonify({"error":{"code":"AUTHENTICATION_REQUIRED","message":"Sign in required"}}),401)
 if not is_admin(u):return (jsonify({"error":{"code":"FORBIDDEN","message":"Administrator access required"}}),403)
 return None
@bp.get("/thresholds")
def thresholds():
 e=admin()
 if e:return e
 rows=WarehouseThreshold.query.order_by(WarehouseThreshold.cartridge_model,WarehouseThreshold.color).all()
 return jsonify({"data":[{"id":x.id,"model":x.cartridge_model,"color":x.color,"minimum_stock":x.minimum_stock,"compatible_printer_models":x.compatible_printer_models or [],"refill_deadline_days":x.refill_deadline_days} for x in rows]})
@bp.put("/thresholds")
def save_threshold():
 e=admin()
 if e:return e
 d=request.get_json(silent=True) or {}
 model=str(d.get("model") or "").strip();color=str(d.get("color") or "").lower()
 if not model or color not in {"black","cyan","magenta","yellow"}:return jsonify({"error":{"code":"validation_error","message":"model and valid color required"}}),422
 try:minimum=int(d.get("minimum_stock",0));deadline=int(d.get("refill_deadline_days",14))
 except (TypeError,ValueError):return jsonify({"error":{"code":"validation_error","message":"Stock threshold and refill deadline must be integers"}}),422
 if minimum<0 or deadline<1 or deadline>365:return jsonify({"error":{"code":"validation_error","message":"minimum_stock must be >=0 and deadline 1..365"}}),422
 x=WarehouseThreshold.query.filter_by(cartridge_model=model,color=color).first()
 if not x:x=WarehouseThreshold(cartridge_model=model,color=color);db.session.add(x)
 x.minimum_stock=minimum;x.refill_deadline_days=deadline;x.compatible_printer_models=d.get("compatible_printer_models") or []
 actor=current_user();db.session.add(ActivityLog(user_id=actor.id,action="warehouse.threshold_changed",entity_type="warehouse_threshold",entity_id=str(x.id),details={"model":model,"color":color,"minimum_stock":minimum}))
 db.session.commit()
 return jsonify({"data":{"model":model,"color":color,"minimum_stock":minimum,"refill_deadline_days":deadline}})
@bp.get("/alerts")
def alerts():
 e=admin()
 if e:return e
 rows=WarehouseAlert.query.order_by(WarehouseAlert.created_at.desc()).limit(200).all()
 return jsonify({"data":[{"id":x.id,"model":x.cartridge_model,"color":x.color,"available_stock":x.available_stock,"status":x.status,"created_at":x.created_at.isoformat(),"resolved_at":x.resolved_at.isoformat() if x.resolved_at else None} for x in rows]})
