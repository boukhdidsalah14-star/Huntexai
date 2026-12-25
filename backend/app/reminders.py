"""Trial and renewal notices, and Expo delivery receipts. Run by the scheduler with the price alerts."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import DateTime, String
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, mapped_column

from app import main as m
from app import push
from app import ext_routes as ext

TRIAL_NOTICE = timedelta(hours=24)
RENEWAL_NOTICE = timedelta(days=3)


class LifecycleNotice(m.Base):
    __tablename__ = "lifecycle_notices"
    user_id = mapped_column(String, primary_key=True)
    kind = mapped_column(String, primary_key=True)  # includes the expiry it refers to, so a renewal can be reminded again


class PushTicket(m.Base):
    """An accepted send still awaiting Expo's delivery receipt."""
    __tablename__ = "push_tickets"
    ticket_id = mapped_column(String, primary_key=True)
    token = mapped_column(String, nullable=False)
    created_at = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))


m.Base.metadata.create_all(m.engine)


def _utc(value):
    return value.replace(tzinfo=timezone.utc) if value and value.tzinfo is None else value


def _due(user, now):
    paid_until = _utc(user.paid_until)
    if paid_until:
        if now < paid_until <= now + RENEWAL_NOTICE:
            return ("renewal:" + paid_until.date().isoformat(), "HUNTX Premium ends soon",
                    f"Premium ends on {paid_until.date().isoformat()} (UTC). Renew in the Account tab; nothing is charged automatically.")
        return None
    start = _utc(user.trial_started_at)
    if not start or user.trial_disabled:
        return None
    ends = start + timedelta(days=m.TRIAL_DAYS)
    if now < ends <= now + TRIAL_NOTICE:
        return ("trial_ending", "Your HUNTX trial ends within a day", "Open the Account tab to see Premium. Nothing is charged automatically.")
    if ends <= now < ends + timedelta(days=2):
        return ("trial_ended", "Your HUNTX trial has ended", "Research features are locked until you subscribe.")
    return None


def send_lifecycle_notices(now=None):
    now = now or datetime.now(timezone.utc)
    sent = 0
    with Session(ext.engine) as db:
        reachable = {row[0] for row in db.query(ext.PushToken.user_id).distinct().all()}
    with Session(m.engine) as db:
        due = [(u.id, _due(u, now)) for u in db.query(m.User).filter(m.User.id.in_(reachable)).all()] if reachable else []
    for user_id, notice in due:
        if not notice:
            continue
        kind, title, body = notice
        with Session(m.engine) as db:
            db.add(LifecycleNotice(user_id=user_id, kind=kind))
            try:
                db.commit()
            except IntegrityError:
                continue
        ext.notify_user(user_id, "system", title, body, {"event": kind.split(":")[0]})
        sent += 1
    return sent


def check_receipts(post=None, now=None):
    """Remove devices Expo reports as gone. Delivery receipts appear some minutes after sending."""
    now = now or datetime.now(timezone.utc)
    with Session(m.engine) as db:
        waiting = {t.ticket_id: (t.token, _utc(t.created_at)) for t in
                   db.query(PushTicket).filter(PushTicket.created_at <= now - timedelta(minutes=15)).limit(900).all()}
    if not waiting:
        return {"checked": 0, "removed_devices": 0}
    receipts = push.receipts(list(waiting), post=post)
    gone = [waiting[i][0] for i, r in receipts.items() if i in waiting and r.get("status") == "error"
            and (r.get("details") or {}).get("error") == "DeviceNotRegistered"]
    done = [i for i, (_, created) in waiting.items() if i in receipts or created < now - timedelta(days=1)]
    ext.forget_tokens(gone)
    with Session(m.engine) as db:
        db.query(PushTicket).filter(PushTicket.ticket_id.in_(done)).delete(synchronize_session=False)
        db.commit()
    return {"checked": len(done), "removed_devices": len(gone)}
