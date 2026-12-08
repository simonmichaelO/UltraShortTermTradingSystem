"""Tests for the standalone report; it is never a control surface."""

from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from EA.Tests.OfflineShadowReplay.build_shadow_report import html_bytes, main


class Report(unittest.TestCase):
    def test_report_reproducible_and_no_external_assets_or_connections(self):
        a = html_bytes()
        self.assertEqual(a, html_bytes())
        text = a.decode('utf-8')
        self.assertIn("connect-src 'none'", text)
        self.assertNotRegex(text, r'(?i)<(?:link|script|iframe|img)[^>]+\b(?:src|href)=|\bfetch\s*\(')
        self.assertEqual(text.count('role="tabpanel"'), 5)
        self.assertEqual(len(re.findall(r'<button\b[^>]*\baria-selected="true"', text)), 1)

    def test_gap_band_is_a_real_break_in_the_paper_equity_line(self):
        page = html_bytes().decode('utf-8')
        gap = page.split('id="gap" aria-labelledby', 1)[1].split('id="wide" aria-labelledby', 1)[0]
        self.assertEqual(gap.count('class="equity-segment"'), 2)
        self.assertEqual(gap.count('class="gap-band"'), 1)
        self.assertIn('337 / 360', gap)
        self.assertIn('<td>01:44</td><td>Expired on missing quote</td>', gap)

    def test_renderer_never_overwrites_a_file(self):
        with TemporaryDirectory(prefix='tickframe-shadow-report-') as scratch:
            path = Path(scratch) / 'report.html'
            path.write_bytes(b'keep')
            with patch('sys.argv', ['shadow-report', str(path)]), self.assertRaises(FileExistsError):
                main()
            self.assertEqual(path.read_bytes(), b'keep')


if __name__ == '__main__':
    unittest.main()
