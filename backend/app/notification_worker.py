"""Standalone persistent notification delivery worker."""
import logging,signal,threading,time
from sqlalchemy import text
from . import create_app
from .extensions import db
from .services.notification_service import dispatch_due
logging.basicConfig(level=logging.INFO,format="%(asctime)s %(levelname)s %(message)s")
log=logging.getLogger("printmanager.notifications")
stop=threading.Event()
def halt(signum,frame):stop.set()
def main():
 signal.signal(signal.SIGINT,halt)
 if hasattr(signal,"SIGTERM"):signal.signal(signal.SIGTERM,halt)
 app=create_app()
 with app.app_context():
  connection=db.engine.connect()
  try:
   if connection.execute(text("SELECT GET_LOCK('printmanager_notification_worker',0)")).scalar()!=1:
    raise RuntimeError("Another notification worker already holds the database lock")
   log.info("Notification worker started")
   while not stop.is_set():
    try:count=dispatch_due(50)
    except Exception:db.session.rollback();log.exception("Notification dispatch cycle failed");count=0
    if count:log.info("Processed notification deliveries: %s",count)
    stop.wait(5)
  finally:
   try:connection.execute(text("SELECT RELEASE_LOCK('printmanager_notification_worker')"))
   except Exception:pass
   connection.close();db.session.remove();log.info("Notification worker stopped")
if __name__=="__main__":main()
