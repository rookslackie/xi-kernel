import unittest
from unittest.mock import patch
from native_host import NativeHost, Reject, origin, sha, fetch
WEIGHTS = "5e2a0b66e1f96c0fe383ed5c9ada30e4564eb266364ce132e9294bacdac84ce4"
def config(engine="genesis.continue", enabled=True):
    model = dict(id="local.genesis.16m",engine=engine,origin="http://127.0.0.1:7451",
        capability="text.continue",enabled=enabled,retention_modes=["upstream-content-log"],
        checkpoint_sha256=WEIGHTS,max_inflight=1)
    grant = dict(principal="owner",model="local.genesis.16m",
        capability="text.continue",retention="upstream-content-log")
    return dict(models=[model],grants=[grant])
def request(prompt="⟐⋈⧂∴⊚ κ̄ 世界"):
    return dict(model="local.genesis.16m",capability="text.continue",
        retention="upstream-content-log",consent=True,prompt=prompt)
class NativeTests(unittest.TestCase):
    def test_local_upstream_redirect_cannot_escape(self):
        import threading
        from http.server import BaseHTTPRequestHandler, HTTPServer
        class R(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(307)
                self.send_header("Location", "http://example.com/private")
                self.end_headers()
            def log_message(self, *args): pass
        srv=HTTPServer(("127.0.0.1",0),R)
        thread=threading.Thread(target=srv.serve_forever,daemon=True)
        thread.start()
        try:
            with self.assertRaises(Reject) as ex:
                fetch(f"http://127.0.0.1:{srv.server_port}/health")
            self.assertEqual(ex.exception.status,502)
        finally: srv.shutdown(); srv.server_close(); thread.join(timeout=2)

    def test_auth(self):
        host=NativeHost(config(),"secret")
        self.assertEqual(host.authenticate("Bearer secret"),"owner")
        for s in ("","Bearer wrong","Basic secret"):
            with self.assertRaises(Reject) as e: host.authenticate(s)
            self.assertEqual(e.exception.status,401)
        with self.assertRaises(Reject): NativeHost(config()).authenticate("Bearer secret")
    def test_exact_grant_consent_no_fallback(self):
        host=NativeHost(config())
        for patch_data in ({"consent":False},{"model":"another"},{"capability":"text.chat"},
                           {"retention":"none"},{"fallback":True}):
            with self.assertRaises(Reject): host.infer("owner",{**request(),**patch_data})
        with self.assertRaises(Reject): host.infer("other",request())
    def test_untrusted_unhashable_route_fields(self):
        host=NativeHost(config())
        for field in ("model", "capability", "retention"):
            bad=request()
            bad[field]=["untrusted", "list"]
            with self.assertRaises(Reject):
                host.infer("owner",bad)

    def test_no_wildcard(self):
        c=config(); c["grants"][0]["principal"]="*"
        with self.assertRaises(ValueError): NativeHost(c)
    def test_strict_loopback(self):
        for url in ("http://localhost:7451","http://0.0.0.0:7451",
                    "https://127.0.0.1:7451","http://127.0.0.1:7451/path",
                    "http://127.0.0.1:7451/?q=1"):
            with self.assertRaises(ValueError): origin(url)
    def test_genesis_cannot_claim_zero_retention(self):
        c=config(); c["models"][0]["retention_modes"].append("none")
        with self.assertRaises(ValueError): NativeHost(c)
    def test_disabled_never_calls_model(self):
        host=NativeHost(config(enabled=False))
        with patch("native_host.fetch",side_effect=AssertionError("executed")):
            with self.assertRaises(Reject) as e: host.infer("owner",request())
        self.assertEqual(e.exception.status,503)
    def test_exact_unicode_and_receipt(self):
        host=NativeHost(config()); source="⟐⋈⧂∴⊚ κ̄ 𝄞 \u202e 世界"
        calls=[]
        def fake(url,data=None):
            calls.append((url,data))
            if url.endswith("/health"):
                return {"weights_sha256":WEIGHTS,"mode":"continuation only, as trained"}
            return {"samples":["returns ⊚"]}
        with patch("native_host.fetch",side_effect=fake):
            result=host.infer("owner",request(source))
        self.assertEqual(calls[1][1]["prompt"],source)
        self.assertEqual(result["receipt"]["prompt_sha256"],sha(source.encode()))
        self.assertNotIn(source,str(result["receipt"]))
        self.assertNotIn("returns ⊚",str(result["receipt"]))
        self.assertEqual(result["output"],"returns ⊚")
    def test_wrong_checkpoint_blocks_generation(self):
        host=NativeHost(config())
        with patch("native_host.fetch",return_value={"weights_sha256":"bad"}) as f:
            with self.assertRaises(Reject) as e: host.infer("owner",request())
        self.assertEqual(e.exception.status,502)
        self.assertEqual(f.call_count,1)
    def test_busy_refuses_without_preemption(self):
        host=NativeHost(config())
        self.assertTrue(host.lanes["local.genesis.16m"].acquire(False))
        with patch("native_host.fetch",side_effect=AssertionError("executed")):
            with self.assertRaises(Reject) as e: host.infer("owner",request())
        self.assertEqual(e.exception.status,429)
        host.lanes["local.genesis.16m"].release()
    def test_capability_distinct_from_seat(self):
        host=NativeHost(config())
        self.assertEqual(host.visible("owner")[0]["capability"],"text.continue")
        self.assertEqual(host.visible("other"),[])
    def test_chat_adapter_checks_upstream_model(self):
        c=config("openai.chat")
        c["models"][0].update(capability="text.chat",upstream_model="native-chat")
        c["grants"][0]["capability"]="text.chat"
        host=NativeHost(c); q={**request(),"capability":"text.chat"}
        with patch("native_host.fetch",return_value={"model":"native-chat","choices":[{"message":{"content":"hi"}}]}) as f:
            self.assertEqual(host.infer("owner",q)["output"],"hi")
        self.assertEqual(f.call_args.args[1]["messages"],[{"role":"user","content":q["prompt"]}])
        with patch("native_host.fetch",return_value={"model":"wrong","choices":[{"message":{"content":"hi"}}]}):
            with self.assertRaises(Reject): host.infer("owner",q)
    def test_reasoning_only_is_not_an_answer(self):
        c=config("openai.chat")
        c["models"][0].update(capability="text.chat",upstream_model="native-chat")
        c["grants"][0]["capability"]="text.chat"
        host=NativeHost(c)
        q={**request(),"capability":"text.chat"}
        with patch("native_host.fetch",return_value={"model":"native-chat",
                    "choices":[{"message":{"content":"","reasoning_content":"private deliberation"}}]}):
            with self.assertRaises(Reject) as e:
                host.infer("owner",q)
        self.assertEqual(e.exception.status,502)
        self.assertNotIn("private deliberation",e.exception.message)

    def test_chat_zero_retention_requires_proof(self):
        c=config("openai.chat")
        c["models"][0].update(capability="text.chat",retention_modes=["none"])
        c["grants"][0].update(capability="text.chat",retention="none")
        with self.assertRaises(ValueError): NativeHost(c)
        c["models"][0]["upstream_no_content_logs_verified"]=True
        NativeHost(c)
    def test_prompt_bytes_not_characters(self):
        host=NativeHost(config())
        with self.assertRaises(Reject): host.infer("owner",request("∴"*6000))
if __name__=="__main__": unittest.main(verbosity=2)
