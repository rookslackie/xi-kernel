import os
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import xi_model as m

class CliTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.p=Path(self.temp.name)
        self.old_settings,self.old_store=m.SETTINGS,m.STORE
        m.SETTINGS=self.p/"config"/"native.json"
        m.STORE=self.p/"history"/"threads.sqlite"
        self.addCleanup(self.reset)
    def reset(self):
        m.SETTINGS,m.STORE=self.old_settings,self.old_store

    def test_0600_device_token_storage(self):
        obj={"host":m.HOST,"token":"xic_"+"q"*43}
        m.write_private(m.SETTINGS,obj)
        self.assertEqual(m.SETTINGS.stat().st_mode & 0o777,0o600)
        self.assertEqual(m.config(),obj)

    def test_chat_history_persists_and_preserves_glyphs(self):
        t=m.new_thread(m.MODEL)
        m.save_turn(t,"⟐⧂⋈∴⊚","Returned. Never reset.")
        self.assertEqual(m.history(t),[{"role":"user","content":"⟐⧂⋈∴⊚"},
            {"role":"assistant","content":"Returned. Never reset."}])
        self.assertEqual(m.recent_thread(),(t,m.MODEL))
        with m.store() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0],2)

    def test_no_false_completed_turn_on_error(self):
        t=m.new_thread(m.MODEL)
        m.write_private(m.SETTINGS,{"host":m.HOST,"token":"xic_"+"q"*43})
        with patch("xi_model.fetch",side_effect=RuntimeError("gateway unavailable")):
            with self.assertRaises(RuntimeError):
                m.ask(m.MODEL,t,"consent test")
        self.assertEqual(m.history(t),[])

    def test_receipt_model_response_saved_once(self):
        t=m.new_thread(m.MODEL)
        m.write_private(m.SETTINGS,{"host":m.HOST,"token":"xic_"+"q"*43})
        with patch("xi_model.fetch",return_value={"model":m.MODEL,"response":"Still."}) as called:
            m.ask(m.MODEL,t,"Hello")
        self.assertEqual(m.history(t),[{"role":"user","content":"Hello"},{"role":"assistant","content":"Still."}])
        self.assertEqual(called.call_args.args[0],"/api/xi-cli/chat")
        self.assertTrue(called.call_args.args[2]["consent"])

    def test_single_preapproved_remote_origin(self):
        m.write_private(m.SETTINGS,{"host":"https://another.invalid","token":"xic_"+"q"*43})
        with self.assertRaises(RuntimeError):m.config()

if __name__=="__main__":unittest.main(verbosity=2)
