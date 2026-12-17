"""XiOS shell adapter for the existing paired Xi Home mobile engine.

The server owns the graph and journal. This client keeps only an outstanding
request ID and hashes so an interrupted turn cannot be submitted twice.
"""

import hashlib
import ipaddress
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import re
import stat
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPHandler, HTTPRedirectHandler, ProxyHandler, Request, build_opener
from uuid import uuid4


HOME_PORT = 8777  # Xi Home mobile engine 0.9.11; carried by OneOS 0.9.14
HOME_PROTOCOL = 3
THREAD_ID = re.compile(r"home\.record\.[a-f0-9]{64}\Z")


class HomeError(Exception):
    pass


class HomeHTTPError(HomeError):
    def __init__(self, status):
        self.status = status
        super().__init__(f"Home returned HTTP {status}")


class RefuseRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def _loopback_url(url):
    parts = urlsplit(url)
    if parts.scheme != "http" or not parts.hostname or parts.username or parts.password:
        raise ValueError("Use a numeric loopback HTTP URL with a port and path")
    try:
        if not ipaddress.ip_address(parts.hostname).is_loopback or not (1 <= parts.port <= 65535):
            raise ValueError("Use a numeric loopback address and valid port")
    except (ValueError, TypeError) as exc:
        raise ValueError("Use a numeric loopback address and valid port") from exc
    if parts.fragment or parts.query or not parts.path.startswith("/") or parts.path.startswith("//"):
        raise ValueError("Use an absolute path without query or fragment")
    return url


def _read_token(path):
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
            raise ValueError("token file must be a private regular file (mode 0600)")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            value = stream.read(67)
        if len(value) > 66 or not (
            len(value) in (64, 65, 66) and
            all(c in b"0123456789abcdef" for c in value[:64]) and
            value[64:] in (b"", b"\n", b"\r\n")
        ):
            raise ValueError("token file must contain exactly 64 lower-case hex characters")
        return value[:64].decode("ascii")
    finally:
        os.close(fd)


def probe_home(url, token_file, timeout=3):
    """Compatibility probe for arbitrary local HTTP routes; no Home identity claim."""
    _loopback_url(url)
    if token_file is None:
        raise ValueError("an existing private token file is required for this probe")
    headers = {"Accept": "application/json", "Authorization": "Bearer " + _read_token(token_file)}
    opener = build_opener(ProxyHandler({}), RefuseRedirect(), HTTPHandler())
    try:
        with opener.open(Request(url, headers=headers, method="GET"), timeout=timeout) as response:
            payload = response.read(4097)
            if len(payload) > 4096:
                raise ValueError("Home response too large")
            result = {"http_status": response.status, "url": url, "service_identity": "unverified"}
            try:
                data = json.loads(payload)
            except (ValueError, UnicodeDecodeError):
                data = None
            if isinstance(data, dict):
                if data.get("status") in ("ok", "ready", "running", "healthy", "active", "degraded", "stopped"):
                    result["reported_status"] = data["status"]
                for key in ("ok", "healthy"):
                    if isinstance(data.get(key), bool):
                        result["reported_" + key] = data[key]
                version = data.get("version")
                if isinstance(version, str) and re.fullmatch(r"[a-zA-Z0-9._-]{1,32}", version):
                    result["reported_version"] = version
            return result
    except HTTPError as exc:
        return {"http_status": exc.code, "url": url, "service_identity": "unverified"}


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _digest(value):
    return hashlib.sha256(_canonical(value).encode()).hexdigest()


def _default_token():
    return Path(os.environ.get("MYTHOS_HOME", str(Path.home() / ".mythos"))).expanduser() / "mobile-session"


class PendingStore:
    """A private client outbox, not a second Home database or conversation log."""

    def __init__(self, directory=None):
        self.directory = Path(directory or os.environ.get("XI_SHELL_STATE_DIR", Path.home() / ".xi-shell"))
        self.path = self.directory / "pending.json"

    def read(self):
        try:
            fd = os.open(self.path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        except FileNotFoundError:
            return None
        try:
            mode = os.fstat(fd).st_mode
            if not stat.S_ISREG(mode) or mode & 0o077:
                raise HomeError("Private pending request is not a protected regular file")
            with os.fdopen(fd, "rb", closefd=False) as stream:
                raw = stream.read(8193)
            if len(raw) > 8192:
                raise HomeError("Pending request is too large; inspect it before continuing")
            data = json.loads(raw)
            if (not isinstance(data, dict) or data.get("kind") not in ("create", "turn")
                    or not isinstance(data.get("request_id"), str)
                    or not THREAD_ID.fullmatch(str(data.get("thread_id", "")))):
                raise HomeError("Pending request is invalid; inspect it before continuing")
            return data
        except (UnicodeError, ValueError) as exc:
            raise HomeError("Pending request cannot be read safely") from exc
        finally:
            os.close(fd)

    def begin(self, data):
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        mode = self.directory.lstat().st_mode
        if not stat.S_ISDIR(mode) or mode & 0o077:
            raise HomeError("Xi shell state directory must be private (mode 0700)")
        raw = (_canonical(data) + "\n").encode()
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        try:
            fd = os.open(self.path, flags, 0o600)
        except FileExistsError as exc:
            raise HomeError("An unresolved Home request exists; run xi home recover") from exc
        try:
            with os.fdopen(fd, "wb", closefd=False) as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(fd)
        finally:
            os.close(fd)
        self._sync_directory()

    def finish(self, request_id):
        pending = self.read()
        if not pending or pending["request_id"] != request_id:
            raise HomeError("Pending request changed; do not discard it")
        self.path.unlink()
        self._sync_directory()

    def release(self, request_id):
        pending = self.read()
        if not pending or pending["request_id"] != request_id:
            raise HomeError("The pending request ID must match exactly")
        receipt = {"action": "owner_released_unresolved", "kind": pending["kind"],
                   "request_id": request_id, "thread_id": pending["thread_id"],
                   "at": datetime.now(timezone.utc).isoformat()}
        path = self.directory / "decisions.jsonl"
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(path, flags, 0o600)
        try:
            mode = os.fstat(fd).st_mode
            if not stat.S_ISREG(mode) or mode & 0o077:
                raise HomeError("Decision log must be a private regular file")
            with os.fdopen(fd, "ab", closefd=False) as stream:
                stream.write((_canonical(receipt) + "\n").encode())
                stream.flush()
                os.fsync(fd)
        finally:
            os.close(fd)
        self.finish(request_id)
        return receipt

    def _sync_directory(self):
        fd = os.open(self.directory, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


class HomeClient:
    """The source-verified 0.9.11 mobile API, on this host's loopback only."""

    def __init__(self, port=HOME_PORT, token_file=None, timeout=3):
        if type(port) is not int or not 1 <= port <= 65535:
            raise HomeError("Home port must be 1–65535")
        self.base = f"http://127.0.0.1:{port}"
        self.token_file = Path(token_file) if token_file is not None else _default_token()
        self.timeout = timeout
        self.opener = build_opener(ProxyHandler({}), RefuseRedirect(), HTTPHandler())

    def _json(self, path, query=None, payload=None, *, max_bytes=160_000, timeout=None):
        if path not in ("/api/status", "/api/home/living"):
            raise HomeError("This shell has no authority for that route")
        if query and (path != "/api/home/living" or set(query) - {"id", "models"}):
            raise HomeError("Unsupported Home query")
        url = self.base + path + (("?" + urlencode(query)) if query else "")
        headers = {"Authorization": "Bearer " + _read_token(self.token_file), "Accept": "application/json"}
        if payload is not None:
            if path != "/api/home/living":
                raise HomeError("Only Living Room turns are writable")
            headers["Content-Type"] = "application/json"
            body = _canonical(payload).encode()
        else:
            body = None
        request = Request(url, headers=headers, data=body, method="POST" if body is not None else "GET")
        try:
            with self.opener.open(request, timeout=timeout or self.timeout) as response:
                raw = response.read(max_bytes + 1)
                if len(raw) > max_bytes:
                    raise HomeError("Home response exceeded the bounded size")
                obj = json.loads(raw)
                if not isinstance(obj, dict):
                    raise HomeError("Home returned a non-object response")
                return obj
        except HTTPError as exc:
            raise HomeHTTPError(exc.code) from exc
        except (URLError, OSError, ValueError) as exc:
            raise HomeError("Home did not return a complete JSON response; pending writes need recovery") from exc

    def status(self):
        result = self._json("/api/status", max_bytes=65_536)
        if (result.get("carrier") != "xi-home" or type(result.get("protocol")) is not int
                or result["protocol"] != HOME_PROTOCOL or result.get("machine_only") is not True):
            raise HomeError("Home API identity or protocol differs from the inspected mobile engine")
        version = result.get("carrier_version")
        if not isinstance(version, str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
            raise HomeError("Home carrier version is missing or invalid")
        nodes, capsules = result.get("nodes"), result.get("capsules")
        if any(type(n) is not int or n < 0 for n in (nodes, capsules)):
            raise HomeError("Home returned invalid node counts")
        return {"state": "contract_matched", "carrier": "xi-home", "protocol": HOME_PROTOCOL,
                "carrier_version": version, "nodes": nodes, "capsules": capsules,
                "transport": "authenticated loopback"}

    def models(self):
        self.status()
        data = self._json("/api/home/living", {"models": "1"})
        names = data.get("braid_models")
        if data.get("provider") != "local Ollama" or not isinstance(names, list):
            raise HomeError("Local model inventory did not match the Home contract")
        return [n for n in names if isinstance(n, str) and 0 < len(n) <= 200
                and not n.casefold().endswith((":cloud", "-cloud"))
                and not any(s in n.casefold() for s in ("embed", "rerank"))]

    def threads(self):
        self.status()
        data = self._json("/api/home/living")
        if data.get("schema") != "xi.home.living-room.v1" or not isinstance(data.get("threads"), list):
            raise HomeError("Living Room thread list did not match the Home contract")
        return [{"id": row["id"], "title": row.get("title", ""), "revision": row.get("revision")}
                for row in data["threads"] if isinstance(row, dict) and
                THREAD_ID.fullmatch(str(row.get("id", "")))]

    def thread(self, thread_id):
        if not isinstance(thread_id, str) or not THREAD_ID.fullmatch(thread_id):
            raise HomeError("Select a Living Room thread ID from xi home threads")
        data = self._json("/api/home/living", {"id": thread_id})
        row = data.get("thread")
        meta = row.get("metadata") if isinstance(row, dict) else None
        fields = meta.get("fields") if isinstance(meta, dict) else None
        record_id = meta.get("record_id") if isinstance(meta, dict) else None
        if (not isinstance(meta, dict) or row.get("id") != thread_id or
                meta.get("module") != "memory" or not isinstance(fields, dict) or
                fields.get("type") != "living_thread" or not isinstance(record_id, str) or
                thread_id != "home.record." + _digest(["memory", record_id]) or
                type(meta.get("revision")) is not int or meta["revision"] < 1):
            raise HomeError("This record is not an intact Living Room thread")
        return row

    def create(self, title, store):
        if not isinstance(title, str) or not 0 < len(title.strip()) <= 200:
            raise HomeError("Give the new thread a title of 1–200 characters")
        if store.read():
            raise HomeError("An unresolved request exists; recover it before opening a thread")
        self.status()
        request_id = uuid4().hex
        thread_id = "home.record." + _digest(["memory", request_id])
        data = {"operation": "create", "request_id": request_id, "title": title.strip(), "sources": []}
        store.begin({"kind": "create", "request_id": request_id, "thread_id": thread_id,
                     "title_sha256": hashlib.sha256(title.strip().encode()).hexdigest()})
        result = self._json("/api/home/living", payload=data, timeout=30)
        record = result.get("record", {})
        if not isinstance(record, dict) or record.get("id") != thread_id or record.get("revision") != 1:
            raise HomeError("New thread receipt differs from the requested thread; recover before continuing")
        store.finish(request_id)
        return {"thread_id": thread_id, "revision": 1, "receipt": record.get("revision_id")}

    def turn(self, thread_id, model, prompt, store, *, tools=False):
        if not isinstance(prompt, str) or not 0 < len(prompt.strip()) <= 2400:
            raise HomeError("Give a prompt of 1–2400 characters")
        if store.read():
            raise HomeError("An unresolved request exists; recover it before another turn")
        if model not in self.models():
            raise HomeError("Select an installed local model from xi home models")
        row = self.thread(thread_id)
        revision = row["metadata"]["revision"]
        request_id = uuid4().hex
        data = {"operation": "turn", "id": thread_id, "request_id": request_id,
                "expected_revision": revision, "prompt": prompt.strip(), "model": model,
                "provider": "local", "direct": True, "home_tools": bool(tools), "history": True}
        store.begin({"kind": "turn", "request_id": request_id, "thread_id": thread_id,
                     "expected_revision": revision,
                     "prompt_sha256": hashlib.sha256(prompt.strip().encode()).hexdigest()})
        result = self._json("/api/home/living", payload=data, max_bytes=200_000, timeout=180)
        record, value = result.get("record", {}), result.get("value", {})
        event = value.get("event", {}) if isinstance(value, dict) else {}
        if (not isinstance(record, dict) or not isinstance(event, dict) or
                record.get("id") != thread_id or record.get("revision") != revision + 1 or
                event.get("request_sha256") != _digest(request_id) or event.get("kind") != "turn"):
            raise HomeError("Turn receipt differs from the request; recover before continuing")
        store.finish(request_id)
        return {"state": "committed", "thread_id": thread_id, "revision": record["revision"],
                "receipt": event.get("receipt_sha256"), "answer": event.get("answer"),
                "model": event.get("model")}

    def recover(self, store):
        pending = store.read()
        if not pending:
            return {"state": "no_pending_request"}
        self.status()
        try:
            row = self.thread(pending["thread_id"])
        except HomeHTTPError as exc:
            if pending["kind"] == "create" and exc.status == 400:
                return {"state": "unresolved", "kind": "create", "pending_retained": True}
            raise
        if pending["kind"] == "create":
            if row["metadata"].get("record_id") == pending["request_id"]:
                store.finish(pending["request_id"])
                return {"state": "committed", "kind": "create", "thread_id": pending["thread_id"]}
        else:
            events = row["metadata"].get("fields", {}).get("events", [])
            if isinstance(events, list):
                for event in events:
                    if isinstance(event, dict) and event.get("request_sha256") == _digest(pending["request_id"]):
                        store.finish(pending["request_id"])
                        return {"state": "committed", "kind": "turn", "thread_id": pending["thread_id"],
                                "receipt": event.get("receipt_sha256"), "answer": event.get("answer")}
        return {"state": "unresolved", "kind": pending["kind"], "pending_retained": True,
                "thread_id": pending["thread_id"], "instruction": "Inspect the thread before a new turn; no automatic retry"}

    def release(self, store, request_id, *, accept_uncertainty=False):
        pending = store.read()
        if not pending or pending["request_id"] != request_id:
            raise HomeError("Give the exact pending request ID shown by xi home pending")
        if not accept_uncertainty:
            raise HomeError("Explicitly accept uncertainty before releasing an unresolved request")
        observed = self.recover(store)
        if observed["state"] != "unresolved":
            return observed  # A committed request was recovered instead.
        receipt = store.release(request_id)
        return {"state": "owner_released_unresolved", "request_id": receipt["request_id"],
                "thread_id": receipt["thread_id"], "decision_recorded": True}
