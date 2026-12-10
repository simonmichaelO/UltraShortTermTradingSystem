"""Export the new standalone fixture notebook without altering D-028, D-030 or v0.8."""

import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

from EA.Tests.OfflineEntryHistory.cases import walkthroughs
from EA.Tests.OfflineExecutionLab.lifecycle import STEP_E6
from EA.Tests.OfflineWorkbench.build_workbench import ROOT, SUITES, render_document

FRONTEND = ROOT / 'Frontend' / 'OfflineEntryHistory'


def html_bytes():
    return render_document((FRONTEND / 'notebook.html').read_text(encoding='utf-8'),
                           (FRONTEND / 'notebook.css').read_text(encoding='utf-8'),
                           (FRONTEND / 'notebook.js').read_text(encoding='utf-8'),
                           dict(cases=walkthroughs(), step_e6=STEP_E6))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--check', action='store_true', help='Run all offline Python suites before export.')
    args = parser.parse_args()
    if args.output.suffix.lower() != '.html' or args.output.exists():
        parser.error('Provide a new .html output path.')
    if args.check:
        for suite in (*SUITES, 'OfflineExecutionLab', 'OfflineEntryHistory'):
            print(f'Checking {suite}...', flush=True)
            subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', f'EA/Tests/{suite}', '-q'],
                           cwd=ROOT, check=True)
    body = html_bytes()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('xb') as handle:
        handle.write(body)
    print(f'Tickframe Late-fill Recovery: {args.output}\nBytes: {len(body):,}\nSHA-256: {sha256(body).hexdigest()}')


if __name__ == '__main__':
    main()
