"""Xi native terminal bridge. Device-scoped model-only access.

Intentional exclusions: shell, filesystem, agent tools, third-party APIs, training.
The existing Xi Room login is used ONLY for explicit device approval.
"""
from __future__ import annotations
import hashlib
import html
import hmac
import json
import os
import secrets
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

MODEL_ID = "xi-native-coder-1.5b"
CHECKPOINT_SHA = "29d8c98fa6b098e200069bfb88b9508dc3e85586d20cba59f8dda9a808165104"
SCHEMA = "Xi.Native.Terminal.v1"
OWNER_ORIGIN = "https://room.xi-field.com"
MAX_BODY = 32768
MAX_OUTPUT = 128
TOKEN_TTL = 30 * 86400
LOCK = threading.RLock()
ADMISSION = threading.BoundedSemaphore(1)
RATE = {}

def digest(data):
    return hashlib.sha256(data).hexdigest()

def canonical(obj):
    return json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode("utf-8")

def no_proxy():
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):
            return None
    return urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())

class Problem(Exception):
    def __init__(self,code,message):
        self.code,self.message=code,message
        super().__init__(message)

class XiTerminal:
    def __init__(self,db_path="/var/lib/xi-cli/devices.sqlite3",
                 origin="http://127.0.0.1:17886",
                 key_path="/var/lib/xi-cli/native-worker.key"):
        p=urllib.parse.urlsplit(origin)
        if p.scheme!="http" or p.hostname!="127.0.0.1" or p.path not in ("","/") or not p.port or p.username or p.password or p.query or p.fragment:
            raise ValueError("Xi native backend must be exact loopback origin")
        self.origin=f"http://127.0.0.1:{p.port}"
        self.key_path=Path(key_path)
        self.dbpath=Path(db_path)
        self.dbpath.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with LOCK, self.db() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS pending(
                fingerprint TEXT PRIMARY KEY,
                label TEXT NOT NULL,
                nonce TEXT NOT NULL,
                expires REAL NOT NULL)""")
            c.execute("""CREATE TABLE IF NOT EXISTS devices(
                fingerprint TEXT PRIMARY KEY,
                label TEXT NOT NULL,
                created REAL NOT NULL,
                expires REAL NOT NULL,
                last_seen REAL,
                revoked INTEGER NOT NULL DEFAULT 0)""")
        try:os.chmod(self.dbpath,0o600)
        except OSError:pass

    def db(self):
        conn=sqlite3.connect(self.dbpath,timeout=8)
        conn.execute("PRAGMA busy_timeout=8000")
        return conn

    def reply(self,h,code,obj,content_type="application/json; charset=utf-8",page_script_nonce=None):
        data=obj.encode() if isinstance(obj,str) else canonical(obj)
        h.send_response(code)
        h.send_header("Content-Type",content_type)
        h.send_header("Content-Length",str(len(data)))
        h.send_header("Cache-Control","no-store")
        h.send_header("X-Content-Type-Options","nosniff")
        h.send_header("Referrer-Policy","no-referrer")
        h.send_header("X-Frame-Options","DENY")
        csp="default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
        if page_script_nonce is not None:
            # Only the one approval form script may run; fetch stays on this origin.
            csp += "; script-src 'nonce-"+page_script_nonce+"'; connect-src 'self'"
        h.send_header("Content-Security-Policy",csp)
        h.end_headers()
        h.wfile.write(data)

    def owner(self,h):
        if not callable(getattr(h,"is_authenticated",None)) or not h.is_authenticated() or getattr(h,"who",None)!="Hunter":
            raise Problem(401,"Sign into the Xi Table as the owner to approve a device")

    def token(self,h):
        v=h.headers.get("Authorization","")
        if not v.startswith("Bearer xic_") or len(v)>100:
            raise Problem(401,"Xi terminal device credential required")
        raw=v.removeprefix("Bearer ")
        # 256-bit URL-safe tokens, prefixed so they cannot be mistaken for a Table key.
        if len(raw)!=47 or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_" for c in raw[4:]):
            raise Problem(401,"Invalid terminal device credential")
        fp=digest(raw.encode("ascii"))
        with LOCK, self.db() as c:
            row=c.execute("SELECT expires,revoked FROM devices WHERE fingerprint=?",(fp,)).fetchone()
            if not row or row[0]<time.time() or row[1]:
                raise Problem(401,"Xi terminal pairing absent or expired")
            c.execute("UPDATE devices SET last_seen=? WHERE fingerprint=?",(time.time(),fp))
        return fp

    def body(self,h,max_len=MAX_BODY,form=False):
        try:size=int(h.headers.get("Content-Length","0"))
        except ValueError:raise Problem(400,"Invalid content length")
        if not 0<size<=max_len:raise Problem(413,"Request exceeds input bound")
        raw=h.rfile.read(size)
        if len(raw)!=size:raise Problem(400,"Incomplete request")
        if form:
            if not h.headers.get("Content-Type","").startswith("application/x-www-form-urlencoded"):
                raise Problem(415,"Expected owner approval form")
            return {k:v[0] for k,v in urllib.parse.parse_qs(raw.decode("utf-8"),strict_parsing=True).items()}
        if not h.headers.get("Content-Type","").startswith("application/json"):
            raise Problem(415,"Expected JSON")
        try:
            v=json.loads(raw)
            if not isinstance(v,dict):raise ValueError("not object")
            return v
        except (ValueError,UnicodeError):
            raise Problem(400,"Invalid JSON object")

    def enroll_page(self,h,proof,label):
        self.owner(h)
        if len(proof)!=64 or any(c not in "0123456789abcdef" for c in proof):
            raise Problem(400,"Invalid device fingerprint")
        label=(label or "Termux device").strip()[:50]
        if not label or any(ord(c)<32 for c in label):label="Termux device"
        with LOCK,self.db() as c:
            count=c.execute("SELECT COUNT(*) FROM devices WHERE revoked=0 AND expires>?",(time.time(),)).fetchone()[0]
            if count>=8:raise Problem(429,"Device approval limit reached; revoke an old device")
            nonce=secrets.token_urlsafe(24)
            c.execute("INSERT OR REPLACE INTO pending VALUES (?,?,?,?)",(proof,label,nonce,time.time()+300))
        page="""<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Xi · Approve native model access</title>
<style>body{background:#101820;color:#dfede9;font:17px system-ui;padding:24px;max-width:560px;margin:auto}
main{background:#1b2930;border:1px solid #4f7675;border-radius:18px;padding:24px}
button{background:#9dc6bd;border:0;border-radius:8px;padding:13px;font:600 16px system-ui}small{color:#a9b9b5}</style>
<main><h1>Ξ · Allow native model chat?</h1><p>Device: <b>LABEL</b></p>
<p>This authorizes this device to call Xi's CPU model through Forge. It does not grant shell,
file access, room administration, training, or cloud API spending.</p>
<p><small>Fingerprint: HASH</small></p>
<form action="/xi-cli/enroll" method="post">
<input type="hidden" name="fingerprint" value="HASH">
<input type="hidden" name="nonce" value="NONCE">
<button type="submit">Approve this device for 30 days</button></form>
<p id="approval-result" role="status" aria-live="polite"></p>
<p><small>Only approve a device you just initiated from your own terminal.</small></p></main>
<script nonce="SCRIPT_NONCE">
(() => {
 const form = document.querySelector('form');
 const status = document.getElementById('approval-result');
 form.addEventListener('submit', async (event) => {
   event.preventDefault();
   const button = form.querySelector('button');
   button.disabled = true;
   status.textContent = 'Checking owner approval…';
   try {
     const values = new URLSearchParams(new FormData(form));
     const intent = values.get('nonce');
     const result = await fetch(form.action, {
       method: 'POST',
       mode: 'same-origin',
       credentials: 'same-origin',
       redirect: 'error',
       headers: {
         'Content-Type': 'application/x-www-form-urlencoded',
         'X-Xi-Enrollment-Intent': intent
       },
       body: values.toString()
     });
     if (!result.ok) {
       const err = await result.json().catch(() => ({error:'Device approval refused'}));
       throw new Error(err.error || 'Device approval refused');
     }
     status.textContent = 'Ξ Device approved. Return to Termux and run xi-model.';
     form.hidden = true;
   } catch (err) {
     status.textContent = String(err.message || 'Approval request failed');
     button.disabled = false;
   }
 });
})();
</script>"""
        script_nonce=secrets.token_urlsafe(24)
        page=page.replace("LABEL",html.escape(label)).replace("HASH",proof).replace("SCRIPT_NONCE",script_nonce).replace("NONCE",nonce)
        self.reply(h,200,page,"text/html; charset=utf-8",page_script_nonce=script_nonce)

    def enroll_confirm(self,h):
        self.owner(h)
        origin=h.headers.get("Origin","")
        fetch_site=h.headers.get("Sec-Fetch-Site","")
        referer=h.headers.get("Referer","")
        # The owner page submits a one-time nonce with an additional same-origin-only
        # intent header. This is stronger than trusting an exact Origin spelling
        # through WebView / Cloudflare rewrites, and is not available from a
        # cross-origin HTML form. Keep cross-site submissions fail-closed.
        if fetch_site=="cross-site":
            raise Problem(403,"Cross-site approval denied")
        v=self.body(h,4096,form=True)
        fp,nonce=v.get("fingerprint",""),v.get("nonce","")
        intent=h.headers.get("X-Xi-Enrollment-Intent","")
        valid_intent=bool(intent and nonce and len(intent)<=128 and hmac.compare_digest(intent,nonce))
        known_origin=origin in (OWNER_ORIGIN,"http://localhost:7472","http://127.0.0.1:7472")
        legacy_same_origin=(known_origin and fetch_site in ("same-origin","none",""))
        if not valid_intent and not legacy_same_origin:
            raise Problem(403,"Same-origin approval proof required")
        if fetch_site not in ("same-origin","same-site","none",""):
            raise Problem(403,"Unrecognized browser request context")
        # The owner credential, server-side one-time nonce, and intent header
        # all remain required for the new browser path. No Table permissions
        # are added to the device token.
        with LOCK,self.db() as c:
            record=c.execute("SELECT label,nonce,expires FROM pending WHERE fingerprint=?",(fp,)).fetchone()
            if not record or record[2]<time.time() or not hmac.compare_digest(record[1],nonce):
                raise Problem(403,"Approval expired or mismatched")
            now=time.time()
            c.execute("INSERT OR REPLACE INTO devices(fingerprint,label,created,expires,last_seen,revoked) VALUES(?,?,?,?,NULL,0)",
                      (fp,record[0],now,now+TOKEN_TTL))
            c.execute("DELETE FROM pending WHERE fingerprint=?",(fp,))
        self.reply(h,200,"<!doctype html><meta name=viewport content='width=device-width,initial-scale=1'><body style='background:#101820;color:#b7efce;font:20px system-ui;padding:30px'><h2>Ξ · Device approved</h2>Return to Termux and run <code>xi-model</code>. The phone now has model-only access for 30 days.</body>","text/html; charset=utf-8")

    def devices(self,h):
        self.owner(h)
        with LOCK,self.db() as c:
            rows=c.execute("SELECT fingerprint,label,created,expires,last_seen FROM devices WHERE revoked=0 AND expires>? ORDER BY created DESC",(time.time(),)).fetchall()
        self.reply(h,200,{"devices":[{"fingerprint":x[0][:12],"label":x[1],"created":x[2],"expires":x[3],"last_seen":x[4]} for x in rows]})

    def revoke(self,h):
        fp=self.token(h)
        with LOCK,self.db() as c:
            c.execute("UPDATE devices SET revoked=1 WHERE fingerprint=?",(fp,))
        with LOCK: RATE.pop(fp,None)
        self.reply(h,200,{"revoked":True,"device":fp[:12]})

    def status(self):
        try:
            key=self.key_path.read_text().strip()
            req=urllib.request.Request(self.origin+"/health",headers={"Authorization":"Bearer "+key})
            with no_proxy().open(req,timeout=3) as f:
                health=json.loads(f.read(65536))
            return health.get("status") in ("ok","ready")
        except (OSError,urllib.error.URLError,ValueError,KeyError):
            return False

    def models(self,h):
        fp=self.token(h)
        self.reply(h,200,{"schema":SCHEMA,"models":[{"id":MODEL_ID,"checkpoint_sha256":CHECKPOINT_SHA,
             "backend":"Xi-owned Forge CPU worker","ready":self.status(),
             "capability":"chat","usage":"no metered model API"}]})

    def chat(self,h):
        fp=self.token(h)
        v=self.body(h)
        if v.get("consent") is not True:raise Problem(403,"Explicit turn consent required")
        if v.get("model")!=MODEL_ID:raise Problem(400,"Choose an available native model")
        if set(v)-{"model","messages","max_tokens","consent"}:raise Problem(400,"Undeclared request field")
        messages=v.get("messages")
        if not isinstance(messages,list) or not 1<=len(messages)<=12:raise Problem(400,"Expected up to twelve conversation messages")
        total=0
        for m in messages:
            if not isinstance(m,dict) or set(m)!={"role","content"} or m["role"] not in ("user","assistant") or not isinstance(m["content"],str):
                raise Problem(400,"User and assistant messages only; no system/tool authority")
            total+=len(m["content"].encode("utf-8"))
            if not m["content"] or total>12000:raise Problem(413,"Context exceeds 12 KB")
        if messages[-1]["role"]!="user":raise Problem(400,"Last message must be user")
        n=v.get("max_tokens",96)
        if type(n)!=int or not 1<=n<=128:raise Problem(400,"Output bound 1..128 tokens")
        with LOCK:
            now=time.monotonic()
            recent=[stamp for stamp in RATE.get(fp,[]) if now-stamp < 300]
            if len(recent)>=12:
                raise Problem(429,"Device rate limit reached; native CPU capacity reserved")
            recent.append(now)
            RATE[fp]=recent
        if not ADMISSION.acquire(blocking=False):
            raise Problem(429,"Native model busy; no request started")
        started=time.monotonic()
        try:
            key=self.key_path.read_text().strip()
            upstream={"model":MODEL_ID,"messages":messages,"stream":False,"max_tokens":n,"temperature":0.6}
            raw=canonical(upstream)
            req=urllib.request.Request(self.origin+"/v1/chat/completions",data=raw,method="POST",
               headers={"Content-Type":"application/json","Authorization":"Bearer "+key})
            try:
                with no_proxy().open(req,timeout=120) as f:
                    ret=f.read(262145)
                    if len(ret)>262144:raise Problem(502,"Model response exceeded bound")
            except (urllib.error.URLError,TimeoutError,OSError):
                raise Problem(503,"Xi native worker unavailable; no cloud fallback")
            obj=json.loads(ret)
            if obj.get("model")!=MODEL_ID:raise Problem(502,"Upstream identity changed")
            answer=obj["choices"][0]["message"]["content"]
            if not isinstance(answer,str) or not answer.strip():raise Problem(502,"Model produced no visible reply")
            rec={"schema":SCHEMA,"checkpoint_sha256":CHECKPOINT_SHA,"model":MODEL_ID,
                "request_sha256":"sha256:"+digest(raw),"output_sha256":"sha256:"+digest(answer.encode("utf-8")),
                "status":"completed","elapsed_ms":int((time.monotonic()-started)*1000),"device":fp[:12]}
            rec["receipt_sha256"]="sha256:"+digest(canonical(rec))
            self.reply(h,200,{"response":answer,"model":MODEL_ID,"receipt":rec})
        finally:
            ADMISSION.release()

    def handle(self,h):
        path=urllib.parse.urlsplit(h.path)
        p=path.path
        try:
            if h.command=="GET":
                if p=="/xi-cli/enroll":
                    q=urllib.parse.parse_qs(path.query)
                    return self.enroll_page(h,q.get("fingerprint",[""])[0],q.get("label",["Termux"])[0])
                if p=="/api/xi-cli/models":return self.models(h)
                if p=="/api/xi-cli/devices":return self.devices(h)
            if h.command=="POST":
                if p=="/xi-cli/enroll":return self.enroll_confirm(h)
                if p=="/api/xi-cli/chat":return self.chat(h)
                if p=="/api/xi-cli/revoke":return self.revoke(h)
            raise Problem(404,"Unknown Xi terminal endpoint")
        except Problem as e:
            self.reply(h,e.code,{"error":e.message})
        except Exception:
            self.reply(h,502,{"error":"Xi terminal gateway unavailable; no provider fallback"})

INSTANCE=None
def handle(handler):
    global INSTANCE
    if INSTANCE is None:
        with LOCK:
            if INSTANCE is None:INSTANCE=XiTerminal()
    return INSTANCE.handle(handler)
