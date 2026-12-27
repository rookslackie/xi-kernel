"""Isolated CPU-only chat smoke. Exits cleanly and does not touch resident models."""
import argparse
import hashlib
import json
import os
import secrets
import shutil
import socket
import subprocess
import tempfile
import time
from pathlib import Path
import urllib.request
import urllib.error
from native_host import NativeHost

def run(binary, gguf):
    binary,gguf=Path(binary),Path(gguf)
    if not binary.is_file() or not os.access(binary,os.X_OK) or not gguf.is_file():
        raise RuntimeError("independent binary and GGUF must exist")
    with gguf.open("rb") as handle:
        if handle.read(4)!=b"GGUF":
            raise RuntimeError("not a GGUF model")
    with socket.socket() as s:
        s.bind(("127.0.0.1",0))
        port=s.getsockname()[1]
    alias="xi-native-smoke-model"
    argv=[str(binary),"-m",str(gguf),"--alias",alias,"--host","127.0.0.1",
          "--port",str(port),"-ngl","0","-c","512","-t","2","--no-webui",
          "--reasoning","off","--chat-template-kwargs",'{"enable_thinking":false}']
    if shutil.which("taskset"):
        argv=["taskset","-c","10,11"]+argv
    env=os.environ.copy()
    env["CUDA_VISIBLE_DEVICES"]=""
    start=time.monotonic()
    with tempfile.TemporaryDirectory(prefix="xi-native-smoke-") as d:
        with open(Path(d)/"native-server.log","wb") as output:
            proc=subprocess.Popen(argv,env=env,stdout=output,stderr=subprocess.STDOUT)
            try:
                deadline=time.monotonic()+150
                while time.monotonic()<deadline:
                    if proc.poll() is not None:
                        raise RuntimeError("server exited before ready; code="+str(proc.returncode))
                    try:
                        with urllib.request.urlopen("http://127.0.0.1:"+str(port)+"/health",timeout=1) as response:
                            if response.status==200: break
                    except (urllib.error.URLError,TimeoutError): pass
                    time.sleep(.3)
                else:
                    log=Path(d)/"native-server.log"
                    tail=log.read_text(errors="replace")[-650:] if log.exists() else "(log unavailable)"
                    raise RuntimeError("server readiness timed out; final log: "+tail)
                conf={"models":[{"id":"xi.cpu.smoke","engine":"openai.chat",
                    "origin":"http://127.0.0.1:"+str(port),"capability":"text.chat",
                    "enabled":True,"upstream_model":alias,
                    "retention_modes":["local-session-unverified"],"max_inflight":1}],
                    "grants":[{"principal":"owner","model":"xi.cpu.smoke",
                       "capability":"text.chat","retention":"local-session-unverified"}]}
                adapter=NativeHost(conf,owner_token=secrets.token_hex(16))
                out=adapter.infer("owner",{"model":"xi.cpu.smoke","capability":"text.chat",
                    "retention":"local-session-unverified","consent":True,
                    "prompt":"Answer in one word: cedar","max_tokens":16})
                assert isinstance(out["output"],str) and out["output"].strip()
                receipt=out["receipt"]
                print(json.dumps({"independent_cpu_server":True,"gpu_layers":0,
                    "ollama_api_used":False,"checkpoint_bytes":gguf.stat().st_size,
                    "server_binary_sha256":hashlib.sha256(binary.read_bytes()).hexdigest(),
                    "output":out["output"][:120],
                    "receipt_sha256":receipt["receipt_sha256"],
                    "elapsed_total_s":round(time.monotonic()-start,2)},ensure_ascii=False))
            finally:
                proc.terminate()
                try: proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill();proc.wait(timeout=5)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--binary",required=True)
    p.add_argument("--gguf",required=True)
    a=p.parse_args()
    run(a.binary,a.gguf)
