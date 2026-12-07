from flask import Blueprint,jsonify,request
from ..extensions import db
from ..models import Cartridge
bp=Blueprint('cartridges',__name__)
def pack(c): return {'id':c.id,'serial_number':c.serial_number,'manufacturer':c.manufacturer,'model':c.model,'color':c.color,'status':c.status,'location':c.location,'refill_count':c.refill_count,'max_refills':8,'remaining_refills':8-c.refill_count}
@bp.get('')
def listing():
 page=max(request.args.get('page',1,type=int),1); size=min(max(request.args.get('per_page',20,type=int),1),100); q=Cartridge.query
 if request.args.get('status'): q=q.filter_by(status=request.args['status'])
 total=q.count(); rows=q.order_by(Cartridge.id.desc()).offset((page-1)*size).limit(size).all(); return jsonify({'data':[pack(x) for x in rows],'pagination':{'page':page,'per_page':size,'total':total,'pages':(total+size-1)//size}})
@bp.post('')
def create():
 d=request.get_json(silent=True) or {}
 if not all(d.get(k) for k in ('serial_number','model','color')): return jsonify({'error':{'code':'validation_error','message':'serial_number, model and color required'}}),422
 if d['color'] not in ('black','cyan','magenta','yellow'): return jsonify({'error':{'code':'validation_error','message':'Invalid color'}}),422
 c=Cartridge(serial_number=d['serial_number'].strip(),model=d['model'].strip(),color=d['color'],manufacturer=d.get('manufacturer','HP'),location=d.get('location','Main warehouse')); db.session.add(c)
 try: db.session.commit()
 except Exception: db.session.rollback(); return jsonify({'error':{'code':'conflict','message':'Cartridge serial number exists'}}),409
 return jsonify({'data':pack(c)}),201
