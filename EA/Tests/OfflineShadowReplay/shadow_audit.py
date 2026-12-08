"""Read-only alignment of paper observations with fictional account-control evidence."""

from dataclasses import dataclass

from EA.Tests.OfflineShadowReplay.shadow_control import ControlMark
from EA.Tests.OfflineShadowReplay.shadow_runner import Opportunity, PaperRun, PaperTrade


@dataclass(frozen=True, slots=True)
class AuditRow:
    opportunity: Opportunity
    at_signal: ControlMark
    at_resolution: ControlMark
    trade: PaperTrade | None


def align(paper: PaperRun, controls: tuple[ControlMark, ...]) -> tuple[AuditRow, ...]:
    """Attach reasons by timestamp, never by paper balance, side or fill result."""
    if (type(controls) is not tuple or len(controls) != paper.duration
            or any(type(m) is not ControlMark or m.second != i for i, m in enumerate(controls))):
        raise ValueError('Fictional control evidence does not cover the fixed replay clock.')
    closed = {t.signal_second: t for t in paper.trades}
    filled = {o.signal.second for o in paper.opportunities if o.outcome == 'paper_fill'}
    booked = set(closed)
    if paper.open_signal_second is not None:
        if paper.open_signal_second in booked:
            raise ValueError('A paper trade cannot be both open and closed.')
        booked.add(paper.open_signal_second)
    if len(closed) != len(paper.trades) or filled != booked:
        raise ValueError('Paper ledger does not match its modeled entries.')
    rows = []
    previous = -1
    for o in paper.opportunities:
        at = o.signal.second
        trade = closed.get(at)
        if (not previous < at <= o.resolved_second < paper.duration
                or (trade is not None and (o.outcome != 'paper_fill' or trade.entered_second != o.resolved_second
                                           or trade.side != o.signal.side))):
            raise ValueError('Paper opportunity has incompatible timing or identity.')
        rows.append(AuditRow(o, controls[at], controls[o.resolved_second], trade))
        previous = at
    return tuple(rows)
