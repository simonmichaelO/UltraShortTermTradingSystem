"""Reproducible offline export, with no re-simulation in the browser."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from EA.Tests.OfflineRecoveryLab.build_recovery_lab import build_frames, html_bytes, main


class WalkthroughTests(unittest.TestCase):
    def test_walkthrough_gates_match_the_fixture_trace(self):
        trace = build_frames()
        self.assertEqual(len(trace), 13)
        self.assertEqual([r["intent_id"] for r in trace[2]["reservations"]], [41, 42])
        self.assertEqual(trace[2]["reserved"], (143, 590))
        self.assertEqual(trace[4]["accounted"], (0, 0))
        self.assertEqual(trace[6]["accounted"], (48, 220))
        self.assertEqual(trace[6]["tracked"], (113, 470))
        self.assertEqual(trace[7]["phase"], "reconcile_pending")
        self.assertEqual(trace[9]["code"], "arm_blocked_daily_drawdown")
        self.assertEqual(trace[10]["phase"], "reconcile_pending")
        self.assertEqual(trace[11]["phase"], "off_confirmed")
        self.assertEqual(trace[12]["phase"], "simulated_auto")
        self.assertEqual(trace[12]["paper_cents"], 1032)

    def test_reproducible_standalone_html_contains_the_generated_frames(self):
        contents = html_bytes()
        self.assertEqual(contents, html_bytes())
        doc = contents.decode("utf-8")
        data = doc.split('<script id="fixture-data" type="application/json">', 1)[1].split('</script>', 1)[0]
        self.assertEqual(json.loads(data), json.loads(json.dumps(build_frames())))
        self.assertIn("connect-src 'none'", doc)
        self.assertNotRegex(doc, r'(?i)<(?:script|iframe|img)[^>]+\bsrc=|<link\b|\bfetch\s*\(')

    def test_export_refuses_to_overwrite_any_file(self):
        with TemporaryDirectory(prefix="tickframe-recovery-export-") as scratch:
            path = Path(scratch) / "existing.html"
            path.write_bytes(b"existing")
            with patch("sys.argv", ["offline-recovery-export", str(path)]), self.assertRaises(FileExistsError):
                main()
            self.assertEqual(path.read_bytes(), b"existing")


if __name__ == "__main__":
    unittest.main()
