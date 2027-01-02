import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"python"))
import preferences as p
import fdroid
import transfer
import updates


class Settings(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for key in ("CONFIG","LAST"):
            self.enterContext(patch.object(p,key,folder/key))
        self.enterContext(patch.object(fdroid,"SOURCES",folder/"sources"))
        self.command = self.enterContext(patch.object(p.subprocess,"run"))
        self.scan = self.enterContext(patch.object(updates,"scan",return_value=dict(rows=[dict(status="available")],count=1)))

    def test_default_off(self):
        p.check()
        self.scan.assert_not_called()
        self.command.assert_not_called()

    def test_schedule(self):
        p.save(dict(p.DEFAULT,automatic=True,hours=6,language="de"))
        self.assertTrue(p.CONFIG.with_name("automatic-enabled").exists())
        p.check()
        p.check()
        self.scan.assert_called_once_with(True,True)
        self.assertIn("Verfügbare Updates · 1",self.command.call_args.args[0])
        p.save(p.DEFAULT)
        self.assertFalse(p.CONFIG.with_name("automatic-enabled").exists())

    def test_no_notification(self):
        p.write(p.CONFIG,dict(automatic=True,notify=False))
        p.check()
        self.command.assert_not_called()
        self.assertEqual(p.read(p.LAST)["count"],1)

    def test_no_wifi(self):
        p.write(p.CONFIG,dict(automatic=True,wifi=True))
        with patch.object(p,"wireless",return_value=""):
            p.check()
            self.scan.assert_not_called()
            with self.assertRaisesRegex(ValueError,"wifi"):
                p.open_apk("https://example.org")

    def test_fdroid_filter(self):
        a = dict(manifest=dict(versionCode=1,versionName="1"),file=dict(
            name="/org.test_1.apk",size=5,sha256="0"*64))
        data = {"packages":{"org.test":{"metadata":{}, "versions":{
            "a":a,"b":dict(a,manifest=dict(versionCode=2,nativecode=["x86"])),
            "c":dict(a,manifest=dict(versionCode=3,usesSdk=dict(minSdkVersion=36))),
            "d":dict(a,manifest=dict(versionCode=4),releaseChannels=["Beta"])}}}}
        self.assertEqual(fdroid.compact(data,35)["org.test"]["number"],1)

    def test_separate_sources(self):
        item = dict(type="BASE",size=1,sha256="a"*64,url="https://f-droid.org/repo/org.test.apk")
        self.assertTrue(transfer.validate([item],True))
        with self.assertRaises(ValueError):
            transfer.validate([item])

    def test_language_default_and_saved_choices(self):
        self.assertEqual(p.get()["language"], "en")
        for choice in ("system", "de", "en"):
            p.write(p.CONFIG, {"language": choice})
            self.assertEqual(p.get()["language"], choice)

    def test_system_apps_hidden_by_default(self):
        self.assertFalse(p.get()["showSystem"])
        p.write(p.CONFIG,dict(language="de",fdroid=True))
        self.assertFalse(p.get()["showSystem"])
        p.save(dict(p.get(),showSystem=True))
        self.assertTrue(p.get()["showSystem"])
        self.assertTrue(p.get()["fdroid"])
        self.command.assert_not_called()

    def test_fdroid_cache_under_ascii_locale(self):
        import subprocess
        import os
        import json
        path = p.CONFIG.parent/"fdroid.json"
        path.write_text(json.dumps({"title":"Größe 🌍"}, ensure_ascii=False), encoding="utf-8")
        subprocess.run([sys.executable,"-c",
                        "import preferences,sys; from pathlib import Path; "
                        "assert preferences.read(Path(sys.argv[1]))['title'].endswith(chr(0x1f30d))",str(path)],
                       cwd=Path(p.__file__).parent, env=dict(os.environ,LC_ALL="C",PYTHONUTF8="0",PYTHONCOERCECLOCALE="0"),check=True)
