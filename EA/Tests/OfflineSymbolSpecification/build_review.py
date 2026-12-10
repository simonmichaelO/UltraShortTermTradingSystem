"""Build a standalone symbol-specification evidence view with no server, network or order path."""

import argparse
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys

from EA.Tests.OfflineSymbolSpecification.cases import payload
from EA.Tests.OfflineWorkbench.build_workbench import ROOT, render_document

FRONTEND = ROOT / 'Frontend' / 'OfflineSymbolSpecification'
BASE_CSS = ROOT / 'Frontend' / 'OfflineEntryHistory' / 'notebook.css'
TESTS = ROOT / 'EA' / 'Tests'


def offline_suites() -> tuple[str, ...]:
    """Every offline suite that really carries unittest cases, in a stable order."""
    return tuple(sorted(path.name for path in TESTS.iterdir()
                        if path.is_dir() and any(path.glob('test_*.py'))))


def html_bytes():
    return render_document((FRONTEND / 'specification.html').read_text(encoding='utf-8'),
                           BASE_CSS.read_text(encoding='utf-8') + (FRONTEND / 'specification.css').read_text(encoding='utf-8'),
                           (FRONTEND / 'specification.js').read_text(encoding='utf-8'), payload())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--check', action='store_true', help='Run the offline Python suites before export.')
    args = parser.parse_args()
    if args.output.suffix.lower() != '.html' or args.output.exists():
        parser.error('Provide a new .html path; existing files are never replaced.')
    if args.check:
        suites = offline_suites()
        for suite in suites:
            print(f'Checking {suite}...', flush=True)
            subprocess.run([sys.executable, '-B', '-m', 'unittest', 'discover', '-s', f'EA/Tests/{suite}', '-q'],
                           cwd=ROOT, check=True, env={**os.environ, 'PYTHONPATH': 'Backend'})
        print(f'Checked {len(suites)} offline suites.', flush=True)
    body = html_bytes()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('xb') as output:
        output.write(body)
    print(f'Tickframe Offline Symbol Specification: {args.output}\nBytes: {len(body):,}\nSHA-256: {sha256(body).hexdigest()}')


if __name__ == '__main__':
    main()
