"""Scheduled stock threshold evaluator; run independently of Flask web workers."""
import logging,signal,threading
from datetime import datetime,timezone
from sqlalchemy import func,text
from . import create_app
from .extensions import db
from .models import Cartridge,WarehouseThreshold,WarehouseAlert,User
from .services.notification_service import enqueue
logging.basicConfig(level=logging.INFO,format="%(asctime)s %(levelname)s %(message)s")
log=logging.getLogger("printmanager.inventory")
stop=threading.Event()
def halt(signum,frame):stop.set()
def check_inventory():
 for rule in WarehouseThreshold.query.all():
  stock= db.session.query(func.count(Cartridge.id)).filter_by(model=rule.cartridge_model,color=rule.color,status="available").scalar() or 0
  key=rule.cartridge_model+":"+rule.color
  alert=WarehouseAlert.query.filter_by(alert_key=key).first()
  if stock<rule.minimum_stock:
   reopened=not alert or alert.status=="resolved"
   if not alert:
    alert=WarehouseAlert(alert_key=key,cartridge_model=rule.cartridge_model,color=rule.color,available_stock=stock,status="open")
    db.session.add(alert);db.session.flush()
   else:
    alert.available_stock=stock;alert.status="open";alert.resolved_at=None
   if reopened:
    recipients=[u.id for u in User.query.filter_by(is_active=True).all() if any(r.name.upper() in {"ADMIN","ADMINISTRATOR"} for r in u.roles) or any(p.code=="warehouse.manage" for p in u.permissions)]
    enqueue(recipients,"Warehouse stock below threshold",f"{rule.cartridge_model} {rule.color}: {stock} available; minimum is {rule.minimum_stock}.","critical" if stock==0 else "warning","warehouse_alert",alert.id,"warehouse:"+key+":"+str(alert.id)+":"+str(int(datetime.now(timezone.utc).timestamp())))
  elif alert and alert.status=="open":
   alert.available_stock=stock;alert.status="resolved";alert.resolved_at=datetime.now(timezone.utc)
 db.session.commit()
def main():
 signal.signal(signal.SIGINT,halt)
 if hasattr(signal,"SIGTERM"):signal.signal(signal.SIGTERM,halt)
 app=create_app()
 with app.app_context():
  connection=db.engine.connect()
  try:
   if connection.execute(text("SELECT GET_LOCK('printmanager_inventory_worker',0)")).scalar()!=1:raise RuntimeError("Another inventory worker already holds the database lock")
   log.info("Inventory worker started")
   while not stop.is_set():
    try:check_inventory()
    except Exception:db.session.rollback();log.exception("Inventory threshold cycle failed")
    stop.wait(3600)
  finally:
   try:connection.execute(text("SELECT RELEASE_LOCK('printmanager_inventory_worker')"))
   except Exception:pass
   connection.close();db.session.remove();log.info("Inventory worker stopped")
if __name__=="__main__":main()
