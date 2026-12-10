"""Export the extended standalone workbench without altering the earlier D-028 deliverable."""

import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

from EA.Tests.OfflineExecutionLab.cases import cases
from EA.Tests.OfflineExecutionLab.lifecycle import STEP_E6
from EA.Tests.OfflineWorkbench.build_workbench import (
    FRONTEND as BASE_FRONTEND, ROOT, SUITES, build_payload, insert_once, render_document,
)

FRONTEND = ROOT / 'Frontend' / 'OfflineExecutionLab'


def html_bytes():
    template = (BASE_FRONTEND / 'workbench.template.html').read_text(encoding='utf-8')
    css = (BASE_FRONTEND / 'workbench.css').read_text(encoding='utf-8') + (FRONTEND / 'execution.css').read_text(encoding='utf-8')
    js = (BASE_FRONTEND / 'workbench.js').read_text(encoding='utf-8') + (FRONTEND / 'execution.js').read_text(encoding='utf-8')
    nav_anchor = '        <button type="button" class="nav-item" data-nav="readiness">'
    nav_button = ('        <button type="button" class="nav-item" data-nav="execution">'
                  '<svg class="icon" aria-hidden="true"><use href="#icon-stack"></use></svg><span>Execution</span></button>\n')
    footer = '        <footer class="workspace-footer">'
    fragment = (FRONTEND / 'execution.fragment.html').read_text(encoding='utf-8')
    template = insert_once(template, nav_anchor, nav_button + nav_anchor)
    template = insert_once(template, footer, fragment + footer)
    template = insert_once(template, '<title>Tickframe — Offline Workbench</title>',
                           '<title>Tickframe — Execution Workbench</title>')
    template = insert_once(template, 'tabindex="-1">Offline Workbench</h1>', 'tabindex="-1">Execution Workbench</h1>')
    template = insert_once(template, 'Replay synthetic markets, follow exposure across a restart, and see what still needs real-world verification.',
                           'Walk through a mock order from reservation to confirmation. Then explore the separate paper replay and recovery fixtures.')
    template = insert_once(template, 'data-go="replay">Explore market replay', 'data-go="execution">Inspect mock execution')
    template = insert_once(template, 'data-go="readiness">View readiness', 'data-go="replay">Explore market replay')
    template = insert_once(template, '03 / DELIVERY STATUS', '04 / DELIVERY STATUS')
    template = insert_once(template, '<li><div><strong>Exposure recovery</strong>',
                           '<li><div><strong>Mock execution</strong><small>6 controlled order cases</small></div>'
                           '<span class="badge badge-success">Tested offline</span></li>\n'
                           '                <li><div><strong>Exposure recovery</strong>')
    template = insert_once(template, '<tr><td><strong>Dashboard foundation</strong>',
                           '<tr><td><strong>Execution · Stage 4</strong></td><td><span class="badge badge-amber">Open</span></td>'
                           '<td>One mock intent at a time, with bounded pricing, partial fills and withdrawal evidence. '
                           'No native adapter, asynchronous reconciliation or management sign-off.</td></tr>\n'
                           '                <tr><td><strong>Dashboard foundation</strong>')
    # The original delivered dashboard retains its historical handoff card; this build reflects the pause.
    card = '          <article class="next-task">'
    if template.count(card) != 1:
        raise RuntimeError('Expected the readiness owner task card.')
    start = template.index(card)
    end = template.index('</article>', start) + len('</article>')
    template = template[:start] + '''          <article class="next-task">
            <div class="next-icon"><svg class="icon" aria-hidden="true"><use href="#icon-lock"></use></svg></div>
            <div><p class="eyebrow">NO OPERATOR ACTION NEEDED</p><h2>Private source backup is on hold.</h2><p>Offline development can continue. Resume the backup only when you ask. There is no Git, Windows, MT5 or broker task for this checkpoint.</p></div>
          </article>''' + template[end:]
    data = build_payload()
    data.update(execution=cases(), execution_step_e6=STEP_E6)
    return render_document(template, css, js, data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--check', action='store_true', help='Run the legacy and execution offline Python suites first.')
    args = parser.parse_args()
    if args.output.suffix.lower() != '.html' or args.output.exists():
        parser.error('Use a new .html output path.')
    if args.check:
        for suite in (*SUITES, 'OfflineExecutionLab'):
            print(f'Checking {suite}...', flush=True)
            subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', f'EA/Tests/{suite}', '-q'],
                           cwd=ROOT, check=True)
    body = html_bytes()
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with args.output.open('xb') as output:
        output.write(body)
    print(f'Tickframe Execution Workbench: {args.output}\nBytes: {len(body):,}\nSHA-256: {sha256(body).hexdigest()}')


if __name__ == '__main__':
    main()
