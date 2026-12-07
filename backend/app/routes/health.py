from flask import Blueprint,jsonify
from sqlalchemy import text
from ..extensions import db
bp=Blueprint('health',__name__)
@bp.get('/health')
def health():
 try: db.session.execute(text('SELECT 1')); return jsonify({'status':'ok','database':'connected'}),200
 except Exception: db.session.rollback(); return jsonify({'status':'degraded','database':'unavailable'}),503

from flask_wtf.csrf import generate_csrf
@bp.get('/csrf-token')
def csrf_token(): return jsonify({'csrf_token':generate_csrf()})
