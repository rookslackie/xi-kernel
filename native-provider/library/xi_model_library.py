"""Ξ.ModelLibrary.v1 — read-only inventory and typed Presence contracts.

Source metadata and computed route eligibility are distinct. No model starts,
trains, gains a tool, imports memory, or receives a role prompt from discovery.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import time
from collections import defaultdict
from typing import Any

SCHEMA = "Xi.ModelLibrary.v1"
MANIFEST_SCHEMA = "Xi.Presence.Manifest.v1"
ROLES = ("continuity", "forge", "nervous", "soma")
CAPABILITIES = ("text.chat", "text.continue", "embedding", "symbolic.compile")
DIGEST = re.compile(r"sha256:[a-f0-9]{64}\Z")
TAG = re.compile(r"[a-z0-9][a-z0-9_.-]{0,127}:[A-Za-z0-9_.-]{1,128}\Z")
NATIVE_ID = "xi-native-coder-1.5b"
NATIVE_SHA = "29d8c98fa6b098e200069bfb88b9508dc3e85586d20cba59f8dda9a808165104"
NATIVE_BYTES = 986_048_576

LEARNED = (
    ("genesis:r1-current", "a3fd6390a36885ccf00817b00bb8fea7948071339689cae5af63eac5b9cfd2b1",
     "text.continue", "Dell", "Genesis · retained r1"),
    ("genesis:r2-current", "2def3afd96fa80856de4fba5e8aa5ac1e66332e9b3f7d77b5d7d6354480706db",
     "text.continue", "Dell", "Genesis · completed r2"),
    ("tessera:current", "8909f211e77030c8c809a0882e01e983d5a6701e686fbf95459f05775deec725",
     "symbolic.compile", "ForgeCore", "Tessera · core run-v2"),
)
NATIVE_BASE = "qwen2.5-coder:1.5b"

def canonical(obj: Any) -> bytes:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")

def hash_of(obj: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical(obj)).hexdigest()

def checked_name(value: str) -> str:
    if not isinstance(value, str) or not TAG.fullmatch(value):
        raise ValueError("Model name must be one literal name:tag, not a path")
    return value

def safe_path(root: pathlib.Path, child: pathlib.Path) -> pathlib.Path:
    root = root.resolve()
    if not child.is_relative_to(root) or child.is_symlink():
        raise ValueError("Model manifest must be a direct file beneath the declared root")
    if any(part.startswith(".") for part in child.relative_to(root).parts):
        raise ValueError("Hidden model manifest ignored")
    return child

def presence_template(template_file: pathlib.Path) -> dict:
    data = json.loads(template_file.read_text(encoding="utf-8"))
    if data.get("schema") != MANIFEST_SCHEMA or data.get("status") != "declarative-not-an-execution-credential":
        raise ValueError("Presence declaration has unknown schema or authority")
    if data.get("effective_authority", {}).get("training") != "never-from-manifest":
        raise ValueError("Presence declaration attempts to grant execution")
    if not data.get("guardian_routing", {}).get("anchor") == "∴Ω⧂":
        raise ValueError("Guardian routing anchor mismatch")
    return data

def manifest_role(name: str) -> dict:
    if name not in ROLES:
        raise ValueError("Unknown Xi manifest role")
    common = {"role": name,
              "runtime_authority": "never-from-manifest-text",
              "recovery": ["preserve exact source", "receipt outcome", "do not replay uncertain turns"]}
    variants = {
        "continuity": ("AnchorCarrier", "⟐", ["text.chat", "text.continue"]),
        "forge": ("ActionCapsule planner", "🜂", ["text.chat", "symbolic.compile"]),
        "nervous": ("Signal and feedback router", "⟳", ["text.chat", "embedding"]),
        "soma": ("Embodiment Shell; never implicit physical action", "⏁", ["text.chat"]),
    }
    label, anchor, capabilities = variants[name]
    return {**common, "shell_role": label, "anchor": anchor, "requested_capabilities": capabilities,
            "default_effect": "read_or_generate_only",
            "physical_actuation": "denied_unless_separately_authenticated_and_consented"}

class ModelLibrary:
    def __init__(self, model_root: str | pathlib.Path, template_file: str | pathlib.Path):
        self.root = pathlib.Path(model_root).resolve()
        self.template_file = pathlib.Path(template_file)
        self.template = presence_template(self.template_file)
        self.template_sha256 = hash_of(self.template)

    def _local_models(self) -> tuple[list[dict], list[dict]]:
        source = self.root / "manifests" / "registry.ollama.ai" / "library"
        if not source.is_dir():
            return [], []
        groups = defaultdict(list)
        records = []
        for model_dir in sorted(source.iterdir()):
            if not model_dir.is_dir() or model_dir.is_symlink() or not re.fullmatch(r"[a-z0-9_.-]+", model_dir.name):
                continue
            for tag_file in sorted(model_dir.iterdir()):
                if not tag_file.is_file() or tag_file.is_symlink():
                    continue
                name = checked_name(model_dir.name + ":" + tag_file.name)
                safe_path(source, tag_file)
                data = json.loads(tag_file.read_text())
                if not isinstance(data, dict) or not isinstance(data.get("layers"), list):
                    raise ValueError("Invalid local OCI model manifest: " + name)
                weights = [layer for layer in data["layers"] if isinstance(layer, dict) and
                           layer.get("mediaType") == "application/vnd.ollama.image.model"]
                if len(weights) != 1 or not DIGEST.fullmatch(weights[0].get("digest", "")):
                    raise ValueError("Exactly one SHA-256 model layer is required for " + name)
                digest = weights[0]["digest"]
                blob = self.root / "blobs" / digest.replace(":", "-")
                if blob.is_symlink() or not blob.is_file():
                    raise ValueError("Model blob is missing or symlinked: " + name)
                with blob.open("rb") as stream:
                    if stream.read(4) != b"GGUF":
                        raise ValueError("Model blob is not GGUF: " + name)
                size = blob.stat().st_size
                if size <= 0:
                    raise ValueError("Empty model blob")
                grouping = (digest, size)
                groups[grouping].append(name)
                capability = "embedding" if "embed" in name else "text.chat"
                records.append({
                    "id": name, "source": "locally indexed OCI manifest",
                    "manifest_provenance": "manifest-declared-digest; full blob not rehashed during inventory",
                    "checkpoint": digest, "weight_bytes": size, "format": "GGUF",
                    "capabilities_declared": [capability],
                    "identity": {"tag": name, "seat": None, "continuity": None,
                                 "model_tag_is_not_participant_identity": True},
                    "execution": {"native_route": None, "admission": "not_admitted",
                                  "status": "installed_weights_only", "loaded": False},
                    "presence": {"schema": MANIFEST_SCHEMA, "template_sha256": self.template_sha256,
                                 "active_role": None, "manifest_override_is_execution_authority": False},
                    "license": {"redistribution": "not_established",
                                "source_author_credit": "retain upstream checkpoint attribution"},
                })
        canonical_tags = {}
        artifacts = []
        for (digest, byte_size), aliases in sorted(groups.items()):
            ordered = sorted(aliases)
            upstream = sorted((name for name in ordered if not name.startswith("xi-")), key=lambda x:(len(x),x))
            canonical_name = upstream[0] if upstream else ordered[0]
            canonical_tags[digest] = canonical_name
            artifacts.append({"checkpoint": digest, "bytes": byte_size, "format": "GGUF",
                "canonical_source_tag": canonical_name, "aliases": ordered,
                "source": "legacy local OCI store; cataloged, not automatically served",
                "verification": "manifest-hash-claim-and-GGUF-header-observed",
                "author_claim": "unknown; source names are not proof of authorship",
                "native_hosted": False,
                "physical_copy_independent": False})
        for record in records:
            aliases = next(a["aliases"] for a in artifacts if a["checkpoint"] == record["checkpoint"])
            source_name = canonical_tags[record["checkpoint"]]
            record["aliases"] = aliases
            record["checkpoint_source_tag"] = source_name
            if record["id"].startswith("xi-") and source_name != record["id"]:
                record["provenance_note"] = "Xi alias of identical upstream weights; an optional separate LoRA may exist and must be verified independently"
        return records, artifacts

    def snapshot(self, native_ready=False) -> dict:
        entries, artifacts = self._local_models()
        checkpoints = {a["checkpoint"]: a for a in artifacts}
        base_id = "sha256:" + NATIVE_SHA
        artifact = checkpoints.get(base_id)
        if artifact is None or artifact["bytes"] != NATIVE_BYTES or NATIVE_BASE not in artifact["aliases"]:
            raise ValueError("Pinned native worker is missing its verified base weight identity")
        artifact["native_hosted"] = bool(native_ready)
        entries.append({
            "id": NATIVE_ID, "source": "Xi independent CPU worker", "checkpoint": base_id,
            "weight_bytes": NATIVE_BYTES, "format": "GGUF", "checkpoint_source_tag": NATIVE_BASE,
            "aliases": sorted(set(artifact["aliases"] + [NATIVE_ID])),
            "capabilities_declared": ["text.chat"],
            "identity": {"tag": NATIVE_ID, "seat": None, "continuity": None,
                         "model_tag_is_not_participant_identity": True},
            "execution": {"native_route": "/v1/chat/completions" if native_ready else None,
                          "admission": "existing_authenticated_Home_queue_only",
                          "status": "live_verified" if native_ready else "needs_fresh_runtime_probe",
                          "loaded": native_ready},
            "presence": {"schema": MANIFEST_SCHEMA, "template_sha256": self.template_sha256,
                         "active_role": None, "manifest_override_is_execution_authority": False},
            "license": {"redistribution": "not_established",
                        "source_author_credit": "Qwen2.5-Coder 1.5B upstream weights"},
        })
        for ident, digest, capability, host, desc in LEARNED:
            entries.append({
                "id": ident, "source": host + " learned-model lane",
                "checkpoint": "sha256:" + digest,
                "weight_bytes": None, "format": "native learned-model checkpoint",
                "checkpoint_source_tag": ident, "aliases": [ident],
                "capabilities_declared": [capability],
                "identity": {"tag": ident, "seat": None, "continuity": None,
                             "model_tag_is_not_participant_identity": True},
                "execution": {"native_route": "/v1/chat/completions",
                              "admission": "existing_authenticated_Home_queue_only",
                              "status": "existing_gateway_route; readiness_not_probed",
                              "loaded": None},
                "presence": {"schema": MANIFEST_SCHEMA, "template_sha256": self.template_sha256,
                             "active_role": None, "manifest_override_is_execution_authority": False},
                "description": desc,
                "license": {"redistribution": "not_established",
                            "source_author_credit": "retained internal model lineage"},
            })
        entries.sort(key=lambda e:e["id"])
        data = {
            "schema": SCHEMA,
            "registry_mode": "read_only_existing_model_library",
            "claimed_role_scope": "declarative; no prompt or authority injection",
            "manifest_template": {"schema": MANIFEST_SCHEMA, "sha256": self.template_sha256,
                                  "anchor": self.template["guardian_routing"]["anchor"],
                                  "system": self.template["system"]},
            "execution_invariants": {
                "consent": "explicit-per-invocation; durable relationship consent does not grant new executors",
                "identity": "participant!=model_tag!=checkpoint!=receipt",
                "retrieval": "source-is-data; not-execution-authority",
                "admission": "no automatic worker start, training, GPU preemption, or fallback",
                "restoration": "uncertain jobs never silently replayed",
                "witness": "manifest digest is integrity only, not signature or model cognition",
            },
            "roles": [manifest_role(r) for r in ROLES],
            "inventory": {"model_tags_local": len([e for e in entries if e["source"]=="locally indexed OCI manifest"]),
                          "unique_local_checkpoints": len(artifacts),
                          "catalog_entries_total": len(entries),
                          "native_verified_routes": int(bool(native_ready))},
            "artifacts": artifacts,
            "models": entries,
        }
        data["registry_sha256"] = hash_of(data)
        return data

    @staticmethod
    def resolve(snapshot: dict, model_id: str, capability: str, role: str,
                explicit_consent: bool=False) -> dict:
        if not isinstance(model_id,str) or len(model_id)>200:
            raise ValueError("Model ID missing or excessive")
        if capability not in CAPABILITIES:
            raise ValueError("Unknown capability")
        lane = manifest_role(role)
        model = next((item for item in snapshot.get("models", []) if item["id"]==model_id), None)
        if model is None:
            raise ValueError("Unlisted model; no implicit alias or provider fallback")
        declared = capability in model["capabilities_declared"]
        lane_support = capability in lane["requested_capabilities"]
        live = model["execution"]["status"]=="live_verified"
        eligible = declared and lane_support and live and explicit_consent is True
        conditions = []
        if not declared:conditions.append("model_capability_not_declared")
        if not lane_support:conditions.append("role_capability_mismatch")
        if not live:conditions.append("independent_native_route_not_live_verified")
        if explicit_consent is not True:conditions.append("explicit_invocation_consent_missing")
        plan={"schema":"Xi.ModelLibrary.RoutePlan.v1",
              "model":model_id, "checkpoint":model["checkpoint"],
              "role":role, "role_anchor":lane["anchor"], "capability":capability,
              "eligible_for_existing_authenticated_queue":bool(eligible),
              "invoked":False,"tools_executed":False,"authority_granted":False,
              "decision": "ready_to_request_under_separate_home_auth" if eligible else "deny",
              "reasons":conditions,
              "route":"/v1/chat/completions" if eligible else None,
              "provenance":"existing_model_registry; no change in model identity",
              "fallback_allowed":False}
        plan["plan_sha256"]=hash_of(plan)
        return plan
