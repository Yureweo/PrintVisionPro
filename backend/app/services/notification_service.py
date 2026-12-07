"""Persistent notification creation and confirmed SMTP/Slack delivery."""
import os,smtplib,ssl,json,urllib.request,urllib.error
from email.message import EmailMessage
from datetime import datetime,timezone,timedelta
from flask import current_app
from ..extensions import db
from ..models import Notification,NotificationDelivery,NotificationPreference,User

def enqueue(user_ids,title,message,severity="info",entity_type=None,entity_id=None,dedupe_key=None):
    now=datetime.now(timezone.utc)
    for uid in set(user_ids):
        key=f"{dedupe_key or 'event'}:{uid}"
        if Notification.query.filter_by(dedupe_key=key).first():continue
        n=Notification(recipient_user_id=uid,dedupe_key=key,severity=severity,title=title,message=message,entity_type=entity_type,entity_id=str(entity_id) if entity_id is not None else None)
        db.session.add(n);db.session.flush()
        db.session.add(NotificationDelivery(notification_id=n.id,channel="in_app",status="delivered",delivered_at=now,next_attempt_at=now))
        prefs={p.channel:p.enabled for p in NotificationPreference.query.filter_by(user_id=uid).all()}
        if os.getenv("SMTP_HOST") and prefs.get("email",True):
            db.session.add(NotificationDelivery(notification_id=n.id,channel="email",status="pending",next_attempt_at=now))
        if os.getenv("SLACK_BOT_TOKEN") and os.getenv("SLACK_CHANNEL") and prefs.get("slack",True):
            db.session.add(NotificationDelivery(notification_id=n.id,channel="slack",status="pending",next_attempt_at=now))
    db.session.commit()

def send_email(user,notification):
    host=os.getenv("SMTP_HOST");port=int(os.getenv("SMTP_PORT","587"))
    msg=EmailMessage();msg["Subject"]=f"[PRINTMANAGER] {notification.title}"
    msg["From"]=os.getenv("SMTP_FROM","printmanager@localhost");msg["To"]=user.email
    msg.set_content(f"{notification.severity.upper()}: {notification.title}\n\n{notification.message}")
    username=os.getenv("SMTP_USERNAME");password=os.getenv("SMTP_PASSWORD")
    if os.getenv("SMTP_USE_SSL","false").lower()=="true":
        with smtplib.SMTP_SSL(host,port,timeout=15,context=ssl.create_default_context()) as smtp:
            if username:smtp.login(username,password or "")
            smtp.send_message(msg)
    else:
        with smtplib.SMTP(host,port,timeout=15) as smtp:
            smtp.ehlo()
            if os.getenv("SMTP_USE_TLS","true").lower()=="true":smtp.starttls(context=ssl.create_default_context());smtp.ehlo()
            if username:smtp.login(username,password or "")
            smtp.send_message(msg)

def send_slack(user,notification):
    payload={"channel":os.environ["SLACK_CHANNEL"],"text":f"*{notification.severity.upper()} — {notification.title}*\n{notification.message}"}
    request=urllib.request.Request("https://slack.com/api/chat.postMessage",data=json.dumps(payload).encode(),
      headers={"Authorization":"Bearer "+os.environ["SLACK_BOT_TOKEN"],"Content-Type":"application/json"},method="POST")
    with urllib.request.urlopen(request,timeout=15) as response:
        result=json.loads(response.read().decode())
    if not result.get("ok"):raise RuntimeError("Slack API rejected notification")

def dispatch_due(limit=50):
    now=datetime.now(timezone.utc)
    rows=(NotificationDelivery.query.filter(NotificationDelivery.status.in_(["pending","retry"]),
        NotificationDelivery.next_attempt_at<=now).order_by(NotificationDelivery.next_attempt_at)
        .with_for_update(skip_locked=True).limit(limit).all())
    processed=0
    for delivery in rows:
        notification=db.session.get(Notification,delivery.notification_id)
        user=db.session.get(User,notification.recipient_user_id) if notification else None
        try:
            if not user or not notification:raise RuntimeError("Notification recipient is unavailable")
            if delivery.channel=="email":send_email(user,notification)
            elif delivery.channel=="slack":send_slack(user,notification)
            else:delivery.status="delivered";delivery.delivered_at=now;db.session.commit();continue
            delivery.status="delivered";delivery.delivered_at=datetime.now(timezone.utc);delivery.last_error=None
        except Exception as exc:
            delivery.attempt_count+=1
            # Provider exception text can contain request details; store only a safe class/status.
            delivery.last_error=type(exc).__name__
            if delivery.attempt_count>=6:delivery.status="failed"
            else:
                delivery.status="retry"
                delivery.next_attempt_at=now+timedelta(seconds=min(3600,30*(2**(delivery.attempt_count-1))))
        db.session.commit();processed+=1
    return processed
