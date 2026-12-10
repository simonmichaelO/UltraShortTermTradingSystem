"""Six bounded synthetic traces that are never connected to the real market."""

from dataclasses import asdict, replace

from EA.Tests.OfflineExecutionLab.lifecycle import Deal, FEE_PER_SIDE, Lifecycle, Plan, Quote, Terminal

START = Quote(0, 108_060, 108_066, 1, 4)
MARKET = Plan(810, 820, 'EURUSD', 'market', 'buy', 4, 2, 3, 108_076, 108_030)
BUY_LIMIT = replace(MARKET, order_id=811, ticket_id=821, kind='limit', bound=108_058, expires_s=8)
SELL_STOP = replace(MARKET, order_id=812, ticket_id=822, kind='stop', side='sell', eligible_s=1, expires_s=8,
                    trigger=108_045, bound=108_033, stop=108_099)
SELL_LIMIT = replace(MARKET, order_id=813, ticket_id=823, kind='limit', side='sell', eligible_s=1, expires_s=9,
                     bound=108_070, stop=108_110)


def deal_for(lab: Lifecycle, deal_id=901, steps=None) -> Deal:
    p, offer = lab.plan, lab.offer
    if offer is None:
        raise RuntimeError('Fixture lost the expected quote offer.')
    size = offer.max_steps if steps is None else steps
    return Deal(p.order_id, p.ticket_id, p.symbol, deal_id, lab.second, size, offer.price, size * FEE_PER_SIDE, p.stop)


def terminal_for(lab: Lifecycle, reason: str) -> Terminal:
    p, s = lab.plan, lab.state()
    return Terminal(p.order_id, p.ticket_id, p.symbol, lab.second, reason, True,
                    tuple(d.deal_id for d in lab.deals), s.known_filled_steps, s.working_steps)


class Trace:
    def __init__(self, key: str, label: str, description: str, plan: Plan):
        self.lab = Lifecycle(plan, START)
        self.data = dict(key=key, label=label, description=description, plan=asdict(plan), events=[])
        self.record('Plan reserved in the fixture', 'The bounded entry plan reserves its worst-price modeled loss and margin. Nothing is filled.',
                    'plan_reserved', 'plan_reserved')

    def record(self, title, note, result, expected):
        if result != expected:
            raise RuntimeError(f'{self.data["key"]}: {title} returned {result}, expected {expected}.')
        self.data['events'].append(dict(time=self.lab.second, title=title, note=note, result=result,
                                        quote=None if self.lab.quote is None else asdict(self.lab.quote),
                                        offer=None if self.lab.offer is None else asdict(self.lab.offer),
                                        state=asdict(self.lab.state()), deals=[asdict(d) for d in self.lab.deals]))

    def quote(self, second, quote, title, note, expected):
        self.record(title, note, self.lab.observe_second(second, quote), expected)

    def receipt(self, kind, title, note, expected):
        self.record(title, note, self.lab.observe_receipt(kind), expected)

    def deal(self, evidence, title, note, expected='deal_booked'):
        self.record(title, note, self.lab.observe_deal(evidence), expected)

    def terminal(self, evidence, title, note, expected='terminal_verified'):
        self.record(title, note, self.lab.observe_terminal(evidence), expected)


def _market():
    t = Trace('market', 'Market · receipt vs. fill', 'One eligible second and a capped executable price. A receipt, a price offer and a confirmed deal are three different events.', MARKET)
    t.receipt('entry_received', 'Receipt arrives', 'A receipt proves neither a deal nor protection. All 0.04 lots stay reserved.', 'entry_receipt_only')
    t.quote(1, replace(START, second=1), 'Too early to price', 'There is a quote, but the plan has one eligible second: t=2.', 'too_early')
    t.quote(2, Quote(2, 108_063, 108_069, 1, 4), 'Observed ask qualifies', 'The fill model uses the ask plus one point of adverse slippage, giving 108070. This is still a quote offer, not a deal.', 'price_eligible_not_filled')
    t.deal(deal_for(t.lab), 'Deal and original stop joined', 'The mock confirmation agrees with quote, ticket, cost and original stop. 0.04 lots move from working to held; the entry fee is paid once.')
    return t.data


def _gap():
    t = Trace('gap', 'Market · missing quote', 'A missing eligible second expires the pricing window, but the reserve stays until a definitive terminal record.', MARKET)
    t.receipt('entry_received', 'Receipt only', 'Neither price nor executed volume has been established.', 'entry_receipt_only')
    t.quote(2, None, 'No quote in the eligible second', 'There is no executable price. Do not reuse a quote or book a fill.', 'no_quote')
    t.quote(3, Quote(3, 108_064, 108_070, 1, 4), 'Quote returns too late', 'The market window was [2, 3). The return at t=3 cannot become an entry; the unresolved reserve is still held.', 'window_ended_evidence_required')
    t.terminal(terminal_for(t.lab, 'expired'), 'Expiry confirmed, zero deals', 'Matching evidence accounts for all 0.04 lots as withdrawn. Only now does the fixture release their reservation.')
    return t.data


def _limit():
    t = Trace('limit', 'Limit · price ceiling', 'A buy limit cannot fill above its ceiling, including the price adjustment in this fixture.', BUY_LIMIT)
    t.quote(2, Quote(2, 108_052, 108_057, 2, 4), 'Ask touches but priced offer is too high', 'Ask 108057 alone would fit. With the supplied two points of slip the price would be 108059, above the 108058 ceiling.', 'outside_price_bound')
    t.quote(3, Quote(3, 108_050, 108_055, 1, 4), 'Executable price now fits', 'The modeled price is 108056. A limit is a price bound, not a promise of a fill.', 'price_eligible_not_filled')
    evidence = deal_for(t.lab)
    t.deal(replace(evidence, price=108_055), 'Unmatched price refused', 'Even a seemingly better price cannot be booked unless it matches the quote/cost fixture.', 'deal_does_not_join_quote_or_fee')
    t.deal(evidence, 'Only the matching deal books', 'The 108056 confirmation joined to the original stop transfers the reservation once.')
    return t.data


def _stop():
    t = Trace('stop', 'Stop · trigger vs. price', 'A sell stop triggers on the bid. Crossing the trigger is not the same as obtaining a price within the guard.', SELL_STOP)
    t.quote(1, Quote(1, 108_049, 108_055, 1, 4), 'Waiting for the sell trigger', 'The bid is still above 108045, so no trigger or offer is recorded.', 'waiting_for_trigger')
    t.quote(2, Quote(2, 108_026, 108_032, 2, 4), 'Stop triggers outside the price bound', 'The trigger is recorded at t=2. The modeled sell price of 108024 is below the 108033 floor, so no deal is possible on this observation.', 'outside_price_bound')
    t.quote(3, None, 'No new price during the gap', 'Only the observed trigger remains; no fill is backdated or invented during the missing second.', 'no_quote')
    t.quote(4, Quote(4, 108_049, 108_055, 1, 4), 'Trigger stays latched after rebound', 'The original t=2 trigger persists. The current 108048 modeled sell price is within the floor.', 'price_eligible_not_filled')
    t.deal(deal_for(t.lab), 'Observed offer is confirmed', 'The joined deal uses the later observed bid side, not the original trigger price.')
    return t.data


def _cancel_race():
    t = Trace('cancel', 'Partial fill · cancel race', 'An acknowledged cancellation can race a fill. Only a joined terminal proof releases the working remainder.', SELL_LIMIT)
    t.lab.observe_second(1)
    t.receipt('cancel_requested', 'Cancellation request observed', 'The existing intent remains unresolved. A request is not a terminal outcome.', 'cancel_request_observed')
    t.lab.observe_second(2)
    t.receipt('cancel_received', 'Cancellation receipt arrives', 'The receipt leaves all 0.04 lots reserved. It does not prevent a later confirmed race fill.', 'cancel_receipt_only')
    t.quote(3, Quote(3, 108_075, 108_079, 1, 1), 'One step of modeled liquidity', 'The eligible 108074 price is inside the sell limit, but only 0.01 lots can be priced on this quote.', 'price_eligible_not_filled')
    evidence = deal_for(t.lab)
    t.deal(evidence, 'Partial fill confirmed after cancel receipt', '0.01 lots are held and 0.03 are still reserved. In this fixture, a partial fill can be smaller than the 0.02-lot minimum for a new request.')
    t.lab.observe_second(4)
    t.deal(evidence, 'Duplicate fill changes nothing', 'No extra volume or fee is booked. The old quote is not reused.', 'deal_already_booked')
    end = terminal_for(t.lab, 'withdrawn')
    t.terminal(replace(end, deal_ids=(), filled_steps=0, withdrawn_steps=4), 'All-withdrawn claim refused', 'The claim ignores the confirmed 0.01-lot deal. The remainder stays reserved.', 'terminal_does_not_join_book')
    t.terminal(end, 'Only the remaining 0.03 lots are released', 'The cancellation record agrees with the confirmed deal history. The separate 0.01-lot position stays on the book with its modeled risk and margin.')
    return t.data


def _protection():
    t = Trace('protection', 'Unconfirmed protective stop', 'Matching an entry price and quantity is not enough to treat the position as protected or to clear its reservation.', MARKET)
    t.quote(2, Quote(2, 108_063, 108_069, 1, 2), 'Price eligible; no protection yet', 'The quote supports up to 0.02 lots. A position stop has not been observed.', 'price_eligible_not_filled')
    t.deal(replace(deal_for(t.lab), verified_stop=None), 'Priced leg lacks stop proof', 'The lab keeps the full reserve, blocks new pricing, and does not portray an unprotected account as flat or safe.', 'initial_protection_unconfirmed')
    t.quote(3, None, 'Expiry does not resolve uncertainty', 'The pricing window ended, but the priced leg still lacks joined protection evidence.', 'unconfirmed_protection_hold')
    t.terminal(terminal_for(t.lab, 'expired'), 'Zero-fill claim remains blocked', 'Even a terminal claim with arithmetic that balances cannot discard the unresolved deal evidence. No emergency action is inferred.', 'unconfirmed_protection_hold')
    return t.data


def cases():
    return [_market(), _gap(), _limit(), _stop(), _cancel_race(), _protection()]
