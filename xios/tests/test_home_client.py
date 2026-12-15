import contextlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from home_client import HomeClient, HomeError, PendingStore, _digest
import xi


class HomeFixture(BaseHTTPRequestHandler):
    def respond(self, code, value):
        raw = json.dumps(value).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def authenticated(self):
        if self.headers.get("Authorization") != "Bearer " + "a" * 64:
            self.respond(401, {"error": "Pairing required"})
            return False
        return True

    def do_GET(self):
        if not self.authenticated():
            return
        path = urlsplit(self.path)
        state = self.server.state
        if path.path == "/api/status":
            result = {"carrier": "xi-home", "carrier_version": "0.9.11", "protocol": 3,
                      "machine_only": True, "nodes": 12, "capsules": 2}
            result.update(state.get("status_override") or {})
            self.respond(200, result)
            return
        if path.path != "/api/home/living":
            self.respond(404, {})
            return
        query = parse_qs(path.query)
        if query.get("models") == ["1"]:
            self.respond(200, {"provider": "local Ollama", "models": ["local:1b", "remote:cloud"],
                               "braid_models": ["local:1b"]})
        elif query.get("id"):
            thread = state["threads"].get(query["id"][0])
            self.respond(200 if thread else 400, {"thread": thread} if thread else {"error": "No thread"})
        else:
            self.respond(200, {"schema": "xi.home.living-room.v1",
                               "threads": [{"id": row["id"], "title": row["title"],
                                            "revision": row["metadata"]["revision"]}
                                           for row in state["threads"].values()]})

    def do_POST(self):
        if not self.authenticated():
            return
        if self.path != "/api/home/living":
            self.respond(404, {})
            return
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        state = self.server.state
        state["posts"].append(data)
        if state.pop("drop_before_commit", False):
            self.close_connection = True
            return
        if data["operation"] == "create":
            ident = "home.record." + _digest(["memory", data["request_id"]])
            row = {"id": ident, "title": data["title"], "metadata": {
                "module": "memory", "record_id": data["request_id"], "revision": 1,
                "fields": {"type": "living_thread", "events": []}}}
            state["threads"][ident] = row
            value = {"record": {"id": ident, "revision": 1, "revision_id": "revision.one"},
                     "value": {"created": True}}
        elif data["operation"] == "turn":
            row = state["threads"][data["id"]]
            if data["expected_revision"] != row["metadata"]["revision"]:
                self.respond(409, {"error": "Revision changed"})
                return
            event = {"kind": "turn", "request_sha256": _digest(data["request_id"]),
                     "receipt_sha256": "receipt." + data["request_id"],
                     "answer": "Return: " + data["prompt"], "model": data["model"]}
            row["metadata"]["fields"]["events"].append(event)
            row["metadata"]["revision"] += 1
            value = {"record": {"id": row["id"], "revision": row["metadata"]["revision"]},
                     "value": {"event": event}}
        else:
            self.respond(400, {"error": "Unsupported operation"})
            return
        if state.pop("drop_next", False):
            self.close_connection = True
            return
        self.respond(200, value)

    def log_message(self, *args):
        pass


class HomeClientTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), HomeFixture)
        cls.worker = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.worker.join(timeout=3)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        secret = Path(self.temp.name) / "mobile-session"
        secret.write_text("a" * 64, encoding="ascii")
        secret.chmod(0o600)
        self.client = HomeClient(port=self.server.server_port, token_file=secret)
        self.store = PendingStore(Path(self.temp.name) / "state")
        self.server.state = {"threads": {}, "posts": []}

    def test_existing_home_contract_new_thread_and_local_turn(self):
        self.assertEqual(self.client.status()["state"], "contract_matched")
        self.assertFalse(self.store.directory.exists())
        self.assertEqual(self.client.models(), ["local:1b"])
        opened = self.client.create("Still with", self.store)
        self.assertEqual(self.store.read(), None)
        self.assertEqual(self.client.threads()[0]["id"], opened["thread_id"])
        answer = self.client.turn(opened["thread_id"], "local:1b", "Hello", self.store)
        self.assertEqual(answer["answer"], "Return: Hello")
        self.assertEqual(answer["revision"], 2)
        self.assertEqual(self.server.state["posts"][-1]["home_tools"], False)
        self.assertIsNone(self.store.read())

    def test_shell_status_uses_exact_home_handshake(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            code = xi.execute(["home", "status", "--port", str(self.server.server_port),
                               "--token-file", str(self.client.token_file)])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output.getvalue())["carrier_version"], "0.9.11")
        self.assertFalse(self.store.directory.exists())

    def test_interrupted_turn_recovers_without_second_inference(self):
        opened = self.client.create("Recovery", self.store)
        self.server.state["drop_next"] = True
        with self.assertRaises(HomeError):
            self.client.turn(opened["thread_id"], "local:1b", "private prompt", self.store)
        pending = self.store.read()
        self.assertEqual(pending["kind"], "turn")
        self.assertNotIn("private prompt", self.store.path.read_text())
        posted = len(self.server.state["posts"])
        recovered = self.client.recover(self.store)
        self.assertEqual(recovered["state"], "committed")
        self.assertEqual(recovered["answer"], "Return: private prompt")
        self.assertEqual(len(self.server.state["posts"]), posted)
        self.assertIsNone(self.store.read())

    def test_contract_mismatch_refuses_to_mutate(self):
        self.server.state["status_override"] = {"carrier": "other"}
        with self.assertRaises(HomeError):
            self.client.create("No false owner", self.store)
        self.assertFalse(self.store.directory.exists())
        self.assertEqual(self.server.state["posts"], [])

    def test_remote_model_alias_refused(self):
        opened = self.client.create("Local only", self.store)
        with self.assertRaises(HomeError):
            self.client.turn(opened["thread_id"], "remote:cloud", "Hello", self.store)
        self.assertEqual(len(self.server.state["posts"]), 1)
        self.assertIsNone(self.store.read())

    def test_unresolved_turn_blocks_automatic_retry(self):
        opened = self.client.create("Hold the thread", self.store)
        self.server.state["drop_before_commit"] = True
        with self.assertRaises(HomeError):
            self.client.turn(opened["thread_id"], "local:1b", "first invitation", self.store)
        posted = len(self.server.state["posts"])
        self.assertEqual(self.client.recover(self.store)["state"], "unresolved")
        with self.assertRaises(HomeError):
            self.client.turn(opened["thread_id"], "local:1b", "second invitation", self.store)
        self.assertEqual(len(self.server.state["posts"]), posted)
        self.assertIsNotNone(self.store.read())
        request_id = self.store.read()["request_id"]
        with self.assertRaises(HomeError):
            self.client.release(self.store, request_id)
        self.assertIsNotNone(self.store.read())
        receipt = self.client.release(self.store, request_id, accept_uncertainty=True)
        self.assertEqual(receipt["state"], "owner_released_unresolved")
        self.assertIsNone(self.store.read())
        self.assertEqual(json.loads((self.store.directory / "decisions.jsonl").read_text())["request_id"], request_id)

    def test_interrupted_create_recovers_without_second_post(self):
        self.server.state["drop_next"] = True
        with self.assertRaises(HomeError):
            self.client.create("Uncertain create", self.store)
        posted = len(self.server.state["posts"])
        self.assertEqual(self.client.recover(self.store)["state"], "committed")
        self.assertEqual(len(self.server.state["posts"]), posted)
        self.assertIsNone(self.store.read())


if __name__ == "__main__":
    unittest.main()
