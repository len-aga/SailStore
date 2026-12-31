import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"python"))
import updates as u


class Updates(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(u, "CONFIG", Path(tmp.name)/"updates.json"))
        self.local = [dict(pkg=p, title=p, info="1.9") for p in
                      ("org.one", "org.two", "com.android.settings", u.catalog.HELPER)]
        self.enterContext(patch.object(u.catalog, "local", return_value=dict(error=False, rows=self.local)))
        self.transfer = self.enterContext(patch.object(u, "transfer"))
        self.transfer.resolve.side_effect = lambda _, lang, pkgs: [
            dict(pkg=p, version="1.10", code="99", eligible=True) for p in pkgs]
        self.transfer.state.return_value = dict(stage="ready")
        self.transfer.android_install.return_value = "requested"
        self.transfer.status.return_value = "success"
        u.phase = "idle"

    def test_compare(self):
        for a,b,status in [("1.9","1.10","available"),("2","1.99","current"),
                           ("v1.0","1","current"),("1.0-beta","1","unknown"),
                           ("","","unknown"),("beta","beta","current")]:
            self.assertEqual(u.compare(a,b), status)

    def test_privacy(self):
        self.assertEqual(len(u.scan(False, True)["rows"]), 2)
        self.transfer.resolve.assert_not_called()
        u.exclude("org.two", True)
        self.assertEqual(u.scan(True, True)["count"], 1)
        self.transfer.resolve.assert_called_once_with("--updates", True, ["org.one"])
        self.assertEqual(u.start("", True)["total"], 1)
        self.assertEqual(u.poll(True)["phase"], "launch")
        u.poll(True)
        self.assertEqual(u.poll(True)["completed"], 1)
        u.exclude("org.two", False)
        self.assertEqual(u.scan(True, True)["count"], 2)

    def test_single(self):
        u.scan(True, False)
        u.start("org.two", False)
        self.transfer.start.assert_called_once_with("org.two", False, ("99","1.10"))
        u.poll(True)
        u.poll(True)
        self.assertEqual(u.poll(False)["count"], 1)

    def test_serial(self):
        u.scan(True, True)
        u.start("", True)
        for n in (1, 2):
            self.assertEqual(u.poll(False)["phase"], "download")
            self.assertEqual(u.poll(True)["phase"], "launch")
            self.assertEqual(u.poll(True)["phase"], "confirm")
            result = u.poll(False)
            self.assertEqual(result["completed"], n)
            self.assertEqual(self.transfer.start.call_count, n)
            u.poll(True)
        self.assertEqual(result["phase"], "idle")

    def test_cancel(self):
        u.scan(True, True)
        u.start("", True)
        u.poll(True)
        u.poll(True)
        self.transfer.status.return_value = "cancelled"
        self.assertEqual(u.poll(True)["phase"], "idle")
        self.assertEqual(self.transfer.start.call_count, 1)

    def test_changed(self):
        u.scan(True, True)
        u.start("org.one", True)
        self.local[0]["info"] = "2"
        u.poll(True)
        self.assertEqual(u.poll(True)["failed"], 1)
        self.transfer.android_install.assert_not_called()

    def test_network(self):
        self.transfer.resolve.side_effect = ValueError()
        result = u.scan(True, False)
        self.assertEqual(result["count"], 0)
        self.assertEqual(result["rows"][0]["status"], "network")
