"""The standalone exit report must faithfully show unpriced cases."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from EA.Tests.OfflineExitDelay.build_exit_report import main, report_bytes


class ReportTests(unittest.TestCase):
    def test_report_is_deterministic_and_does_not_label_open_exposure_flat(self):
        content = report_bytes()
        self.assertEqual(content, report_bytes())
        text = content.decode('utf-8')
        self.assertIn('| Eligible quote missing | t=16 → t=18 → t=22 | 5 | −$103.80 |', text)
        self.assertIn('| No eligible quote returns | t=16 → t=18 → — | 9 | **Open; no realized exit** |', text)
        self.assertIn('**$39.60 original loss estimate** and **$55.20 projected margin**', text)
        self.assertIn('no exit fee, realized exit or ending equity mark', text)

    def test_export_never_replaces_existing_report(self):
        with TemporaryDirectory(prefix='tickframe-exit-report-') as scratch:
            path = Path(scratch) / 'existing.md'
            path.write_bytes(b'preserve')
            with patch('sys.argv', ['exit-report', str(path)]), self.assertRaises(FileExistsError):
                main()
            self.assertEqual(path.read_bytes(), b'preserve')


if __name__ == '__main__':
    unittest.main()
