import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import app.main as m
import app.ext_routes as ext
from app import reminders

NOW = datetime(2026, 6, 15, 12, tzinfo=timezone.utc)


class ReminderTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        m.Base.metadata.create_all(self.engine)
        for target in (m, ext):
            patch = mock.patch.object(target, "engine", self.engine)
            patch.start()
            self.addCleanup(patch.stop)
        with Session(self.engine) as db:
            trial_end = NOW - timedelta(days=m.TRIAL_DAYS)
            db.add(m.User(id="trial", email="t@x.test", trial_started_at=trial_end + timedelta(hours=5)))
            db.add(m.User(id="renew", email="r@x.test", paid_until=NOW + timedelta(days=2)))
            db.add(m.User(id="quiet", email="q@x.test", paid_until=NOW + timedelta(days=20)))
            db.add(m.User(id="nodevice", email="n@x.test", paid_until=NOW + timedelta(days=1)))
            for user in ("trial", "renew", "quiet"):
                db.add(ext.PushToken(user_id=user, token="tok-" + user))
            db.commit()

    def test_each_notice_is_sent_once_to_reachable_users(self):
        with mock.patch.object(ext, "notify_user") as notify:
            self.assertEqual(reminders.send_lifecycle_notices(NOW), 2)
            self.assertEqual(reminders.send_lifecycle_notices(NOW), 0)
        self.assertEqual(sorted(c.args[0] for c in notify.call_args_list), ["renew", "trial"])

    def test_a_gone_device_is_removed_from_its_receipt(self):
        with Session(self.engine) as db:
            db.add(reminders.PushTicket(ticket_id="a", token="tok-trial", created_at=NOW - timedelta(hours=1)))
            db.commit()
        reply = {"data": {"a": {"status": "error", "details": {"error": "DeviceNotRegistered"}}}}
        self.assertEqual(reminders.check_receipts(post=lambda *a: reply, now=NOW), {"checked": 1, "removed_devices": 1})
        with Session(self.engine) as db:
            self.assertIsNone(db.query(ext.PushToken).filter_by(token="tok-trial").first())
            self.assertEqual(db.query(reminders.PushTicket).count(), 0)


if __name__ == "__main__":
    unittest.main()
