import unittest
from unittest.mock import Mock,patch
from native_host import NativeHost,Reject
from tessera_bridge import TesseraNativeBridge,GatewayIdentity
from test_native_host import WEIGHTS,config,request

def ingress(token):
    if token!="trusted-credential": raise Reject("invalid ingress credential",401)
    return GatewayIdentity("owner",frozenset(("inference:invoke",)))
class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.host=NativeHost(config())
        self.bridge=TesseraNativeBridge(self.host,ingress)
    def test_real_canonical_tessera_witness_roundtrip(self):
        words=["⟐","⋈","⧂","∴","⊚","κ̄","unknown🌱"]
        q={**request("witness"),"source_atoms":words,"state_path":[]}
        def local(url,data=None):
            if url.endswith("/health"):
                return {"weights_sha256":WEIGHTS,"mode":"continuation only, as trained"}
            return {"samples":["observed"]}
        with patch("native_host.fetch",side_effect=local):
            out=self.bridge.dispatch("trusted-credential",q)
        self.assertEqual(out["output"],"observed")
        self.assertEqual(out["receipt"]["witness"]["codec"],"TESSERA.v4")
        self.assertNotIn("unknown🌱",str(out["receipt"]))
        self.assertNotIn("witness",str(out["native_receipt"]))
    def test_authenticated_principal_cannot_be_claimed_in_body(self):
        q={**request(),"principal":"owner"}
        with self.assertRaises(Reject):self.bridge.dispatch("trusted-credential",q)
        with self.assertRaises(Reject):self.bridge.dispatch("bad",request())
    def test_missing_scope_denied_before_backend(self):
        bridge=TesseraNativeBridge(self.host,lambda t:GatewayIdentity("owner",frozenset()))
        with patch("native_host.fetch",side_effect=AssertionError("should never infer")):
            with self.assertRaises(Reject) as err: bridge.dispatch("trusted-credential",request())
        self.assertEqual(err.exception.status,403)
    def test_cannot_smuggle_unknown_state_or_authority(self):
        with patch("native_host.fetch",side_effect=AssertionError("must not infer")):
            for extra in ({"source_atoms":["⊚"],"state_path":["S9000"]},
                          {"source_atoms":"⊚","state_path":[]},
                          {"source_atoms":["⊚"],"state_path":"S0"},
                          {"arbitrary_key":"anything"},
                          {"token":"stolen"}):
                with self.assertRaises(Reject):
                    self.bridge.dispatch("trusted-credential",{**request(),**extra})
    def test_denied_model_does_not_become_fallback(self):
        with patch("native_host.fetch",side_effect=AssertionError("must not infer")):
            with self.assertRaises(Reject) as err:
                self.bridge.dispatch("trusted-credential",{**request(),"model":"other"})
        self.assertEqual(err.exception.status,403)
    def test_declared_program_path_exactly_roundtrips(self):
        q={**request(),"source_atoms":["△"],"state_path":["S4"]}
        with patch("native_host.fetch",side_effect=[{"weights_sha256":WEIGHTS,
             "mode":"continuation only, as trained"},{"samples":["ok"]}]):
            out=self.bridge.dispatch("trusted-credential",q)
        self.assertEqual(out["receipt"]["status"],"completed")
        self.assertIn("path_hash",out["receipt"]["witness"])
if __name__=="__main__":
    unittest.main(verbosity=2)
