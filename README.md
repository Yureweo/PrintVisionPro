# PRINTMANAGER

Flask-based printer fleet and cartridge inventory management foundation. Runs directly on Windows or Linux with a local Python virtual environment and a locally installed MySQL 8.0+ service. **Docker is not used or required.**

## Current implementation boundary

The repository includes a Flask application factory, SQLAlchemy models, Flask-Migrate integration, MySQL/PyMySQL configuration, health/dashboard/printer/cartridge API blueprints, cartridge refill service logic, CSRF protection, and a Fetch-based frontend. Authentication/RBAC enforcement, printer monitoring integrations, background jobs, notification delivery, and production-grade operational workflows are not implemented.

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
DATABASE_URL=mysql+pymysql://printmanager_user:YOUR_PASSWORD@127.0.0.1:3306/printmanager?charset=utf8mb4
SESSION_COOKIE_SECURE=false
DEMO_MODE=false
CORS_ORIGINS=http://localhost:8080,http://127.0.0.1:8080
~~~

You may alternatively copy backend/.env.example to backend/.env. Shell environment variables take precedence. URL-encode special characters in the database password. Never commit .env or real credentials. Set FLASK_DEBUG=0 and SESSION_COOKIE_SECURE=true behind HTTPS in production.

## 4. Initialize and apply migrations

Run from the repository root after activating the environment and configuring .env:

~~~bash
flask --app run.py db init
flask --app run.py db migrate -m "Initial migration"
flask --app run.py db upgrade
~~~

No committed migration history existed when the repository was inspected. Run db init once. Review generated migration scripts before applying them. On subsequent schema changes, run only db migrate and db upgrade; do not initialize again. These commands do not intentionally drop or recreate the database. Back up production data before applying migrations.

## 5. Administrator and demo data

The current schema has User and Role records but no implemented login/authentication or authorization enforcement. No administrator/demo bootstrap scripts existed in the inspected project; those are not silently simulated by this refactor. Create users only through a reviewed, secure bootstrap process once authentication is implemented. Demo inventory should be loaded only after an explicit seed dataset and script are added.

## 6. Start the Flask backend

From the repository root:

~~~bash
python run.py
~~~

Or:

~~~bash
flask --app run.py run --debug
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

There was no existing automated test suite in the repository. Add integration tests against a disposable test database before production use. The health endpoint performs a real SELECT 1 and reports database availability.

## 9. Database backup

A native backup helper is not included yet. With MySQL client utilities installed, a manual backup can be made with:

~~~bash
mysqldump --host=127.0.0.1 --user=printmanager_user --password --default-character-set=utf8mb4 printmanager > printmanager-backup.sql
~~~

The command prompts for the password. Store backups securely and test restores periodically.

## Troubleshooting

- Connection refused: confirm the native MySQL service is running on 127.0.0.1:3306.
- Access denied: check the username/password and MySQL account host grants; URL-encode special password characters.
- Unknown database: create printmanager using the SQL above; the app never creates or drops it automatically.
- Missing SECRET_KEY or DATABASE_URL: copy the environment template and replace placeholders.
- CORS error on port 8080: add the exact browser origin to CORS_ORIGINS and restart Flask. Same-origin Flask hosting avoids CORS.
- PowerShell activation blocked: use the process-scoped execution policy command above.
- Migration directory already exists: do not repeat db init; use db migrate then review db upgrade.

## Security and feature status

This is a development foundation, not production-ready. Existing printer/cartridge CRUD endpoints are not protected by implemented authentication/RBAC. Do not expose it to untrusted networks. Printer SNMP/IPP monitoring, scheduled connectivity/inventory checks, notifications, full cartridge lifecycle APIs, authentication/TOTP, admin bootstrap, and production hardening remain future work.
