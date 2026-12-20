"""Regression tests for structure validation through the TLE command line."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = ROOT / "tools" / "tle_validator.py"


class TleValidatorTest(unittest.TestCase):
    def run_validator(self, lines):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "test.tle"
            source.write_text("\n".join(lines) + "\n", encoding="utf-8")
            return subprocess.run([sys.executable, str(VALIDATOR), str(source)], cwd=tmp,
                                  capture_output=True, text=True, timeout=10)


    def test_unreadable_catalogue_has_a_cli_diagnostic(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad_encoding = Path(tmp) / "bad.tle"
            bad_encoding.write_bytes(bytes([255]))
            for source in (Path(tmp), bad_encoding):
                with self.subTest(source=source):
                    result = subprocess.run([sys.executable, str(VALIDATOR), str(source)],
                                            capture_output=True, text=True, timeout=10)
                    self.assertEqual(result.returncode, 1)
                    self.assertIn("Could not read TLE file", result.stdout)
                    self.assertNotIn("Traceback", result.stderr)

    def test_empty_catalogue_does_not_claim_success(self):
        for lines in ([], ["# Cancelled export", "", "  # No records"]):
            with self.subTest(lines=lines):
                result = self.run_validator(lines)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("No TLE records found", result.stdout)
                self.assertNotIn("Validation PASSED", result.stdout)

    def test_requires_both_valid_lines_to_name_the_same_catalogue_entry(self):
        source = (ROOT / "data/constellations/sentinel2.tle").read_text().splitlines()
        first = next(i for i, line in enumerate(source) if line.startswith("1 "))
        original1, original2 = source[first:first + 2]
        # Replace the catalogue field and recompute the checksum independently.
        changed_id = "12345" if original2[2:7] != "12345" else "54321"
        changed_body = original2[:2] + changed_id + original2[7:68]
        checksum = sum(int(c) if c in "0123456789" else int(c == "-")
                       for c in changed_body) % 10
        mixed = changed_body + str(checksum)

        for header in ([], ["SATELLITE NAME"]):
            with self.subTest(header=header):
                valid = self.run_validator([*header, original1, original2])
                self.assertEqual(valid.returncode, 0, valid.stdout + valid.stderr)
                broken = self.run_validator([*header, original1, mixed])
                self.assertEqual(broken.returncode, 1, broken.stdout + broken.stderr)
                self.assertIn("Satellite catalogue IDs differ", broken.stdout)
                self.assertNotIn("checksum mismatch", broken.stdout)


if __name__ == "__main__":
    unittest.main()
