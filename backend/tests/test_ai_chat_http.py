"""Real HTTP on both sides: a client calls the running HUNTX app, which calls a local stand-in for OpenAI.

The stand-in replays fixed wire data in the shape of the Responses API. Nothing here is a model reply and
nothing contacts OpenAI; it proves request building, stream parsing, retries, fallback and accounting.
"""
import json
import os
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock
from urllib.request import ProxyHandler, Request, build_opener, install_opener

import uvicorn
from sqlalchemy.orm import Session

import app.main as m  # must load before app.ai_chat
import app.ai_chat as chat
from tests.test_assistant_push import RouteCase

USAGE = {"input_tokens": 100, "output_tokens": 20}


def sse(*events):
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events).encode()


def delta(text):
    return {"type": "response.output_text.delta", "delta": text}


def completed():
    return {"type": "response.completed", "response": {"status": "completed", "usage": USAGE}}


class StandIn(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    queue, seen = [], []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.seen.append({"path": self.path, "auth": self.headers["Authorization"], "body": body})
        status, data, truncate = self.queue.pop(0)
        self.send_response(status)
        self.send_header("Content-Type", "text/event-stream" if status == 200 else "application/json")
        self.send_header("Transfer-Encoding", "chunked")
        self.send_header("Connection", "close")
        self.end_headers()
        for i in range(0, len(data), 17):  # split mid-line, as a network would
            piece = data[i:i + 17]
            self.wfile.write(f"{len(piece):x}\r\n".encode() + piece + b"\r\n")
        if not truncate:
            self.wfile.write(b"0\r\n\r\n")
        self.close_connection = True

    def log_message(self, *args):
        pass


def ok(*events, truncate=False):
    return (200, sse(*events), truncate)


def fail(status, code):
    return (status, json.dumps({"error": {"code": code, "message": "x"}}).encode(), False)


class HttpIntegrationTests(RouteCase):
    def setUp(self):
        super().setUp()
        self.user()
        chat._minute._hits.clear()
        install_opener(build_opener(ProxyHandler({})))
        StandIn.queue, StandIn.seen = [], []
        self.openai = ThreadingHTTPServer(("127.0.0.1", 0), StandIn)
        threading.Thread(target=self.openai.serve_forever, daemon=True).start()
        self.extra = [
            mock.patch.object(chat, "OPENAI_URL", f"http://127.0.0.1:{self.openai.server_port}/v1/responses"),
            mock.patch.dict(os.environ, {"OPENAI_API_KEY": "not-a-real-key"}),
            mock.patch.dict(m.app.dependency_overrides, {m.current_user: lambda: {"id": "u1"}}),
        ]
        for p in self.extra:
            p.start()
        self.server = uvicorn.Server(uvicorn.Config(m.app, host="127.0.0.1", port=0, log_level="error"))
        self.thread = threading.Thread(target=self.server.run, daemon=True)
        self.thread.start()
        deadline = time.time() + 10
        while not self.server.started and time.time() < deadline:
            time.sleep(0.02)
        self.base = f"http://127.0.0.1:{self.server.servers[0].sockets[0].getsockname()[1]}"

    def tearDown(self):
        self.server.should_exit = True
        self.thread.join(10)
        self.openai.shutdown()
        self.openai.server_close()
        for p in reversed(self.extra):
            p.stop()
        install_opener(build_opener())
        super().tearDown()

    def send(self, text="hello"):
        request = Request(self.base + "/me/chat/stream", data=json.dumps({"text": text}).encode(), method="POST",
                          headers={"Content-Type": "application/json"})
        with build_opener(ProxyHandler({})).open(request, timeout=30) as response:
            self.assertTrue(response.headers["Content-Type"].startswith("text/event-stream"))
            blocks = response.read().decode().strip().split("\n\n")
        return [(b.split("\n")[0][7:], json.loads(b.split("\n")[1][6:])) for b in blocks]

    def usage(self):
        with Session(self.engine) as db:
            return [(r.input_tokens, r.output_tokens, r.status) for r in db.query(chat.AiUsage).all()]

    def test_tool_round_trip_request_format_and_accounting(self):
        item = {"type": "function_call", "name": "get_portfolio", "call_id": "call_1", "arguments": "{}"}
        StandIn.queue = [ok({"type": "response.output_item.done", "item": item}, completed()),
                         ok(delta("FIXTURE "), delta("TEXT é"), completed())]
        out = self.send()
        self.assertEqual("".join(d["text"] for e, d in out if e == "delta"), "FIXTURE TEXT é")
        self.assertEqual(out[-1], ("done", {"mode": "AI", "model": "gpt-6-luna"}))
        first, second = StandIn.seen
        self.assertEqual((first["path"], first["auth"]), ("/v1/responses", "Bearer not-a-real-key"))
        body = first["body"]
        self.assertEqual((body["model"], body["stream"], body["store"]), ("gpt-6-luna", True, False))
        self.assertEqual(body["reasoning"], {"effort": "low"})
        self.assertEqual(body["include"], ["reasoning.encrypted_content"])
        for tool in body["tools"]:
            self.assertEqual(tool["type"], "function")
            self.assertTrue(tool["strict"])
            self.assertFalse(tool["parameters"]["additionalProperties"])
        self.assertEqual(second["body"]["input"][-2], item)
        self.assertEqual(second["body"]["input"][-1]["call_id"], "call_1")
        self.assertEqual(self.usage(), [(200, 40, "COMPLETED")])

    def test_auth_failure_falls_back_labelled_built_in(self):
        StandIn.queue = [fail(401, "invalid_api_key")]
        out = self.send()
        self.assertEqual(out[-1][1]["mode"], "BUILT_IN")
        self.assertIn("invalid_api_key", out[-1][1]["reason"])
        self.assertEqual(self.usage(), [(0, 0, "FAILED")])

    def test_no_quota_is_not_retried(self):
        StandIn.queue = [fail(429, "insufficient_quota")]
        self.assertEqual(self.send()[-1][1]["mode"], "BUILT_IN")
        self.assertEqual(len(StandIn.seen), 1)

    def test_server_error_is_retried(self):
        StandIn.queue = [fail(500, "server_error"), ok(delta("FIXTURE"), completed())]
        with mock.patch.object(chat.time, "sleep"):
            history = [{"role": "user", "content": "x"}]
            got = list(chat.converse(history, "JARVIS", "en", self.uid, "m", [0, 0, 0], sleep=lambda s: None))
        self.assertEqual(got, [("delta", "FIXTURE")])
        self.assertEqual(len(StandIn.seen), 2)

    def test_dropped_connection_is_reported_and_still_counted(self):
        StandIn.queue = [ok(delta("FIXTURE partial"), truncate=True)]
        out = self.send()
        self.assertEqual(out[-1][0], "error")
        self.assertNotIn("done", [e for e, _ in out])
        (_, tokens_out, status), = self.usage()
        self.assertEqual(status, "FAILED")
        self.assertGreaterEqual(tokens_out, 1500)

    def test_cut_off_reply_is_not_saved_as_complete(self):
        StandIn.queue = [ok(delta("FIXTURE half"), {"type": "response.incomplete", "response": {"usage": USAGE}})]
        out = self.send()
        self.assertEqual(out[-1][0], "error")
        with Session(self.engine) as db:
            self.assertEqual([r.role for r in db.query(chat.ChatMessage).all()], ["user"])
        self.assertEqual(self.usage(), [(100, 20, "FAILED")])


if __name__ == "__main__":
    unittest.main()
