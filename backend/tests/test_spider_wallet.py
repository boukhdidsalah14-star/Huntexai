"""Spider Wallet creation: one per account, HUNTX is removed from root, unfinished wallets are never used."""
import os
from unittest import mock

from fastapi import HTTPException
from sqlalchemy.orm import Session

import app.main as m
import app.spider_wallet as sw
import app.trading_routes as tr
from tests.test_billing_push_prefs import DbCase

ADDRESS = "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU"
ENV = {"SPIDER_WALLET_CREATION_ENABLED": "true", "TURNKEY_ORGANIZATION_ID": "parent",
       "TURNKEY_API_PUBLIC_KEY": "02ab", "TURNKEY_API_PRIVATE_KEY": "01", "AUTO_TRADING_WALLETS": ""}
IDENTITY = {"id": "u1", "email": "a@b.c"}


class SpiderWalletTests(DbCase):
    def setUp(self):
        super().setUp()
        self.make_user(paid_days=10)
        self.calls, self.fail = [], None
        self.patches = [mock.patch.dict(os.environ, ENV), mock.patch.object(tr, "engine", self.engine),
                        mock.patch.object(sw.turnkey, "activity", self.activity),
                        mock.patch.object(sw.turnkey, "call", lambda path, body: {"userId": "delegate"}),
                        mock.patch.object(tr, "_audit", lambda *a: None)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        super().tearDown()

    def activity(self, path, kind, organization_id, parameters):
        self.calls.append((path, organization_id, parameters))
        if self.fail == path:
            raise sw.turnkey.SignerError("boom")
        return {"create_sub_organization": {"createSubOrganizationResultV9": {
                    "subOrganizationId": "sub", "wallet": {"addresses": [ADDRESS]}, "rootUserIds": ["owner", "delegate"]}},
                "create_policy": {"createPolicyResult": {"policyId": "p1"}},
                "update_root_quorum": {}}[path]

    def test_funding_needs_a_recovery_page(self):
        with mock.patch.dict(os.environ, {"SPIDER_WALLET_RECOVERY_URL": ""}):
            view = sw.spider_create(IDENTITY)
            self.assertIsNone(view["recovery_url"])
            self.assertIn("Do not add funds", view["notice"])
        with mock.patch.dict(os.environ, {"SPIDER_WALLET_RECOVERY_URL": "https://recover.example/"}):
            view = sw.spider_status(IDENTITY)
        self.assertEqual(view["recovery_url"], "https://recover.example/?org=sub")

    def test_creates_restricts_and_links(self):
        view = sw.spider_create(IDENTITY)
        self.assertEqual((view["status"], view["wallet_address"]), ("READY", ADDRESS))
        self.assertEqual([c[0] for c in self.calls], ["create_sub_organization", "create_policy", "update_root_quorum"])
        self.assertEqual(self.calls[0][2]["rootUsers"][0]["userEmail"], "a@b.c")
        self.assertEqual(self.calls[2][2], {"threshold": 1, "userIds": ["owner"]})
        self.assertEqual(tr._bound_wallet("u1"), ("sub", ADDRESS))
        with Session(self.engine) as db:
            self.assertEqual(db.get(tr.AutoWallet, "u1").wallet_address, ADDRESS)
        sw.spider_create(IDENTITY)
        self.assertEqual(len(self.calls), 3)

    def test_unfinished_wallet_is_unusable_and_resumes_without_a_second_wallet(self):
        self.fail = "update_root_quorum"
        with self.assertRaises(HTTPException):
            sw.spider_create(IDENTITY)
        self.assertIsNone(tr._bound_wallet("u1"))
        self.assertIsNone(sw.spider_status(IDENTITY)["wallet_address"])
        self.fail = None
        self.assertEqual(sw.spider_create(IDENTITY)["status"], "READY")
        names = [c[0] for c in self.calls]
        self.assertEqual(names.count("create_sub_organization"), 1)
        self.assertEqual(names.count("create_policy"), 1)

    def test_off_by_default_and_needs_email(self):
        with mock.patch.dict(os.environ, {"SPIDER_WALLET_CREATION_ENABLED": ""}):
            with self.assertRaises(HTTPException) as off:
                sw.spider_create(IDENTITY)
        self.assertEqual(off.exception.status_code, 503)
        with self.assertRaises(HTTPException) as no_email:
            sw.spider_create({"id": "u1", "email": None})
        self.assertEqual(no_email.exception.status_code, 409)
        self.assertEqual(self.calls, [])

    def test_policy_limits_programs_destinations_and_token_instructions(self):
        condition = sw.policy_condition(ADDRESS)
        for part in (sw.JUPITER, sw.sol.SOLANA_FEE_RECIPIENT, sw.stx.associated_token_address(ADDRESS, m.SOL_MINT),
                     "spl_transfers.count() == 0", "['09', '11']", "i.accounts[1].account_key == '%s'" % ADDRESS):
            self.assertIn(part, condition)
