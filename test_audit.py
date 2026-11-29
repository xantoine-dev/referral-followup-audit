import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def read_csv(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


class ReferralTest(unittest.TestCase):
    def run_audit(self, out, *extra, success=True):
        cmd = [sys.executable, str(ROOT / "audit.py"), "--out", str(out), *extra]
        run = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
        if success:
            self.assertEqual(run.returncode, 0, run.stderr)
        else:
            self.assertNotEqual(run.returncode, 0)
        return run

    def test_exact_rows_and_exceptions(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            self.run_audit(out)
            rows = read_csv(out / "referral_audit.csv")
            self.assertEqual(rows, read_csv(ROOT / "data/expected.csv"))
            self.assertEqual(read_csv(out / "pandas_check.csv"), rows)
            self.assertEqual({r["contact_id"]: r["reason"] for r in read_csv(out / "exceptions.csv")},
                             {"c07": "before referral", "c08": "unknown referral", "c09": "after cutoff"})

    def test_changed_window_and_empty_cohort(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            self.run_audit(out, "--window", "14")
            rows = read_csv(out / "referral_audit.csv")
            self.assertEqual([r["referral_id"] for r in rows if r["outcome"] == "on time"], ["A", "E"])
            self.run_audit(out, "--cutoff", "2025-04-29")
            self.assertIn("No eligible referrals", (out / "decision.md").read_text())

    def test_replayed_event_and_conflicting_event(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            path = out / "contacts.csv"
            records = (ROOT / "data/contacts.csv").read_text()
            path.write_text(records + "c01,A,2025-05-03,reached\n")
            self.run_audit(out, "--contacts", str(path))
            self.assertEqual(read_csv(out / "referral_audit.csv"), read_csv(ROOT / "data/expected.csv"))
            path.write_text(records + "c01,B,2025-05-04,reached\n")
            error = self.run_audit(out, "--contacts", str(path), success=False)
            self.assertIn("conflicting contact_id", error.stderr)

    def test_empty_contact_export_and_empty_cohort(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            contacts = out / "contacts.csv"
            contacts.write_text("contact_id,referral_id,contact_on,disposition\n")
            self.run_audit(out, "--contacts", str(contacts))
            self.assertIn("0 of 4", (out / "decision.md").read_text())
            referrals = out / "referrals.csv"
            referrals.write_text("referral_id,referred_on\n")
            self.run_audit(out, "--contacts", str(contacts), "--referrals", str(referrals))
            self.assertEqual(read_csv(out / "referral_audit.csv"), [])
            self.assertIn("No eligible referrals", (out / "decision.md").read_text())

    def test_misaligned_row_is_not_silently_shifted(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            referrals = out / "referrals.csv"
            referrals.write_text("referral_id,referred_on\nEXTRA,A,2025-05-01\n")
            result = self.run_audit(out, "--referrals", str(referrals), success=False)
            self.assertIn("field count", result.stderr)
            self.assertFalse((out / "decision.md").exists())


if __name__ == "__main__":
    unittest.main()
