from sqlalchemy import select
from ..extensions import db
from ..models import Cartridge,CartridgeHistory
def refill_cartridge(cartridge_id,actor_user_id=None):
 with db.session.begin():
  c=db.session.execute(select(Cartridge).where(Cartridge.id==cartridge_id).with_for_update()).scalar_one()
  if c.status not in ('sent_for_refill','returned_from_refill'): raise ValueError('Cartridge is not in refill workflow')
  if c.refill_count>=8: raise ValueError('Maximum refill count of 8 reached')
  old=c.status; c.refill_count+=1; c.status='returned_from_refill'; db.session.add(CartridgeHistory(cartridge_id=c.id,actor_user_id=actor_user_id,action='refilled',from_status=old,to_status=c.status))
 return c
