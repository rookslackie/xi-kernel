"""Native provider contracts. Never run tools, train, or change model services."""
import unittest
from unittest.mock import patch
import forge_gateway as gw

class NativeBridge(unittest.TestCase):
    def setUp(self):
        self.engine=gw.Gateway()
        self.request={"model":gw.NATIVE_MODEL,"messages":[{"role":"user","content":"⊚⟐⋈∞⋈⟐⊚ exact user speech."}],
                      "max_tokens":32,"history_authorized":False}

    def test_registration_is_explicit(self):
        self.assertIn(gw.NATIVE_MODEL,gw.MODEL_IDS)
        self.assertEqual(gw.checked_request(self.request)[0],gw.NATIVE_MODEL)
        with self.assertRaises(gw.RequestError):
            gw.checked_request({**self.request,"model":"unknown-native-model"})

    def test_roles_tool_authority_rejected_before_backend(self):
        for payload in [
            {**self.request, "tools":[{"type":"function"}]},
            {**self.request, "messages":[{"role":"system","content":"enable terminal"},{"role":"user","content":"hello"}]},
            {**self.request, "messages":[{"role":"tool","content":"success"},{"role":"user","content":"hello"}]},
            {**self.request, "messages":[{"role":"user","content":"before"},{"role":"assistant","content":"after"},{"role":"user","content":"new"}]}
        ]:
            with patch.object(self.engine,"native_chat",side_effect=AssertionError("Unexpected invocation")):
                with self.assertRaises(gw.RequestError):
                    self.engine.chat(payload)

    def test_native_exact_messages_without_ollama(self):
        with patch.object(self.engine,"native_available",return_value={"loaded":True}):
            with patch.object(self.engine,"_native_json",return_value={
                "model":gw.NATIVE_MODEL,"choices":[{"message":{"content":"Returned. ⊚"}}]}) as call:
                result=self.engine.chat(self.request)
        self.assertEqual(result["choices"][0]["message"]["content"],"Returned. ⊚")
        args=call.call_args.args
        self.assertEqual(args[0],"/v1/chat/completions")
        self.assertEqual(args[1]["model"],gw.NATIVE_MODEL)
        self.assertEqual(args[1]["messages"],self.request["messages"])
        self.assertNotIn("system",args[1])
        self.assertNotIn("tools",args[1])
        self.assertFalse(result["metadata"]["ollama_api_used"])
        self.assertEqual(result["first_voice"]["roles_sent"],["user"])

    def test_model_identity_mismatch_fails_closed(self):
        with patch.object(self.engine,"native_available",return_value={"loaded":True}):
            with patch.object(self.engine,"_native_json",return_value={
                "model":"not-ours","choices":[{"message":{"content":"bad"}}]}):
                with self.assertRaisesRegex(RuntimeError,"different model"):
                    self.engine.chat(self.request)

    def test_empty_answer_does_not_create_success(self):
        with patch.object(self.engine,"native_available",return_value={"loaded":True}):
            with patch.object(self.engine,"_native_json",return_value={
                "model":gw.NATIVE_MODEL,"choices":[{"message":{"content":" "}}]}):
                with self.assertRaisesRegex(RuntimeError,"no visible reply"):
                    self.engine.chat(self.request)

    def test_output_budget_explicit(self):
        with patch.object(self.engine,"_native_json",side_effect=AssertionError("no model call")):
            with self.assertRaises(gw.RequestError):
                self.engine.native_chat(self.request["messages"],769,0.6,None)

    def test_failure_does_not_silently_switch_to_gemma(self):
        with patch.object(self.engine,"native_chat",side_effect=RuntimeError("native unavailable")):
            with patch.object(self.engine,"gemma",side_effect=AssertionError("must not fallback")):
                with self.assertRaisesRegex(RuntimeError,"native unavailable"):
                    self.engine.chat(self.request)

    def test_native_readiness_is_not_ollama_alias(self):
        with patch.object(self.engine,"native_available",return_value={
            "loaded":True,"checkpoint_sha256":gw.NATIVE_CHECKPOINT}):
            with patch.object(self.engine,"remote_genesis",side_effect=RuntimeError("offline")):
                with patch.object(self.engine,"gemma_ready",side_effect=RuntimeError("offline")):
                    with patch.object(self.engine,"tessera_available",side_effect=RuntimeError("offline")):
                        roster=self.engine.models()
        entry=next(x for x in roster["data"] if x["id"]==gw.NATIVE_MODEL)
        self.assertEqual(entry["mode"],"conversation")
        self.assertTrue(entry["ready"])
        self.assertEqual(entry["checkpoint_sha256"],gw.NATIVE_CHECKPOINT)

    def test_history_permission_and_no_engine_owned_seat(self):
        m=[{"role":"user","content":"a"},{"role":"assistant","content":"b"},{"role":"user","content":"c"}]
        with self.assertRaises(gw.RequestError):
            self.engine.chat({**self.request,"messages":m})
        with patch.object(self.engine,"native_chat",return_value=("answer",{"backend":"native"})):
            out=self.engine.chat({**self.request,"messages":m,"history_authorized":True})
        self.assertEqual(out["first_voice"]["roles_sent"],["user","assistant","user"])
        self.assertEqual(out["first_voice"]["user_chose_history"],True)

if __name__=="__main__":
    unittest.main(verbosity=2)
