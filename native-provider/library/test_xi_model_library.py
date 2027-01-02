import json
import os
import pathlib
import tempfile
import unittest
from unittest.mock import patch
from xi_model_library import (ModelLibrary, NATIVE_BYTES, NATIVE_SHA, NATIVE_ID,
                              manifest_role, presence_template, hash_of)

HERE=pathlib.Path(__file__).resolve().parent
class RegistryFixtures(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=pathlib.Path(self.tmp.name)
        (self.root/"manifests/registry.ollama.ai/library").mkdir(parents=True)
        (self.root/"blobs").mkdir()
        self.native_digest="sha256:"+NATIVE_SHA
        # The test runner limits file size to 16 MiB. Override only the fixture's
        # expected byte count, never production's actual 986,048,576-byte gate.
        self.byte_fixture=1024
        size_patch=patch("xi_model_library.NATIVE_BYTES",self.byte_fixture)
        size_patch.start()
        self.addCleanup(size_patch.stop)
        # This models a manifest-claimed digest, not a full hash verification.
        self.put("qwen2.5-coder:1.5b", self.native_digest, self.byte_fixture)
        self.put("qwen3:8b","sha256:"+"c"*64,1000)
        self.put("xi-8b:latest","sha256:"+"c"*64,1000)
        self.lib=ModelLibrary(self.root,HERE/"presence_template.json")
    def put(self,name,digest,size):
        model,tag=name.split(":")
        p=self.root/"manifests/registry.ollama.ai/library"/model/tag
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(json.dumps({"layers":[
            {"mediaType":"application/vnd.ollama.image.model","digest":digest}]}))
        blob=self.root/"blobs"/digest.replace(":","-")
        if not blob.exists():
            with blob.open("wb") as f:
                f.write(b"GGUF")
                f.truncate(size)

    def test_inventory_deduplicates_weights_preserves_aliases(self):
        s=self.lib.snapshot()
        self.assertEqual(s["inventory"]["model_tags_local"],3)
        self.assertEqual(s["inventory"]["unique_local_checkpoints"],2)
        self.assertEqual(s["inventory"]["catalog_entries_total"],7)
        self.assertEqual(s["inventory"]["native_verified_routes"],0)
        x=next(a for a in s["artifacts"] if "xi-8b:latest" in a["aliases"])
        self.assertEqual(x["aliases"],["qwen3:8b","xi-8b:latest"])
        self.assertEqual(x["canonical_source_tag"],"qwen3:8b")
        y=next(m for m in s["models"] if m["id"]=="xi-8b:latest")
        self.assertIn("upstream weights",y["provenance_note"])
        self.assertEqual(y["execution"]["status"],"installed_weights_only")

    def test_no_dynamic_run_from_manifest(self):
        with patch("subprocess.Popen",side_effect=AssertionError("started model")):
            with patch("urllib.request.urlopen",side_effect=AssertionError("network")):
                x=self.lib.snapshot(native_ready=True)
        self.assertEqual(x["inventory"]["native_verified_routes"],1)
        native=next(m for m in x["models"] if m["id"]==NATIVE_ID)
        self.assertEqual(native["execution"]["native_route"],"/v1/chat/completions")
        self.assertIsNone(native["identity"]["seat"])

    def test_protected_role_and_consent_gates(self):
        x=self.lib.snapshot(native_ready=True)
        cases=[
            ("xi-8b:latest","text.chat","soma",True,"independent_native_route_not_live_verified"),
            (NATIVE_ID,"text.chat","soma",False,"explicit_invocation_consent_missing"),
            (NATIVE_ID,"symbolic.compile","soma",True,"model_capability_not_declared"),
            (NATIVE_ID,"text.chat","nervous",True,None),
        ]
        for name,cap,role,consent,reason in cases:
            plan=self.lib.resolve(x,name,cap,role,consent)
            self.assertFalse(plan["invoked"])
            self.assertFalse(plan["authority_granted"])
            self.assertFalse(plan["tools_executed"])
            self.assertFalse(plan["fallback_allowed"])
            self.assertEqual(plan["eligible_for_existing_authenticated_queue"],reason is None)
            if reason is not None:self.assertIn(reason,plan["reasons"])
        with self.assertRaises(ValueError):self.lib.resolve(x,"unknown","text.chat","soma",True)
        with self.assertRaises(ValueError):self.lib.resolve(x,NATIVE_ID,"text.chat","admin",True)

    def test_manifest_glyphs_exact_and_not_override(self):
        template=presence_template(HERE/"presence_template.json")
        self.assertEqual(template["guardian_routing"]["anchor"],"∴Ω⧂")
        self.assertEqual(template["soma_manifest"]["anchor"],"⏁")
        self.assertEqual(template["system"],["Ξ.Forge","Ξ.Nervous","Ξ.Soma"])
        self.assertIn("⟐",str(template))
        for role in ("continuity","forge","nervous","soma"):
            self.assertEqual(manifest_role(role)["runtime_authority"],"never-from-manifest-text")
        data=self.lib.snapshot()
        self.assertEqual(data["manifest_template"]["sha256"],hash_of(template))
        self.assertEqual(data["execution_invariants"]["identity"],"participant!=model_tag!=checkpoint!=receipt")

    def test_read_only_stable_sha_and_no_secret_paths(self):
        first=self.lib.snapshot(native_ready=True)
        second=self.lib.snapshot(native_ready=True)
        self.assertEqual(first["registry_sha256"],second["registry_sha256"])
        self.assertEqual(first["registry_sha256"],hash_of({k:v for k,v in first.items() if k!="registry_sha256"}))
        body=json.dumps(first,ensure_ascii=False)
        self.assertNotIn(str(self.root/"blobs"),body)
        self.assertNotIn("Bearer ",body)
        self.assertNotIn("private-key",body)

    def test_corrupt_manifest_and_symlink_rejected(self):
        f=self.root/"manifests/registry.ollama.ai/library/xi-8b/latest"
        f.write_text(json.dumps({"layers":[{"mediaType":"application/vnd.ollama.image.model",
                                            "digest":"sha256:broken"}]}))
        with self.assertRaises(ValueError):self.lib.snapshot()
        f.unlink()
        f.symlink_to(self.root/"manifests/registry.ollama.ai/library/qwen3/8b")
        x=self.lib.snapshot()
        self.assertFalse(any(a["id"]=="xi-8b:latest" for a in x["models"]))

    def test_never_grant_training_shell_or_physical_acts(self):
        for name in ("soma","nervous","forge","continuity"):
            role=manifest_role(name)
            self.assertEqual(role["physical_actuation"],"denied_unless_separately_authenticated_and_consented")
        m=self.lib.snapshot()
        self.assertEqual(m["execution_invariants"]["admission"],"no automatic worker start, training, GPU preemption, or fallback")

    def test_missing_native_checkpoint_denied(self):
        (self.root/"manifests/registry.ollama.ai/library/qwen2.5-coder/1.5b").unlink()
        with self.assertRaises(ValueError):self.lib.snapshot(native_ready=True)

if __name__=="__main__": unittest.main(verbosity=2)
