from flask import Blueprint,jsonify,request
from ..extensions import db
from ..models import Printer
bp=Blueprint('printers',__name__)
def pack(p): return {'id':p.id,'name':p.name,'manufacturer':p.manufacturer,'model':p.model,'serial_number':p.serial_number,'ip_address':p.ip_address,'location':p.location,'department':p.department,'status':p.status}
@bp.get('')
def listing():
 page=max(request.args.get('page',1,type=int),1); size=min(max(request.args.get('per_page',20,type=int),1),100); q=Printer.query.filter_by(is_active=True).filter(Printer.deleted_at.is_(None)); term=request.args.get('q','').strip()
 if term: q=q.filter(db.or_(Printer.name.ilike(f'%{term}%'),Printer.model.ilike(f'%{term}%'),Printer.ip_address.ilike(f'%{term}%')))
 if request.args.get('status'): q=q.filter_by(status=request.args['status'])
 total=q.count(); rows=q.order_by(Printer.name).offset((page-1)*size).limit(size).all(); return jsonify({'data':[pack(x) for x in rows],'pagination':{'page':page,'per_page':size,'total':total,'pages':(total+size-1)//size}})
@bp.post('')
def create():
 d=request.get_json(silent=True) or {}
 if not d.get('name') or not d.get('model'): return jsonify({'error':{'code':'validation_error','message':'name and model required'}}),422
 p=Printer(name=d['name'].strip(),model=d['model'].strip(),manufacturer=d.get('manufacturer','HP'),serial_number=d.get('serial_number'),ip_address=d.get('ip_address'),location=d.get('location'),department=d.get('department')); db.session.add(p)
 try: db.session.commit()
 except Exception: db.session.rollback(); return jsonify({'error':{'code':'conflict','message':'Unique printer field conflict'}}),409
 return jsonify({'data':pack(p)}),201
