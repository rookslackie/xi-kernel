"""Opt-in adapter of Xi-native inference to the *existing* Tessera gateway authority.

No HTTP endpoint, service change, autonomous routing, owner-token extraction, or
implicit fallback. Authenticator is supplied only by trusted gateway ingress.
Tessera witness packets describe exact source/path; they do NOT grant execution.
"""
from dataclasses import dataclass
from typing import Callable, Mapping
from native_host import NativeHost, Reject, sha, canonical

REQUEST_FIELDS=frozenset(("model","capability","retention","consent","prompt",
             "source_atoms","state_path","max_tokens","max_new_bytes","seed","fallback"))
FORBIDDEN=frozenset(("principal","subject","seat","authorization","token","identity"))

@dataclass(frozen=True)
class GatewayIdentity:
    """Produced by authenticated gateway ingress, NEVER constructed from request JSON."""
    subject: str
    scopes: frozenset[str]

class TesseraNativeBridge:
    def __init__(self, provider: NativeHost, authenticate: Callable[[str],GatewayIdentity],
                 *, codec=None):
        self.provider=provider
        self.authenticate=authenticate
        if codec is None:
            from xi_api import tessera
            codec=tessera
        self.codec=codec

    def dispatch(self, credential: str, request: dict) -> dict:
        if not isinstance(request,dict):
            raise Reject("request must be an object")
        if FORBIDDEN.intersection(request) or not set(request).issubset(REQUEST_FIELDS):
            raise Reject("body identity or undeclared request field rejected",400)
        if not isinstance(credential,str) or not credential:
            raise Reject("authenticated ingress required",401)
        identity=self.authenticate(credential)
        if not isinstance(identity,GatewayIdentity) or not identity.subject:
            raise Reject("authenticated identity absent",401)
        if not isinstance(identity.scopes,frozenset) or "inference:invoke" not in identity.scopes:
            raise Reject("inference capability not granted",403)
        # A Tessera source is an optional declaration, *not* a routing grant.
        atoms=request.get("source_atoms")
        path=request.get("state_path")
        witness=None
        if atoms is not None or path is not None:
            if (not isinstance(atoms,list) or not isinstance(path,list)
                or not all(isinstance(x,str) for x in atoms+path)
                or len(atoms)>4096 or len(path)>64
                or any(not a or len(a.encode("utf8"))>512 for a in atoms)
                or any(not a or len(a)>8 for a in path)):
                raise Reject("invalid Tessera atom/path declaration")
            try:
                packet=self.codec.encode_v4(atoms,path)
                decoded=self.codec.decode_v4(packet)
            except (TypeError,ValueError,KeyError) as e:
                raise Reject("Tessera declaration invalid or verification failed") from e
            if decoded.get("source")!=atoms or decoded.get("path")!=path:
                raise Reject("Tessera witness mismatch",502)
            witness={"packet_sha256":sha(packet),"source_hash":decoded["source_hash"],
                     "path_hash":decoded["path_hash"],"codec":"TESSERA.v4"}
        native={k:v for k,v in request.items() if k not in ("source_atoms","state_path")}
        result=self.provider.infer(identity.subject,native)
        attestation={"schema":"Xi.Tessera.NativeBridgeReceipt.v1",
             "principal":identity.subject,
             "provider_receipt":result["receipt"]["receipt_sha256"],
             "status":"completed",
             "witness":witness}
        attestation["receipt_sha256"]=sha(canonical(attestation))
        return {"output":result["output"],"receipt":attestation,
                "native_receipt":result["receipt"]}
