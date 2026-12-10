"""Fixed export snapshots and round-trip checks for the read-only continuity view."""

from contextlib import redirect_stderr
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from EA.Tests.OfflinePairedOrders.build_review import html_bytes as paired_html
from EA.Tests.OfflinePositionContinuity.build_review import html_bytes, main


class ReviewChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.body = html_bytes()
        cls.text = cls.body.decode('utf-8')
        cls.data = json.loads(cls.text.split('<script type="application/json" id="continuity-data">', 1)[1].split('</script>', 1)[0])

    def test_standalone_deterministic_output(self):
        self.assertEqual(self.body, html_bytes())
        self.assertIn("connect-src 'none'", self.text)
        self.assertNotIn('__WORKBENCH_', self.text)
        self.assertNotIn('<script src=', self.text)
        self.assertIn('No close or entry can be sent.', self.text)

    def test_payload_keeps_distinct_exit_and_entry_facts(self):
        cases = self.data['cases']
        self.assertEqual(sum(len(c['frames']) for c in cases), 18)
        after_restart = cases[0]['frames'][6]['view']
        self.assertEqual((after_restart['tickets'][0]['open_e6'], after_restart['tickets'][1]['reserved_e6']), (30_000, 40_000))
        final = cases[0]['frames'][-1]['view']
        self.assertEqual((final['cash_cents'], final['realized_cents']), (7980, -8))
        self.assertEqual([d['deal_id'] for d in final['exit_deals']], [961, 962])
        self.assertIn('residual_protection_unconfirmed', cases[1]['frames'][2]['view']['gates'])

    def test_shared_row_codec_did_not_change_paired_order_deliverable(self):
        self.assertEqual(sha256(paired_html()).hexdigest(), 'd0afdef4b61433a4dd706afaaf6df77bd57869d21b86bcb194a2c4e03354ab44')

    def test_export_refuses_existing_file(self):
        with TemporaryDirectory(prefix='tickframe-continuity-output-') as tmp:
            path = Path(tmp) / 'review.html'
            path.write_bytes(b'prior')
            with patch('sys.argv', ['continuity', str(path)]), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                main()
            self.assertEqual(path.read_bytes(), b'prior')


if __name__ == '__main__':
    unittest.main()
