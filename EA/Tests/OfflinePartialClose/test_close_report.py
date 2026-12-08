"""The report preserves open exposure and exactly-once fictional cash accounting."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from EA.Tests.OfflinePartialClose.build_close_report import main, report_bytes


class ReportTests(unittest.TestCase):
    def test_report_reproducibility_and_open_remainder(self):
        body = report_bytes()
        self.assertEqual(body, report_bytes())
        text = body.decode('utf-8')
        self.assertIn('| After restart: last verified snapshot | 0.02 | 0.04 | 0.02 | +$0.32 | $26.45 / $36.85 |', text)
        self.assertIn('| Same deals reported again | 0.04 | 0.02 | 0.00 | −$1.78 | $13.23 / $18.43 |', text)
        self.assertIn('| 502 | 0.02 | −$2.00 | $0.06 | $0.04 | −$2.10 |', text)
        self.assertIn('Paper cash is **$998.16**', text)
        self.assertIn('No floating value or equity mark is inferred.', text)

    def test_export_refuses_existing_path(self):
        with TemporaryDirectory(prefix='tickframe-partial-export-') as tmp:
            path = Path(tmp) / 'report.md'
            path.write_bytes(b'preserve')
            with patch('sys.argv', ['partial-report', str(path)]), self.assertRaises(FileExistsError):
                main()
            self.assertEqual(path.read_bytes(), b'preserve')


if __name__ == '__main__':
    unittest.main()
