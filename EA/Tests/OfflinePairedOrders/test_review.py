"""Verify an independent, deterministic and view-only account review export."""

from contextlib import redirect_stderr
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from EA.Tests.OfflineEntryHistory.build_notebook import html_bytes as earlier
from EA.Tests.OfflinePairedOrders.build_review import html_bytes, main


class ReviewChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.body = html_bytes()
        cls.text = cls.body.decode('utf-8')
        cls.data = json.loads(cls.text.split('<script type="application/json" id="pair-data">', 1)[1].split('</script>', 1)[0])

    def test_deterministic_and_self_contained_with_no_send_path(self):
        self.assertEqual(self.body, html_bytes())
        self.assertIn("connect-src 'none'", self.text)
        self.assertNotIn('__WORKBENCH_', self.text)
        self.assertNotIn('<script src=', self.text)
        self.assertIn('No order path.', self.text)

    def test_exposes_separate_reserves_caps_and_same_day_lock(self):
        cases = self.data['cases']
        self.assertEqual([c['key'] for c in cases], ['pair', 'recall', 'day'])
        self.assertEqual(sum(len(c['frames']) for c in cases), 21)
        split = cases[0]['frames'][4]['review']
        self.assertEqual([o['quantity']['reserved_steps'] for o in split['orders']], [0, 4])
        self.assertEqual(split['report']['projected']['margin'], 7184)
        both = cases[0]['frames'][-1]['review']
        self.assertEqual(both['report']['caps'], both['report']['projected'])
        self.assertEqual(both['fees_cents'], 9)
        recall = cases[1]['frames'][-1]['review']
        self.assertEqual([o['quantity']['reserved_steps'] for o in recall['orders']], [3, 0])
        self.assertEqual(cases[2]['frames'][-1]['review']['gates'], ['daily_drawdown'])

    def test_late_fill_notebook_output_unchanged(self):
        self.assertEqual(sha256(earlier()).hexdigest(), '63c8bc20b61ac4e311663bfa53ed43d187a59ea990d4e33bca9cf0f3698f06e7')

    def test_existing_output_never_overwritten(self):
        with TemporaryDirectory(prefix='tickframe-pair-export-') as tmp:
            path = Path(tmp) / 'existing.html'
            path.write_bytes(b'keep')
            with patch('sys.argv', ['build-review', str(path)]), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                main()
            self.assertEqual(path.read_bytes(), b'keep')


if __name__ == '__main__':
    unittest.main()
