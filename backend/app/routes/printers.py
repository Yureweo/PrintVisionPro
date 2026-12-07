from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from sqlalchemy import or_

from ..extensions import db
from ..models import ActivityLog, Cartridge, Maintenance, Printer

bp = Blueprint("printers", __name__)
STATUSES = {"online", "offline", "warning", "critical", "unknown"}
FIELDS = {"name", "manufacturer", "model", "serial_number", "ip_address", "mac_address", "hostname", "location", "department"}


def pack(printer):
    return {
        "id": printer.id, "name": printer.name, "manufacturer": printer.manufacturer,
        "model": printer.model, "serial_number": printer.serial_number,
        "ip_address": printer.ip_address, "mac_address": printer.mac_address,
        "hostname": printer.hostname, "location": printer.location,
        "department": printer.department, "status": printer.status,
        "firmware_version": printer.firmware_version,
        "last_communication": printer.last_communication.isoformat() if printer.last_communication else None,
        "is_active": printer.is_active,
    }


def _audit(action, printer, details=None):
    db.session.add(ActivityLog(action=action, entity_type="printer", entity_id=str(printer.id), details=details or {}))


def _get_printer(printer_id):
    return Printer.query.filter_by(id=printer_id).filter(Printer.deleted_at.is_(None)).first()


@bp.get("")
def listing():
    page = max(request.args.get("page", 1, type=int), 1)
    size = min(max(request.args.get("per_page", 20, type=int), 1), 100)
    query = Printer.query.filter_by(is_active=True).filter(Printer.deleted_at.is_(None))
    from ..security import current_user, is_admin
    actor = current_user()
    if actor and not is_admin(actor):
        from ..models import PrinterAssignment
        assigned = db.session.query(PrinterAssignment.printer_id).filter_by(user_id=actor.id)
        query = query.filter(Printer.id.in_(assigned))
    term = request.args.get("q", "").strip()
    if term:
        like = f"%{term}%"
        query = query.filter(or_(Printer.name.ilike(like), Printer.model.ilike(like),
                                 Printer.manufacturer.ilike(like), Printer.ip_address.ilike(like),
                                 Printer.serial_number.ilike(like), Printer.location.ilike(like),
                                 Printer.department.ilike(like)))
    for field in ("status", "manufacturer", "model", "location", "department"):
        value = request.args.get(field)
        if value:
            query = query.filter(getattr(Printer, field) == value)
    allowed_sort = {"name", "manufacturer", "model", "location", "status", "created_at"}
    sort = request.args.get("sort", "name")
    if sort not in allowed_sort:
        return jsonify({"error": {"code": "validation_error", "message": "Invalid sort field"}}), 422
    if request.args.get("direction", "asc") == "desc":
        query = query.order_by(getattr(Printer, sort).desc())
    else:
        query = query.order_by(getattr(Printer, sort).asc())
    total = query.count()
    rows = query.offset((page - 1) * size).limit(size).all()
    return jsonify({"data": [pack(row) for row in rows],
                    "pagination": {"page": page, "per_page": size, "total": total,
                                   "pages": (total + size - 1) // size}})


@bp.post("")
def create():
    data = request.get_json(silent=True) or {}
    if not str(data.get("name", "")).strip() or not str(data.get("model", "")).strip():
        return jsonify({"error": {"code": "validation_error", "message": "name and model are required"}}), 422
    values = {key: data.get(key) for key in FIELDS if key in data}
    values["name"] = str(values["name"]).strip()
    values["model"] = str(values["model"]).strip()
    values["manufacturer"] = str(values.get("manufacturer") or "Unknown").strip()
    printer = Printer(**values)
    try:
        db.session.add(printer)
        db.session.flush()
        _audit("printer.created", printer)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"error": {"code": "conflict", "message": "A unique printer field conflicts with an existing record"}}), 409
    return jsonify({"data": pack(printer)}), 201


@bp.get("/<int:printer_id>")
def detail(printer_id):
    printer = _get_printer(printer_id)
    if not printer:
        return jsonify({"error": {"code": "not_found", "message": "Printer not found"}}), 404
    return jsonify({"data": pack(printer)})


@bp.put("/<int:printer_id>")
def update(printer_id):
    printer = _get_printer(printer_id)
    if not printer:
        return jsonify({"error": {"code": "not_found", "message": "Printer not found"}}), 404
    data = request.get_json(silent=True) or {}
    if "name" in data and not str(data["name"]).strip():
        return jsonify({"error": {"code": "validation_error", "message": "name cannot be empty"}}), 422
    for key in FIELDS:
        if key in data:
            setattr(printer, key, str(data[key]).strip() if data[key] is not None else None)
    try:
        _audit("printer.updated", printer, {"fields": sorted(set(data) & FIELDS)})
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"error": {"code": "conflict", "message": "A unique printer field conflicts with an existing record"}}), 409
    return jsonify({"data": pack(printer)})


@bp.delete("/<int:printer_id>")
def deactivate(printer_id):
    printer = _get_printer(printer_id)
    if not printer:
        return jsonify({"error": {"code": "not_found", "message": "Printer not found"}}), 404
    if Cartridge.query.filter_by(printer_id=printer.id).first():
        return jsonify({"error": {"code": "conflict", "message": "Remove installed cartridges before deactivating this printer"}}), 409
    printer.is_active = False
    printer.deleted_at = datetime.now(timezone.utc)
    _audit("printer.deactivated", printer)
    db.session.commit()
    return "", 204


@bp.get("/<int:printer_id>/status")
def status(printer_id):
    printer = _get_printer(printer_id)
    if not printer:
        return jsonify({"error": {"code": "not_found", "message": "Printer not found"}}), 404
    return jsonify({"data": {"status": printer.status, "last_communication": printer.last_communication.isoformat() if printer.last_communication else None,
                             "monitoring": "not_configured", "telemetry_available": False}})


@bp.get("/<int:printer_id>/history")
def history(printer_id):
    printer = _get_printer(printer_id)
    if not printer:
        return jsonify({"error": {"code": "not_found", "message": "Printer not found"}}), 404
    rows = Maintenance.query.filter_by(printer_id=printer.id).order_by(Maintenance.created_at.desc()).all()
    return jsonify({"data": [{"id": x.id, "title": x.title, "description": x.description,
                              "status": x.status, "created_at": x.created_at.isoformat()} for x in rows]})


@bp.get("/<int:printer_id>/consumables")
def consumables(printer_id):
    printer = _get_printer(printer_id)
    if not printer:
        return jsonify({"error": {"code": "not_found", "message": "Printer not found"}}), 404
    return jsonify({"data": [{"id": c.id, "serial_number": c.serial_number, "model": c.model,
                              "color": c.color, "status": c.status}
                             for c in Cartridge.query.filter_by(printer_id=printer.id).all()]})
