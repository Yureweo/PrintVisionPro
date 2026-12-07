from flask import Blueprint,jsonify,current_app
from sqlalchemy import func
from ..extensions import db
from ..models import Printer,Cartridge
bp=Blueprint('dashboard',__name__)
@bp.get('/overview')
def overview():
 p={s:db.session.query(func.count(Printer.id)).filter_by(status=s,is_active=True).scalar() for s in ('online','offline','warning','critical','unknown')}; c={s:db.session.query(func.count(Cartridge.id)).filter_by(status=s).scalar() for s in ('available','installed','sent_for_refill','depleted','retired')}; return jsonify({'data':{'printers':p,'cartridges':c,'demo_mode':current_app.config['DEMO_MODE']}})
