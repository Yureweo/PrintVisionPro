# Notifications, email and Slack

PRINTMANAGER stores in-app notifications and external delivery attempts in MySQL. The notification worker is a separate native Python process and uses a MySQL advisory lock to prevent duplicate workers.

## Environment

```dotenv
SMTP_HOST=smtp.example.org
SMTP_PORT=587
SMTP_USERNAME=printmanager@example.org
SMTP_PASSWORD=store-outside-source-control
SMTP_FROM=PRINTMANAGER <printmanager@example.org>
SMTP_USE_TLS=true
SMTP_USE_SSL=false
SLACK_BOT_TOKEN=xoxb-your-bot-token
SLACK_CHANNEL=C0123456789
```

SMTP and Slack credentials are read only by the backend process. They are not returned by the API. Grant the Slack bot only the channel/message scopes required by your workspace and invite it to the target channel. Use TLS for SMTP; do not enable SSL and STARTTLS simultaneously.

## API

- `GET /api/v1/notifications`: current user's inbox, unread count and pagination.
- `POST /api/v1/notifications/{id}/read`: mark only the current user's notification read.
- `GET/PUT /api/v1/notifications/preferences`: current user's email/Slack preferences.
- `GET /api/v1/integrations`: safe configured/enabled metadata.
- `POST /api/v1/integrations/smtp/test`: send a test message to the current administrator. A positive result means the SMTP server accepted the message, not that it reached the final mailbox.
- `POST /api/v1/integrations/slack/test`: send a test message; success requires Slack API `ok=true`.

## Start delivery worker

From the repository root with the virtual environment active:

```powershell
$env:PYTHONPATH = "backend"
python -m app.notification_worker
```

Linux:

```bash
PYTHONPATH=backend python -m app.notification_worker
```

The queue stores channel, status, attempts, next retry time, last safe error class and confirmed delivery timestamp. Failed deliveries retry with exponential backoff and stop after six attempts. In-app notifications are immediately persisted; email/Slack deliveries are pending until provider acceptance is confirmed.

## Current limits

The initial event producer is printer status transitions and warehouse threshold alerts. Not every cartridge lifecycle, security, integration-health or maintenance event is wired yet. There is no notification administration UI or delivery-history screen yet. Delivery workers require the corresponding migrations and external SMTP/Slack configuration. No external delivery has been tested in this development environment.
