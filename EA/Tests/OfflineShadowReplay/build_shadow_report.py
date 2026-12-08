"""Generate a standalone, read-only paper replay report from fixed synthetic cases."""

import argparse
from dataclasses import dataclass
from hashlib import sha256
from html import escape
from itertools import groupby
from pathlib import Path

from app.replay.model import ReplayInput

from EA.Tests.OfflineShadowReplay.shadow_audit import align
from EA.Tests.OfflineShadowReplay.shadow_control import control_tape
from EA.Tests.OfflineShadowReplay.shadow_runner import RULE, paper_replay

ROOT = Path(__file__).resolve().parents[3]
TEMPLATE = ROOT / 'Frontend' / 'OfflineShadowReplay' / 'paper_replay.template.html'


@dataclass(frozen=True, slots=True)
class Case:
    key: str
    short: str
    title: str
    tape: str
    seed: int
    delay: int
    note: str


CASES = (
    Case('mixed-now', 'Mixed · 0s', 'Mixed session, no entry delay', 'baseline', 42, 0,
         'The original rule and cost model reproduce the v0.8 closed-trade ledger on this tape.'),
    Case('mixed-delay', 'Mixed · 2s', 'Same tape, two-second entry delay', 'baseline', 42, 2,
         'Compare with Mixed · 0s: the seed, quote path, control trace and rule are identical. A later entry can change size, exit time and the next available opportunity.'),
    Case('gap', 'Feed gap · 4s', 'Missing quote at the planned entry', 'feed_gap', 10, 4,
         'The estimate from 01:40 expires at 01:44. The tape has no quotes for 23 seconds. No fill is moved to the first returning quote.'),
    Case('wide', 'Wide spreads', 'Wide spread vetoes the estimates', 'wide_spread', 42, 2,
         'The signal rule still reports opportunities, but all 32 are refused by the paper spread check. Zero fills is a result, not missing data.'),
    Case('shocks', 'Price shocks', 'Stress tape with adverse moves', 'volatile', 42, 2,
         'The same rule can lose after costs. This stress example does not measure slippage or profitability on a broker.'),
)
DEFAULT = 'mixed-delay'
CONTEXT = {
    'manual_off': ('Manual Off', 'off'),
    'control_clear': ('Auto, fixture only', 'clear'),
    'reconciliation_pending': ('Recovery pending', 'recovery'),
    'fresh_arm_required': ('Fresh arm required', 'await'),
    'daily_drawdown': ('Daily drawdown lock', 'lock'),
}
OUTCOMES = {
    'paper_fill': 'Paper fill', 'paper_busy': 'Paper slot occupied', 'gap_before_fill': 'Expired on missing quote',
    'wide_spread': 'Spread veto', 'stop_crossed_before_fill': 'Invalidated before fill', 'outside_entry_window': 'Too late for this tape',
    'entry_budget': 'Below model budget', 'margin_cap': 'Margin veto', 'single_risk': 'Per-position risk veto',
}
EXITS = {'time_limit': 'Time limit', 'stop': 'Stop', 'end_of_tape': 'Tape end', 'objective': 'Objective'}


def half_usd(halves, signed=False):
    dollars, mills = divmod(abs(halves) * 5, 1000)
    change = '−' if halves < 0 else '+' if signed and halves > 0 else ''
    dec = f'{mills:03d}' if mills % 10 else f'{mills // 10:02d}'
    return f'{change}${dollars:,}.{dec}'


def usd(cents, signed=False):
    return 'Unavailable' if cents is None else half_usd(2 * cents, signed)


def clock(second):
    return f'{second // 60:02d}:{second % 60:02d}'


def chart(run, controls, key):
    lo = min([run.starting_cents, *(m.equity_cents for m in run.marks)])
    hi = max([run.starting_cents, *(m.equity_cents for m in run.marks)])
    step = max(100, ((hi - lo + 399) // 400) * 100)
    lo, hi = lo // step * step - step, (hi + step - 1) // step * step + step
    parts = [f'<svg id="chart-{key}" class="plot" viewBox="0 0 700 230" role="img" '
             f'aria-label="Virtual paper equity for {escape(run.symbol)}. {len(run.marks)} observed seconds; dashed areas have no marks.">',
             f'<defs><pattern id="gap-{key}" width="8" height="8" patternUnits="userSpaceOnUse">'
             '<path d="M-1 1L1 -1 M0 8L8 0 M7 9L9 7" stroke="#ccac73" stroke-width="1" opacity=".65"/>'
             '</pattern></defs>']

    def x(s):
        return 78 + s / run.duration * 608

    def y(n):
        return 20 + (hi - n) / (hi - lo) * 148

    for i in range(5):
        value = lo + (hi - lo) * i // 4
        yy = y(value)
        parts.append(f'<text x="66" y="{yy + 4:.1f}" text-anchor="end">{usd(value)}</text>'
                     f'<line x1="78" x2="686" y1="{yy:.1f}" y2="{yy:.1f}" stroke="#d9e6df"/>')
    for start, end in run.gaps:
        parts.append(f'<rect class="gap-band" x="{x(start):.1f}" y="20" width="{x(end) - x(start):.1f}" '
                     f'height="148" fill="url(#gap-{key})"/>')
    for _, contiguous in groupby(enumerate(run.marks), key=lambda item: item[1].second - item[0]):
        dots = [(x(m.second), y(m.equity_cents)) for _, m in contiguous]
        if len(dots) == 1:
            parts.append(f'<circle cx="{dots[0][0]:.1f}" cy="{dots[0][1]:.1f}" r="3" fill="#13674e"/>')
        else:
            points = ' '.join(f'{a:.2f},{b:.2f}' for a, b in dots)
            parts.append(f'<polyline class="equity-segment" points="{points}" fill="none" '
                         'stroke="#13674e" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"/>')
    for reason, group in groupby(controls, key=lambda m: m.reason):
        states = tuple(group)
        first, end = states[0].second, states[-1].second + 1
        label, style = CONTEXT[reason]
        parts.append(f'<rect class="lane {style}" x="{x(first):.2f}" y="180" width="{x(end) - x(first):.2f}" height="12">'
                     f'<title>{label}: {clock(first)} to {clock(end)}</title></rect>')
    for i in range(4):
        stamp = run.duration * i // 3
        anchor = 'start' if i == 0 else 'end' if i == 3 else 'middle'
        parts.append(f'<text x="{x(stamp):.1f}" y="214" text-anchor="{anchor}">{clock(stamp)}</text>')
    return ''.join(parts) + '</svg>'


def metric(label, value, detail, style=''):
    return f'<div class="card metric {style}"><dt>{label}</dt><dd>{value}</dd><p>{detail}</p></div>'


def table(title, headings, body, empty):
    if not body:
        return f'<p class="nada">{empty}</p>'
    header = ''.join(f'<th scope="col">{h}</th>' for h in headings)
    return (f'<div class="table-scroll" tabindex="0" role="region" aria-label="{title}">'
            f'<table aria-label="{title}"><thead><tr>{header}</tr></thead><tbody>{"".join(body)}</tbody></table></div>')


def row(cells):
    return '<tr>' + ''.join(f'<td>{cell}</td>' for cell in cells) + '</tr>'


def view(case, controls):
    run = paper_replay(ReplayInput(scenario=case.tape, seed=case.seed), delay_s=case.delay)
    events = align(run, controls)
    net = run.closed_net_cents
    wins = sum(t.net_cents > 0 for t in run.trades)
    losses = sum(t.net_cents < 0 for t in run.trades)
    trade_count = len(run.trades)
    flats = trade_count - wins - losses
    blocked = sum(r.trade is not None and r.at_signal.reason != 'control_clear' for r in events)
    raw, delay, spread, slip, fees = [sum(getattr(t, name) for t in run.trades) for name in
                                     ('raw_half_cents', 'delay_half_cents', 'spread_half_cents',
                                      'slippage_half_cents', 'fees_cents')]
    result_style = 'gain' if net > 0 else 'loss' if net < 0 else ''
    cells = ''.join(metric(*m) for m in (
        ('Virtual ending equity', usd(run.marked_ending_cents), f'From {usd(run.starting_cents)} in paper cash'),
        ('Closed paper P/L', usd(net, True), 'Net after modeled costs', result_style),
        ('Closed paper trades', str(trade_count), f'{wins} wins · {losses} losses' + (f' · {flats} flat' if flats else '')),
        ('Observed tape', f'{len(run.marks)} / {run.duration}', f'{run.duration - len(run.marks)} missing seconds'),
    ))
    bridge = ''.join(f'<div><dt>{name}</dt><dd>{half_usd(value, True)}</dd></div>' for name, value in (
        ('Move from signal midpoint', raw), ('Entry delay effect', -delay), ('Bid/ask spread', -spread),
        ('Adverse slippage', -slip), ('Two-sided fees', -2 * fees)))
    groups, closed, signals = [], [], []
    for code, (label, _) in CONTEXT.items():
        same = [r for r in events if r.at_signal.reason == code]
        observed_trades = [r.trade for r in same if r.trade is not None]
        groups.append(row((label, len(same), len(observed_trades), usd(sum(t.net_cents for t in observed_trades), True))))
    for r in events:
        o, trade = r.opportunity, r.trade
        sig = clock(o.signal.second)
        context = CONTEXT[r.at_signal.reason][0]
        second_context = CONTEXT[r.at_resolution.reason][0]
        if context != second_context:
            context += ' → ' + second_context
        signals.append(row((sig, o.signal.side.title(), context, clock(o.resolved_second),
                            OUTCOMES.get(o.outcome, escape(o.outcome.replace('_', ' ').capitalize())))))
        if trade is not None:
            why = EXITS[trade.exit_reason] + (' · data gap crossed' if trade.crossed_gap else '')
            closed.append(row((sig, trade.side.title(), f'{clock(trade.entered_second)} → {clock(trade.closed_second)}',
                               context, why, usd(trade.net_cents, True))))
    legend = ''.join(f'<span><i class="swatch {style}"></i>{label}</span>' for label, style in CONTEXT.values())
    missing = ''.join(f'<p class="gap-note">No equity or fills from <strong>{clock(a)}–{clock(b - 1)}</strong>.'
                      ' The line resumes only when observations return.</p>' for a, b in run.gaps)
    return f'''<section class="case" id="{case.key}" aria-labelledby="tab-{case.key}" role="tabpanel"{'' if case.key == DEFAULT else ' hidden'}>
      <header class="case-head"><div><p class="kicker">{escape(run.symbol)} / seed {case.seed} / {case.delay}s entry delay</p>
      <h2>{escape(case.title)}</h2><p>{escape(case.note)}</p></div></header>
      <dl class="metrics">{cells}</dl>
      <div class="row-grid">
        <section class="card chart-card"><div class="card-head"><h3>Paper equity</h3><span class="badge subtle">Virtual USD</span></div>
          {chart(run, controls, case.key)}
          <div class="legend" aria-label="Fictional account control lane">{legend}</div>
          <p class="caption">The strip is a separate fictional account’s entry state. Its drawdown latches at 03:25; it is not an equity series.</p>{missing}</section>
        <section class="card bridge"><h3>Cost bridge</h3><p class="caption">Closed paper trades only. Costs embedded in fills are attributed, not charged twice.</p>
          <dl>{bridge}<div class="bridge-net"><dt>Net paper P/L</dt><dd class="{result_style}">{usd(net, True)}</dd></div></dl></section>
      </div>
      <section class="card log"><div class="card-head"><h3>Paper activity by account state</h3></div>
        <p class="caption"><strong>{blocked} of {trade_count}</strong> closed paper trades began from signals while fixture entries were blocked. Counts and P/L are assigned at signal time, not presented as missed live profit.</p>
        {table('Account-state comparison', ('State at signal', 'Signals', 'Closed paper', 'Paper net'), groups, '')}
      </section>
      <section class="card log"><div class="card-head"><h3>Closed paper trades</h3><span class="badge subtle">{trade_count} modeled</span></div>
        {table('Paper trade ledger', ('Signal', 'Side', 'Entry → exit', 'Account context', 'Paper exit', 'Net'), closed, 'No paper trade was opened in this case.')}
      </section>
      <details class="card log"><summary>Review all {len(events)} signals</summary>
        <p class="caption">A signal does not imply a fill. The result clock is when the paper outcome was known.</p>
        {table('Signal audit', ('Signal', 'Side', 'Account context', 'Result time', 'Paper outcome'), signals, 'No signal was generated.')}
      </details>
    </section>'''


def html_bytes():
    template = TEMPLATE.read_text(encoding='utf-8')
    controls = control_tape(360)
    tabs = ''.join(f'<button role="tab" id="tab-{c.key}" aria-controls="{c.key}" '
                   f'aria-selected="{str(c.key == DEFAULT).lower()}" tabindex="{0 if c.key == DEFAULT else -1}" '
                   f'type="button">{escape(c.short)}</button>' for c in CASES)
    inserts = {'__TABS__': tabs, '__VIEWS__': ''.join(view(c, controls) for c in CASES), '__RULE__': escape(RULE)}
    for key, value in inserts.items():
        if template.count(key) != 1:
            raise RuntimeError(f'Expected one {key} placeholder.')
        template = template.replace(key, value)
    return template.encode('utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.output.suffix.lower() != '.html':
        parser.error('Output must have an .html extension.')
    payload = html_bytes()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('xb') as handle:
        handle.write(payload)
    print(f'Offline report: {args.output}\nSHA-256: {sha256(payload).hexdigest()}')


if __name__ == '__main__':
    main()
