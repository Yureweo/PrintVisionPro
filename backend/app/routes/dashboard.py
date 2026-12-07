from flask import Blueprint, jsonify, current_app
from sqlalchemy import func

from ..extensions import db
from ..models import Cartridge, Maintenance, Printer

bp = Blueprint("dashboard", __name__)


def _stats():
    printer_counts = {
        status: db.session.query(func.count(Printer.id))
        .filter_by(status=status, is_active=True)
        .filter(Printer.deleted_at.is_(None))
        .scalar()
        for status in ("online", "offline", "warning", "critical", "unknown")
    }
    cartridge_counts = {
        status: db.session.query(func.count(Cartridge.id)).filter_by(status=status).scalar()
        for status in ("available", "installed", "sent_for_refill", "returned_from_refill", "depleted", "retired")
    }
    return printer_counts, cartridge_counts


@bp.get("/overview")
def overview():
    printers, cartridges = _stats()
    return jsonify({"data": {
        "printers": printers,
        "cartridges": cartridges,
        "at_refill_limit": Cartridge.query.filter(Cartridge.refill_count >= 8).count(),
        "demo_mode": current_app.config.get("DEMO_MODE", False),
        "monitoring": "not_configured",
    }})


@bp.get("/printer-statistics")
def printer_statistics():
    printers, _ = _stats()
    return jsonify({"data": {"total": sum(printers.values()), **printers}})


@bp.get("/cartridge-statistics")
def cartridge_statistics():
    _, cartridges = _stats()
    return jsonify({"data": {"total": sum(cartridges.values()), **cartridges, "at_refill_limit": Cartridge.query.filter(Cartridge.refill_count >= 8).count()}})


@bp.get("/warehouse")
def warehouse():
    _, cartridges = _stats()
    by_model = db.session.query(Cartridge.model, func.count(Cartridge.id)).filter_by(status="available").group_by(Cartridge.model).all()
    by_color = db.session.query(Cartridge.color, func.count(Cartridge.id)).filter_by(status="available").group_by(Cartridge.color).all()
    return jsonify({"data": {
        "counts": cartridges,
        "by_model": [{"model": model, "quantity": quantity} for model, quantity in by_model],
        "by_color": [{"color": color, "quantity": quantity} for color, quantity in by_color],
        "thresholds": "not_configured",
    }})


@bp.get("/maintenance")
def recent_maintenance():
    rows = Maintenance.query.order_by(Maintenance.created_at.desc()).limit(10).all()
    return jsonify({"data": [{
        "id": row.id, "printer_id": row.printer_id, "title": row.title,
        "status": row.status, "created_at": row.created_at.isoformat()
    } for row in rows]})
