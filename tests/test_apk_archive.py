import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"python"))
import apk_archive as archive
import transfer
import fdroid


class Archive(unittest.TestCase):
    def setUp(self):
        work = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(archive, "ROOT", work/"archive"))
        self.enterContext(patch.object(fdroid, "SOURCES", work/"source.json"))
        self.file = work/"sample.apk"
        self.file.write_bytes((ROOT/"assets/removal.apk").read_bytes())
        part = dict(sha256=hashlib.sha256(self.file.read_bytes()).hexdigest(),
                    size=self.file.stat().st_size)
        self.parts = [(self.file, part)] * 2
        self.addCleanup(transfer.discard)

    def test_roundtrip(self):
        key = archive.save(transfer.HELPER, self.parts, True, "0.2")
        self.assertEqual(archive.save(transfer.HELPER, self.parts, True, "0.2"), key)
        self.file.unlink()
        self.assertEqual(len(archive.listing()), 1)
        self.assertEqual(transfer.open_archive(key)["count"], 2)
        transfer.discard()
        self.assertEqual(archive.load(key)[0]["code"], "3")
        self.assertTrue(archive.remove(key))
        self.assertEqual(archive.listing(), [])

    def test_reject_modified(self):
        key = archive.save(transfer.HELPER, self.parts, False, "0.2")
        (archive.folder(key)/"1.apk").write_bytes(b"corrupt")
        self.assertFalse(transfer.open_archive(key))
        self.assertFalse(archive.remove("../"))
        self.assertFalse(transfer.open_archive("/tmp"))

    def test_source_switch(self):
        for value in (True, False):
            fdroid.record("org.example",value)
            self.assertIs(fdroid.preferences.read(fdroid.SOURCES)["org.example"],value)

    def test_export_import(self):
        for count in (1, 2):
            key = archive.save(transfer.HELPER, self.parts[:count], True, "0.3")
            with patch.object(Path, "home", return_value=self.file.parent):
                name = archive.export_entry(key)
                self.assertTrue(name.endswith(".apk" if count==1 else ".apks"))
                self.assertNotEqual(name, archive.export_entry(key))
                self.assertTrue(archive.remove(key))
                self.assertTrue(archive.import_file(self.file.parent/"Downloads"/name))
            entry, parts = archive.load(key)
            self.assertIsNone(entry["repo"])
            self.assertEqual(len(parts), count)

    def test_bad_bundle(self):
        import zipfile
        bundle = self.file.with_suffix(".apks")
        with zipfile.ZipFile(bundle,"w") as z:
            z.write(self.file,"../base.apk")
        self.assertFalse(archive.import_file(bundle))

    def test_backup(self):
        with patch.object(transfer,"MEDIA",self.file.parent/"media"), patch.object(
                transfer,"command",return_value=transfer.HELPER+"/"+transfer.HELPER+".BackupActivity"):
            self.assertEqual(transfer.backup_start(transfer.HELPER,True),"requested")
            self.assertEqual(transfer.backup_poll(),"waiting")
            folder = transfer._backup[0]
            (folder/"0.apk").write_bytes(self.file.read_bytes())
            (folder/"result").write_text("1 fdroid")
            (folder/"status").write_text("success")
            self.assertEqual(transfer.backup_poll(),"success")
            self.assertTrue(archive.listing()[0]["repo"])
            self.assertFalse(folder.exists())

    def test_existing_entry_keeps_name_after_uninstall(self):
        archive.save(transfer.HELPER, self.parts, True, "0.3")
        with patch.object(archive.catalog, "local", return_value={"rows":[dict(pkg=transfer.HELPER,title="Example")]}):
            self.assertEqual(archive.listing()[0]["title"], "Example")
        with patch.object(archive.catalog, "local", return_value={"rows":[]}):
            self.assertEqual(archive.listing()[0]["title"], "Example")

    def test_bundled_exporter(self):
        with patch.object(Path, "home", return_value=self.file.parent):
            first = archive.export_tool()
            second = archive.export_tool()
            self.assertEqual(first, "SailStore-Exporter.apk")
            self.assertNotEqual(first, second)
            self.assertFalse(archive.remove(first))
            self.assertEqual(archive.listing(), [])
            apk = self.file.parent/"Downloads"/first
            self.assertEqual(apk.read_bytes(), (ROOT/"assets"/first).read_bytes())
            self.assertEqual(archive.manifest.identity(apk)[0], "org.lenaga.sailstore.exporter")
            self.assertEqual(archive.manifest.minimum_sdk(apk), 26)
