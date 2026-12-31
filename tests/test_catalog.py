import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"python"))
import catalog

class Catalog(unittest.TestCase):
    def test_links(self):
        item = '<a href="/store/apps/details?id=com.test.app"><span>A &amp; B</span></a>'
        rows=catalog.parse_search(item*2+item.replace('com.test.app','../x'))
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["title"],"A & B")
    def test_local(self):
        with patch.object(catalog,"command",return_value="org.test.app;X;App;2.1;private\n"*2):
            self.assertEqual(catalog.local()["rows"],[dict(pkg="org.test.app",title="App",info="2.1",icon="")])
    def test_reject(self):
        with patch.object(catalog,"command") as run:
            self.assertFalse(catalog.launch("org.test&x=1"))
            run.assert_not_called()
    def test_detail(self):
        with patch.object(catalog,"fetch",return_value='<script type="application/ld+json">{"operatingSystem":"ANDROID","name":"Demo"}</script>'):
            self.assertEqual(catalog.details("org.test",True)["title"],"Demo")

    def test_launch(self):
        with patch.object(catalog,"command",return_value="org.test.app;org.test.Main;Demo;2;icon") as cmd:
            self.assertFalse(catalog.launch("org.bad;arg"))
            cmd.assert_not_called()
            self.assertFalse(catalog.launch("org.other"))
            self.assertTrue(catalog.launch("org.test.app"))
            self.assertEqual(cmd.call_args.args,("/usr/bin/apkd-launcher","org.test.app.apk","org.test.app/org.test.Main"))

    def test_removal_target(self):
        with patch.object(catalog,"activity",return_value="org.test.Main"), patch.object(catalog,"command",return_value="") as run:
            self.assertEqual(catalog.uninstall("org.test;anything"),"invalid")
            run.assert_not_called()
            self.assertEqual(catalog.uninstall("org.test"),"helper")
            run.return_value=catalog.COMPONENT
            self.assertEqual(catalog.uninstall("org.test"),"requested")
            self.assertEqual(run.call_args.args,("/usr/bin/apkd-launcher","-a","android.intent.action.VIEW","-d","sailstore-remove:org.test",catalog.HELPER+".apk",catalog.COMPONENT))

    def test_microg(self):
        line="com.google.android.gms;org.microg.gms.ui.SettingsActivity;microG;0.3"
        with patch.object(catalog,"command",return_value=line):
            self.assertEqual(catalog.local()["rows"][0]["source"],"microg")

    def test_android_settings(self):
        with patch.object(catalog,"command",return_value="com.android.settings;com.android.settings.Settings;Settings;15"):
            self.assertEqual(catalog.local()["rows"][0]["source"],"system")

    def test_appsupport_components(self):
        entries = ["com.android.camera2","com.android.gallery3d","com.android.documentsui","org.videolan.vlc"]
        with patch.object(catalog,"command",return_value="\n".join(p+";Main;App;1" for p in entries)):
            self.assertEqual([r["pkg"] for r in catalog.local()["rows"] if r.get("source")!="system"],["org.videolan.vlc"])

class DetailUpdates(unittest.TestCase):
    def setUp(self):
        self.blocked = self.enterContext(patch("updates.exclusions", return_value=set()))
        self.enterContext(patch("preferences.read", return_value={}))
        self.resolve = self.enterContext(patch("transfer.resolve"))

    def check_offer(self):
        return catalog.detail_update("org.test", "1.9", False, False)

    def test_play(self):
        for version, status in [("1.10","available"),("1.9","current"),("beta","unknown")]:
            self.resolve.return_value = [dict(pkg="org.test", version=version, code="10", eligible=True)]
            self.assertEqual(self.check_offer()["status"], status)
        self.resolve.side_effect = OSError()
        self.assertEqual(self.check_offer()["status"], "unknown")

    def test_excluded(self):
        self.blocked.return_value = {"org.test"}
        self.assertEqual(self.check_offer()["status"], "excluded")
        self.resolve.assert_not_called()

    def test_fdroid(self):
        with patch("preferences.get", return_value={"fdroid":True}), patch("fdroid.apps", return_value={
                "org.test":dict(version="2", number=12)}):
            self.assertEqual(catalog.detail_update("org.test","1",True,True),
                             dict(status="available",remote="2",code="12"))
        self.resolve.assert_not_called()

    def test_verified_offer(self):
        with patch("transfer.start") as start:
            catalog.download_update("org.test",True,True,"12","2")
            start.assert_called_once_with("org.test",True,("12","2"),repo=True)
