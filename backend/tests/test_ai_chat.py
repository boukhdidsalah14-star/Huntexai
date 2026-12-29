"""Responses API chat. OpenAI is replaced by scripted events: these tests never call the real service."""
import json
import os
import unittest
from unittest import mock
from urllib.error import HTTPError

from fastapi import HTTPException
from sqlalchemy.orm import Session

import app.main as m  # must load before app.ai_chat, which main imports at its end
import app.ai_chat as chat
from tests.test_assistant_push import RouteCase

USAGE = {"input_tokens": 10, "output_tokens": 5}


def reply(text):
    return [{"type": "response.output_text.delta", "delta": text},
            {"type": "response.completed", "response": {"output": [], "usage": USAGE}}]


def call(name, args):
    item = {"type": "function_call", "name": name, "call_id": "c1", "arguments": json.dumps(args)}
    return [{"type": "response.output_item.done", "item": item},
            {"type": "response.completed", "response": {"usage": USAGE}}]


def http_error(code):
    return HTTPError("u", code, "x", {}, None)


class ChatTests(RouteCase):
    def setUp(self):
        super().setUp()
        chat._minute._hits.clear()
        self.sent = []
        self.env = mock.patch.dict(os.environ, {"OPENAI_API_KEY": "test-key", "AI_REQUESTS_PER_MINUTE": "50"})
        self.env.start()
        self.user()

    def tearDown(self):
        self.env.stop()
        super().tearDown()

    def script(self, *rounds):
        queue = list(rounds)

        def events(payload, key):
            self.sent.append(json.loads(json.dumps(payload)))
            step = queue.pop(0)
            if isinstance(step, Exception):
                raise step
            yield from step

        return mock.patch.object(chat, "openai_events", events)

    def send(self, text="hello", **extra):
        response = chat.chat_stream({"text": text, **extra}, self.uid)

        async def read():
            return [chunk async for chunk in response.body_iterator]

        import asyncio
        out = []
        for chunk in asyncio.run(read()):
            head, data = chunk.strip().split("\n", 1)
            out.append((head[7:], json.loads(data[6:])))
        return out

    def test_streams_stores_history_and_counts_tokens(self):
        with self.script(reply("Hi there"), reply("Again")):
            first = self.send("hello", identity="JARVIS")
            session_id = first[0][1]["id"]
            self.send("more", session_id=session_id, identity="JARVIS")
        self.assertEqual(first[-1], ("done", {"mode": "AI", "model": "gpt-6-luna"}))
        self.assertEqual([x["content"] for x in self.sent[1]["input"]], ["hello", "Hi there", "more"])
        self.assertFalse(self.sent[0]["store"])
        self.assertIn("You are Atlas", self.sent[0]["instructions"])
        self.assertEqual(chat.usage_today("u1"), (2, 30))
        self.assertEqual(len(chat.chat_session(session_id, self.uid)["messages"]), 4)

    def test_personas_and_models_are_distinct_and_configurable(self):
        self.assertEqual(len(set(chat.PERSONAS.values())), 3)
        with mock.patch.dict(os.environ, {"OPENAI_MODEL": "a", "OPENAI_MODEL_OVERLORD": "b"}):
            self.assertEqual((chat.model_for("JARVIS"), chat.model_for("OVERLORD")), ("a", "b"))

    def test_signal_history_tool_returns_only_this_users_recommendations(self):
        with self.script(call("get_signals", {}), reply("No signal history yet")):
            out = self.send("show my HUNTX signals")
        self.assertIn(("tool", {"name": "get_signals"}), out)
        result = self.sent[1]["input"][-1]
        self.assertEqual(result["type"], "function_call_output")
        self.assertEqual(json.loads(result["output"])["plan"], "trial")

    def test_no_tool_can_trade_or_change_settings(self):
        names = {t["name"] for t in chat.TOOLS}
        self.assertEqual(names, set(chat.HANDLERS))
        self.assertTrue(all(n.startswith(("get_", "analyze_", "search_")) for n in names))
        self.assertIn("error", json.loads(chat.run_tool("execute_trade", "{}", self.uid)))

    def test_research_tools_exclude_personal_wallet_portfolio_and_trading_controls(self):
        names = {tool["name"] for tool in chat.TOOLS}
        self.assertEqual(names, {"get_market_snapshot", "analyze_token", "search_trend_subject", "get_wallet", "get_signals"})
        self.assertFalse({"get_portfolio", "get_trading_status"} & names)

    def test_token_analysis_dispatches_to_the_selected_supported_chain(self):
        sol = {"chain": "solana", "address": "SolMint"}
        eth = {"chain": "ethereum", "address": "0x" + "a" * 40}
        with mock.patch.object(chat.ext, "token_intelligence", return_value={"chain": "solana"}) as sol_check:
            self.assertEqual(json.loads(chat.run_tool("analyze_token", json.dumps(sol), self.uid))["chain"], "solana")
        sol_check.assert_called_once_with("SolMint", "CONFIRMED_OPPORTUNITY", self.uid)
        with mock.patch.object(chat.ext, "evm_token_intelligence", return_value={"chain": "ethereum"}) as evm_check:
            self.assertEqual(json.loads(chat.run_tool("analyze_token", json.dumps(eth), self.uid))["chain"], "ethereum")
        evm_check.assert_called_once_with("ethereum", eth["address"], self.uid)

    def test_trend_subject_tool_calls_the_public_crawler(self):
        report = {"query": "viral frog", "dataState": "LIVE", "resultCount": 4}
        with mock.patch.object(chat, "search_trend_subject", return_value=report) as search:
            out = json.loads(chat.run_tool("search_trend_subject", json.dumps({"query": "viral frog"}), self.uid))
        search.assert_called_once_with("viral frog")
        self.assertEqual(out["dataState"], "LIVE")

    def test_retries_then_succeeds(self):
        with self.script(http_error(503), reply("ok")), mock.patch.object(chat.time, "sleep"):
            history = [{"role": "user", "content": "x"}]
            got = list(chat.converse(history, "JARVIS", "en", self.uid, "m", [0, 0, 0], sleep=lambda s: None))
        self.assertEqual(got, [("delta", "ok")])

    def test_failure_falls_back_and_is_labelled_built_in(self):
        with self.script(http_error(401)):
            out = self.send("hello")
        self.assertEqual(out[-1][1]["mode"], "BUILT_IN")
        self.assertNotIn("test-key", json.dumps(out))

    def test_without_a_key_nothing_is_called_AI(self):
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": ""}), self.script():
            out = self.send("hello")
        self.assertEqual(out[-1][1]["mode"], "BUILT_IN")
        self.assertEqual(self.sent, [])

    def test_partial_reply_is_reported_and_not_stored(self):
        with self.script([{"type": "response.output_text.delta", "delta": "Hal"}]):
            out = self.send("hello")
        self.assertEqual(out[-1][0], "error")
        self.assertEqual(len(chat.chat_session(out[0][1]["id"], self.uid)["messages"]), 1)

    def test_stop_command_works_without_the_model(self):
        with self.script():
            self.send("emergency stop")
        self.assertTrue(m.get_emergency_stop(self.uid)["active"])

    def test_daily_limit(self):
        with mock.patch.dict(os.environ, {"AI_DAILY_REQUESTS_TRIAL": "1"}), self.script(reply("a")):
            self.send("one")
            with self.assertRaises(HTTPException) as ctx:
                self.send("two")
        self.assertEqual(ctx.exception.status_code, 429)

    def test_other_users_cannot_read_or_continue_a_chat(self):
        with self.script(reply("a")):
            session_id = self.send("one")[0][1]["id"]
        with self.assertRaises(HTTPException):
            chat.chat_session(session_id, {"id": "u2"})
        with self.assertRaises(HTTPException):
            chat.delete_chat_session(session_id, {"id": "u2"})

    def test_wallet_secrets_are_rejected_before_storage(self):
        with self.assertRaises(HTTPException):
            self.send("my seed phrase is apple")
        with Session(self.engine) as db:
            self.assertEqual(db.query(chat.ChatMessage).count(), 0)


if __name__ == "__main__":
    unittest.main()
