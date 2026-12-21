import datetime
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import build  # noqa: E402
import email_gen  # noqa: E402
import normalize_standfirst  # noqa: E402
import validate_issue  # noqa: E402

GOOD = """# Threat Feed — Weekly Brief, 11 December 2026

*A standfirst on one line.*

**1. Example item — CVSS 9.1**

**Action:** Patch it.

**Source:** Example advisory, 10 December 2026.
"""


def write(tmp, name, text):
    p = Path(tmp) / name
    p.write_text(text, encoding="utf-8")
    return p


class Validator(unittest.TestCase):
    def test_good_issue_passes(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(validate_issue.check_file(write(t, "2026-12-11.md", GOOD)), [])

    def test_sample_archive_passes(self):
        for p in sorted((ROOT / "nbtf-archive").glob("*.md")):
            self.assertEqual(validate_issue.check_file(p), [], p.name)

    def test_codename_blocked(self):
        with tempfile.TemporaryDirectory() as t:
            errs = validate_issue.check_file(write(t, "2026-12-11.md", GOOD + "\nDrafted by agent-codename.\n"))
            self.assertTrue(any("FORBIDDEN" in e for e in errs))

    def test_missing_source_blocked(self):
        with tempfile.TemporaryDirectory() as t:
            errs = validate_issue.check_file(write(t, "2026-12-11.md", GOOD.replace("**Source:** Example advisory, 10 December 2026.", "")))
            self.assertTrue(any("Source" in e for e in errs))

    def test_bad_cvss_and_placeholder_and_banned_phrase(self):
        with tempfile.TemporaryDirectory() as t:
            text = GOOD.replace("CVSS 9.1", "CVSS 12.0") + "\n[CVE HERE] A robust fix.\n"
            errs = " ".join(validate_issue.check_file(write(t, "2026-12-11.md", text)))
            self.assertIn("out of range", errs)
            self.assertIn("Bracketed placeholder", errs)
            self.assertIn("robust", errs)

    def test_bad_filename(self):
        with tempfile.TemporaryDirectory() as t:
            errs = validate_issue.check_file(write(t, "sector-retail-2026-12-01.md", GOOD))
            self.assertTrue(errs and "matches no known pattern" in errs[0])


class Normalizer(unittest.TestCase):
    def test_wrapped_standfirst_is_joined(self):
        text = "# T\n\n*First half\nsecond half.*\n\nBody\n"
        self.assertIn("*First half second half.*", normalize_standfirst.normalize(text))

    def test_unclosed_standfirst_left_alone(self):
        text = "# T\n\n*Never closed\nstill open\n\nBody\n"
        self.assertEqual(normalize_standfirst.normalize(text), text)

    def test_idempotent(self):
        self.assertEqual(normalize_standfirst.normalize(GOOD), GOOD)


class StrictAndGate(unittest.TestCase):
    def issues(self):
        return [build.parse_issue(p) for p in sorted((ROOT / "nbtf-archive").glob("*.md"))]

    def test_both_editions_in_window(self):
        weekly, ai, _ = email_gen.pick_this_week(self.issues(), now=datetime.date(2026, 12, 14))
        self.assertIsNotNone(weekly)
        self.assertIsNotNone(ai)

    def test_missing_edition_means_skip(self):
        weekly, ai, _ = email_gen.pick_this_week(self.issues(), now=datetime.date(2026, 12, 25))
        self.assertTrue(weekly is None or ai is None)

    def test_digest_renders(self):
        issues = self.issues()
        weekly, ai, sector = email_gen.pick_this_week(issues, now=datetime.date(2026, 12, 14), window_days=30)
        html = email_gen.render_digest(weekly, ai, sector, site_url="https://example.com", date_disp="11 December 2026")
        self.assertIn("https://example.com/issues/2026-12-11.html", html)
        self.assertNotIn("\u2014", html)

    def test_dry_run_is_default(self):
        os.environ.pop("NBTF_DRY_RUN", None)
        src = (ROOT / "send_weekly.py").read_text(encoding="utf-8")
        self.assertIn('os.environ.get("NBTF_DRY_RUN", "1") != "0"', src)


if __name__ == "__main__":
    unittest.main()
