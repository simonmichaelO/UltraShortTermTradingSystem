"""Check deterministic, isolated notebook exports and the earlier workbench bytes."""

from contextlib import redirect_stderr
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from EA.Tests.OfflineEntryHistory.build_notebook import html_bytes, main
from EA.Tests.OfflineExecutionLab.build_execution_workbench import html_bytes as previous_bytes


class NotebookChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = html_bytes().decode('utf-8')
        cls.data = json.loads(cls.html.split('<script type="application/json" id="notebook-data">', 1)[1].split('</script>', 1)[0])

    def test_export_is_exact_reproducible_and_uses_only_embedded_assets(self):
        self.assertEqual(self.html.encode('utf-8'), html_bytes())
        self.assertIn("connect-src 'none'", self.html)
        self.assertNotIn('<script src=', self.html)
        self.assertNotIn('__WORKBENCH_', self.html)
        self.assertIn('No order path.', self.html)
        self.assertEqual(self.data['step_e6'], 10_000)

    def test_export_preserves_execution_arrival_protection_and_reopening(self):
        cases = self.data['cases']
        self.assertEqual([c['key'] for c in cases], ['late', 'gap', 'dispute'])
        self.assertEqual(sum(len(c['frames']) for c in cases), 26)
        frames = cases[0]['frames']
        s = next(f for f in frames if f['code'] == 'deal_booked_once')
        self.assertEqual(s['ledger']['at_s'], 8)
        self.assertEqual(s['evidence'], ['deal', 'executed_s', 2])
        self.assertEqual(s['legs'][0]['first_seen_s'], 7)
        self.assertEqual(frames[-1]['ledger']['withdrawn_steps'], 3)
        self.assertFalse(frames[-1]['ledger']['fresh_history'])
        self.assertEqual(cases[2]['frames'][-1]['ledger']['reserved_steps'], 4)

    def test_previous_execution_workbench_bytes_are_unchanged(self):
        self.assertEqual(sha256(previous_bytes()).hexdigest(),
                         'c67ced6491e5d9c0780ee3c441614cc4cf3363d24810ee13aef9762b5a65f5ff')

    def test_existing_output_is_not_replaced(self):
        with TemporaryDirectory(prefix='tickframe-history-export-') as scratch:
            target = Path(scratch) / 'existing.html'
            target.write_bytes(b'keep')
            with patch('sys.argv', ['build-notebook', str(target)]), redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                main()
            self.assertEqual(target.read_bytes(), b'keep')


if __name__ == '__main__':
    unittest.main()
