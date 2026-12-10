"""Verify the packaged stop evidence and preserve the preceding standalone export."""

from contextlib import redirect_stderr
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from EA.Tests.OfflinePositionContinuity.build_review import html_bytes as position_html
from EA.Tests.OfflineStopRecovery.build_review import html_bytes, main


class ViewChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.body = html_bytes()
        cls.text = cls.body.decode('utf-8')
        cls.data = json.loads(cls.text.split('<script type="application/json" id="stop-data">', 1)[1].split('</script>', 1)[0])

    def test_reproducible_file_has_no_executable_order_path_or_network(self):
        self.assertEqual(self.body, html_bytes())
        self.assertIn("connect-src 'none'", self.text)
        self.assertNotIn('__WORKBENCH_', self.text)
        self.assertNotIn('<script src=', self.text)
        self.assertIn('No stop amendment, entry or exit can be sent.', self.text)

    def test_snapshot_distinguishes_pending_and_historical_from_current_stop(self):
        main, wider, gap = (c['frames'] for c in self.data['cases'])
        self.assertEqual(list(map(len, (main, wider, gap))), [10, 4, 4])
        v = main[6]['view']
        self.assertEqual((v['pending']['target_stop'], v['last_confirmed'], v['current_stop']), (108064, 108074, None))
        self.assertEqual(main[-1]['view']['risk'][0]['loss_cents'], 0)
        self.assertEqual(wider[2]['view']['risk'][0]['loss_cents'], 120)
        self.assertEqual(gap[-1]['view']['status'], 'blocked')

    def test_earlier_codec_extraction_leaves_prior_position_review_exact(self):
        self.assertEqual(sha256(position_html()).hexdigest(), '5c02e8f13786a0137f6a955fc39304f7e39d854121d047cb90c61257b9adce52')

    def test_refuse_existing_file(self):
        with TemporaryDirectory(prefix='tickframe-stop-view-') as tmp:
            file = Path(tmp) / 'existing.html'
            file.write_bytes(b'old')
            with patch('sys.argv', ['stop-review', str(file)]), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                main()
            self.assertEqual(file.read_bytes(), b'old')


if __name__ == '__main__':
    unittest.main()
