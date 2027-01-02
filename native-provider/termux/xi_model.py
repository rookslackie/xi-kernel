#!/usr/bin/env python3
"""Xi · native-model terminal. Python stdlib. No paid model API or model install.

Pair through the owner-authenticated Xi Table browser. Only a random per-device
model-chat credential is stored on this device (0600), never the Table master key.
"""
from __future__ import annotations
import hashlib
import json
import os
import secrets
import shlex
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

HOST="https://room.xi-field.com"
MODEL="xi-native-coder-1.5b"
SETTINGS=Path.home()/".config/xi/native-model.json"
STORE=Path.home()/".local/share/xi/native-model-threads.sqlite3"
VERSION="0.1.0"

def write_private(path,obj):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    tmp=path.with_name(path.name+".new")
    fd=os.open(str(tmp),os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(obj,f,ensure_ascii=False,sort_keys=True,indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if tmp.exists():tmp.unlink()

def config():
    try:
        obj=json.loads(SETTINGS.read_text())
        if obj.get("host")!=HOST:raise RuntimeError("Credential host does not match the Xi Table")
        return obj
    except FileNotFoundError:return None

def store():
    STORE.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    c=sqlite3.connect(STORE)
    c.execute("CREATE TABLE IF NOT EXISTS threads(id TEXT PRIMARY KEY,model TEXT NOT NULL,created REAL NOT NULL,updated REAL NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS messages(seq INTEGER PRIMARY KEY,thread TEXT NOT NULL,role TEXT NOT NULL,content TEXT NOT NULL)")
    try:os.chmod(STORE,0o600)
    except OSError:pass
    return c

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def fetch(path,token=None,payload=None,timeout=10):
    # Always HTTPS to the single configured Xi owner domain; never follow
    # redirects that might disclose our device token to another host.
    if not path.startswith("/") or path.startswith("//"):raise ValueError("Invalid API path")
    data=None if payload is None else json.dumps(payload,ensure_ascii=False).encode("utf-8")
    headers={"Accept":"application/json","User-Agent":"XiNativeTermux/"+VERSION}
    if data is not None:headers["Content-Type"]="application/json"
    if token:headers["Authorization"]="Bearer "+token
    req=urllib.request.Request(HOST+path,data=data,headers=headers,
                               method="POST" if data is not None else "GET")
    client=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    try:
        with client.open(req,timeout=timeout) as r:
            return json.loads(r.read(262145))
    except urllib.error.HTTPError as e:
        try:
            value=json.loads(e.read(4096)).get("error",str(e.reason))
        except (ValueError,AttributeError):
            value=f"HTTP {e.code}"
        raise RuntimeError(f"{value} (HTTP {e.code})")
    except urllib.error.URLError as e:
        raise RuntimeError("Cannot reach Xi Table. Check connection and HTTPS access.") from e

def pair():
    current=config()
    if current and current.get("token"):
        token=current["token"]
    else:
        token="xic_"+secrets.token_urlsafe(32)
        write_private(SETTINGS,{"host":HOST,"token":token,"created":time.time()})
    proof=hashlib.sha256(token.encode("ascii")).hexdigest()
    label="Termux"
    url=HOST+"/xi-cli/enroll?"+urllib.parse.urlencode({"fingerprint":proof,"label":label})
    print("\nΞ · Pair your terminal to Forge native models")
    print("Approval grants model chat only—not shell, tools, files or Table administration.")
    print("Opening your authenticated Xi Table browser…")
    if shutil_which("termux-open-url"):
        try:subprocess.run(["termux-open-url",url],check=False,timeout=5)
        except (OSError,subprocess.TimeoutExpired):print("Open this link in the Table browser:",url)
    else:
        print("Open this link in the Table browser:",url)
    print("\nTap 'Approve this device', then return here.")
    print("You can use 'xi-model' again if you leave this screen.")
    for _ in range(25):
        try:
            reply=fetch("/api/xi-cli/models",token,timeout=7)
            print("✓ Terminal paired to Xi Forge")
            return reply
        except RuntimeError as e:
            if "HTTP 401" not in str(e):
                print("Connection:",str(e))
                break
        time.sleep(2)
    print("Pairing not confirmed yet. Open the approval page, then rerun xi-model.")
    return None

def shutil_which(command):
    from shutil import which
    return which(command)

def available(ensure=True):
    c=config()
    if not c or not c.get("token"):
        if not ensure:raise RuntimeError("Run xi-model login to approve this device")
        return pair()
    try:return fetch("/api/xi-cli/models",c["token"])
    except RuntimeError as e:
        if "HTTP 401" in str(e):
            if ensure:return pair()
        raise

def new_thread(model):
    ident=uuid.uuid4().hex
    with store() as c:
        c.execute("INSERT INTO threads VALUES(?,?,?,?)",(ident,model,time.time(),time.time()))
    return ident

def list_threads():
    with store() as c:rows=c.execute("SELECT id,model,datetime(updated,'unixepoch','localtime') FROM threads ORDER BY updated DESC LIMIT 20").fetchall()
    for i,(t,m,date) in enumerate(rows,1):print(f"{i:2}. {t[:12]} · {m} · {date}")
    return rows

def recent_thread():
    with store() as c:
        row=c.execute("SELECT id,model FROM threads ORDER BY updated DESC LIMIT 1").fetchone()
    return row

def history(t):
    with store() as c:
        return [{"role":r,"content":content} for r,content in c.execute(
            "SELECT role,content FROM messages WHERE thread=? ORDER BY seq",(t,)).fetchall()]

def save_turn(t,question,answer):
    with store() as c:
        c.execute("INSERT INTO messages(thread,role,content) VALUES(?,?,?)",(t,"user",question))
        c.execute("INSERT INTO messages(thread,role,content) VALUES(?,?,?)",(t,"assistant",answer))
        c.execute("UPDATE threads SET updated=? WHERE id=?",(time.time(),t))

def ask(model,t,question):
    # Bounded context, kept on the phone and transmitted only with explicit turns.
    messages=history(t)[-10:]+[{"role":"user","content":question}]
    while len(json.dumps(messages,ensure_ascii=False).encode("utf-8"))>11000 and len(messages)>1:
        messages=messages[1:]
    if len(json.dumps(messages,ensure_ascii=False).encode("utf-8"))>11000:
        raise RuntimeError("Message exceeds the native context budget")
    c=config()
    reply=fetch("/api/xi-cli/chat",c["token"],
                 {"model":model,"messages":messages,"consent":True,"max_tokens":128},timeout=150)
    result=reply.get("response")
    if not isinstance(result,str) or not result.strip():
        raise RuntimeError("Native worker returned no visible reply")
    save_turn(t,question,result)
    print("\n"+result+"\n")
    return reply

def interactive():
    data=available()
    if not data:return 1
    models=[x for x in data.get("models",[]) if x.get("ready")]
    if not models:
        print("Forge native models are resting or unavailable. No cloud fallback.")
        return 2
    row=recent_thread()
    model,t=(row[1],row[0]) if row and any(m["id"]==row[1] for m in models) else (models[0]["id"],None)
    if t is None:t=new_thread(model)
    print("Ξ · Native terminal | Forge-owned inference | no per-call API fees")
    print("Model:",model)
    print("Commands: /models · /model <id> · /new · /threads · /resume <number> · /history · /quit")
    while True:
        try:line=input("Ξ> ").strip()
        except (KeyboardInterrupt,EOFError):print();break
        if not line:continue
        if line.startswith("/"):
            command,_,arg=line.partition(" ")
            arg=arg.strip()
            if command in ("/quit","/exit"):break
            if command=="/help":
                print("/models /model <id> /new /threads /resume <number> /history /quit");continue
            if command=="/models":
                try:data=available(False)
                except RuntimeError as e:print(e);continue
                for m in data.get("models",[]):print("✓" if m.get("ready") else "○",m["id"],m.get("backend",""))
                continue
            if command=="/model":
                if not any(m["id"]==arg and m.get("ready") for m in models):
                    print("Model not ready. /models shows available ones.");continue
                model,t=arg,new_thread(arg);print("New thread:",t[:12]);continue
            if command=="/new":
                t=new_thread(model);print("New thread:",t[:12]);continue
            if command=="/threads":
                list_threads();continue
            if command=="/resume":
                rows=list_threads()
                try:
                    idx=int(arg)-1
                    if not 0<=idx<len(rows):raise ValueError()
                    t,model=rows[idx][0],rows[idx][1]
                    print("Resumed",t[:12],"·",model)
                except ValueError:print("Use /resume <number> from /threads")
                continue
            if command=="/history":
                for m in history(t):print(m["role"].upper()+":",m["content"][:500])
                continue
            print("Unknown command. Try /help");continue
        try:ask(model,t,line)
        except RuntimeError as e:print("Xi:",e,"· Your question was not recorded as completed.")
    return 0

def main(argv):
    if any(a in ("--version","-V") for a in argv):
        print("Xi Native Termux",VERSION);return 0
    if argv and argv[0]=="login":return 0 if pair() else 1
    if argv and argv[0]=="logout":
        c=config()
        if c and c.get("token"):
            try:
                fetch("/api/xi-cli/revoke",c["token"],{},timeout=10)
                print("Xi device access revoked; your local conversation history remains.")
            except RuntimeError as e:
                print("Xi: Revocation not confirmed:",e)
                return 1
        if SETTINGS.exists():SETTINGS.unlink()
        return 0
    if argv and argv[0]=="models":
        v=available();print(json.dumps(v,indent=2));return 0
    if argv and argv[0]=="ask":
        v=available()
        if not v:return 1
        models=[x for x in v.get("models",[]) if x.get("ready")]
        if not models:return 2
        t=new_thread(models[0]["id"])
        ask(models[0]["id"],t," ".join(argv[1:]))
        return 0
    return interactive()

if __name__=="__main__":
    try:sys.exit(main(sys.argv[1:]))
    except RuntimeError as e:
        print("Xi:",e,file=sys.stderr);sys.exit(1)
