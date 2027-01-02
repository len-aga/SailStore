import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"python"))
import catalog


class Interface(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(catalog, "LIBRARY", Path(temp)/"library.json"))

    def test_helper_status(self):
        component = catalog.HELPER + "/" + catalog.HELPER + ".BackupActivity"
        with patch.object(catalog, "command") as query:
            query.return_value = "SailStore v0.3 (" + component + ")"
            self.assertEqual(catalog.helper_status(), "0.3")
            self.assertIn("-q", query.call_args.args)
            query.return_value = component
            self.assertEqual(catalog.helper_status(), "installed")
            query.return_value = "Can be opened with 0 apps:"
            self.assertEqual(catalog.helper_status(), "missing")
            query.side_effect = OSError()
            self.assertEqual(catalog.helper_status(), "unknown")

    def test_history(self):
        for i in range(22):
            catalog.library("search", "App "+str(i))
        catalog.library("search", "app 9")
        history = catalog.library()["history"]
        self.assertEqual(len(history),20)
        self.assertEqual(history[0],"app 9")
        self.assertNotIn("App 9",history)
        catalog.library("clear")
        self.assertFalse(catalog.library()["history"])

    def test_favorite(self):
        item = dict(pkg="org.example", title="Example", icon="file:///tmp/icon.png")
        catalog.library("favorite",item)
        catalog.library("clear")
        self.assertEqual(catalog.library()["favorites"][0]["icon"],"")
        catalog.library("favorite",item)
        self.assertFalse(catalog.library()["favorites"])

    def test_info(self):
        data = dict(title="Example", description="Text<br>Second &amp; third", rating=4.2,
                    icon="", shots=["file:///private", "https://play-lh.googleusercontent.com/a"])
        with patch("transfer.resolve",return_value=data):
            info = catalog.app_info("org.example",True)
            self.assertEqual(info["description"],"Text\nSecond & third")
            self.assertEqual(len(info["shots"]),1)

    def test_charts(self):
        with patch("transfer.resolve",return_value=[]) as resolve:
            self.assertTrue(catalog.charts("x/../","TOP_SELLING_FREE",True)["error"])
            resolve.assert_not_called()
            catalog.charts("TOOLS","TOP_SELLING_FREE",True)
            resolve.assert_called_once_with("--charts",True,["TOOLS","TOP_SELLING_FREE"])

    def test_play_newest_first(self):
        rows = [dict(pkg="org.test"+str(i),title=str(i),info="",icon="",released=i)
                for i in [0,1000,3000,2000]]
        with patch("transfer.resolve",return_value=rows):
            self.assertEqual([r["released"] for r in catalog.charts("GAME","TOP_SELLING_FREE",True,True)["rows"]],
                             [3000,2000,1000])

    def test_fdroid_hits(self):
        import fdroid
        paths = {"/repo/org.test_one_12.apk":{"hits":8},"/repo/org.test_one_13.apk":{"hits":4},
                 "/archive/org.test_one_10.apk":{"hits":3},"/repo/index.jar":{"hits":9}}
        self.assertEqual(fdroid.hits(paths),{"org.test_one":12})

    def test_fdroid_discovery(self):
        import fdroid
        data = {"org.a":dict(added=1000,updated=4000),"org.b":dict(added=3000,updated=3000)}
        for r in data.values():
            r.update(version="1",name=["App"]*2,icon=[""]*2,summary=[""]*2,description=[""]*2,min=21)
        with patch.object(fdroid,"apps",return_value=data):
            self.assertEqual(fdroid.discover("added",True)["rows"][0]["pkg"],"org.b")
            self.assertEqual(fdroid.discover("updated",True)["rows"][0]["pkg"],"org.a")

    def test_fdroid_search_terms(self):
        import fdroid
        data = {"org.demo.app":dict(version="1",name=["F-Droid"]*2,icon=[""]*2,
                summary=["App catalog","Über Apps"],description=[""]*2,min=21)}
        with patch.object(fdroid,"apps",return_value=data):
            for term in ("fdroid","F-Droid","droid uber","über f","org.demo.app"):
                self.assertEqual(fdroid.search(term,True)["total"],1)
            self.assertEqual(fdroid.search("missing",True)["total"],0)
