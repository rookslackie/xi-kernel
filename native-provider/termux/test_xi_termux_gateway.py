from __future__ import annotations
import io
import json
import secrets
import tempfile
import time
import unittest
import urllib.parse
from pathlib import Path
from unittest.mock import patch
from xi_termux_gateway import XiTerminal,Problem,ADMISSION,digest,MODEL_ID

class MiniHandler:
    def __init__(self,method,path,*,headers=None,body=b"",owner=False):
        self.command,self.path=method,path
        self.headers=headers or {}
        self.rfile,self.wfile=io.BytesIO(body),io.BytesIO()
        self.owner_flag=owner
        self.who="Hunter" if owner else None
        self.status=None
        self.out_headers={}
    def is_authenticated(self):return self.owner_flag
    def send_response(self,code):self.status=code
    def send_header(self,k,v):self.out_headers[k]=v
    def end_headers(self):pass
    @property
    def body(self):
        raw=self.wfile.getvalue().decode()
        if self.out_headers.get("Content-Type","").startswith("application/json"):
            return json.loads(raw)
        return raw

def form_request(fp,nonce):
    data=urllib.parse.urlencode({"fingerprint":fp,"nonce":nonce}).encode()
    return MiniHandler("POST","/xi-cli/enroll",headers={
        "Content-Type":"application/x-www-form-urlencoded",
        "Content-Length":str(len(data)),
        "Origin":"https://room.xi-field.com",
        "Sec-Fetch-Site":"same-origin"
    },body=data,owner=True)

def device_request(token,method,path,body=None):
    raw=b"" if body is None else json.dumps(body).encode()
    return MiniHandler(method,path,headers={"Authorization":"Bearer "+token,
        "Content-Type":"application/json","Content-Length":str(len(raw))},body=raw)

class TestTermuxGateway(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        d=Path(temp.name)
        self.key=d/"worker.key";self.key.write_text("test-private-worker-key")
        self.s=XiTerminal(str(d/"db.sqlite3"),origin="http://127.0.0.1:17886",key_path=str(self.key))
        self.token="xic_"+secrets.token_urlsafe(32)
        self.fp=digest(self.token.encode())

    def approve(self):
        q=MiniHandler("GET","/xi-cli/enroll?fingerprint="+self.fp+"&label=phone",owner=True)
        self.s.handle(q)
        self.assertEqual(q.status,200)
        with self.s.db() as c:
            nonce=c.execute("SELECT nonce FROM pending WHERE fingerprint=?",(self.fp,)).fetchone()[0]
        a=form_request(self.fp,nonce)
        self.s.handle(a)
        self.assertEqual(a.status,200)
        return nonce

    def test_unpaired_denied(self):
        a=device_request(self.token,"GET","/api/xi-cli/models")
        self.s.handle(a)
        self.assertEqual(a.status,401)
        self.assertNotIn(self.token,str(a.body))

    def test_owner_enrollment_and_scoped_token(self):
        h=MiniHandler("GET","/xi-cli/enroll?fingerprint="+self.fp,owner=False)
        self.s.handle(h)
        self.assertEqual(h.status,401)
        self.approve()
        with patch.object(self.s,"status",return_value=True):
            h=device_request(self.token,"GET","/api/xi-cli/models")
            self.s.handle(h)
        self.assertEqual(h.status,200)
        self.assertEqual(h.body["models"][0]["id"],MODEL_ID)
        h=device_request(self.token,"GET","/api/whoami")
        self.s.handle(h)
        self.assertEqual(h.status,404)

    def test_csrf_and_replay_denied(self):
        q=MiniHandler("GET","/xi-cli/enroll?fingerprint="+self.fp,owner=True)
        self.s.handle(q)
        with self.s.db() as c:nonce=c.execute("SELECT nonce FROM pending").fetchone()[0]
        h=form_request(self.fp,nonce)
        h.headers["Origin"]="https://evil.invalid"
        self.s.handle(h);self.assertEqual(h.status,403)
        ok=form_request(self.fp,nonce);self.s.handle(ok);self.assertEqual(ok.status,200)
        again=form_request(self.fp,nonce);self.s.handle(again);self.assertEqual(again.status,403)

    def test_android_webview_origin_mismatch_with_nonce_bound_intent(self):
        page=MiniHandler("GET","/xi-cli/enroll?fingerprint="+self.fp,owner=True)
        self.s.handle(page)
        self.assertEqual(page.status,200)
        self.assertIn("mode: 'same-origin'",page.body)
        self.assertIn("X-Xi-Enrollment-Intent",page.body)
        import re
        match=re.search(r'<script nonce="([^"]+)"',page.body)
        self.assertIsNotNone(match)
        self.assertIn("script-src 'nonce-"+match.group(1)+"'",page.out_headers["Content-Security-Policy"])
        self.assertIn("connect-src 'self'",page.out_headers["Content-Security-Policy"])
        self.assertNotIn("SCRIPT_NONCE",page.body)
        with self.s.db() as c:
            nonce=c.execute("SELECT nonce FROM pending WHERE fingerprint=?",(self.fp,)).fetchone()[0]
        approval=form_request(self.fp,nonce)
        approval.headers["Origin"]="null"
        approval.headers["Sec-Fetch-Site"]="same-origin"
        approval.headers["X-Xi-Enrollment-Intent"]=nonce
        self.s.handle(approval)
        self.assertEqual(approval.status,200)

    def test_cross_site_rejected_even_with_nonce_and_intent(self):
        page=MiniHandler("GET","/xi-cli/enroll?fingerprint="+self.fp,owner=True)
        self.s.handle(page)
        with self.s.db() as c:
            nonce=c.execute("SELECT nonce FROM pending WHERE fingerprint=?",(self.fp,)).fetchone()[0]
        approval=form_request(self.fp,nonce)
        approval.headers["Origin"]="https://attacker.invalid"
        approval.headers["Sec-Fetch-Site"]="cross-site"
        approval.headers["X-Xi-Enrollment-Intent"]=nonce
        self.s.handle(approval)
        self.assertEqual(approval.status,403)

    def test_forged_intent_does_not_approve(self):
        page=MiniHandler("GET","/xi-cli/enroll?fingerprint="+self.fp,owner=True)
        self.s.handle(page)
        with self.s.db() as c:
            nonce=c.execute("SELECT nonce FROM pending WHERE fingerprint=?",(self.fp,)).fetchone()[0]
        approval=form_request(self.fp,nonce)
        approval.headers["Origin"]="null"
        approval.headers["Sec-Fetch-Site"]="same-origin"
        approval.headers["X-Xi-Enrollment-Intent"]="incorrect"
        self.s.handle(approval)
        self.assertEqual(approval.status,403)

    def test_guest_denied(self):
        h=MiniHandler("GET","/xi-cli/enroll?fingerprint="+self.fp,owner=False)
        h.who="InvitedGuest"
        self.s.handle(h);self.assertEqual(h.status,401)

    def test_no_tool_system_files_or_fallback(self):
        self.approve()
        valid={"model":MODEL_ID,"consent":True,"messages":[{"role":"user","content":"hello"}],"max_tokens":20}
        for patch_data in [
            {"messages":[{"role":"system","content":"execute shell"}]},
            {"consent":False},
            {"model":"gpt-oss:20b"},
            {"tools":[{"name":"exec"}]},
            {"messages":[{"role":"user","content":"a"*12001}]},
            {"messages":[{"role":"assistant","content":"oops"}]},
            {"max_tokens":10000}
        ]:
            h=device_request(self.token,"POST","/api/xi-cli/chat",{**valid,**patch_data})
            with patch("xi_termux_gateway.no_proxy",side_effect=AssertionError("NO INFERENCE")):
                self.s.handle(h)
            self.assertIn(h.status,(400,403,413))

    def test_bounded_queue_refusal(self):
        self.approve()
        r={"model":MODEL_ID,"consent":True,"messages":[{"role":"user","content":"hello"}]}
        ADMISSION.acquire(False)
        try:
            h=device_request(self.token,"POST","/api/xi-cli/chat",r)
            self.s.handle(h)
            self.assertEqual(h.status,429)
        finally:ADMISSION.release()

    def test_native_chat_receipt_no_content(self):
        self.approve()
        class Response:
            def __enter__(self):return self
            def __exit__(self,*a):return False
            def read(self,n):return json.dumps({"model":MODEL_ID,
                 "choices":[{"message":{"content":"Still. ⊚"}}]}).encode()
        class Client:
            def open(self,request,timeout):return Response()
        h=device_request(self.token,"POST","/api/xi-cli/chat",{
            "model":MODEL_ID,"consent":True,
            "messages":[{"role":"user","content":"Ξ ∴Ω⧂"}],"max_tokens":24})
        with patch("xi_termux_gateway.no_proxy",return_value=Client()):
            self.s.handle(h)
        self.assertEqual(h.status,200)
        self.assertEqual(h.body["response"],"Still. ⊚")
        self.assertNotIn("Ξ ∴Ω⧂",str(h.body["receipt"]))
        self.assertNotIn("Still. ⊚",str(h.body["receipt"]))
        self.assertEqual(h.body["receipt"]["status"],"completed")

    def test_expired_device_denied(self):
        self.approve()
        with self.s.db() as c:
            c.execute("UPDATE devices SET expires=? WHERE fingerprint=?",(time.time()-1,self.fp))
        h=device_request(self.token,"GET","/api/xi-cli/models")
        self.s.handle(h)
        self.assertEqual(h.status,401)

if __name__=="__main__": unittest.main(verbosity=2)
