from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from sqlalchemy import or_, select

from ..extensions import db
from ..models import ActivityLog, Cartridge, CartridgeHistory, Printer

bp = Blueprint("cartridges", __name__)
COLORS = {"black", "cyan", "magenta", "yellow"}
EDITABLE = {"manufacturer", "model", "color", "location", "notes", "compatible_printer_models"}


def pack(cartridge):
    return {
        "id": cartridge.id, "serial_number": cartridge.serial_number,
        "manufacturer": cartridge.manufacturer, "model": cartridge.model,
        "color": cartridge.color, "status": cartridge.status,
        "location": cartridge.location, "refill_count": cartridge.refill_count,
        "max_refills": 8, "remaining_refills": 8 - cartridge.refill_count,
        "printer_id": cartridge.printer_id,
        "compatible_printer_models": cartridge.compatible_printer_models or [],
        "notes": cartridge.notes,
    }


def _audit(action, cartridge, details=None):
    db.session.add(ActivityLog(action=action, entity_type="cartridge",
                               entity_id=str(cartridge.id), details=details or {}))


def _history(cartridge, action, old_status, notes=None):
    db.session.add(CartridgeHistory(cartridge_id=cartridge.id, action=action,
                                    from_status=old_status, to_status=cartridge.status, notes=notes))


def _get(cartridge_id):
    return db.session.execute(select(Cartridge).where(Cartridge.id == cartridge_id).with_for_update()).scalar_one_or_none()


@bp.get("")
def listing():
    page = max(request.args.get("page", 1, type=int), 1)
    size = min(max(request.args.get("per_page", 20, type=int), 1), 100)
    query = Cartridge.query
    from ..security import current_user, is_admin
    actor = current_user()
    if actor and not is_admin(actor):
        from ..models import PrinterAssignment
        assigned = db.session.query(PrinterAssignment.printer_id).filter_by(user_id=actor.id)
        query = query.filter((Cartridge.printer_id.in_(assigned)) | (Cartridge.printer_id.is_(None)))
    term = request.args.get("q", "").strip()
    if term:
        like = f"%{term}%"
        query = query.filter(or_(Cartridge.serial_number.ilike(like), Cartridge.model.ilike(like),
                                 Cartridge.manufacturer.ilike(like), Cartridge.color.ilike(like)))
    for field in ("status", "manufacturer", "model", "color", "location"):
        if request.args.get(field):
            query = query.filter(getattr(Cartridge, field) == request.args[field])
    allowed_sort = {"serial_number", "model", "manufacturer", "color", "status", "refill_count", "created_at"}
    sort = request.args.get("sort", "created_at")
    if sort not in allowed_sort:
        return jsonify({"error": {"code": "validation_error", "message": "Invalid sort field"}}), 422
    column = getattr(Cartridge, sort)
    query = query.order_by(column.desc() if request.args.get("direction") == "desc" else column.asc())
    total = query.count()
    rows = query.offset((page - 1) * size).limit(size).all()
    return jsonify({"data": [pack(x) for x in rows],
                    "pagination": {"page": page, "per_page": size, "total": total,
                                   "pages": (total + size - 1) // size}})


@bp.post("")
def create():
    data = request.get_json(silent=True) or {}
    if not all(str(data.get(key, "")).strip() for key in ("serial_number", "model", "color")):
        return jsonify({"error": {"code": "validation_error", "message": "serial_number, model and color are required"}}), 422
    color = str(data["color"]).lower()
    if color not in COLORS:
        return jsonify({"error": {"code": "validation_error", "message": "Invalid cartridge color"}}), 422
    compatible = data.get("compatible_printer_models") or []
    if not isinstance(compatible, list) or any(not isinstance(x, str) for x in compatible):
        return jsonify({"error": {"code": "validation_error", "message": "compatible_printer_models must be a list of strings"}}), 422
    cartridge = Cartridge(
        serial_number=str(data["serial_number"]).strip(), model=str(data["model"]).strip(),
        color=color, manufacturer=str(data.get("manufacturer") or "Unknown").strip(),
        location=str(data.get("location") or "Main warehouse").strip(),
        notes=data.get("notes"), compatible_printer_models=compatible,
    )
    try:
        db.session.add(cartridge)
        db.session.flush()
        _history(cartridge, "registered", None)
        _audit("cartridge.created", cartridge)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"error": {"code": "conflict", "message": "Cartridge serial number already exists"}}), 409
    return jsonify({"data": pack(cartridge)}), 201


@bp.get("/<int:cartridge_id>")
def detail(cartridge_id):
    cartridge = Cartridge.query.get_or_404(cartridge_id)
    return jsonify({"data": pack(cartridge)})


@bp.put("/<int:cartridge_id>")
def update(cartridge_id):
    cartridge = _get(cartridge_id)
    if not cartridge:
        return jsonify({"error": {"code": "not_found", "message": "Cartridge not found"}}), 404
    data = request.get_json(silent=True) or {}
    if "color" in data and data["color"] not in COLORS:
        return jsonify({"error": {"code": "validation_error", "message": "Invalid cartridge color"}}), 422
    if "compatible_printer_models" in data and (
        not isinstance(data["compatible_printer_models"], list)
        or any(not isinstance(x, str) for x in data["compatible_printer_models"])
    ):
        return jsonify({"error": {"code": "validation_error", "message": "compatible_printer_models must be a list of strings"}}), 422
    for key in EDITABLE:
        if key in data:
            setattr(cartridge, key, data[key])
    _audit("cartridge.updated", cartridge, {"fields": sorted(set(data) & EDITABLE)})
    db.session.commit()
    return jsonify({"data": pack(cartridge)})


def _transition(cartridge_id, action, allowed, new_status, notes=None):
    try:
        cartridge = _get(cartridge_id)
        if not cartridge:
            return jsonify({"error": {"code": "not_found", "message": "Cartridge not found"}}), 404
        if cartridge.status not in allowed:
            return jsonify({"error": {"code": "invalid_transition", "message": f"Cannot {action} a cartridge in status {cartridge.status}"}}), 409
        old = cartridge.status
        cartridge.status = new_status
        if action == "remove":
            cartridge.printer_id = None
            cartridge.location = "Main warehouse"
        elif action == "install":
            data = request.get_json(silent=True) or {}
            printer = db.session.get(Printer, data.get("printer_id"))
            from ..security import current_user, is_admin, can_access_printer
            actor = current_user()
            if actor and not is_admin(actor) and printer and not can_access_printer(actor, printer.id):
                return jsonify({"error": {"code": "not_found", "message": "Printer not found"}}), 404
            if not printer or not printer.is_active:
                return jsonify({"error": {"code": "validation_error", "message": "A valid active printer_id is required"}}), 422
            compatible_models = cartridge.compatible_printer_models or []
            if not compatible_models or printer.model not in compatible_models:
                return jsonify({"error": {"code": "incompatible_printer", "message": "Compatibility is not configured for this printer model"}}), 422
            if cartridge.printer_id:
                return jsonify({"error": {"code": "conflict", "message": "Cartridge is already assigned to a printer"}}), 409
            cartridge.printer_id = printer.id
            cartridge.location = printer.location or f"Printer {printer.id}"
        elif action == "send-refill":
            cartridge.location = "Refill service"
        elif action == "return-refill":
            if cartridge.refill_count >= 8:
                return jsonify({"error": {"code": "refill_limit", "message": "Maximum refill count of 8 reached"}}), 409
            cartridge.refill_count += 1
            cartridge.location = "Main warehouse"
        elif action == "retire":
            cartridge.printer_id = None
        _history(cartridge, action, old, notes)
        _audit(f"cartridge.{action}", cartridge, {"notes": notes})
        db.session.commit()
        return jsonify({"data": pack(cartridge)})
    except Exception:
        db.session.rollback()
        raise


@bp.post("/<int:cartridge_id>/install")
def install(cartridge_id):
    data = request.get_json(silent=True) or {}
    return _transition(cartridge_id, "install", {"available", "returned_from_refill"}, "installed", data.get("notes"))


@bp.post("/<int:cartridge_id>/remove")
def remove(cartridge_id):
    data = request.get_json(silent=True) or {}
    return _transition(cartridge_id, "remove", {"installed"}, "available", data.get("notes"))


@bp.post("/<int:cartridge_id>/send-refill")
def send_refill(cartridge_id):
    data = request.get_json(silent=True) or {}
    return _transition(cartridge_id, "send-refill", {"available", "depleted"}, "sent_for_refill", data.get("notes"))


@bp.post("/<int:cartridge_id>/return-refill")
def return_refill(cartridge_id):
    data = request.get_json(silent=True) or {}
    return _transition(cartridge_id, "return-refill", {"sent_for_refill"}, "returned_from_refill", data.get("notes"))


@bp.post("/<int:cartridge_id>/retire")
def retire(cartridge_id):
    data = request.get_json(silent=True) or {}
    return _transition(cartridge_id, "retire", {"available", "depleted", "returned_from_refill"}, "retired", data.get("notes"))


@bp.get("/<int:cartridge_id>/history")
def history(cartridge_id):
    if not db.session.get(Cartridge, cartridge_id):
        return jsonify({"error": {"code": "not_found", "message": "Cartridge not found"}}), 404
    rows = CartridgeHistory.query.filter_by(cartridge_id=cartridge_id).order_by(CartridgeHistory.created_at.desc()).all()
    return jsonify({"data": [{"id": x.id, "action": x.action, "from_status": x.from_status,
                              "to_status": x.to_status, "notes": x.notes,
                              "created_at": x.created_at.isoformat()} for x in rows]})
