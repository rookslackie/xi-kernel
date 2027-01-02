"""One-way, source-preserving GGUF migration into Xi's named weight vault.

A migration tool only: after import, the serving process must point to the
Xi vault, not call Ollama. Hardlink shares an inode and does not prove license.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
TAGS = re.compile(r"^[a-z0-9][a-z0-9._-]*:[a-z0-9][a-z0-9._-]*$")
def sha256(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        while block:=f.read(8*1024*1024): h.update(block)
    return h.hexdigest()
def inspect(root, model):
    if not TAGS.fullmatch(model): raise ValueError("model must be a single library-name:tag")
    name,tag=model.split(":")
    mpath=root/"manifests"/"registry.ollama.ai"/"library"/name/tag
    manifest=json.loads(mpath.read_text())
    layers=[r for r in manifest.get("layers",[]) if "model" in r.get("mediaType","")]
    if len(layers)!=1: raise ValueError("model must resolve to one explicit weights layer")
    digest=layers[0].get("digest","")
    if not re.fullmatch(r"sha256:[a-f0-9]{64}",digest): raise ValueError("invalid content digest")
    src=root/"blobs"/digest.replace(":","-")
    if not src.is_file() or src.is_symlink():
        raise ValueError("model layer missing or symlinked")
    with src.open("rb") as handle:
        if handle.read(4)!=b"GGUF":
            raise ValueError("model layer not GGUF")
    return digest.split(":")[1],src
def migrate(root,vault,tag,execute=False):
    root,vault=Path(root),Path(vault)
    digest,src=inspect(root,tag)
    dst=vault/"weights"/("sha256-"+digest+".gguf")
    created=False
    if execute:
        dst.parent.mkdir(mode=0o750,parents=True,exist_ok=True)
        if not dst.exists():
            os.link(src,dst)
            created=True
        if not dst.is_file() or dst.is_symlink() or os.stat(src).st_ino!=os.stat(dst).st_ino:
            raise ValueError("destination exists but is not the declared source inode")
    verify_path=dst if execute else src
    observed=sha256(verify_path)
    if observed!=digest:
        # Never unlink or mutate the source; only an untrusted new destination.
        if created: dst.unlink()
        raise ValueError("content digest mismatch")
    return {"schema":"Xi.NativeVault.ModelReceipt.v1","tag":tag,
            "checkpoint_sha256":digest,"model_format":"GGUF",
            "bytes":verify_path.stat().st_size,"vault_path":str(dst),
            "status":"verified-hardlink" if execute else "verified-source-only",
            "license":"needs independent review before redistribution",
            "physical_copy_independent":False,
            "source_referenced_after_import":False if execute else True,
            "in_place_mutation_must_be_prohibited":True}
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("tag")
    p.add_argument("--source-root",default="/usr/share/ollama/.ollama/models")
    p.add_argument("--vault",default="/root/forgecore/models/xi-native-vault-v1")
    p.add_argument("--execute",action="store_true")
    a=p.parse_args()
    print(json.dumps(migrate(a.source_root,a.vault,a.tag,a.execute),indent=2))
