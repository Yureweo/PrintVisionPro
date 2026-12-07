"""Run as a separate process: python -m app.worker (from backend directory)."""
import logging
import signal
import threading
import time
from datetime import datetime, timezone
from sqlalchemy import text
from . import create_app
from .extensions import db
from .models import Printer, PrinterMonitoringConfig, PrinterStatusHistory
from .services.snmp_service import collect, validate_target

logging.basicConfig(level=logging.INFO,format="%(asctime)s %(levelname)s %(message)s")
log=logging.getLogger("printmanager.monitor")
stop=threading.Event()

def _shutdown(signum,frame):
    stop.set()

def poll_once():
    configs=PrinterMonitoringConfig.query.filter_by(enabled=True).all()
    for cfg in configs:
        if stop.is_set():break
        printer=db.session.get(Printer,cfg.printer_id)
        old_status=printer.status if printer else None
        if not printer or not printer.is_active or not printer.ip_address:continue
        now=datetime.now(timezone.utc)
        try:
            validate_target(printer.ip_address)
            if cfg.protocol=="ipp":
                raise NotImplementedError("IPP transport is not enabled; SNMPv3/SNMPv2c only")
            metrics=collect(cfg,printer)
            status="online"
            device_status=metrics.get("device_status")
            if device_status in {"unknown","other"}:status="warning"
            printer.status=status;printer.last_communication=now
            db.session.add(PrinterStatusHistory(printer_id=printer.id,status=status,metrics=metrics,collected_at=now))
            if old_status != status:
                from .models import PrinterAssignment
                from .services.notification_service import enqueue
                recipients=[x[0] for x in db.session.query(PrinterAssignment.user_id).filter_by(printer_id=printer.id).all()]
                if recipients:
                    title="Printer recovered" if status=="online" else "Printer unavailable"
                    detail="Printer " + printer.name + " changed status to " + status + "."
                    enqueue(recipients,title,detail,"warning" if status!="online" else "info","printer",printer.id,"printer:"+str(printer.id)+":"+status+":"+str(int(now.timestamp())))

        except Exception as exc:
            # Never include device credentials or raw protocol payloads in logs.
            reason="destination_policy" if isinstance(exc,ValueError) else ("timeout" if isinstance(exc,TimeoutError) else "monitoring_error")
            printer.status="offline" if reason=="timeout" else "warning"
            safe_message={"destination_policy":"Destination rejected by administrator network policy","timeout":"SNMP device timed out","monitoring_error":"SNMP monitoring request failed"}[reason]
            db.session.add(PrinterStatusHistory(printer_id=printer.id,status=printer.status,metrics={"availability":"unavailable"},error_code=reason,error_description=safe_message,collected_at=now))
            if old_status != printer.status:
                from .models import PrinterAssignment
                from .services.notification_service import enqueue
                recipients=[x[0] for x in db.session.query(PrinterAssignment.user_id).filter_by(printer_id=printer.id).all()]
                if recipients:
                    enqueue(recipients,"Printer monitoring alert","Printer " + printer.name + " is currently " + printer.status + ".","critical" if printer.status=="offline" else "warning","printer",printer.id,"printer:"+str(printer.id)+":"+printer.status+":"+str(int(now.timestamp())))

            log.warning("Monitoring failed for printer_id=%s reason=%s",printer.id,reason)
        db.session.commit()

def main():
    signal.signal(signal.SIGINT,_shutdown)
    if hasattr(signal,"SIGTERM"):signal.signal(signal.SIGTERM,_shutdown)
    app=create_app()
    with app.app_context():
        # MySQL advisory lock prevents a second worker instance from polling in parallel.
        connection=db.engine.connect()
        try:
            acquired=connection.execute(text("SELECT GET_LOCK('printmanager_monitor_worker', 0)")).scalar()
            if acquired!=1:raise RuntimeError("Another monitoring worker already holds the database lock")
            log.info("Monitoring worker started")
            while not stop.is_set():
                started=time.monotonic()
                poll_once()
                interval=max(30,int(app.config.get("MONITORING_INTERVAL_SECONDS",180)))
                stop.wait(max(1,interval-(time.monotonic()-started)))
        finally:
            try:connection.execute(text("SELECT RELEASE_LOCK('printmanager_monitor_worker')"))
            except Exception:pass
            connection.close()
            db.session.remove()
            log.info("Monitoring worker stopped")

if __name__=="__main__":main()
