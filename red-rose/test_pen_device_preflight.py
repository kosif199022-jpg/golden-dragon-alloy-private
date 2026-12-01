import argparse
import unittest
from unittest.mock import patch
from living_pen import device_preflight as d

class DevicePreflightTest(unittest.TestCase):
    @patch("living_pen.device_preflight.bootstrap.report")
    def test_unknown_asks_without_probe(self, report):
        self.assertEqual(d.plan("drawing")["status"], "needs_input")
        report.assert_not_called()

    @patch("living_pen.device_preflight.bootstrap.report")
    def test_yes_without_verified_host_does_not_probe(self, report):
        self.assertEqual(d.plan("video", "yes")["status"], "host_unverified")
        report.assert_not_called()

    @patch("living_pen.device_preflight.bootstrap.report")
    def test_no_is_fallback_even_with_attestation(self, report):
        self.assertEqual(d.plan("video", "no", True)["status"], "fallback")
        report.assert_not_called()

    @patch("living_pen.device_preflight.workforce_catalog.inventory")
    @patch("living_pen.device_preflight.bootstrap.report")
    def test_advanced_inventory_is_not_execution(self, report, inventory):
        report.return_value = {"modules":{"numpy":"missing"}}
        inventory.return_value = {"entries":[{"status":"research-only"},{"status":"bounded-native-adapter","name":"Ruby"}]}
        r = d.plan("video", "yes", True)
        self.assertEqual(r["status"], "inventory_only")
        self.assertFalse(r["installation_performed"])
        self.assertEqual(r["native_candidates"][0]["name"], "Ruby")
        self.assertEqual(len(r["missing_wheel_candidates"]), 1)
        self.assertEqual(report.call_count, 5)

    def test_cli_parses_unknown(self):
        p = argparse.ArgumentParser()
        d.register(p.add_subparsers(dest="action", required=True))
        args = p.parse_args(["device-preflight","--task","video"])
        self.assertEqual(args.connection, "unknown")

    def test_existing_environment_candidate_is_read_only(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "dragon-tools" / "living-pen-lab" / ".venv"
            (root / "Scripts").mkdir(parents=True)
            exe = root / "Scripts" / "python.exe"
            exe.touch()
            self.assertEqual(d.existing_environments(tmp), [])
            (root / "pyvenv.cfg").touch()
            self.assertEqual(d.existing_environments(tmp), [{"interpreter":str(exe), "status":"candidate_not_tested"}])

    def test_japanese_profile_candidates_require_files(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "dragon-tools" / "living-pen-lab" / "runtime-profiles"
            n = root / "nadesiko-3.8.12"
            e = n / "node_modules/nadesiko3/src/cnako3.mjs"
            e.parent.mkdir(parents=True)
            e.touch()
            self.assertEqual(d.existing_native_profiles(tmp), {})
            (n / "package-lock.json").touch()
            self.assertEqual(d.existing_native_profiles(tmp)["nadesiko"]["status"], "candidate_not_tested")
            self.assertNotIn("tonyu", d.existing_native_profiles(tmp))

    @patch("living_pen.device_preflight.existing_native_profiles")
    @patch("living_pen.device_preflight.workforce_catalog.inventory")
    @patch("living_pen.device_preflight.bootstrap.report")
    def test_discovery_uses_explicit_override(self, report, inventory, discover):
        report.return_value = {"modules": {}}
        inventory.return_value = {"entries": []}
        discover.return_value = {"nadesiko": {"directory": "candidate"}, "tonyu": {"directory": "other"}}
        r = d.plan("video", "yes", True, nadesiko_dir="explicit")
        inventory.assert_called_once_with("explicit", "other")
        self.assertEqual(r["effective_native_profiles"]["nadesiko"], "explicit")
        discover.reset_mock()
        d.plan("video", "no")
        discover.assert_not_called()
