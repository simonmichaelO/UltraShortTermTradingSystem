"""Verify the added view without changing any previously delivered artifact."""

from contextlib import redirect_stderr
from hashlib import sha256
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from EA.Tests.OfflineExecutionLab.build_execution_workbench import html_bytes, main
from EA.Tests.OfflineWorkbench.build_workbench import html_bytes as earlier_bytes


class ExportChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.body = html_bytes()
        cls.text = cls.body.decode('utf-8')
        text = cls.text.split('<script type="application/json" id="workbench-data">', 1)[1].split('</script>', 1)[0]
        cls.data = json.loads(text)

    def test_extra_view_is_reproducible_and_network_disabled(self):
        self.assertEqual(self.body, html_bytes())
        self.assertIn('data-view="execution"', self.text)
        self.assertIn("connect-src 'none'", self.text)
        self.assertIn('Private source backup is on hold.', self.text)
        self.assertIn('data-go="execution">Inspect mock execution', self.text)
        self.assertNotIn('Change repository visibility', self.text)
        self.assertNotIn('<script src=', self.text)
        self.assertNotIn('__WORKBENCH_', self.text)

    def test_preserves_market_scenarios_and_exact_evidence_of_six_new_traces(self):
        self.assertEqual(len(self.data['cases']), 128)
        self.assertEqual(self.data['execution_step_e6'], 10_000)
        execution = self.data['execution']
        self.assertEqual(len(execution), 6)
        self.assertEqual(sum(len(case['events']) for case in execution), 34)
        rows = {c['key']: c['events'] for c in execution}
        self.assertEqual(rows['cancel'][-1]['state']['known_filled_steps'], 1)
        self.assertEqual(rows['cancel'][-1]['state']['withdrawn_steps'], 3)
        self.assertEqual(rows['cancel'][-1]['state']['held_loss_cents'], 46)
        self.assertTrue(rows['protection'][-1]['state']['proof_needed'])
        self.assertFalse(rows['gap'][-1]['deals'])

    def test_prior_d028_build_is_byte_for_byte_unchanged(self):
        self.assertEqual(sha256(earlier_bytes()).hexdigest(),
                         'ce0e6a221f7c5e2411167cd22d45bceb9db0425496a12a19277a58a5b782ec5f')

    def test_publish_requires_a_new_path(self):
        with TemporaryDirectory(prefix='tickframe-exec-report-') as tmp:
            output = Path(tmp) / 'report.html'
            output.write_text('keep')
            with patch('sys.argv', ['execution-workbench', str(output)]), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main()
            self.assertEqual(output.read_text(), 'keep')


if __name__ == '__main__':
    unittest.main()
