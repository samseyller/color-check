import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import color_diff as colors


class ColorTests(unittest.TestCase):
    def run_cli(self, *args, expected=0):
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "color_diff.py"), *args],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, expected, result)
        self.assertNotIn("Traceback", result.stderr)
        return result.stdout

    def test_reference_values(self):
        self.assertAlmostEqual(colors.distance("#ffffff", "#000000"), 100, places=4)
        self.assertEqual(colors.contrast("#000000", "#ffffff"), 21)
        self.assertEqual(colors.contrast("#123456", "#123456"), 1)
        self.assertAlmostEqual(colors.contrast("#ff0000", "#ffffff"), 3.99848, places=4)
        for kind, expected in zip(("protan", "deutan", "tritan"), (0.152286, 0.367322, 1)):
            self.assertAlmostEqual(colors.simulate([1, 0, 0], kind)[0], expected)

    def test_pairs_and_simulations(self):
        values = json.loads(self.run_cli("--json", "a=#060", "b=#e00", "c=#060", expected=1))
        self.assertEqual(len(values["pairs"]), 3)
        same, different, _ = values["pairs"]
        self.assertEqual(same["flagged"], ["normal", "protan", "deutan", "tritan"])
        self.assertEqual(different["flagged"], ["protan"])
        self.assertEqual(different["protan"], 1.1)
        self.assertEqual(values["contrast"], [])

    def test_example_fix(self):
        result = json.loads(self.run_cli("--json", "--text", "--bg", "#fff", "#0f766e", "#b45309"))
        self.assertEqual(result["pairs"][0]["protan"], 11.2)
        self.assertEqual([item["ratio"] for item in result["contrast"]], [5.47, 5.02])

    def test_contrast_modes(self):
        for mode in [(), ("--large-text",)]:
            self.assertIn("4.48:1 ok", self.run_cli(*mode, "--bg", "#FFF", "#777"))
        self.assertIn("below 4.5", self.run_cli("--text", "--bg", "fff", "label=777", expected=1))
        self.assertIn("4.54:1 ok", self.run_cli("--text", "--bg", "fff", "767676"))

    def test_non_ascii_name_with_legacy_output_encoding(self):
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "color_diff.py"), "準備=#0f766e", "b=#b45309"],
                                capture_output=True, env={**os.environ, "PYTHONIOENCODING": "cp1252"})
        self.assertEqual(result.returncode, 0, result)
        self.assertIn("準備 / b", result.stdout.decode("utf-8"))

    def test_invalid_input(self):
        for args in [("##fff", "#ccc"), ("ffffff80", "#000"), ("#777",),
                     ("--text", "--large-text", "--bg", "#fff", "#777"),
                     ("--text", "#fff", "#000"), ("#zzzzzz", "#000")]:
            with self.subTest(args=args):
                self.run_cli(*args, expected=2)
