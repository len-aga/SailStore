import hashlib
from pathlib import Path
import tempfile
import sys
import unittest
import json
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"python"))
import transfer as t

class Transfer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.file = Path(self.tmp.name)/"test.apk"
        with zipfile.ZipFile(self.file,"w") as apk:
            apk.writestr("AndroidManifest.xml",b"fixture")
        self.base = dict(type="BASE",sha256=hashlib.sha256(self.file.read_bytes()).hexdigest(),
                         url="https://play.googleapis.com/test",size=self.file.stat().st_size)
        self.addCleanup(t.discard)

    def test_validate(self):
        for files in ([],[self.base]*2,[dict(self.base,type="SPLIT")],[dict(self.base,url="http://example.org")],[dict(self.base,sha256="")]):
            with self.assertRaises(ValueError):
                t.validate(files)

    def test_tampering(self):
        t.verify(self.file,self.base)
        self.file.write_bytes(b"bad")
        with self.assertRaises(ValueError):
            t.verify(self.file,self.base)

    def test_private_media_directory(self):
        from unittest.mock import patch
        media = self.file.parent/"media"
        media.mkdir(mode=0o700)
        with patch.object(t, "MEDIA", media):
            t.prepare_media()
            self.assertEqual(media.stat().st_mode & 0o7777, 0o2770)
            media.rmdir()
            media.symlink_to(self.file.parent)
            with self.assertRaises(OSError):
                t.prepare_media()

    def test_android_install(self):
        from unittest.mock import patch
        t._pending=(self.tmp,"org.example",[(self.file,self.base)]*2,{})
        t.update("ready")
        with patch.object(t,"MEDIA",self.file.parent/"media"), patch.object(t,"command",return_value=t.INSTALLER) as cmd:
            self.assertEqual(t.android_install("org.other"),"error")
            cmd.assert_not_called()
            self.assertEqual(t.android_install("org.example"),"requested")
            folder=t._stage
            self.assertEqual((folder/"split1.apk").read_bytes(),self.file.read_bytes())
            self.assertEqual(len(json.loads((folder/"request.json").read_text())["hashes"]),2)
            self.assertEqual(cmd.call_args.args[-1],t.INSTALLER)
            (folder/"status").write_text("cancelled")
            self.assertEqual(t.status(),"cancelled")
            t.clear_stage()
            self.assertFalse(folder.exists())

    def test_single_and_missing_helper(self):
        from unittest.mock import patch
        t._pending=(self.tmp,"org.example",[(self.file,self.base)],{})
        t.update("ready")
        with patch.object(t,"MEDIA",self.file.parent/"media"), patch.object(t,"command",return_value="") as cmd:
            self.assertEqual(t.android_install("org.example"),"helper")
            self.assertIsNone(t._stage)
            cmd.return_value=t.INSTALLER
            self.assertEqual(t.android_install("org.example"),"requested")
            self.assertEqual((t._stage/"base.apk").read_bytes(),self.file.read_bytes())
            self.assertEqual(json.loads((t._stage/"request.json").read_text())["hashes"],[self.base["sha256"]])
