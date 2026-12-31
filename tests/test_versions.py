from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from io import BytesIO

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"python"))
import catalog
import manifest
import transfer


class Versions(unittest.TestCase):
    def test_minimum_sdk(self):
        self.assertEqual(manifest.minimum_sdk(ROOT/"assets/removal.apk"), 26)
        self.assertEqual(manifest.minimum_sdk(ROOT/"README.md"), 0)

    def test_manifest(self):
        self.assertEqual(manifest.identity(ROOT/"assets/removal.apk"), (catalog.HELPER, "3", "0.3"))

    def test_invalid(self):
        for code in ("", "1.5", "-1", "0", "2147483648", "0001"):
            self.assertFalse(transfer.specific("org.example", True, code))

    def test_history(self):
        data = b'{"versions":[{"versionCode":1},{"versionCode":3,"date":"2026-10-23T12:00Z"},{"versionCode":1}]}'
        with patch.object(catalog, "urlopen", return_value=BytesIO(data)) as get:
            result = catalog.versions("org.example")
            self.assertTrue(get.call_args.args[0].get_header("User-agent").startswith("SailStore/"))
            self.assertEqual([r["code"] for r in result["rows"]], ["3","1"])
            self.assertEqual(result["rows"][0]["date"], "2026-10-23")

    def test_unavailable(self):
        with patch.object(catalog, "urlopen", side_effect=OSError()):
            self.assertTrue(catalog.versions("org.example")["error"])
