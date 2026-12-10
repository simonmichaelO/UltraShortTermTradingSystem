"""Derive both trailed residuals from the attested D-033 prefix.

Neither cost basis is supplied by this slice. Leg 0 reuses the basis that `read_origin` already
derives and cross-checks; leg 1 is derived here from the same prefix's recorded entry deal and is
tied to the attested book five independent ways before it may be used. Everything is synthetic
fixture arithmetic on integer points: nothing is sent, armed, scheduled or executed.
"""

from dataclasses import dataclass

from EA.Tests.OfflineEntryHistory.model import Key
from EA.Tests.OfflinePositionContinuity.journal import load as load_positions
from EA.Tests.OfflineRecoveryLab.recovery_ledger import Head, InvalidCheckpoint
from EA.Tests.OfflinePositionContinuity.book import TicketFacts
from EA.Tests.OfflineStopRecovery.book import Basis, Origin, read_origin
from EA.Tests.OfflineWorkbench.portfolio_case import RiskRow


@dataclass(frozen=True, slots=True)
class Leg:
    """One trailed residual: attested identity, derived cost basis and original stop."""
    index: int
    key: Key
    symbol: str
    side: str
    basis: Basis
    original_stop: int

    @property
    def break_even(self):
        return self.basis.break_even

    @property
    def open_e6(self):
        return self.basis.open_e6


@dataclass(frozen=True, slots=True)
class Pair:
    """The immutable D-033 origin plus both derived residuals."""
    origin: Origin
    legs: tuple[Leg, Leg]


def _verify(leg: Leg, ticket: TicketFacts, row: RiskRow, deal, derived: bool) -> None:
    """Tie one derived basis to the attested prefix before it may model anything.

    `derived` marks a basis this slice built from the attested entry deal itself (leg 1), which must
    equal that deal exactly. Leg 0 keeps the basis `read_origin` proved, whose entry fee is the
    *unallocated* remainder after the partial close, so it is bounded by the deal's fee instead.
    """
    implied = Basis(row.side, deal.price, ticket.open_e6, deal.fee_cents)
    if not (ticket.entry_deals == (deal.deal_id,)
            and ticket.stop_points == deal.verified_stop == leg.original_stop
            and ticket.open_e6 == leg.open_e6 == row.volume_e6
            and row.side == leg.side == leg.basis.side
            and row.key == ticket.key.ticket_id
            and leg.key == ticket.key and leg.index >= 0
            and deal.symbol == leg.symbol == ticket.key.symbol
            and deal.ticket_id == ticket.key.ticket_id
            and not ticket.reserved_e6 and ticket.open_e6
            and leg.basis.entry_points == deal.price
            and (leg.basis == implied if derived else 0 < leg.basis.entry_fee_cents <= deal.fee_cents)
            and leg.basis.loss_at(ticket.stop_points) == row.loss_cents):
        raise InvalidCheckpoint('A trailed residual disagrees with the attested position book.')


def read_pair(path, seed, expected: Head) -> Pair:
    """Re-read the D-033 replay and derive both residuals from it, never from supplied numbers."""
    origin = read_origin(path, seed, expected)      # D-034's own validated leg-0 derivation.
    _, book = load_positions(path, seed, expected)  # Re-read for the attested entry deals.
    orders = book._pair._orders
    legs = []
    for index, ticket in enumerate(origin.tickets):
        row = origin.risk[index]
        if row.key != ticket.key.ticket_id or row.symbol != ticket.key.symbol:
            raise InvalidCheckpoint('The account risk rows do not line up with the tickets.')
        recorded = tuple(leg.deal for leg in orders[ticket.key].legs)
        if len(recorded) != 1:
            raise InvalidCheckpoint('Each trailed residual needs exactly one attested entry deal.')
        deal = recorded[0]
        # Leg 0 keeps the basis `read_origin` already proved; leg 1 is derived the same way.
        basis = origin.basis if index == 0 else Basis(row.side, deal.price, ticket.open_e6, deal.fee_cents)
        leg = Leg(index, ticket.key, ticket.key.symbol, row.side, basis, ticket.stop_points)
        _verify(leg, ticket, row, deal, index > 0)
        legs.append(leg)
    pair = Pair(origin, tuple(legs))
    # This slice trails two distinct residuals quoted on one symbol, so a single Market
    # observation serves both legs on opposite executable sides. That shape is asserted, not assumed.
    if pair.legs[0].key == pair.legs[1].key or len({leg.symbol for leg in pair.legs}) != 1:
        raise InvalidCheckpoint('This fixture trails two distinct residuals on one quoted symbol.')
    return pair
