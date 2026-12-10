"""Export a standalone read-only entry-to-close continuity review from the fixture."""

import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

from EA.Tests.OfflineExecutionLab.lifecycle import STEP_E6
from EA.Tests.OfflinePositionContinuity.cases import payload
from EA.Tests.OfflineWorkbench.build_workbench import ROOT, SUITES, render_document
from EA.Tests.OfflineWorkbench.portfolio_case import MAX_SLOTS

DIRECTORY = ROOT / 'Frontend' / 'OfflinePositionContinuity'
BASE = ROOT / 'Frontend' / 'OfflineEntryHistory' / 'notebook.css'


def html_bytes():
    return render_document((DIRECTORY / 'continuity.html').read_text(encoding='utf-8'),
                           BASE.read_text(encoding='utf-8') + (DIRECTORY / 'continuity.css').read_text(encoding='utf-8'),
                           (DIRECTORY / 'continuity.js').read_text(encoding='utf-8'),
                           dict(payload(), step_e6=STEP_E6, max_slots=MAX_SLOTS))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--check', action='store_true', help='Run this review\'s offline Python suites before export.')
    args = parser.parse_args()
    if args.output.suffix.lower() != '.html' or args.output.exists():
        parser.error('Provide a new .html output path.')
    if args.check:
        suites = (*SUITES, 'OfflineExecutionLab', 'OfflineEntryHistory', 'OfflinePairedOrders',
                  'OfflinePositionContinuity')
        for suite in suites:
            print(f'Checking {suite}...', flush=True)
            subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', f'EA/Tests/{suite}', '-q'], cwd=ROOT, check=True)
        print(f'Checked {len(suites)} offline suites.', flush=True)
    result = html_bytes()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('xb') as handle:
        handle.write(result)
    print(f'Tickframe Position Continuity: {args.output}\nBytes: {len(result):,}\nSHA-256: {sha256(result).hexdigest()}')


if __name__ == '__main__':
    main()
