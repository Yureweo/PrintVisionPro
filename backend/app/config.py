import os
class Config:
 SECRET_KEY=os.getenv('SECRET_KEY','unsafe-dev-key-change-me')
 SQLALCHEMY_DATABASE_URI=os.getenv('DATABASE_URL','mysql+pymysql://printmanager:change-me@localhost:3306/printmanager?charset=utf8mb4')
 SQLALCHEMY_TRACK_MODIFICATIONS=False
 SQLALCHEMY_ENGINE_OPTIONS={'pool_pre_ping':True,'pool_recycle':280}
 SESSION_COOKIE_HTTPONLY=True
 SESSION_COOKIE_SAMESITE='Lax'
 SESSION_COOKIE_SECURE=os.getenv('SESSION_COOKIE_SECURE','false').lower()=='true'
 WTF_CSRF_TIME_LIMIT=3600
 DEMO_MODE=os.getenv('DEMO_MODE','false').lower()=='true'
