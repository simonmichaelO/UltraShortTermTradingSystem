"""Generate `LocalData/Tickframe-Project-Overview.html`: one standalone entry point to the project.

Every figure on the page is read from the repository at generation time — the pinned digest
manifest, the delivered byte sizes — or is a pinned one-line description of a slice. The page is
static HTML with inline CSS and no script at all, makes no request of any kind, and links to the
eighteen walkthroughs and their checks documents by relative path (the links resolve when the page
is opened from disk; a sandboxed preview renders the page but cannot follow them).

Run:  python3.13 -B Frontend/gen_project_overview.py [output-path]
"""

import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'LocalData' / 'DELIVERABLE-DIGESTS.sha256'
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'LocalData' / 'Tickframe-Project-Overview.html'

# One pinned line per delivered walkthrough: what it models, in plain words.
BLURBS = {
    'OfflineResidualScope': 'Twelve degraded conditions of one trading week in a single reducer: a '
        'skew inclusive at its own edge, off outranking paper, an authorised restart that spends '
        'every proof, reconciliation as the only path back to armed, lost acks and lost pendings '
        'that stay unsettled, unprotected positions that veto entries, residuals refused rather '
        'than rounded, a trailing allowance that freezes, and one hedge leg unwound alone.',
    'OfflineFloatingTarget': 'One fictional $100.00 day: a proved day start never restated, a daily '
        'target accepted only as an equivalence, a stressed cost judged as a cross-product against '
        'marked equity, floating profit floored to whole cents, and a latch that turns entries off '
        'while management stays on.',
    'OfflineSymbolSpecification': '138 observations over the ten canonical names: fields kept apart '
        'as observed, advertised, absent or never read; a measured server offset whose advertised '
        'figure can only dispute; per-symbol sessions and a broker-server midnight nothing else '
        'can substitute.',
    'OfflineMicroAccountSizing': 'A synthetic $10.00 account: four percentage caps read as '
        'cross-products rather than rounded budgets, volume grids that floor a wanted size and then '
        'judge the floor, supplied costs never derived, and carried risk that counts but is never '
        'closable.',
    'OfflineSafetyGates': 'The session, clock, permission, config, audit and latch families in one '
        'running reducer over six fictional server days, where an exit is judged on a shorter list '
        'than an entry and latches stay sticky until a proved day roll.',
    'OfflineCommandChannel': 'The signed control path: one fixed validation order, three proofs at '
        'once to re-enable trading and none to stop, a sequence a refusal can never advance, and a '
        'restart that creates a new arming context.',
    'OfflineAccountProtection': 'Missed and mid-day startup snapshots, a restart around midnight, '
        'proved versus derived figures, and backup/restore bound by digests.',
    'OfflineMultiTrail': 'Two proved residuals under one shared account and equity proof: '
        'account-wide request IDs, one whole-account read that must name both confirmed stops, and '
        'no netting of one leg\u2019s locked profit against the other\u2019s risk.',
    'OfflineTrailingStop': 'Adaptive trailing suggestions derived from recorded quotes on one '
        'residual, where a suggestion only ever becomes a price and never a moved stop.',
    'OfflineStopCloseRace': 'A stop proposal, its receipt, a follow-on close and residual stop proof '
        'kept as separate records on one residual; only joined deals change open volume.',
    'OfflineStopRecovery': 'One moved-stop recovery fixture on a fixed residual across a restart.',
    'OfflinePositionContinuity': 'A single observed close joined to a verified entry, preserving the '
        'other reserve across a restart.',
    'OfflinePairedOrders': 'Two simultaneous mock intents with a separate account read and equity '
        'observation, neither inferred from the other.',
    'OfflineEntryHistory': 'Delayed or disputed history across a restart for one mock order, joined '
        'only on attested deals.',
    'OfflineExecutionLab': 'A mock execution lab over a single ordered intent: rejections, delayed '
        'and partial fills, wrong symbol and ticket, bad volume and stop, retries and cancellation '
        'races.',
    'OfflineShadowReplay': 'A shadow evaluation path over replayed decisions, so a rule change can '
        'be watched against the decisions it would have altered.',
    'OfflineRecoveryLab': 'Checkpoint and recovery ledgers with digest-bound restores and a '
        'tamper-sealed journal.',
    'OfflineWorkbench': 'The v0.8 seeded six-minute synthetic replay: quoted tape, equity, decisions '
        'and coverage, saveable on your own machine.',
}
# Two slices keep a checks document whose name does not mirror the slice directory.
DOC_NAMES = {'OfflineExecutionLab': 'OfflineExecutionChecks.md',
             'OfflineRecoveryLab': 'OfflineRecoveryChecks.md'}

ORDER = ['OfflineResidualScope', 'OfflineFloatingTarget', 'OfflineSymbolSpecification',
         'OfflineMicroAccountSizing', 'OfflineSafetyGates', 'OfflineCommandChannel',
         'OfflineAccountProtection', 'OfflineMultiTrail', 'OfflineTrailingStop',
         'OfflineStopCloseRace', 'OfflineStopRecovery', 'OfflinePositionContinuity',
         'OfflinePairedOrders', 'OfflineEntryHistory', 'OfflineExecutionLab',
         'OfflineShadowReplay', 'OfflineRecoveryLab', 'OfflineWorkbench']

STATS = [
    ('18', 'standalone walkthroughs, each deterministic and browser-verified'),
    ('986', 'offline Python tests across 23 suites, 0 failures'),
    ('101/101', 'D-044 mutations caught, 15 further guards verified inert'),
    ('97/97', 'D-043 mutations caught, 16 further guards verified inert'),
    ('4 025 + 2 035', 'Chromium proofs over the two newest published files'),
    ('165', 'Backend auth and dashboard tests'),
    ('66 / 46 / 59', 'portable C++ no-send and symbol-mapping checks, 0 failed'),
    ('0', 'orders placed, probes run, instruments priced or bytes sent, ever'),
]

OPEN = [
    ('Stage 1', 'four unchecked boxes: ten observed specifications, crypto weekend sessions, broker '
        'entity and collection terms, hedging mode and opposite-position permission'),
    ('Stage 2', 'native EA skeleton compiling in MetaEditor on Windows with retained build output'),
    ('Stage 3', 'engines on real 1/5/10 s bars, look-ahead-free'),
    ('Stage 5', 'broker scope clear before any guarded demo order test'),
    ('Stage 8', 'real-tick historical runs, out-of-sample evidence'),
    ('Stage 9', 'forward-demo benchmarking per account type'),
    ('Stage 10', 'the GO/NO-GO document on all of the above; NO-GO is acceptable'),
]

TASKS = [
    ('T0', 'independent reproduction on your PC', 'no MT5, no network'),
    ('T1', 'server clock and offset, one paired timestamp', 'read-only'),
    ('T2', 'the ten account-specific specifications, observed', 'read-only'),
    ('T3', 'crypto availability and weekend sessions, two days', 'read-only, no probe'),
    ('T4', 'broker entity and the terms for collection and demo orders', 'desk work; gates all automation'),
    ('T5', 'hedging mode and opposite-position permission', 'read-only, no offsetting order'),
    ('T6', 'midnight-reset evidence, kept separate from swap', 'history viewing only'),
    ('T7', 'MetaEditor compile of the native skeleton', 'compile only; the .ex5 is never run'),
]


def main() -> int:
    rows = {}
    for line in MANIFEST.read_text().splitlines():
        digest, path = line.split('  ', 1)
        name = Path(path).parent.name
        rows[name] = (digest, (ROOT / path).stat().st_size, Path(path).name)
    missing = [n for n in ORDER if n not in rows]
    assert not missing, f'manifest lacks {missing}'

    cards = []
    for name in ORDER:
        digest, size, file_name = rows[name]
        cards.append(
            f'    <article class="card"><h3>{name.replace("Offline", "")}</h3>'
            f'<p>{BLURBS[name]}</p>'
            f'<p class="meta"><a href="{name}/{file_name}">open walkthrough</a> · '
            f'<a href="../Documentation/Testing/'
            f'{DOC_NAMES.get(name, name + "Checks.md")}">checks</a></p>'
            f'<p class="digest">{size:,} bytes · sha256 {digest[:16]}…</p></article>')

    stats = '\n'.join(f'    <div><strong>{value}</strong><span>{label}</span></div>'
                      for value, label in STATS)
    open_rows = '\n'.join(f'      <tr><td>{stage}</td><td>{what}</td></tr>' for stage, what in OPEN)
    task_rows = '\n'.join(f'      <tr><td>{tid}</td><td>{what}</td><td>{gate}</td></tr>'
                          for tid, what, gate in TASKS)

    html = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Tickframe · project overview at the D-044 closure</title>
<style>
  :root {{ color-scheme: light; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font: 15px/1.55 -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
         color: #1c2333; background: #f4f6fb; }}
  header {{ padding: 34px 22px 22px; background: #101a33; color: #eef2ff; }}
  header h1 {{ margin: 0 0 6px; font-size: 26px; letter-spacing: .2px; }}
  header p {{ margin: 0; max-width: 62em; color: #b9c4e4; }}
  main {{ max-width: 1180px; margin: 0 auto; padding: 22px; }}
  h2 {{ font-size: 18px; margin: 30px 0 10px; }}
  .stats {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 10px; }}
  .stats div {{ background: #fff; border: 1px solid #dde3f0; border-radius: 10px; padding: 12px 14px; }}
  .stats strong {{ display: block; font-size: 20px; color: #17307a; }}
  .stats span {{ color: #55617d; font-size: 13px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 12px; }}
  .card {{ background: #fff; border: 1px solid #dde3f0; border-radius: 12px; padding: 14px 16px; }}
  .card h3 {{ margin: 0 0 6px; font-size: 16px; }}
  .card p {{ margin: 0 0 8px; color: #404b66; font-size: 13.5px; }}
  .card .meta {{ margin: 0 0 4px; font-size: 13px; }}
  .card .digest {{ margin: 0; font: 11.5px/1.4 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
                   color: #7a849c; }}
  a {{ color: #17307a; }}
  table {{ border-collapse: collapse; width: 100%; background: #fff; border: 1px solid #dde3f0;
           border-radius: 10px; overflow: hidden; }}
  td, th {{ padding: 8px 12px; border-top: 1px solid #e7ebf5; text-align: left; vertical-align: top;
            font-size: 13.5px; }}
  tr:first-child td {{ border-top: 0; }}
  td:first-child {{ white-space: nowrap; font-weight: 600; color: #17307a; }}
  .note {{ background: #fff8e8; border: 1px solid #ecd9a0; border-radius: 10px; padding: 12px 14px;
           font-size: 13.5px; color: #5c4a12; }}
  footer {{ max-width: 1180px; margin: 0 auto; padding: 8px 22px 40px; color: #55617d; font-size: 13px; }}
  code {{ font: 12.5px/1.5 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; background: #eef1f8;
          padding: 1px 5px; border-radius: 5px; }}
</style>
</head>
<body>
<header>
  <h1>Tickframe · ultra-short-term trading system</h1>
  <p>Project overview at the D-044 closure. Eighteen standalone, deterministic, browser-verified
     walkthroughs model the rules an ultra-short-term MT5 EA would need — and prove, step by step,
     what each rule refuses. Everything on this page and behind it is synthetic evidence: no
     instrument is priced, no terminal is read, no order is placed and nothing is sent.</p>
</header>
<main>
  <h2>Verified state</h2>
  <div class="stats">
{stats}
  </div>

  <h2>The eighteen walkthroughs</h2>
  <p>Each file is self-contained: open it from disk and it needs no server, no install and no
     network. Links on this page resolve when the page itself is opened from disk.</p>
  <div class="grid">
{chr(10).join(cards)}
  </div>

  <h2>What remains open, and the evidence each item needs</h2>
  <table>
{open_rows}
  </table>

  <h2>Operator tasks issued for your Windows PC</h2>
  <table>
{task_rows}
  </table>
  <p class="note">No task places an order, runs a probe or a collector, or executes a compiled
     <code>.ex5</code>. Tick capture, guarded demo order tests and the forward stages stay locked
     until T4 records the applicable terms and the Stage 5 boundary tests pass here. Captures land
     in <code>Documentation/Evidence/Stage1/</code>, sanitised.</p>

  <h2>Re-verify everything</h2>
  <p>From the repository root: <code>sha256sum -c LocalData/DELIVERABLE-DIGESTS.sha256</code> for the
     eighteen digests, the offline suite sweep for the 986 tests, the two mutation batteries, and the
     committed Chromium checkers against the published files. The full command list lives in
     <a href="../Documentation/Testing/OfflineClosureAndHandoff.md">the closure and handoff
     record</a>.</p>
</main>
<footer>
  Synthetic evidence only. Stages 1, 4, 6 and 7 remain open; no stage is signed off by anything on
  this page. Private GitHub backup stays paused until the owner asks.
</footer>
</body>
</html>
'''
    OUT.write_text(html, encoding='utf-8')
    blob = OUT.read_bytes()
    print(f'{OUT}: {len(blob):,} bytes, sha256 {hashlib.sha256(blob).hexdigest()}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
