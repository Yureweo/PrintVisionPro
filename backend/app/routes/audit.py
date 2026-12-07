"""Read-only administrator audit log browser API."""
from flask import Blueprint,jsonify,request
from sqlalchemy import or_
from ..models import ActivityLog,User
from ..security import current_user,is_admin
bp=Blueprint("audit",__name__)
@bp.get("")
def listing():
 u=current_user()
 if not u:return jsonify({"error":{"code":"AUTHENTICATION_REQUIRED","message":"Sign in required"}}),401
 if not is_admin(u):return jsonify({"error":{"code":"FORBIDDEN","message":"Administrator access required"}}),403
 page=max(request.args.get("page",1,type=int),1);size=min(max(request.args.get("per_page",50,type=int),1),200)
 q=ActivityLog.query
 if request.args.get("user_id",type=int):q=q.filter_by(user_id=request.args.get("user_id",type=int))
 if request.args.get("action"):q=q.filter(ActivityLog.action==request.args["action"])
 if request.args.get("entity_type"):q=q.filter(ActivityLog.entity_type==request.args["entity_type"])
 if request.args.get("from"):q=q.filter(ActivityLog.created_at>=request.args["from"])
 if request.args.get("to"):q=q.filter(ActivityLog.created_at<=request.args["to"])
 term=request.args.get("q","").strip()
 if term:q=q.filter(or_(ActivityLog.action.ilike("%"+term+"%"),ActivityLog.entity_type.ilike("%"+term+"%"),ActivityLog.entity_id.ilike("%"+term+"%")))
 total=q.count();rows=q.order_by(ActivityLog.created_at.desc()).offset((page-1)*size).limit(size).all()
 ids={x.user_id for x in rows if x.user_id};users={x.id:x.full_name for x in User.query.filter(User.id.in_(ids)).all()} if ids else {}
 return jsonify({"data":[{"id":x.id,"timestamp":x.created_at.isoformat(),"actor_id":x.user_id,"actor":users.get(x.user_id,"System"),"action":x.action,"entity_type":x.entity_type,"entity_id":x.entity_id,"metadata":x.details or {}} for x in rows],"pagination":{"page":page,"per_page":size,"total":total,"pages":(total+size-1)//size}})
