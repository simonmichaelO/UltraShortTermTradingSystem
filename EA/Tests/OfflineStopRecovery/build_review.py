"""Export deterministic, standalone stop-recovery evidence with no server or order path."""

import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

from EA.Tests.OfflineStopRecovery.cases import payload
from EA.Tests.OfflineWorkbench.build_workbench import ROOT, SUITES, render_document

FRONTEND = ROOT / 'Frontend' / 'OfflineStopRecovery'
BASE_CSS = ROOT / 'Frontend' / 'OfflineEntryHistory' / 'notebook.css'


def html_bytes():
    return render_document((FRONTEND / 'recovery.html').read_text(encoding='utf-8'),
                           BASE_CSS.read_text(encoding='utf-8') + (FRONTEND / 'recovery.css').read_text(encoding='utf-8'),
                           (FRONTEND / 'recovery.js').read_text(encoding='utf-8'), payload())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('--check', action='store_true', help='Check this review\'s offline Python suites before export.')
    args = p.parse_args()
    if args.output.suffix.lower() != '.html' or args.output.exists():
        p.error('Provide a new .html output path.')
    if args.check:
        suites = (*SUITES, 'OfflineExecutionLab', 'OfflineEntryHistory', 'OfflinePairedOrders',
                  'OfflinePositionContinuity', 'OfflineStopRecovery')
        for suite in suites:
            print(f'Checking {suite}...', flush=True)
            subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', f'EA/Tests/{suite}', '-q'], cwd=ROOT, check=True)
        print(f'Checked {len(suites)} offline suites.', flush=True)
    result = html_bytes()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('xb') as handle:
        handle.write(result)
    print(f'Tickframe Stop Recovery: {args.output}\nBytes: {len(result):,}\nSHA-256: {sha256(result).hexdigest()}')


if __name__ == '__main__':
    main()
