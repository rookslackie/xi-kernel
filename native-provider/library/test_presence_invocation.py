"""Opt-in role binding is a witnessed model invocation, not an authority override."""
import unittest
from unittest.mock import patch
from test_library_http import load

class RoleInvocation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gw=load()
    def setUp(self):
        self.engine=self.gw.Gateway()
        self.req={"model":self.gw.NATIVE_MODEL,
            "messages":[{"role":"user","content":"⟁ΣΔ ⏁ — Hello, keeping my first voice."}],
            "xi_presence_role":"soma","xi_presence_consent":True,
            "stream":False,"max_tokens":32}

    def test_role_witness_recorded_without_prompt_injection(self):
        with patch.object(self.engine,"native_available",return_value={"loaded":True}):
            with patch.object(self.engine,"_native_json",return_value={
                "model":self.gw.NATIVE_MODEL,"choices":[{"message":{"content":"Hello."}}]}) as invoke:
                result=self.engine.chat(self.req)
        presence=result["metadata"]["xi_presence"]
        self.assertEqual(presence["role"],"soma")
        self.assertEqual(presence["anchor"],"⏁")
        self.assertTrue(presence["plan_sha256"].startswith("sha256:"))
        self.assertTrue(presence["manifest_sha256"].startswith("sha256:"))
        self.assertFalse(presence["model_prompt_injected"])
        self.assertFalse(presence["tool_authority_from_manifest"])
        self.assertEqual(result["first_voice"]["roles_sent"],["user"])
        self.assertFalse(result["first_voice"]["context_injected"])
        sent=invoke.call_args.args[1]
        self.assertEqual(sent["messages"],self.req["messages"])
        self.assertNotIn("system",sent)
        self.assertNotIn("tools",sent)

    def test_missing_consent_or_invalid_role_denied(self):
        for field in ({"xi_presence_consent":False},
                      {"xi_presence_role":"root"},
                      {"xi_presence_role":["soma"]},
                      {"xi_presence_consent":None},
                      {"xi_presence_role":None}):
            with patch.object(self.engine,"native_chat",side_effect=AssertionError("model called")):
                with self.assertRaises(self.gw.RequestError):
                    self.engine.chat({**self.req,**field})

    def test_legacy_routes_cannot_claim_role_binding(self):
        for model in ("gemma:7b","genesis:r1-current","tessera:current"):
            with patch.object(self.engine,"gemma",side_effect=AssertionError("legacy called")):
                with self.assertRaises(self.gw.RequestError):
                    self.engine.chat({**self.req,"model":model})

    def test_consent_is_not_a_self_issued_executor_permission(self):
        with patch.object(self.engine,"native_available",return_value={"loaded":True}):
            with patch.object(self.engine,"native_chat",return_value=("ready",{"backend":"native"})) as engine:
                resp=self.engine.chat(self.req)
        self.assertEqual(resp["metadata"]["xi_presence"]["status"],"declared_and_witnessed")
        self.assertFalse(resp["metadata"]["xi_presence"]["tool_authority_from_manifest"])
        engine.assert_called_once()

if __name__=="__main__":unittest.main(verbosity=2)
