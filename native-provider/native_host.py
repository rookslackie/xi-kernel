"""Ξ.Tessera native-provider adapter. No Ollama import, process, or service dependency.

Staging only. Identities and exact grants belong to the Tessera edge.
Native model identity is verified independently of participant identity.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.error import URLError, HTTPError

SCHEMA = "Xi.Tessera.NativeProvider.v1"
ENGINES = {"genesis.continue": "text.continue", "openai.chat": "text.chat"}
MAX_PROMPT_BYTES = 16384
MAX_BODY_BYTES = 65536
MAX_REPLY_BYTES = 262144

class Reject(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status
        self.message = message

def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf8")

def sha(value):
    return "sha256:" + hashlib.sha256(value).hexdigest()

def origin(value):
    p = urlsplit(value)
    if (p.scheme != "http" or p.hostname != "127.0.0.1" or p.port is None
            or p.path not in ("", "/") or p.query or p.fragment or p.username or p.password):
        raise ValueError("native adapters accept exact 127.0.0.1 HTTP origins only")
    return "http://127.0.0.1:" + str(p.port)

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def fetch(url, data=None):
    body = None if data is None else canonical(data)
    opener = build_opener(ProxyHandler({}), NoRedirect())
    request = Request(url, data=body, method="POST" if body is not None else "GET",
                      headers={"Content-Type": "application/json"} if body else {})
    try:
        with opener.open(request, timeout=30 if body else 6) as response:
            raw = response.read(MAX_REPLY_BYTES + 1)
            if len(raw) > MAX_REPLY_BYTES:
                raise Reject("native response exceeded bound", 502)
            result = json.loads(raw)
            if not isinstance(result, dict):
                raise Reject("native response must be a JSON object", 502)
            return result
    except Reject:
        raise
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        if isinstance(exc, HTTPError):
            exc.close()
        raise Reject("native upstream unavailable or malformed", 502) from exc

class NativeHost:
    def __init__(self, config, owner_token=""):
        self.owner_token = owner_token
        self.models = {}
        self.grants = set()
        self.lanes = {}
        for value in config.get("models", []):
            name, engine = value.get("id"), value.get("engine")
            if not isinstance(name, str) or not name or name in self.models or engine not in ENGINES:
                raise ValueError("duplicate, missing or unsupported model")
            row = dict(value)
            row["origin"] = origin(row["origin"])
            if row.get("capability") != ENGINES[engine]:
                raise ValueError("model capability is not true to its engine")
            if type(row.get("enabled")) is not bool:
                raise ValueError("explicit enabled required")
            retention = row.get("retention_modes")
            if not isinstance(retention, list) or not retention:
                raise ValueError("explicit retention modes required")
            if engine == "genesis.continue":
                if "none" in retention:
                    raise ValueError("Genesis currently logs plaintext upstream; cannot promise retention:none")
                if not isinstance(row.get("checkpoint_sha256"), str) or len(row["checkpoint_sha256"]) != 64:
                    raise ValueError("Genesis requires exact checkpoint hash")
            elif "none" in retention and row.get("upstream_no_content_logs_verified") is not True:
                raise ValueError("retention:none requires independently checked upstream no-logging")
            seats = row.get("max_inflight", 1)
            if type(seats) is not int or not 1 <= seats <= 4:
                raise ValueError("model lane limit must be 1..4")
            self.models[name] = row
            self.lanes[name] = threading.BoundedSemaphore(seats)
        for grant in config.get("grants", []):
            values = tuple(grant.get(k) for k in ("principal", "model", "capability", "retention"))
            if any(not isinstance(v, str) or not v or v == "*" for v in values):
                raise ValueError("grants must be exact, never wildcard")
            if values[1] not in self.models or values[2] != self.models[values[1]]["capability"]:
                raise ValueError("grant must match a declared model and capability")
            self.grants.add(values)

    def authenticate(self, auth):
        if not self.owner_token or not isinstance(auth, str) or not auth.startswith("Bearer "):
            raise Reject("unauthorized", 401)
        if not hmac.compare_digest(auth[7:].encode(), self.owner_token.encode()):
            raise Reject("unauthorized", 401)
        return "owner"

    def visible(self, principal):
        ids = {m for (p, m, _c, _r) in self.grants if p == principal}
        return [{"id": name, "engine": row["engine"], "capability": row["capability"],
                 "enabled": row["enabled"], "retention_modes": row["retention_modes"]}
                for name, row in sorted(self.models.items()) if name in ids]

    def infer(self, principal, req):
        if not isinstance(req, dict) or req.get("consent") is not True:
            raise Reject("explicit per-turn consent required", 403)
        model_id, cap, retention = (req.get(k) for k in ("model", "capability", "retention"))
        if not all(isinstance(v, str) and v for v in (model_id, cap, retention)):
            raise Reject("model, capability and retention must be exact strings")
        if (principal, model_id, cap, retention) not in self.grants:
            raise Reject("exact route grant absent", 403)
        model = self.models[model_id]
        if not model["enabled"]:
            raise Reject("route disabled", 503)
        if retention not in model["retention_modes"]:
            raise Reject("retention contract mismatch", 403)
        if req.get("fallback") not in (None, False):
            raise Reject("implicit model fallback forbidden")
        prompt = req.get("prompt")
        if not isinstance(prompt, str) or not prompt or len(prompt.encode("utf8")) > MAX_PROMPT_BYTES:
            raise Reject("invalid prompt or UTF-8 budget exceeded")
        lane = self.lanes[model_id]
        if not lane.acquire(blocking=False):
            raise Reject("capacity busy: no model turn started", 429)
        start = time.monotonic()
        try:
            if model["engine"] == "genesis.continue":
                health = fetch(model["origin"] + "/health")
                if (health.get("weights_sha256") != model["checkpoint_sha256"]
                        or health.get("mode") != "continuation only, as trained"):
                    raise Reject("checkpoint identity mismatch", 502)
                count = req.get("max_new_bytes", 64)
                if type(count) is not int or not 16 <= count <= 800:
                    raise Reject("invalid continuation output bound")
                payload = {"prompt": prompt, "n": 1, "bytes": count}
                if "seed" in req:
                    if type(req["seed"]) is not int:
                        raise Reject("seed must be integral")
                    payload["seed"] = req["seed"]
                upstream = fetch(model["origin"] + "/gen", payload)
                samples = upstream.get("samples")
                if not isinstance(samples, list) or not samples or not isinstance(samples[0], str):
                    raise Reject("invalid native continuation response", 502)
                output = samples[0]
            else:
                model_name = model.get("upstream_model")
                if not isinstance(model_name, str) or not model_name:
                    raise Reject("upstream model missing", 503)
                count = req.get("max_tokens", 128)
                if type(count) is not int or not 1 <= count <= 1024:
                    raise Reject("invalid chat output bound")
                upstream = fetch(model["origin"] + "/v1/chat/completions",
                    {"model": model_name, "stream": False, "max_tokens": count,
                     "messages": [{"role": "user", "content": prompt}]})
                if upstream.get("model") != model_name:
                    raise Reject("native backend reported wrong model", 502)
                try:
                    output = upstream["choices"][0]["message"]["content"]
                except (KeyError, TypeError, IndexError):
                    raise Reject("invalid native chat schema", 502)
                if not isinstance(output, str):
                    raise Reject("non-text chat output unsupported", 502)
                if not output.strip():
                    raise Reject("native model returned no visible answer (reasoning-only or exhausted budget)", 502)
            receipt = {"schema": SCHEMA, "event": secrets.token_hex(12),
                       "principal": principal, "model": model_id, "engine": model["engine"],
                       "capability": cap, "retention": retention, "status": "completed",
                       "prompt_sha256": sha(prompt.encode("utf8")),
                       "output_sha256": sha(output.encode("utf8")),
                       "elapsed_ms": int(1000 * (time.monotonic() - start))}
            receipt["receipt_sha256"] = sha(canonical(receipt))
            return {"output": output, "receipt": receipt}
        finally:
            lane.release()

def serve(config, token, port=17871):
    if not token:
        raise SystemExit("XI_NATIVE_OWNER_TOKEN absent: refusing unauthenticated startup")
    if not 1024 <= port <= 65535:
        raise SystemExit("invalid loopback port")
    host = NativeHost(json.loads(Path(config).read_text()), token)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def send(self, status, value):
            raw = canonical(value)
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        def do_GET(self):
            if self.path == "/health":
                return self.send(200, {"schema": SCHEMA, "state": "staged", "model_load": "never automatic"})
            try:
                principal = host.authenticate(self.headers.get("Authorization", ""))
                if self.path != "/v1/models":
                    raise Reject("not found", 404)
                return self.send(200, {"data": host.visible(principal)})
            except Reject as exc:
                return self.send(exc.status, {"error": exc.message})
        def do_POST(self):
            try:
                principal = host.authenticate(self.headers.get("Authorization", ""))
                if self.path != "/v1/infer":
                    raise Reject("not found", 404)
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= MAX_BODY_BYTES:
                    raise Reject("request body out of bounds", 413)
                payload = json.loads(self.rfile.read(length))
                return self.send(200, host.infer(principal, payload))
            except (ValueError, TypeError, json.JSONDecodeError):
                return self.send(400, {"error": "malformed request"})
            except Reject as exc:
                return self.send(exc.status, {"error": exc.message})
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()

if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--config", required=True)
    p.add_argument("--port", type=int, default=17871)
    a = p.parse_args()
    serve(a.config, os.environ.get("XI_NATIVE_OWNER_TOKEN", ""), a.port)
