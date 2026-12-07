# Phase 4 API and operations reference (implemented subset)

All routes are rooted at `/api/v1`. Session-authenticated state changes require the Flask-WTF CSRF token in `X-CSRFToken`. A 401 means no valid session; a 403 means authenticated but not authorized; printer resources outside an employee's assignments are returned as 404.

## Employees and access

| Method | Endpoint | Purpose |
|---|---|---|
| GET, POST | `/users` | Admin employee list/create |
| GET | `/users/permissions` | Permission catalogue |
| PUT | `/users/{id}` | Update employee profile, role and direct permission codes |
| POST | `/users/{id}/invite` | Issue one-time 72-hour invitation |
| POST | `/auth/invitations/accept` | Set password and begin mandatory TOTP enrollment |
| POST | `/users/{id}/status` | Activate/deactivate |
| DELETE | `/users/{id}` | Soft delete |
| POST | `/users/{id}/reset-2fa` | Invalidate TOTP and recovery codes |
| PUT, DELETE | `/users/{id}/printers/{printer_id}` | Assign/remove printer |
| DELETE | `/users/{id}/invitations` | Revoke unused invitations |

Direct permission codes include `dashboard.view`, `printers.view/create/update/delete/configure`, `cartridges.view/create/update/install/remove/refill`, `warehouse.view/manage`, `notifications.view`, `activity.view`, `settings.view/manage`. ADMIN/Administrator roles bypass granular permissions. USER accounts require explicit permission grants and printer assignments.

## Printer monitoring

- `GET/PUT /printers/{id}/monitoring`
- `GET /printers/{id}/monitoring/history`

Only administrators may configure monitoring. SNMPv3 is preferred. SNMPv2c is refused unless explicitly enabled in server environment. Only registered printer IPs inside approved private CIDRs can be polled. IPP and remote configuration are not implemented.

## Notifications and integrations

- `GET /notifications`, `POST /notifications/{id}/read`
- `GET/PUT /notifications/preferences`
- `GET /integrations`, `POST /integrations/smtp/test`, `POST /integrations/slack/test`

Delivery is database-backed with retry metadata. Provider acceptance is recorded; final mailbox delivery is outside SMTP's guarantee.

## Warehouse, settings and audit

- `GET/PUT /warehouse/thresholds`, `GET /warehouse/alerts`
- `GET/PUT /settings` — non-secret persistent values; integration credentials remain environment-only
- `GET /activity` — administrator-only, read-only paginated audit search

## Worker processes

From repository root with `.venv` active:

```powershell
$env:PYTHONPATH = "backend"
python -m app.worker
python -m app.notification_worker
python -m app.inventory_worker
```

Linux:

```bash
PYTHONPATH=backend python -m app.worker
PYTHONPATH=backend python -m app.notification_worker
PYTHONPATH=backend python -m app.inventory_worker
```

Run each as a separate supervised process. All three use MySQL advisory locks to reject a second concurrent instance. Workers require their corresponding migrations to have been applied first.

## Database upgrade

Back up MySQL first. Inspect `flask --app backend/run.py db current` and `flask --app backend/run.py db heads`, then review each new revision in `backend/migrations/versions`. Apply with `flask --app backend/run.py db upgrade` only after confirming the actual DB is at `b2434a4de4ef` or an ancestor in the same migration chain. Never run `db init` again and never stamp a revision unless every migration effect has been independently verified.
