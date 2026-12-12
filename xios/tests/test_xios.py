import contextlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import xi  # noqa: E402


class ProtocolTest(unittest.TestCase):
    def test_same_dispatcher_as_kernel(self):
        executable = xi.BOOTLAB / "build" / "protocol-host"
        result = subprocess.run([executable], input="help\nstatus\nping\nanchor\necho still with\nwhat\npoweroff\n",
                                text=True, capture_output=True, check=True)
        for phrase in ("help | status", "memory volatile; no filesystem", "pong",
                       "∴Ω⧂", "still with", "ERR unknown command", "XiOS poweroff requested"):
            self.assertIn(phrase, result.stdout)

    def test_bounded_line(self):
        executable = xi.BOOTLAB / "build" / "protocol-host"
        result = subprocess.run([executable], input="a" * 128 + "\nping\npoweroff\n",
                                text=True, capture_output=True, check=True)
        self.assertIn("ERR line too long", result.stdout)
        self.assertIn("pong", result.stdout)


class _Handler(BaseHTTPRequestHandler):
    seen = []

    def do_GET(self):
        self.seen.append((self.path, self.headers.get("Authorization")))
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "http://example.com/private")
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"status":"ready","version":"0.9.14","secret":"private"}')

    def log_message(self, *args):
        pass


class ShellTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.worker = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.worker.join(timeout=3)

    def setUp(self):
        _Handler.seen.clear()

    def test_local_status_is_inspection_only(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"MYTHOS_HOME": directory}):
            status = xi.local_status()
            self.assertTrue(status["home_directory_present"])
            self.assertFalse(status["home_session_file_present"])
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_rejects_remote_destination_before_reading_secret(self):
        for url in ("https://127.0.0.1:8766/health", "http://example.com:8766/health",
                    "http://127.0.0.1.example.com:8766/health", "http://127.0.0.2:8766/health?x=1"):
            with self.assertRaises(ValueError):
                xi.probe_home(url, Path("missing-secret"))
        self.assertEqual(_Handler.seen, [])

    def test_bearer_read_only_and_small_status(self):
        with tempfile.TemporaryDirectory() as directory:
            secret = Path(directory) / "mobile-session"
            secret.write_text("a" * 64 + "\n", encoding="ascii")
            secret.chmod(0o600)
            url = f"http://127.0.0.1:{self.server.server_port}/health"
            result = xi.probe_home(url, secret)
            self.assertEqual(result["http_status"], 200)
            self.assertEqual(result["reported_status"], "ready")
            self.assertEqual(result["service_identity"], "unverified")
            self.assertNotIn("secret", result)
            self.assertEqual(_Handler.seen, [("/health", "Bearer " + "a" * 64)])

    def test_redirect_refused_with_bearer(self):
        with tempfile.TemporaryDirectory() as directory:
            secret = Path(directory) / "mobile-session"
            secret.write_text("b" * 64, encoding="ascii")
            secret.chmod(0o600)
            result = xi.probe_home(f"http://127.0.0.1:{self.server.server_port}/redirect", secret)
            self.assertEqual(result["http_status"], 302)
            self.assertEqual(result["service_identity"], "unverified")
            self.assertEqual(len(_Handler.seen), 1)

    def test_rejected_home_response_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            secret = Path(directory) / "mobile-session"
            secret.write_text("a" * 64, encoding="ascii")
            secret.chmod(0o600)
            url = f"http://127.0.0.1:{self.server.server_port}/redirect"
            with contextlib.redirect_stdout(io.StringIO()) as output:
                code = xi.execute(["home", "status", "--url", url, "--token-file", str(secret)])
            self.assertEqual(code, 1)
            self.assertEqual(json.loads(output.getvalue())["http_status"], 302)

    def test_explicit_token_file_required(self):
        with self.assertRaises(ValueError):
            xi.probe_home(f"http://127.0.0.1:{self.server.server_port}/health", None)
        self.assertEqual(_Handler.seen, [])

    def test_symlink_and_world_readable_secret_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            secret = Path(directory) / "mobile-session"
            secret.write_text("c" * 64, encoding="ascii")
            secret.chmod(0o644)
            with self.assertRaises(ValueError):
                xi._read_token(secret)
            secret.chmod(0o600)
            link = Path(directory) / "link"
            link.symlink_to(secret)
            with self.assertRaises(OSError):
                xi._read_token(link)


if __name__ == "__main__":
    unittest.main()
