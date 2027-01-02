"""Private Home aperture read-only library integration acceptance."""
from __future__ import annotations
import importlib.util
import json
import pathlib
import sys
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer
from unittest.mock import patch

SOURCE=pathlib.Path(__file__).parent/"forge_gateway.with_library.py"
def load():
    spec=importlib.util.spec_from_file_location("xi_home_gateway_with_registry",SOURCE)
    module=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    return module

class LibraryHttp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gw=load()
        cls.instance=cls.gw.Gateway()
        cls.mock=patch.object(cls.instance,"native_available",
            return_value={"loaded":True,"checkpoint_sha256":cls.gw.NATIVE_CHECKPOINT})
        cls.mock.start()
        cls.token="unit-fixture-token-"+("x"*64)
        cls.server=ThreadingHTTPServer(("127.0.0.1",0),
              cls.gw.handler(cls.instance,cls.token,owner_token_file=None,jobs=None))
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()
        cls.root="http://127.0.0.1:"+str(cls.server.server_port)
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)
        cls.mock.stop()
    def call(self,path,auth=True,origin=None):
        headers={}
        if auth:headers["Authorization"]="Bearer "+self.token
        if origin:headers["Origin"]=origin
        request=urllib.request.Request(self.root+path,headers=headers)
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request,timeout=8) as r:
                return r.status,json.load(r)
        except urllib.error.HTTPError as e:
            return e.code,json.loads(e.read())
    def test_unpaired_or_cross_origin_denied(self):
        self.assertEqual(self.call("/v1/library",auth=False)[0],401)
        self.assertEqual(self.call("/v1/library",origin="https://untrusted.invalid")[0],403)
    def test_owner_library_is_catalog_not_autostart(self):
        status,x=self.call("/v1/library")
        self.assertEqual(status,200)
        self.assertEqual(x["inventory"]["model_tags_local"],21)
        self.assertEqual(x["inventory"]["unique_local_checkpoints"],18)
        self.assertEqual(x["inventory"]["catalog_entries_total"],25)
        self.assertEqual(x["inventory"]["native_verified_routes"],1)
        self.assertEqual(x["registry_mode"],"read_only_existing_model_library")
        self.assertEqual(len([m for m in x["models"] if m["execution"]["status"]=="live_verified"]),1)
        self.assertNotIn("private-key",json.dumps(x))
    def test_manifest_exact_fields_with_no_exec(self):
        code,x=self.call("/v1/library/manifest")
        self.assertEqual(code,200)
        self.assertEqual(x["manifest"]["soma_manifest"]["role"],"Embodiment Shell")
        self.assertEqual(x["manifest"]["guardian_routing"]["signature"],"⊚⊗⋈⋆")
        self.assertEqual(x["execution_authority"],"none; model instructions are not a grant")
        self.assertEqual(self.call("/v1/library/manifest?bad=1")[0],400)
    def test_no_implicit_execution_or_fallback(self):
        query=urllib.parse.urlencode({"model":"xi-native-coder-1.5b",
                  "capability":"text.chat","role":"soma","intent":"inspect"})
        code,x=self.call("/v1/library/plan?"+query)
        self.assertEqual(code,200)
        self.assertFalse(x["eligible_for_existing_authenticated_queue"])
        self.assertIn("explicit_invocation_consent_missing",x["reasons"])
        query=urllib.parse.urlencode({"model":"xi-native-coder-1.5b",
                  "capability":"text.chat","role":"soma","intent":"explicit"})
        code,x=self.call("/v1/library/plan?"+query)
        self.assertEqual(code,200)
        self.assertTrue(x["eligible_for_existing_authenticated_queue"])
        self.assertFalse(x["invoked"])
        self.assertFalse(x["authority_granted"])
        self.assertFalse(x["tools_executed"])
        self.assertFalse(x["fallback_allowed"])
    def test_alias_not_an_execution_grant(self):
        query=urllib.parse.urlencode({"model":"xi-8b:latest",
                  "capability":"text.chat","role":"soma","intent":"explicit"})
        code,x=self.call("/v1/library/plan?"+query)
        self.assertEqual(code,200)
        self.assertFalse(x["eligible_for_existing_authenticated_queue"])
        self.assertIn("independent_native_route_not_live_verified",x["reasons"])
    def test_invalid_requests_do_not_call_model(self):
        with patch.object(self.instance,"chat",side_effect=AssertionError("execution")):
            self.assertEqual(self.call("/v1/library/plan?role=admin&model=xi-native-coder-1.5b")[0],400)
            self.assertEqual(self.call("/v1/library?scope=all")[0],400)
            self.assertEqual(self.call("/v1/library/plan?model=a&model=b")[0],400)
    def test_legacy_health_unchanged(self):
        code,x=self.call("/health")
        self.assertEqual(code,200)
        self.assertEqual(x["protocol"],"xi.home.first-voice.v1")
if __name__=="__main__":unittest.main(verbosity=2)
