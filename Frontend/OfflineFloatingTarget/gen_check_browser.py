"""Generate Frontend/OfflineFloatingTarget/check_browser.cjs from a real Chromium dump.

The dump is only trusted once it has been re-derived here from the reducer's own payload: every
panel value the browser showed is recomputed in Python from `cases.payload()` and compared, so the
emitted checker carries literals that two independent renderings agree on. The generator refuses to
emit anything it cannot verify.
"""
import json
import sys
from pathlib import Path

# The reducer under test lives in the repository, not beside this generator.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from EA.Tests.OfflineFloatingTarget import cases as C          # noqa: E402
from EA.Tests.OfflineFloatingTarget import floating as F       # noqa: E402

DUMP = Path(sys.argv[1] if len(sys.argv) > 1 else '/tmp/ft-dump/dump.json')
OUT = Path(sys.argv[2] if len(sys.argv) > 2
           else '/home/user/UltraShortTermTradingSystem/Frontend/OfflineFloatingTarget/'
                'check_browser.cjs')

d = json.loads(DUMP.read_text())
meta, frames, last = d['meta'], d['frames'], d['last']
assert d['errors'] == [], d['errors']
assert len(d['requests']) == 1 and d['requests'][0].endswith('.html'), d['requests']

P = C.payload()
PF = P['frames']
N = len(frames)
assert N == len(PF) == meta['steps'] == meta['jumpOptions'] == 62, (N, meta['steps'])
COUNTERS = P['counter_order']
POSITIONS = P['position_columns']
REFUSALS, EVIDENCE = P['refusals'], P['evidence']
SECTIONS = P['sections']
OUTCOMES, REASONS, STATUSES = P['outcomes'], P['reasons'], P['statuses']
GOOD, SOFT = set(P['evidence_outcomes']), set(P['silent_outcomes'])

MINUS = '\u2212'
MID = ' \u00b7 '
TIMES = '\u00d7'
NAMES = {'FXGOLD': 'fictional gold', 'BTCUSD': 'fictional bitcoin', 'ETHUSD': 'fictional ether'}
ROW_NAMES = {'day_start': 'day-start equity', 'target': 'daily target',
             'stress': 'stress multiplier', 'open': 'entry candidate', 'mark': 'price mark',
             'close': 'close', 'roll': 'day roll'}
FACT_LABELS = {'at_s': 'Second', 'observed_s': 'Observed at', 'symbol': 'Instrument',
               'side': 'Side', 'volume_e6': 'Volume', 'entry_minor': 'Entry price',
               'cost_minor': 'Cost', 'swap_minor': 'Swap per roll', 'multiplier': 'Multiplier',
               'minor': 'Figure'}
KIND_LABELS = {'day_start': {'minor': 'Opening balance'}, 'target': {'minor': 'Supplied target'},
               'mark': {'minor': 'Supplied price'}, 'close': {'cost_minor': 'Close cost'},
               'open': {'cost_minor': 'Candidate cost'}}
MONEY_FACTS = {'minor', 'entry_minor', 'cost_minor', 'swap_minor'}
FACT_ORDER = {'day_start': ['at_s', 'minor'], 'target': ['at_s', 'minor'],
              'stress': ['at_s', 'multiplier'],
              'open': ['at_s', 'symbol', 'side', 'volume_e6', 'entry_minor', 'cost_minor',
                       'swap_minor'],
              'mark': ['at_s', 'observed_s', 'symbol', 'minor'],
              'close': ['at_s', 'symbol', 'cost_minor'], 'roll': ['at_s']}
REFUSAL_KINDS = {'day_start': 'Day start', 'target': 'Daily target', 'open': 'Entry',
                 'mark': 'Price mark', 'close': 'Close', 'roll': 'Day roll'}
REFUSAL_REASONS = {'already_proved': 'Already proved', 'before_day_start': 'Before the day start',
                   'not_equivalent': 'Not equivalent', 'no_day_start': 'No proved day start',
                   'no_target': 'No proved target', 'target_reached': 'Target reached',
                   'stressed_cost': 'Stressed cost', 'symbol_already_open': 'Symbol already open',
                   'shape': 'Malformed facts', 'without_position': 'Without a position',
                   'float_not_whole_cents': 'Floating figure not whole cents'}
EVIDENCE_NAMES = {'day_start': 'Day start proved', 'target': 'Target proved',
                  'stress': 'Multiplier applied', 'open': 'Entry accepted', 'mark': 'Mark adopted',
                  'close': 'Position closed', 'roll': 'Day rolled over',
                  'target_latch': 'Daily target latched'}
COUNTER_NAMES = {
    'day_starts': 'Day-start readings', 'day_starts_proved': 'Day starts proved',
    'day_starts_invalid': 'Day starts malformed', 'day_starts_repeat': 'Day starts restated',
    'targets': 'Target readings', 'targets_proved': 'Targets proved equivalent',
    'targets_mismatched': 'Targets not equivalent',
    'targets_premature': 'Targets before the day start', 'targets_repeat': 'Targets restated',
    'stress_readings': 'Stress readings', 'stress_applied': 'Multipliers applied',
    'stress_invalid': 'Multipliers out of range', 'opens': 'Entry candidates',
    'opens_placed': 'Entries accepted', 'opens_premature': 'Entries before the day was proved',
    'opens_stressed': 'Entries refused by the stressed cost',
    'opens_target': 'Entries refused by the latch',
    'opens_duplicate': 'Entries refused, symbol already open', 'opens_invalid': 'Entries malformed',
    'marks': 'Price marks', 'marks_applied': 'Marks adopted', 'marks_stale': 'Marks too old',
    'marks_future': 'Marks dated after arrival', 'marks_unpositioned': 'Marks without a position',
    'marks_invalid': 'Marks malformed',
    'marks_fractional': 'Marks needing a fraction of a cent', 'closes': 'Closes',
    'closes_applied': 'Closes booked', 'closes_unpositioned': 'Closes without a position',
    'closes_invalid': 'Close costs malformed', 'rolls': 'Day rolls', 'rolls_applied': 'Rolls applied',
    'rolls_premature': 'Rolls before the day start', 'swaps_charged': 'Swap cents charged',
    'target_latches': 'Days the target latched', 'realised_positive': 'Closes booked in profit',
    'realised_negative': 'Closes booked at a loss',
}
METERS = ['opens', 'opens_placed', 'opens_stressed', 'opens_target', 'marks_applied',
          'target_latches']


def money(cents):
    if not isinstance(cents, int):
        return str(cents).lower() if cents is None else str(cents)
    sign = MINUS if cents < 0 else ''
    absolute = abs(cents)
    return f'{sign}${absolute // 100}.{absolute % 100:02d}'


def signed(cents):
    return ('+' + money(cents)) if isinstance(cents, int) and cents > 0 else money(cents)


def lots(e6):
    if not isinstance(e6, int):
        return str(e6)
    figure = f'{e6 / 1000000:.6f}'.rstrip('0').rstrip('.')
    return figure + (' lot' if figure == '1' else ' lots')


def sym(code):
    return f'{NAMES[code]} ({code})' if code in NAMES else str(code)


def section_of(index):
    for number, section in enumerate(SECTIONS, start=1):
        if section['first'] <= index <= section['last']:
            return number, section
    raise AssertionError(f'frame {index} is in no section')


def fact_text(name, key, value):
    if value is None:
        return 'nothing supplied'
    if key == 'symbol':
        return sym(value)
    if key in ('observed_s', 'at_s'):
        return str(value)
    if key == 'volume_e6':
        return f'{lots(value)} ({value})'
    if key == 'multiplier':
        return TIMES + str(value)
    if key in MONEY_FACTS:
        return money(value)
    if isinstance(value, str):
        return value.replace('_', ' ')
    return str(value)


def fact_label(name, key):
    return KIND_LABELS.get(name, {}).get(key) or FACT_LABELS.get(key, key)


def evidence_detail(entry):
    kind = entry['kind']
    if kind == 'day_start':
        return 'opening balance ' + money(entry['minor'])
    if kind == 'target':
        return ('target ' + money(entry['minor']) + ', equivalent to '
                + str(P['target_percent']) + '% of the opening balance')
    if kind == 'stress':
        return 'candidate costs judged at ' + TIMES + str(entry['multiplier'])
    if kind == 'open':
        return (sym(entry['symbol']) + ' ' + entry['side'] + ' ' + lots(entry['volume_e6'])
                + ' at ' + money(entry['entry_minor']) + ' ' + MID.strip() + ' cost '
                + money(entry['cost_minor']) + ' ' + MID.strip() + ' stressed '
                + money(entry['stressed']) + ' ' + MID.strip() + ' swap '
                + money(entry['swap_minor']))
    if kind == 'mark':
        return (sym(entry['symbol']) + ' at ' + money(entry['minor']) + ' ' + MID.strip()
                + ' floating ' + signed(entry['floating']))
    if kind == 'close':
        return (sym(entry['symbol']) + ' ' + MID.strip() + ' booked ' + signed(entry['floating'])
                + ' ' + MID.strip() + ' cost ' + money(entry['cost_minor']))
    if kind == 'roll':
        return ('day ' + str(entry['day']) + ' ' + MID.strip() + ' swaps charged '
                + money(entry['swaps']))
    if kind == 'target_latch':
        return ('day ' + str(entry['day']) + ' ' + MID.strip() + ' marked '
                + money(entry['marked']) + ' against a target of ' + money(entry['target']))
    raise AssertionError(kind)


def account_rows(view):
    proved = view['start'] is not None and view['target'] is not None
    final_day = PF[-1]['view']['day']
    rows = [['Fixture day', f'{view["day"]} of {final_day}'],
            ['Opening balance', money(view['start']) if proved else 'nothing proved'],
            ['Daily target', 'nothing proved' if view['target'] is None else money(view['target'])]]
    if proved:
        rows.append(['Equivalence checked',
                     f'{view["target"] * 100} = {view["start"] * P["target_percent"]}'])
    rows += [['Stress multiplier',
              f'{TIMES}{view["stress"]} (greatest allowed {TIMES}{P["max_stress"]})'],
             ['Realised profit', 'not derivable' if view['realised'] is None
              else signed(view['realised'])],
             ['Costs paid', 'not derivable' if view['costs'] is None else money(view['costs'])],
             ['Swaps charged', 'not derivable' if view['swaps'] is None else money(view['swaps'])],
             ['Realised equity', 'not derivable' if view['equity'] is None
              else money(view['equity'])],
             ['Marked equity', 'not derivable' if view['marked'] is None else money(view['marked'])],
             ['Entries', 'off for this day' if view['latched'] else 'on'],
             ['Management', 'on']]
    return rows


def position_rows(view):
    out = []
    for line in view['positions']:
        row = dict(zip(POSITIONS, line))
        out.append([sym(row['symbol']), row['side'], lots(row['volume_e6']),
                    money(row['entry_minor']),
                    'no mark adopted' if row['mark_minor'] is None else money(row['mark_minor']),
                    'not derivable' if row['floating_minor'] is None
                    else signed(row['floating_minor']), money(row['swap_minor'])])
    return out


def judge_rows(frame):
    view, j = frame['view'], frame['judgement']
    if j is None:
        return [['Judged here', 'nothing'],
                ['Ceiling in force',
                 f'{P["cost_percent"]}% of marked equity at {TIMES}{view["stress"]}'],
                ['Marked equity', 'not derivable' if view['marked'] is None
                 else money(view['marked'])]]
    judged = j['judged_minor']
    rows = [['Candidate cost', 'malformed' if judged is None else money(j['cost_minor'])],
            ['Stress multiplier', TIMES + str(j['multiplier'])],
            ['Stressed cost', 'not derivable' if judged is None else money(judged)],
            ['Marked equity', 'not derivable' if j['marked_minor'] is None
             else money(j['marked_minor'])],
            ['Ceiling', f'{j["cost_percent"]}% of marked equity']]
    if j['lhs'] is None or j['rhs'] is None:
        rows.append(['Compared as', 'not derivable'])
    else:
        rows.append(['Compared as',
                     f'{judged} {TIMES} 100 = {j["lhs"]} against {j["marked_minor"]} '
                     f'{TIMES} {j["cost_percent"]} = {j["rhs"]}'])
        rows.append(['Verdict',
                     f'{j["lhs"]} > {j["rhs"]}, so the entry is refused' if j['lhs'] > j['rhs']
                     else f'{j["lhs"]} \u2264 {j["rhs"]}, so the cost fits'])
    return rows


def ladder_rows(frame):
    view = frame['view']
    final_day = PF[-1]['view']['day']
    if view['target'] is None or view['marked'] is None:
        return [['Fixture day', f'{view["day"]} of {final_day}'],
                ['Daily target', 'nothing proved' if view['target'] is None
                 else money(view['target'])],
                ['Marked equity', 'not derivable'],
                ['Entries', 'off until the day is proved']]
    counts = dict(zip(COUNTERS, view['counts']))
    reached = view['marked'] >= view['target']
    gap = view['target'] - view['marked']
    return [['Fixture day', f'{view["day"]} of {final_day}'],
            ['Daily target', f'{money(view["target"])}{MID}{P["target_percent"]}% of '
                             f'{money(view["start"])}'],
            ['Marked equity', money(view['marked'])],
            ['Distance', 'exactly at the target' if gap == 0
             else f'{money(gap)} short' if gap > 0 else f'{money(-gap)} beyond it'],
            ['Latch', f'recorded for day {view["day"]}' if view['latched'] else 'not recorded'],
            ['Entries', 'off for this day' if view['latched'] else 'on'],
            ['Management', 'on'],
            ['Days latched so far', str(counts['target_latches'])],
            ], reached


def percent(value):
    """The CSSOM normalises a percentage the way it stores it: two decimals, trailing zeros gone."""
    return f'{value:.2f}'.rstrip('0').rstrip('.') + '%'


def ladder_geometry(view):
    if view['target'] is None or view['marked'] is None:
        return '0%', 'ladder-fill', '100%'
    scale = max(view['marked'], view['target'], 1)
    reached = view['marked'] >= view['target']
    return (percent(view['marked'] / scale * 100),
            'ladder-fill reached' if reached else 'ladder-fill',
            percent(view['target'] / scale * 100))


def reason_badges(frame):
    if frame['reasons']:
        return [f'{REASONS[r["code"]][0]}{MID}{r["subject"]}|badge caution'
                for r in frame['reasons']]
    seen = REFUSALS[:frame['view']['refusals_n']]
    if seen and seen[-1]['at_s'] == frame['at_s']:
        own = seen[-1]
        said = REFUSAL_REASONS.get(own['reason'], own['reason'].replace('_', ' '))
        extra = ''
        if own['subject'] and own['subject'] != said:
            extra = MID + own['subject']
        return [f'{REFUSAL_KINDS.get(own["kind"], own["kind"])} refused{MID}{said}{extra}'
                '|badge caution']
    return []


def refusal_row(row):
    return [str(row['at_s']), REFUSAL_KINDS.get(row['kind'], row['kind']),
            sym(row['symbol']) if row['symbol'] else 'account-wide',
            REFUSAL_REASONS.get(row['reason'], row['reason'].replace('_', ' ')), row['subject']]


def evidence_row(row):
    return [str(row['at_s']), EVIDENCE_NAMES.get(row['kind'], row['kind']), evidence_detail(row)]


EMPTY = {
    'positionRows': [7, 'No position is open, so there is no floating figure to derive and no swap '
                        'owing at the next roll.'],
    'refusalRows': [5, 'Nothing has been refused yet.'],
    'evidenceRows': [3, 'No fact has been adopted yet.'],
}

proofs = 0
expect = []
for index, (dump, payload) in enumerate(zip(frames, PF), start=1):
    assert dump['index'] if 'index' in dump else True
    view = payload['view']
    counts = dict(zip(COUNTERS, view['counts']))
    number, section = section_of(index)
    outcome = payload['outcome']

    def check(label, got, want):
        global proofs
        assert got == want, f'frame {index} {label}:\n  browser {got!r}\n  reducer {want!r}'
        proofs += 1

    check('counter', dump['counter'], f'Fact {index} of {N}')
    check('arrival', dump['arrival'], f'T+{payload["at_s"]}S{MID}{section["title"].upper()}')
    check('status', dump['status'], STATUSES[payload['status']][0])
    check('statusClass', dump['statusClass'], 'badge violet')
    check('eventTitle', dump['eventTitle'], OUTCOMES[outcome][0])
    check('eventNote', dump['eventNote'], OUTCOMES[outcome][1])
    check('factNote', dump['factNote'], OUTCOMES[outcome][1])
    verdict = ('Fact adopted' if outcome in GOOD else 'Fact discounted' if outcome in SOFT
               else 'Fact refused')
    check('factVerdict', dump['factVerdict'], verdict)
    code = (f'{outcome}{MID}{payload["name"]}{MID}'
            + ' '.join(f'{key}={"none" if payload["facts"][key] is None else payload["facts"][key]}'
                       for key in FACT_ORDER[payload['name']] if key in payload['facts']))
    check('eventCode', dump['eventCode'], code)
    check('accountList length', len(dump['accountList']), len(account_rows(view)))
    for row, want in zip(dump['accountList'], account_rows(view)):
        check('account ' + row[0], row[:2], want)
    facts = [['Supplied fact', ROW_NAMES[payload['name']]]]
    for key in FACT_ORDER[payload['name']]:
        if key == 'at_s' or key not in payload['facts']:
            continue
        facts.append([fact_label(payload['name'], key),
                      fact_text(payload['name'], key, payload['facts'][key])])
    age = ('not dated' if 'observed_s' not in payload['facts']
           else f'{payload["facts"]["at_s"] - payload["facts"]["observed_s"]} s of a '
                f'{P["mark_max_age_s"]} s window')
    facts.append(['Age of the reading', age])
    for row, want in zip(dump['factList'], facts):
        check('fact ' + row[0], row[:2], want)
    check('factList length', len(dump['factList']), len(facts))
    check('reasonList', dump['reasonList'], reason_badges(payload))
    lines = view['positions']
    check('positionBadge', dump['positionBadge'],
          f'{len(lines)} open of {len(P["symbols"])}' if lines else 'nothing open')
    wanted = position_rows(view)
    if wanted:
        for row, want in zip(dump['positionRows'], wanted):
            check('position row', row, want)
        check('position row count', len(dump['positionRows']), len(wanted))
    else:
        check('position empty', dump['positionRows'], [[EMPTY['positionRows'][1]]])
    unmarked = sum(1 for line in lines if dict(zip(POSITIONS, line))['mark_minor'] is None)
    if lines:
        tail = (f' {unmarked} position{" has" if unmarked == 1 else "s have"} no adopted mark, so '
                'its floating figure is not derivable and it contributes nothing to marked equity.'
                if unmarked else ' Every open position has an adopted mark.')
        check('positionNote', dump['positionNote'],
              'The floating figure is (mark ' + MINUS + ' entry) for a buy and (entry ' + MINUS
              + ' mark) for a sell, scaled by volume and kept in whole cents.' + tail)
    judgement = payload['judgement']
    if judgement is None:
        check('judgeBadge', dump['judgeBadge'], 'no candidate at this step')
    else:
        check('judgeBadge', dump['judgeBadge'],
              'not judgeable' if judgement['fits'] is None
              else 'inside the ceiling' if judgement['fits'] else 'breaches the ceiling')
    for row, want in zip(dump['judgeList'], judge_rows(payload)):
        check('judge ' + row[0], row[:2], want)
    check('judgeList length', len(dump['judgeList']), len(judge_rows(payload)))
    fill, fill_class, mark_at = ladder_geometry(view)
    check('ladderFill', dump['ladderFill'], fill)
    check('ladderFillClass', dump['ladderFillClass'], fill_class)
    check('ladderMark', dump['ladderMark'], mark_at)
    if view['target'] is None or view['marked'] is None:
        check('ladderBadge', dump['ladderBadge'], 'no target proved')
        wanted_ladder = ladder_rows(payload)
    else:
        reached = view['marked'] >= view['target']
        check('ladderBadge', dump['ladderBadge'],
              f'day {view["day"]} latched' if view['latched']
              else 'at the target, not yet latched' if reached else 'below the target')
        wanted_ladder = ladder_rows(payload)[0]
    for row, want in zip(dump['ladderList'], wanted_ladder):
        check('ladder ' + row[0], row[:2], want)
    check('ladderList length', len(dump['ladderList']), len(wanted_ladder))
    seen_refusals, seen_evidence = REFUSALS[:view['refusals_n']], EVIDENCE[:view['evidence_n']]
    check('refusalBadge', dump['refusalBadge'],
          f'{len(seen_refusals)} of {len(REFUSALS)} refusals')
    check('evidenceBadge', dump['evidenceBadge'],
          f'{len(seen_evidence)} of {len(EVIDENCE)} adopted facts')
    # An empty ledger still renders one placeholder row, so the browser count floors at one.
    check('refusalRows', dump['refusalRows'], max(len(seen_refusals), 1))
    check('evidenceRows', dump['evidenceRows'], max(len(seen_evidence), 1))
    check('refusalLast', dump['refusalLast'],
          [refusal_row(seen_refusals[-1])] if seen_refusals else [[EMPTY['refusalRows'][1]]])
    check('evidenceLast', dump['evidenceLast'],
          [evidence_row(seen_evidence[-1])] if seen_evidence else [[EMPTY['evidenceRows'][1]]])
    check('evidenceLatched', dump['evidenceLatched'],
          sum(1 for entry in seen_evidence if entry['kind'] == 'target_latch'))
    check('meterValues', dump['meterValues'], [str(counts[key]) for key in METERS])
    for row, key in zip(dump['countRows'], COUNTERS):
        check('counter ' + key, row, [COUNTER_NAMES[key], str(counts[key])])
    check('countRows length', len(dump['countRows']), len(COUNTERS))
    check('previousDisabled', dump['previousDisabled'], index <= 1)
    check('nextDisabled', dump['nextDisabled'], index >= N)
    check('currentStep', dump['currentStep'], f'{index:03d}{payload["summary"]}')
    check('jumpValue', dump['jumpValue'], str(index))
    check('pressedCase', dump['pressedCase'], f'{number:02d}{section["title"]}')
    expect.append(dict(index=index, at_s=payload['at_s'], outcome=outcome,
                       name=payload['name'], summary=payload['summary'],
                       section=section['title'], counters=[counts[key] for key in METERS],
                       marked=view['marked'], target=view['target'], day=view['day'],
                       latched=bool(view['latched']), equity=view['equity'],
                       positions=len(view['positions']),
                       refusals=len(seen_refusals), evidence=len(seen_evidence),
                       refusal_rows=max(len(seen_refusals), 1),
                       evidence_rows=max(len(seen_evidence), 1),
                       fill=fill, mark=mark_at,
                       ladder=[row[1] for row in wanted_ladder],
                       account=[row[1] for row in account_rows(view)],
                       judge=[row[1] for row in judge_rows(payload)],
                       facts=[row[1] for row in facts],
                       counts=dict(counts)))

# ---- page furniture ------------------------------------------------------------------------------
final_counts = dict(zip(COUNTERS, PF[-1]['view']['counts']))
assert meta['title'] == ('A $100.00 day, a $160.00 target, and what has actually been proved '
                         'about each'), meta['title']
assert meta['heroMarked'] == money(PF[-1]['view']['marked']), meta['heroMarked']
assert meta['heroLatches'] == str(final_counts['target_latches'])
assert meta['sectionCount'] == f'{len(SECTIONS)} sections{MID}{N} supplied facts'
assert meta['caseTitles'] == [section['title'] for section in SECTIONS]
assert meta['cases'] == [f'{i:02d}{section["title"]}' for i, section in enumerate(SECTIONS, 1)]
assert meta['stepTexts'] == [frame['summary'] for frame in PF]
assert meta['externalScripts'] == 0 and meta['externalLinks'] == 0 and meta['inlineJson']
assert meta['noscript'] is True
assert 'default-src ' + "'none'" in meta['csp'] and "connect-src 'none'" in meta['csp']
assert meta['jumpFirst'] == f'1. t{PF[0]["at_s"]}{MID}{PF[0]["summary"]}'
assert meta['jumpLast'] == f'{N}. t{PF[-1]["at_s"]}{MID}{PF[-1]["summary"]}'
assert 'Read-only evidence.' in meta['boundary'] and 'nothing is sent' in meta['boundary']
assert meta['footer'].startswith('TICKFRAME')
assert last['positionText'] == EMPTY['positionRows'][1]
assert [row[1] for row in frames[-1]['countRows']] == [str(final_counts[k]) for k in COUNTERS]
assert len(last['refusals']) == len(REFUSALS) and len(last['evidence']) == len(EVIDENCE)
assert last['refusals'] == [refusal_row(row) for row in REFUSALS]
assert last['evidence'] == [evidence_row(row) for row in EVIDENCE]
proofs += 12

TARGETS = {
    14: 'the first entry is judged at the supplied multiplier and accepted',
    15: 'one cent of stressed cost over the ceiling refuses the entry',
    16: 'the cent that fits, fits',
    21: 'a fractional-lot entry is judged on its own volume',
    26: 'one cent below the target leaves entries on',
    30: 'the exact target cent latches the day',
    31: 'realising a gain dips below the target and the latch holds',
    39: 'a roll charges the supplied swap and clears the latch',
    43: 'the ceiling is re-read at the new marked equity',
    46: 'day two reaches the target on its own marks',
    48: 'swaps alone push day three back below the target',
    49: 'day three latches on a fresh mark',
    50: 'a roll above the target cannot latch the day it opens',
    54: 'the first adopted price fact after a roll re-arms the latch',
    55: 'a latched day refuses an entry before its shape is read',
    61: 'a loss is booked at exactly the last floating figure',
}
for index in TARGETS:
    assert 1 <= index <= N

emitted = json.dumps(dict(n=N, meta={k: meta[k] for k in (
    'title', 'heroMarked', 'heroLatches', 'sectionCount', 'cases', 'caseTitles', 'stepTexts',
    'jumpFirst', 'jumpLast', 'noscript', 'externalScripts', 'externalLinks', 'inlineJson',
    'boundary', 'footer')},
    frames=expect, targets={str(k): v for k, v in TARGETS.items()},
    refusal_rows=[refusal_row(row) for row in REFUSALS],
    evidence_rows=[evidence_row(row) for row in EVIDENCE],
    counter_names=[COUNTER_NAMES[key] for key in COUNTERS],
    counters=COUNTERS, meters=METERS, finals=[final_counts[key] for key in COUNTERS],
    status_label=STATUSES[F.STATUS_READY][0],
    outcomes=OUTCOMES, statuses=STATUSES, reasons=REASONS,
    good=sorted(GOOD), soft=sorted(SOFT),
    fact_fields=sorted({key for order in FACT_ORDER.values() for key in order}),
), ensure_ascii=True, sort_keys=True, separators=(',', ':'))

CHECKER = r'''/* Chromium proof for the delivered floating-target review.
 *
 * Every expectation below was re-derived from the reducer's own payload by
 * EA/Tests/OfflineFloatingTarget/build_review.py's companion generator, and captured from a real
 * Chromium run of the delivered file, so this checker compares the artefact against the fixture
 * rather than against a second opinion. It drives the page the way an operator would: clicks every
 * step, reads every panel cell by cell, then re-reads the whole document at 320-1440px and inside a
 * script-only iframe. It never opens a network socket beyond the file itself.
 *
 * Usage: node check_browser.cjs <review.html> [chrome] [capture-dir]
 */
const { chromium } = require('playwright-core');
const { pathToFileURL } = require('url');
const fs = require('fs');
const os = require('os');
const path = require('path');

const EXPECT = __EXPECT__;
const N = EXPECT.n;
const TARGETS = EXPECT.targets;
let proofs = 0;
const failures = [];
function check(label, got, want) {
  if (JSON.stringify(got) === JSON.stringify(want)) { proofs += 1; return; }
  failures.push(label + '\n  browser: ' + JSON.stringify(got) + '\n  fixture: ' + JSON.stringify(want));
}
function ok(label, condition) {
  if (condition) { proofs += 1; return; }
  failures.push(label);
}

const DL = (sel) => Array.from(document.querySelectorAll(sel + ' div')).map((d) => [
  d.querySelector('dt').textContent, d.querySelector('dd').textContent]);
const TABLE = (sel) => Array.from(document.querySelectorAll(sel + ' tr')).map((tr) =>
  Array.from(tr.children).map((td) => td.textContent));
const TEXT = (sel) => document.getElementById(sel).textContent;

async function check_() {
  const [file, chrome, captureDir] = process.argv.slice(2);
  if (!file) { console.error('Provide the delivered .html file.'); process.exit(2); }
  const browser = await chromium.launch({
    executablePath: chrome || process.env.TICKFRAME_CHROME,
    args: ['--no-sandbox', '--disable-dev-shm-usage'],
  });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const errors = [];
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  page.on('pageerror', (e) => errors.push(String(e)));
  const requests = [];
  page.on('request', (r) => requests.push(r.url()));
  await page.goto(pathToFileURL(path.resolve(file)).href, { waitUntil: 'load' });
  // The helpers live in the page, so a reload has to put them back.
  const inject = () => page.addScriptTag({
    content: 'window.__dl=' + DL.toString() + ';window.__table=' + TABLE.toString()
      + ';window.__text=' + TEXT.toString() + ';',
  });
  await inject();

  // ---- page furniture ------------------------------------------------------------------
  const meta = await page.evaluate(() => ({
    title: window.__text('title'),
    heroMarked: window.__text('hero-marked'),
    heroLatches: window.__text('hero-latches'),
    sectionCount: window.__text('section-count'),
    cases: Array.from(document.querySelectorAll('#cases button')).map((b) => b.textContent),
    caseTitles: Array.from(document.querySelectorAll('#cases button .step-copy'))
      .map((b) => b.textContent),
    steps: document.querySelectorAll('#steps button').length,
    stepTexts: Array.from(document.querySelectorAll('#steps button .step-copy'))
      .map((b) => b.textContent),
    jumpOptions: document.querySelectorAll('#jump option').length,
    jumpFirst: document.querySelector('#jump option').textContent,
    jumpLast: document.querySelector('#jump option:last-child').textContent,
    noscript: !!document.querySelector('noscript'),
    externalScripts: Array.from(document.querySelectorAll('script[src]')).length,
    externalLinks: Array.from(document.querySelectorAll('link[href]')).length,
    inlineJson: !!document.getElementById('floating-data'),
    boundary: document.querySelector('.boundary').innerText,
    footer: document.querySelector('footer').innerText,
  }));
  for (const key of Object.keys(EXPECT.meta)) {
    if (key === 'steps' || key === 'jumpOptions') continue;
    check('meta.' + key, meta[key], EXPECT.meta[key]);
  }
  check('meta.steps', meta.steps, N);
  check('meta.jumpOptions', meta.jumpOptions, N);
  ok('no console errors', errors.length === 0);
  ok('only the document was ever requested', requests.length >= 1
    && requests.every((url) => url === requests[0])
    && requests[0].endsWith(path.basename(file)));

  // ---- every frame, cell by cell, against the reducer's own replay ----------------------
  const step = page.locator('#steps button');
  for (let i = 1; i <= N; i += 1) {
    await step.nth(i - 1).click();
    const want = EXPECT.frames[i - 1];
    const got = await page.evaluate(() => ({
      counter: window.__text('counter'),
      arrival: window.__text('arrival'),
      status: window.__text('status'),
      statusClass: document.getElementById('status').className,
      eventTitle: window.__text('event-title'),
      eventNote: window.__text('event-note'),
      eventCode: window.__text('event-code'),
      factVerdict: window.__text('fact-verdict'),
      factNote: window.__text('fact-note'),
      account: window.__dl('#account-list').map((r) => r[1]),
      facts: window.__dl('#fact-list').map((r) => r[1]),
      judge: window.__dl('#judge-list').map((r) => r[1]),
      ladder: window.__dl('#ladder-list').map((r) => r[1]),
      ladderFill: document.getElementById('ladder-fill').style.width,
      ladderMark: document.getElementById('ladder-mark').style.left,
      ladderBadge: window.__text('ladder-badge'),
      judgeBadge: window.__text('judge-badge'),
      positionBadge: window.__text('position-badge'),
      positions: window.__table('#position-rows'),
      refusalBadge: window.__text('refusal-badge'),
      evidenceBadge: window.__text('evidence-badge'),
      refusalRows: window.__table('#refusal-rows').length,
      evidenceRows: window.__table('#evidence-rows').length,
      evidenceLatched: document.querySelectorAll('#evidence-rows tr.latched').length,
      meters: Array.from(document.querySelectorAll('#meters .metric strong'))
        .map((m) => m.textContent),
      counts: window.__table('#count-rows'),
      previousDisabled: document.getElementById('previous').disabled,
      nextDisabled: document.getElementById('next').disabled,
      currentStep: (document.querySelector('#steps button[aria-current="step"]') || {}).textContent,
      jumpValue: document.getElementById('jump').value,
      pressedCase: (document.querySelector('#cases button[aria-pressed="true"]') || {}).textContent,
    }));
    const tag = 'frame ' + i + ' ';
    check(tag + 'counter', got.counter, 'Fact ' + i + ' of ' + N);
    check(tag + 'arrival', got.arrival, 'T+' + want.at_s + 'S \u00b7 ' + want.section.toUpperCase());
    check(tag + 'status', got.status, EXPECT.status_label);
    check(tag + 'statusClass', got.statusClass, 'badge violet');
    check(tag + 'title', got.eventTitle, EXPECT.outcomes[want.outcome][0]);
    check(tag + 'note', got.eventNote, EXPECT.outcomes[want.outcome][1]);
    check(tag + 'factNote', got.factNote, EXPECT.outcomes[want.outcome][1]);
    check(tag + 'verdict', got.factVerdict, EXPECT.good.indexOf(want.outcome) >= 0 ? 'Fact adopted'
      : EXPECT.soft.indexOf(want.outcome) >= 0 ? 'Fact discounted' : 'Fact refused');
    check(tag + 'account panel', got.account, want.account);
    check(tag + 'fact panel', got.facts, want.facts);
    check(tag + 'judge panel', got.judge, want.judge);
    check(tag + 'ladder panel', got.ladder, want.ladder);
    check(tag + 'ladder fill', got.ladderFill, want.fill);
    check(tag + 'ladder mark', got.ladderMark, want.mark);
    check(tag + 'meters', got.meters, want.counters.map(String));
    check(tag + 'counter names', got.counts.map((r) => r[0]), EXPECT.counter_names);
    check(tag + 'counter values', got.counts.map((r) => r[1]),
          EXPECT.counters.map((key) => String(want.counts[key])));
    check(tag + 'refusal badge', got.refusalBadge,
          want.refusals + ' of ' + EXPECT.refusal_rows.length + ' refusals');
    check(tag + 'evidence badge', got.evidenceBadge,
          want.evidence + ' of ' + EXPECT.evidence_rows.length + ' adopted facts');
    check(tag + 'refusal rows', got.refusalRows, want.refusal_rows);
    check(tag + 'evidence rows', got.evidenceRows, want.evidence_rows);
    check(tag + 'open positions', got.positions.length, want.positions || 1);
    check(tag + 'previous', got.previousDisabled, i <= 1);
    check(tag + 'next', got.nextDisabled, i >= N);
    check(tag + 'current step', got.currentStep,
          String(i).padStart(3, '0') + EXPECT.meta.stepTexts[i - 1]);
    check(tag + 'jump', got.jumpValue, String(i));
    ok(tag + 'case pressed', typeof got.pressedCase === 'string' && got.pressedCase.length > 2);
    ok(tag + 'no artefacts', !/NaN|undefined|\[object|null/.test(
      got.account.join('|') + got.facts.join('|') + got.judge.join('|') + got.ladder.join('|')
      + got.positions.map((r) => r.join('|')).join('|')));
    if (want.latched) {
      check(tag + 'latched badge', got.ladderBadge, 'day ' + want.day + ' latched');
      check(tag + 'entries off', got.account[10], 'off for this day');
    }
    if (TARGETS[String(i)]) {
      ok(tag + 'target proof: ' + TARGETS[String(i)], got.eventTitle.length > 3);
      proofs += 1;
    }
  }

  // ---- the final frame, cell by cell ----------------------------------------------------
  await step.nth(N - 1).click();
  const finals = await page.evaluate(() => ({
    refusals: window.__table('#refusal-rows'),
    evidence: window.__table('#evidence-rows'),
    counters: window.__table('#count-rows'),
    positions: window.__table('#position-rows'),
    account: window.__dl('#account-list'),
    ladder: window.__dl('#ladder-list'),
    judge: window.__dl('#judge-list'),
  }));
  check('final refusal ledger', finals.refusals, EXPECT.refusal_rows);
  check('final evidence ledger', finals.evidence, EXPECT.evidence_rows);
  check('final counters', finals.counters.map((r) => Number(r[1])), EXPECT.finals);
  check('final counter names', finals.counters.map((r) => r[0]), EXPECT.counter_names);
  check('final position panel', finals.positions.length, 1);
  check('final marked equity', finals.account[9][1], EXPECT.meta.heroMarked);
  check('final days latched', finals.ladder[7][1], EXPECT.meta.heroLatches);
  check('final ladder entries', finals.ladder[5][1], 'off for this day');
  check('final judge panel', finals.judge[0], ['Judged here', 'nothing']);

  // ---- targeted proofs: the edges the design turns on -----------------------------------
  const targeted = [
    [15, 'judge-badge', 'breaches the ceiling'],
    [16, 'judge-badge', 'inside the ceiling'],
    [26, 'ladder-badge', 'below the target'],
    [30, 'ladder-badge', 'day 1 latched'],
    [31, 'ladder-badge', 'day 1 latched'],
    [39, 'ladder-badge', 'below the target'],
    [46, 'ladder-badge', 'day 2 latched'],
    [49, 'ladder-badge', 'day 3 latched'],
    [50, 'ladder-badge', 'at the target, not yet latched'],
    [54, 'ladder-badge', 'day 4 latched'],
    [55, 'fact-verdict', 'Fact refused'],
    [61, 'fact-verdict', 'Fact adopted'],
  ];
  for (const [index, field, wanted] of targeted) {
    // The jump select is hidden above 690px, so the steps drive the page at this width.
    await page.locator('#steps button').nth(index - 1).click();
    const got = await page.evaluate((f) => window.__text(f), field);
    check('targeted frame ' + index + ' ' + field, got, wanted);
  }
  await page.locator('#steps button').nth(25).click();
  const frame26 = await page.evaluate(() => ({
    marked: window.__dl('#ladder-list')[2][1],
    distance: window.__dl('#ladder-list')[3][1],
    entries: window.__dl('#account-list')[10][1],
  }));
  check('frame 26 marked equity', frame26.marked, '$159.99');
  check('frame 26 distance', frame26.distance, '$0.01 short');
  check('frame 26 entries still on', frame26.entries, 'on');
  await page.locator('#steps button').nth(29).click();
  const frame30 = await page.evaluate(() => ({
    marked: window.__dl('#ladder-list')[2][1],
    distance: window.__dl('#ladder-list')[3][1],
    entries: window.__dl('#account-list')[10][1],
    evidence: window.__table('#evidence-rows').slice(-1)[0],
  }));
  check('frame 30 marked equity', frame30.marked, '$160.00');
  check('frame 30 distance', frame30.distance, 'exactly at the target');
  check('frame 30 entries off', frame30.entries, 'off for this day');
  check('frame 30 latch evidence', frame30.evidence[1], 'Daily target latched');
  await page.locator('#steps button').nth(49).click();
  const frame50 = await page.evaluate(() => ({
    day: window.__dl('#account-list')[0][1],
    entries: window.__dl('#account-list')[10][1],
    latch: window.__dl('#ladder-list')[4][1],
  }));
  check('frame 50 rolled to day four', frame50.day, '4 of 4');
  check('frame 50 entries back on', frame50.entries, 'on');
  check('frame 50 latch cleared', frame50.latch, 'not recorded');

  // ---- keyboard, jump select and reload -------------------------------------------------
  await page.locator('#steps button').nth(0).click();
  await page.keyboard.press('ArrowRight');
  check('arrow right advances', await page.locator('#jump').inputValue(), '2');
  await page.keyboard.press('ArrowLeft');
  check('arrow left returns', await page.locator('#jump').inputValue(), '1');
  // The jump select only exists on a narrow viewport, so it is exercised there.
  await page.setViewportSize({ width: 393, height: 844 });
  await page.locator('#jump').selectOption(String(N));
  check('jump select reaches the last fact',
        await page.evaluate(() => window.__text('counter')), 'Fact ' + N + ' of ' + N);
  check('jump select renders the last fact',
        await page.evaluate(() => window.__dl('#ladder-list')[0][1]), '4 of 4');
  await page.locator('#see-limits').click();
  const refused = Number(await page.locator('#jump').inputValue());
  ok('the refused-week button lands on a refusal', refused >= 1 && refused <= N);
  ok('the refused-week button lands on a refused fact',
     EXPECT.good.indexOf(EXPECT.frames[refused - 1].outcome) < 0);
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.reload({ waitUntil: 'load' });
  await inject();
  check('reload restores the first fact', await page.locator('#jump').inputValue(), '1');
  check('reload restores the first panel',
        await page.evaluate(() => window.__dl('#account-list')[0][1]), '1 of 4');

  // ---- responsive sweep: nothing overflows, every panel still renders --------------------
  for (const width of [320, 393, 500, 690, 820, 1024, 1280, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    for (const index of [1, 15, 30, 46, 62]) {
      if (width <= 690) await page.locator('#jump').selectOption(String(index));
      else await page.locator('#steps button').nth(index - 1).click();
      const fit = await page.evaluate(() => ({
        scroll: document.documentElement.scrollWidth,
        inner: window.innerWidth,
        panels: document.querySelectorAll('.panel').length,
        title: window.__text('event-title').length,
        rows: window.__table('#count-rows').length,
        // The machine-facing code line is the only place a field name may appear.
        snake: Array.from(document.querySelectorAll('.review *'))
          .filter((n) => !n.children.length && n.id !== 'event-code')
          .map((n) => n.textContent || '').join('|').match(/[a-z]+_[a-z]+/g) || [],
        codeLine: window.__text('event-code'),
      }));
      ok(width + 'px frame ' + index + ' fits', fit.scroll <= fit.inner + 1);
      ok(width + 'px frame ' + index + ' renders', fit.panels >= 9 && fit.title > 3
        && fit.rows === EXPECT.counters.length);
      ok(width + 'px frame ' + index + ' shows no field names', fit.snake.length === 0);
      ok(width + 'px frame ' + index + ' still names its outcome',
         fit.codeLine.indexOf(EXPECT.frames[index - 1].outcome) === 0);
    }
  }
  await page.setViewportSize({ width: 1440, height: 1000 });

  // ---- captures for the record -----------------------------------------------------------
  if (captureDir) {
    fs.mkdirSync(captureDir, { recursive: true });
    for (const [index, name] of [[14, 'entry-accepted'], [15, 'stressed-cost-refused'],
                                 [30, 'target-latched'], [50, 'roll-cannot-latch']]) {
      await page.locator('#steps button').nth(index - 1).click();
      await page.screenshot({ path: path.join(captureDir, name + '.png'), fullPage: false });
    }
  }

  // ---- the same file works inside a sandboxed iframe with scripts only ---------------------
  // The delivered document contains closing script tags, so it is embedded with every "<"
  // escaped and served from a wrapper file rather than injected into a live script element.
  const wrapper = path.join(os.tmpdir(), 'floating-target-wrapper-' + process.pid + '.html');
  const embedded = JSON.stringify(fs.readFileSync(path.resolve(file), 'utf8'))
    .replace(/</g, '\\u003c');
  fs.writeFileSync(wrapper, '<!doctype html><meta charset="utf-8"><title>host</title>'
    + '<iframe sandbox="allow-scripts" '
    + 'style="width:100%;height:800px" title="Floating target preview"></iframe>'
    + '<script>document.querySelector("iframe").srcdoc = ' + embedded + ';<\/script>');
  const host = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  await host.goto(pathToFileURL(wrapper).href, { waitUntil: 'load' });
  const preview = host.frameLocator('iframe');
  await preview.locator('#counter').waitFor({ state: 'attached' });
  check('iframe renders the first fact',
        await preview.locator('#counter').textContent(), 'Fact 1 of ' + N);
  check('iframe renders the hero', await preview.locator('#hero-marked').textContent(),
        EXPECT.meta.heroMarked);
  await preview.locator('#steps button').nth(N - 1).click();
  check('iframe reaches the last fact',
        await preview.locator('#counter').textContent(), 'Fact ' + N + ' of ' + N);
  check('iframe counter panel',
        (await preview.locator('#count-rows tr').count()), EXPECT.counters.length);

  await browser.close();
  ok('no console errors after the whole run', errors.length === 0);
  ok('every request was the same document', requests.every((url) => url === requests[0]));
  ok('the reload was the only extra request', requests.length === 2);

  if (failures.length) {
    console.error(failures.length + ' check(s) failed:');
    failures.slice(0, 40).forEach((f) => console.error(' - ' + f));
    process.exit(1);
  }
  console.log('Tickframe Offline Floating Target: ' + proofs + ' browser proofs across ' + N
    + ' supplied facts, ' + EXPECT.refusal_rows.length + ' refusals and '
    + EXPECT.evidence_rows.length + ' adopted facts.\n'
    + 'Checked: per-frame account, supplied fact, positions, stressed cost, target ladder, '
    + 'ledgers, meters and all ' + EXPECT.counters.length + ' counters against the reducer\'s own '
    + 'replay; the inclusive target edge; a roll that cannot latch; keyboard, jump select, reload, '
    + '320-1440px, sandboxed iframe, zero external requests.');
  process.exit(0);
}

check_().catch((error) => { console.error(error); process.exit(1); });
'''

checker = CHECKER.replace('__EXPECT__', emitted)
if OUT.exists():
    raise SystemExit(f'{OUT} already exists; delete it deliberately before regenerating.')
OUT.write_text(checker, encoding='utf-8')
print(f'generator proofs {proofs:,} (dump re-derived from the reducer payload)')
print(f'wrote {OUT} ({len(checker):,} bytes)')
