"""Account deletion removes personal data, keeps anonymised money records and cannot reset a trial."""
import time
from datetime import datetime, timezone
from unittest import mock

from fastapi import HTTPException
from sqlalchemy.orm import Session

import app.main as m
import app.account as account
import app.ext_routes as ext
import app.trading_routes as tr
from tests.test_billing_push_prefs import DbCase


class AccountDeletionTests(DbCase):
    def setUp(self):
        super().setUp()
        self.quiet = [mock.patch.object(account.sol, "reconcile_submitted", lambda uid: None),
                      mock.patch.object(account.evm, "reconcile_evm", lambda uid: None),
                      mock.patch.dict("os.environ", {"NEON_API_KEY": ""})]
        for p in self.quiet:
            p.start()
        self.make_user(trial_days_ago=20)

    def tearDown(self):
        for p in reversed(self.quiet):
            p.stop()
        super().tearDown()

    def add(self, *rows):
        with Session(self.engine) as db:
            db.add_all(rows)
            db.commit()

    def count(self, model, **where):
        with Session(self.engine) as db:
            return db.query(model).filter_by(**where).count()

    def delete(self, **extra):
        return account.delete_account({"confirm": "DELETE", **extra}, self.uid)

    def test_every_user_table_is_classified(self):
        handled = {model.__tablename__ for model in account.DELETE + account.ANONYMIZE}
        owned = {t.name for t in m.Base.metadata.sorted_tables if "user_id" in t.columns}
        self.assertEqual(owned - handled, set())

    def test_requires_confirmation(self):
        with self.assertRaises(HTTPException) as ctx:
            account.delete_account({}, self.uid)
        self.assertEqual(ctx.exception.status_code, 422)
        self.assertEqual(self.count(m.User), 1)

    def test_deletes_personal_data_and_anonymises_payments(self):
        self.add(m.WatchlistItem(user_id="u1", chain_id="solana", token_address="t"),
                 m.WatchlistItem(user_id="u2", chain_id="solana", token_address="t"),
                 ext.PaymentInvoice(user_id="u1", reference="ref", amount="30", mint="m", wallet="w", days=30, status="PAID"),
                 ext.PaymentPayer(reference="ref", wallet="payer"))
        result = self.delete()
        self.assertTrue(result["data_deleted"])
        self.assertFalse(result["sign_in_removed"])
        self.assertEqual(self.count(m.User), 0)
        self.assertEqual(self.count(m.WatchlistItem, user_id="u1"), 0)
        self.assertEqual(self.count(m.WatchlistItem, user_id="u2"), 1)
        self.assertEqual(self.count(ext.PaymentPayer), 0)
        with Session(self.engine) as db:
            self.assertTrue(db.query(ext.PaymentInvoice).one().user_id.startswith("deleted-"))

    def test_pending_automatic_order_blocks_deletion(self):
        self.add(tr.AutoJob(job_key="k", user_id="u1", side="BUY", mint="m", status="SUBMITTED"))
        with self.assertRaises(HTTPException) as ctx:
            self.delete()
        self.assertEqual(ctx.exception.status_code, 409)
        self.assertEqual(self.count(m.User), 1)

    def test_old_token_is_refused_and_trial_does_not_restart(self):
        with Session(self.engine) as db:
            started = db.get(m.User, "u1").trial_started_at
        old = {"sub": "u1", "email": "a@b.c", "iat": int(time.time()) - 60}
        self.delete()
        with self.assertRaises(HTTPException) as ctx:
            m.current_user(old)
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertEqual(self.count(m.User), 0)
        m.current_user({"sub": "u1", "email": "a@b.c", "iat": int(datetime.now(timezone.utc).timestamp()) + 5})
        with Session(self.engine) as db:
            self.assertEqual(db.get(m.User, "u1").trial_started_at.replace(tzinfo=None), started.replace(tzinfo=None))
