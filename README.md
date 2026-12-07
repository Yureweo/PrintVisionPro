# PRINTMANAGER

Flask-based printer fleet and cartridge inventory management foundation. Runs directly on Windows or Linux with a local Python virtual environment and a locally installed MySQL 8.0+ service. **Docker is not used or required.**

## Current implementation boundary

The existing Vanilla JS interface now has hash-based navigation for Dashboard, Printers, Cartridges, Warehouse, Users, Notifications, Activity Logs, and Settings. Dashboard statistics and warehouse stock are database-derived. Printer CRUD and cartridge CRUD/lifecycle operations are connected to Flask APIs; cartridge lifecycle transitions write history and audit records and enforce compatibility metadata and the eight-refill limit. Users, Notifications, and Settings currently display explicit unavailable states. An initial authentication boundary is present: Argon2 password verification, SQLAlchemy-backed server sessions, login throttling and temporary lockout, encrypted TOTP storage, administrator 2FA enrollment, recovery codes, and a default-deny API gate for non-administrators. Employee assignments, granular permissions, invitations, password reset, monitoring, notifications, and production hardening remain incomplete. Do not expose this application to untrusted networks.

## Requirements

- Python 3.10+ (Python 3.12 recommended)
- MySQL Community Server 8.0+ running as a native OS service
- MySQL command-line client; mysqldump for backups

Install Python from https://www.python.org/downloads/ and install MySQL 8.0+ using the official installer/package for your OS. Start the native MySQL service and verify it listens on 127.0.0.1:3306.

## 1. Create the database and local user

Connect as a MySQL administrator (mysql -u root -p) and execute:

~~~sql
CREATE DATABASE printmanager
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE USER 'printmanager_user'@'localhost'
  IDENTIFIED BY 'CHANGE_THIS_PASSWORD';

GRANT ALL PRIVILEGES ON printmanager.*
  TO 'printmanager_user'@'localhost';

FLUSH PRIVILEGES;
~~~

Use a strong unique password. If MySQL resolves TCP connections differently, create/grant the matching host account (for example, 'printmanager_user'@'127.0.0.1') as well. These statements do not drop or reset an existing database.

## 2. Create and activate .venv

Run from the repository root.

### Windows PowerShell

~~~powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend/requirements.txt
~~~

If script execution is restricted, run Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass for the current PowerShell process, then activate again.

### Windows CMD

~~~cmd
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r backend/requirements.txt
~~~

### Linux

~~~bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r backend/requirements.txt
~~~

The .venv/ directory is ignored by Git and must not be committed.

## 3. Configure environment variables

From the repository root, copy the template:

- PowerShell: Copy-Item .env.example .env
- CMD: copy .env.example .env
- Linux: cp .env.example .env

Edit .env and set:

~~~dotenv
FLASK_ENV=development
FLASK_DEBUG=1
SECRET_KEY=replace-with-a-long-random-secret
TOTP_ENCRYPTION_KEY=replace-with-generated-fernet-key
DATABASE_URL=mysql+pymysql://printmanager_user:YOUR_PASSWORD@127.0.0.1:3306/printmanager?charset=utf8mb4
SESSION_COOKIE_SECURE=false
DEMO_MODE=false
CORS_ORIGINS=http://localhost:8080,http://127.0.0.1:8080
~~~

You may alternatively copy backend/.env.example to backend/.env. Shell environment variables take precedence. URL-encode special characters in the database password. Never commit .env or real credentials. Set FLASK_DEBUG=0 and SESSION_COOKIE_SECURE=true behind HTTPS in production.

## 4. Inspect and apply committed migrations

The repository contains a committed Flask-Migrate/Alembic history under `backend/migrations`. **Do not run `db init`** and do not generate a replacement initial migration.

Back up the existing MySQL database first. From the repository root with `.venv` active:

~~~bash
flask --app backend/run.py db current
flask --app backend/run.py db heads
~~~

The current source migration chain is:

`804d92c144de` → `b2434a4de4ef` → `6c1e9b0f2a41` → `a1d4c9e7f203` → `c4e6a19b7d20` → `d7a2f9c1b604`.

For a new empty schema created from the committed initial migration, apply the chain with:

~~~bash
flask --app backend/run.py db upgrade
~~~

For an existing database, inspect the actual tables, columns, indexes, foreign keys and Alembic revision before upgrading. The authentication migration now checks for its own previously manual/partial effects before adding them, but this does not replace a backup and schema inspection. In particular, the earlier developer database was reported at revision `804d92c144de` with authentication columns and `recovery_codes` already present, while `cartridges.printer_id` and `compatible_printer_models` were missing. The revised `b2434a4de4ef` migration adds only missing objects in that known case; do not stamp revisions manually. Review every later migration before applying it to important data.

On future schema changes, generate migrations only after inspecting the diff, then review the generated Python. Never use `db.create_all()` to upgrade an existing database, and never drop, recreate or truncate existing application tables.

## 5. Administrator and demo data

The repository includes a safe interactive create_admin.py bootstrap and an idempotent seed_demo_data.py helper. Run after migrations:

~~~bash
python scripts/create_admin.py
python scripts/seed_demo_data.py
~~~

The schema includes authentication state, encrypted TOTP storage, and recovery-code records. The administrator helper creates an Argon2-hashed account; first login requires authenticator enrollment. The demo helper inserts clearly marked demo printer/cartridge rows. Do not treat these rows as live stock.

## 6. Start the Flask backend

From the repository root:

~~~bash
python backend/run.py
~~~

Or:

~~~bash
flask --app backend/run.py run --debug
~~~

The API is at http://127.0.0.1:5000/api/v1; health check: http://127.0.0.1:5000/api/v1/health. Flask also serves the frontend at http://127.0.0.1:5000/.

For production, do not use Flask's development server or enable debug mode. A WSGI server such as Gunicorn can load backend.wsgi:app on Linux. On Windows, use a supported WSGI server such as Waitress after adding it as a dependency. Future background workers should run as separate native processes/services.

## 7. Start the frontend separately (optional)

Option A — static development server, from the repository root:

~~~bash
python -m http.server 8080 --directory frontend
~~~

Open http://127.0.0.1:8080. The frontend Fetch client talks to the local Flask API. CORS is limited to origins in CORS_ORIGINS.

Option B — Flask serves the frontend from the same origin. Start Flask as above and open http://127.0.0.1:5000/. This avoids CORS and a second server.

## 8. Tests

Run:

~~~bash
python -m pytest backend/tests
~~~

SQLite-backed tests cover Flask health/frontend serving, printer create/update/deactivate, cartridge lifecycle/history/audit, and the refill limit. They are committed but have not been executed in the GitHub editing environment. Run them locally with the command above. They do not test MySQL-specific behavior; add MySQL integration tests against a disposable database before production use.

## 9. Database backup

A native backup helper is included. With MySQL client utilities installed and DATABASE_URL configured, run:

~~~bash
python scripts/backup_database.py
~~~

The helper uses mysqldump, reads credentials from DATABASE_URL, and writes a timestamped file under backups/. Store backups securely and test restores periodically.

## Troubleshooting

- Connection refused: confirm the native MySQL service is running on 127.0.0.1:3306.
- Access denied: check the username/password and MySQL account host grants; URL-encode special password characters.
- Unknown database: create printmanager using the SQL above; the app never creates or drops it automatically.
- Missing SECRET_KEY or DATABASE_URL: copy the environment template and replace placeholders.
- CORS error on port 8080: add the exact browser origin to CORS_ORIGINS and restart Flask. Same-origin Flask hosting avoids CORS.
- PowerShell activation blocked: use the process-scoped execution policy command above.
- Migration directory already exists: do not repeat db init; use db migrate then review db upgrade.

## Security and feature status

This is an incomplete development build, not production-ready. It now includes an initial RBAC/employee onboarding layer, assignment-scoped printer APIs, SNMPv3-preferred monitoring foundations, persistent notifications with SMTP/Slack delivery workers, warehouse thresholds, settings storage, and an administrator audit API. IPP, complete MIB decoding, polished frontend coverage, exhaustive event wiring, advanced monitoring schedules, full settings runtime application and production hardening remain incomplete. Do not expose it to untrusted networks.


## Authentication setup

Generate a Fernet key and set it as TOTP_ENCRYPTION_KEY in .env:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Back up the database, inspect `flask --app backend/run.py db current`, then use the reviewed Alembic chain described above. The `b2434a4de4ef` migration checks for authentication columns and the recovery-code table before adding them, which supports the known partially pre-applied developer schema. Then run `python scripts/create_admin.py` and open `/login.html`. Administrator and employee accounts must enroll TOTP before receiving a normal authenticated session. Save one-time recovery codes securely. Authentication endpoints are under `/api/v1/auth/`; sessions are stored server-side through Flask-Session. Non-admin users require explicit permission grants and printer assignments.

## Security and feature status

This remains an incomplete development build, not production-ready. The Phase 4 feature branch now contains initial employee onboarding/RBAC, printer assignment isolation, SNMP monitoring foundations, persistent notifications and SMTP/Slack delivery workers, warehouse thresholds, non-secret settings persistence, an audit API and first-pass Vanilla JS admin screens. IPP, complete MIB decoding, advanced monitoring schedules, exhaustive event wiring, full settings runtime application, polished responsive UX and production security review remain incomplete. No migration, test suite or external integration has been executed in this environment. Do not expose it to untrusted networks.


## Employee onboarding and permissions (Phase 4 checkpoint)

Administrator-only employee APIs are available under `/api/v1/users`. Create an inactive employee, issue an invitation with `POST /api/v1/users/<id>/invite`, and deliver the returned one-time token through your corporate channel. The acceptance endpoint is `POST /api/v1/auth/invitations/accept`; it sets the Argon2 password and requires TOTP enrollment before the new employee receives a normal authenticated session. Tokens expire after 72 hours and are stored only as SHA-256 hashes.

Grant explicit permission codes using `PUT /api/v1/users/<id>` with a `permissions` array, and assign printers using `PUT /api/v1/users/<id>/printers/<printer_id>`. Available codes are returned by `GET /api/v1/users/permissions`. Non-admin access is denied unless the corresponding permission is granted. Printer list/detail access is additionally scoped to assignments. Apply the new migration only after backup and schema/revision inspection; do not run `db init` on an existing migrations directory.


## Printer monitoring (early SNMP implementation)

See [docs/PRINTER_MONITORING.md](docs/PRINTER_MONITORING.md) for allow-list configuration, SNMPv3 setup, worker startup and known telemetry limitations. Monitoring is disabled until explicit private CIDRs are configured and an administrator enables a registered printer. IPP and full consumable-table decoding are not yet implemented.

## Notifications and integrations

See [docs/NOTIFICATIONS.md](docs/NOTIFICATIONS.md) for in-app inbox APIs, SMTP/Slack configuration, integration tests and the standalone notification worker. SMTP/Slack are environment-configured; the backend reports safe configuration metadata only.

## Phase 4 API and workers

See [docs/PHASE4_API_AND_OPERATIONS.md](docs/PHASE4_API_AND_OPERATIONS.md) for employee/RBAC, monitoring, notification, warehouse, settings, audit API references, worker startup commands and safe migration guidance. Feature coverage and verification limitations are tracked in [PROJECT_STATUS.md](PROJECT_STATUS.md).
