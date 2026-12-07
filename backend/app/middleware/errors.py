from flask import jsonify
def register_error_handlers(app):
 @app.errorhandler(404)
 def missing(_): return jsonify({'error':{'code':'not_found','message':'Resource not found'}}),404
 @app.errorhandler(500)
 def failed(_):
  from ..extensions import db
  db.session.rollback(); return jsonify({'error':{'code':'internal_error','message':'Unexpected server error'}}),500
