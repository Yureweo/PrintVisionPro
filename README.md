# PRINTMANAGER

Enterprise Printer Fleet Management & Cartridge Inventory Platform.

## Phase 1 foundation

Flask application factory, SQLAlchemy, Flask-Migrate, MySQL 8/PyMySQL, initial relational models, versioned health/dashboard/printer/cartridge endpoints, and a separate Vanilla JavaScript dashboard using Fetch API. Failed API requests remain visible; the frontend never substitutes mock data.

## Docker startup

1. Copy `.env.example` to `.env` and set strong unique secrets.
2. Run `docker compose up --build -d`.
3. Initialize migrations: `docker compose exec backend flask --app run db init`.
4. Generate and apply: `docker compose exec backend flask --app run db migrate -m 'initial schema'` then `docker compose exec backend flask --app run db upgrade`.
5. Serve frontend: `python -m http.server 8080 --directory frontend`.
6. Open http://localhost:8080; health endpoint http://localhost:5000/api/v1/health.

Windows PowerShell supports the same Docker commands. For local Python use Python 3.12+, install `backend/requirements.txt`, configure `DATABASE_URL` for MySQL 8 and run `python run.py` from `backend`.

## Security notice

This is a development foundation, not production-ready. Initial CRUD routes are not yet protected by authentication/RBAC and must not be exposed to untrusted networks. Authentication/TOTP, invitations, full RBAC, SNMPv3/IPP monitoring, notifications, full lifecycle APIs, demo seeding and integration tests remain planned work.
