import json, tempfile, pathlib, hashlib, unittest, os
from import_models import migrate, inspect
class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=pathlib.Path(self.tmp.name)/"source"
        self.vault=pathlib.Path(self.tmp.name)/"vault"
        raw=b"GGUF"+b"test fixture, not a model"
        self.digest=hashlib.sha256(raw).hexdigest()
        blob=self.root/"blobs"/("sha256-"+self.digest)
        blob.parent.mkdir(parents=True);blob.write_bytes(raw)
        self.blob=blob
        m=self.root/"manifests"/"registry.ollama.ai"/"library"/"example"/"test"
        m.parent.mkdir(parents=True)
        m.write_text(json.dumps({"layers":[{"mediaType":"application/vnd.ollama.image.model",
                          "digest":"sha256:"+self.digest}]}))
    def test_plan_is_read_only(self):
        r=migrate(self.root,self.vault,"example:test",False)
        self.assertEqual(r["status"],"verified-source-only")
        self.assertFalse(self.vault.exists())
    def test_verified_link_survives_old_path_removal(self):
        r=migrate(self.root,self.vault,"example:test",True)
        dst=pathlib.Path(r["vault_path"])
        self.assertEqual(os.stat(self.blob).st_ino,os.stat(dst).st_ino)
        self.blob.unlink()
        self.assertEqual(dst.read_bytes(),b"GGUFtest fixture, not a model")
    def test_rejects_traversal_and_remote_names(self):
        for n in ("../example:test","example:../test","owner/model:tag","-:tag"):
            with self.assertRaises((ValueError,FileNotFoundError)):
                inspect(self.root,n)
    def test_rejects_bad_checksum(self):
        self.blob.write_bytes(b"GGUF"+b"tampered")
        with self.assertRaises(ValueError):
            migrate(self.root,self.vault,"example:test",True)
        self.assertFalse(any(self.vault.rglob("*.gguf")))
if __name__=="__main__": unittest.main(verbosity=2)
