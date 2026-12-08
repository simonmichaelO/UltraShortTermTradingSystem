"""Fixed paper-only close evidence for the example and independent boundary tests."""

from EA.Tests.OfflinePartialClose.close_ledger import Book, ClosePlan, CloseProof, Deal, Position


POSITION = Position('fixture-partial-usd', 'EURUSD', 401, 'buy', 60_000, 20_000, 10_000,
                    108_066, 108_010, 1, 100_000, 17, 3967, 5527)
PLAN = ClosePlan(71, 10, 40_000)
SEED = Book(POSITION, PLAN, revision=0, as_of_s=10)
FIRST = Deal(501, 71, 401, 12, 20_000, 108_086, 3)
SECOND = Deal(502, 71, 401, 15, 20_000, 107_966, 4)


def proof_for(book, revision, at_s, deals=(), *, terminal=False, withdrawn=0):
    p = book.position
    closed = sum(d.volume_e6 for d in deals)
    remaining = p.volume_e6 - closed
    return CloseProof(p.scope, p.symbol, p.position_id, book.plan.close_id, revision, at_s, True, terminal,
                      book.plan.volume_e6 - closed - withdrawn, withdrawn, remaining, remaining > 0,
                      p.stop_points if remaining > 0 else None, deals)
