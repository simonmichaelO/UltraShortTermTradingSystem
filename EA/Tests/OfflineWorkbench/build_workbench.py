"""Build one self-contained workbench from fixed offline evidence, with no server."""

import argparse
from base64 import b64encode
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

from app.replay.market import INSTRUMENTS, SCENARIOS
from app.replay.model import ReplayInput, TAPE_SECONDS

from EA.Tests.OfflineExitDelay.exit_cases import CASES
from EA.Tests.OfflineShadowReplay.shadow_runner import paper_replay
from EA.Tests.OfflineWorkbench.portfolio_case import CANDIDATE, portfolio_frames

ROOT = Path(__file__).resolve().parents[3]
FRONTEND = ROOT / 'Frontend' / 'OfflineWorkbench'
FONTS = ROOT / 'Frontend' / 'src' / 'assets' / 'fonts'
SEED = 42
START_CENTS = 100_000
DELAYS = (0, 2)
SUITES = ('OfflineSymbolSizing', 'OfflineWeekendEligibility', 'OfflineEntryControl', 'OfflineRecoveryLab',
          'OfflineShadowReplay', 'OfflineExitDelay', 'OfflinePartialClose', 'OfflineWorkbench')


def replay_cases():
    cases = {}
    for symbol, tape, entry, exit_ in product(INSTRUMENTS, SCENARIOS, DELAYS, DELAYS):
        inputs = ReplayInput(instrument=symbol, scenario=tape, seed=SEED, starting_equity_cents=START_CENTS)
        run = paper_replay(inputs, delay_s=entry, exit_delay_s=exit_)
        marks = [None] * TAPE_SECONDS
        for mark in run.marks:
            marks[mark.second] = mark.equity_cents
        open_ = run.open_exposure
        key = f'{symbol}:{tape}:{entry}:{exit_}'
        cases[key] = dict(
            marks=marks, gaps=run.gaps, ending=run.marked_ending_cents, cash=run.cash_cents,
            closed_net=run.closed_net_cents, observed=len(run.marks), drawdown=run.drawdown_bps,
            wins=sum(t.net_cents > 0 for t in run.trades), open_=None if open_ is None else dict(
                steps=open_.steps, side=open_.side, risk=open_.entry_risk_cents, margin=open_.projected_margin_cents,
                trigger=None if open_.exit_observation is None else open_.exit_observation.trigger_quote.second,
            ), trades=[dict(side=t.side, size=t.steps, start=t.entered_second, end=t.closed_second,
                            net=t.net_cents, fee=t.fees_cents, reason=t.exit_reason) for t in run.trades],
            reasons=dict(sorted(Counter(o.outcome for o in run.opportunities if o.outcome != 'paper_fill').items())),
        )
    return cases


def exit_vectors():
    vectors = []
    for case in CASES:
        run = case.run()
        if run.open_exposure is not None:
            obs = run.open_exposure.exit_observation
            priced = net = None
        else:
            trade, = run.trades
            obs, priced, net = trade.exit_observation, trade.closed_second, trade.net_cents
        vectors.append(dict(label=case.label, trigger=obs.trigger_quote.second, eligible=obs.eligible_second,
                            priced=priced, missing=obs.missing_seconds, net=net))
    return vectors


def build_payload():
    return dict(
        seed=SEED, start=START_CENTS, duration=TAPE_SECONDS, cases=replay_cases(),
        symbols=list(INSTRUMENTS), scenarios=[dict(key=k, label=label, note=note)
                                              for k, (label, note) in SCENARIOS.items()],
        portfolio=portfolio_frames(), exits=exit_vectors(),
        candidate=dict(symbol=CANDIDATE.symbol, volume=CANDIDATE.volume_e6, loss=CANDIDATE.loss_cents,
                       margin=CANDIDATE.margin_cents),
    )


def insert_once(template, token, value):
    if template.count(token) != 1:
        raise RuntimeError(f'Expected one slot for {token}.')
    return template.replace(token, value)


def render_document(template, css, js, data):
    """Inline a fixed workbench layout, local assets and escaped fixture data."""
    licences = '\n\n'.join((FONTS / file).read_text(encoding='utf-8') for file in ('inter-OFL.txt', 'spacegrotesk-OFL.txt'))
    if '</style' in css.lower() or '</script' in js.lower() or '-->' in licences:
        raise RuntimeError('An inline asset contains an unexpected closing tag.')
    for token, filename in (('__INTER__', 'inter-latin.woff2'), ('__SPACE__', 'space-grotesk-latin.woff2')):
        css = insert_once(css, token, b64encode((FONTS / filename).read_bytes()).decode('ascii'))
    payload = json.dumps(data, ensure_ascii=True, sort_keys=True, separators=(',', ':'))
    for token, contents in (('__WORKBENCH_CSS__', css), ('__WORKBENCH_FONT_LICENSES__', licences),
                            ('__WORKBENCH_JS__', js), ('__WORKBENCH_DATA__', payload.replace('<', r'\u003c'))):
        template = insert_once(template, token, contents)
    return template.encode('utf-8')


def html_bytes():
    return render_document((FRONTEND / 'workbench.template.html').read_text(encoding='utf-8'),
                           (FRONTEND / 'workbench.css').read_text(encoding='utf-8'),
                           (FRONTEND / 'workbench.js').read_text(encoding='utf-8'), build_payload())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--check', action='store_true', help='Run the offline Python suites before publishing HTML.')
    args = parser.parse_args()
    if args.output.suffix.lower() != '.html':
        parser.error('Use a new .html path.')
    if args.output.exists():
        parser.error('Will not replace an existing report.')
    if args.check:
        for suite in SUITES:
            print(f'Checking {suite}...', flush=True)
            subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', f'EA/Tests/{suite}', '-q'],
                           cwd=ROOT, check=True)
    body = html_bytes()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('xb') as output:
        output.write(body)
    print(f'Tickframe Offline Workbench: {args.output}\nBytes: {len(body):,}\nSHA-256: {sha256(body).hexdigest()}')


if __name__ == '__main__':
    main()
