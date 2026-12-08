"""Independent expected outcomes for the fictional weekend timeline and edges."""

from dataclasses import replace
import unittest

from EA.Tests.OfflineSymbolSizing.fixture_oracle import Scope, VolumeGrid
from EA.Tests.OfflineWeekendEligibility.weekend_fixture import (
    Case, Evidence, MinimumCost, Mode, SCOPE, rejection_reasons,
)


VERIFIED = Evidence(True, True, True, True, True, True, False)


def sample(day=1, hour=1, minute=0, symbol="BTCUSD", selected=None, mode=Mode.OPEN, age=1, spread=3,
           evidence=VERIFIED, loss=85, open_risk=0, margin=610):
    # Offsets from a fictional Friday at 00:00 in a test server clock.
    at_s = day * 86400 + hour * 3600 + minute * 60
    minimum = {"BTCUSD": 30_000, "ETHUSD": 200_000}.get(symbol, 20_000)
    return Case(
        SCOPE, symbol if selected is None else selected, symbol, mode, at_s,
        None if age is None else at_s - age, spread, evidence, 1000, open_risk,
        VolumeGrid(minimum, minimum * 100, minimum), minimum,
        MinimumCost(SCOPE, symbol, at_s, minimum, loss, margin),
    )


# Concurrent candidate rows under the same selection demonstrate no automatic switch.
# The offsets are test data and not the Exness schedule.
TIMELINE = (
    ("Fri 20:00 · FX open", sample(0, 20, symbol="EURUSD"), ()),
    ("Sat 01:00 · FX selected but closed", sample(symbol="EURUSD", mode=Mode.CLOSED), ("session_closed",)),
    ("Sat 01:00 · BTC open but not selected", sample(selected="EURUSD"), ("not_selected",)),
    ("Sat 01:01 · BTC explicitly selected", sample(minute=1), ()),
    ("Sat 05:00 · maintenance", sample(hour=5, mode=Mode.MAINTENANCE), ("maintenance",)),
    ("Sat 06:00 · quotes only", sample(hour=6, mode=Mode.QUOTE_ONLY), ("quote_only",)),
    ("Sat 06:01 · closing only", sample(hour=6, minute=1, mode=Mode.CLOSE_ONLY), ("close_only",)),
    ("Sat 06:02 · reopened, old quote", sample(hour=6, minute=2, age=10), ("quote_stale_or_future",)),
    ("Sat 06:03 · positions not reconciled", sample(hour=6, minute=3, evidence=replace(VERIFIED, reconciled=False)),
     ("reconciliation_pending",)),
    ("Sat 06:04 · fresh manual arm missing", sample(hour=6, minute=4, evidence=replace(VERIFIED, manually_armed=False)),
     ("not_armed",)),
    ("Sat 06:05 · spread too wide", sample(hour=6, minute=5, spread=9), ("spread_too_wide",)),
    ("Sat 06:06 · BTC minimum loses $1.01", sample(hour=6, minute=6, loss=101), ("per_position_limit",)),
    ("Sat 06:07 · BTC again inside caps", sample(hour=6, minute=7), ()),
    ("Sun 00:00 · day boundary unverified", sample(2, 0, evidence=replace(VERIFIED, day_verified=False)),
     ("broker_day_unverified",)),
    ("Sun 00:01 · reopened with daily latch active", sample(2, 0, 1, evidence=replace(VERIFIED, daily_latched=True)),
     ("daily_latch_active_or_unknown",)),
    ("Sun 02:00 · ETH weekend calendar unverified", sample(2, 2, symbol="ETHUSD", evidence=replace(VERIFIED, calendar_healthy=False)),
     ("calendar_unverified",)),
    ("Sun 02:01 · ETH selected, exact cap equality", sample(2, 2, 1, "ETHUSD", loss=100, open_risk=300, margin=700), ()),
    ("Sun 02:02 · ETH minimum needs $7.01 margin", sample(2, 2, 2, "ETHUSD", margin=701), ("projected_margin_limit",)),
    ("Sun 02:03 · ETH adds too much to existing exposure", sample(2, 2, 3, "ETHUSD", loss=71, open_risk=330),
     ("aggregate_risk_limit",)),
    ("Mon 00:01 · FX explicitly reselected", sample(3, 0, 1, "EURUSD"), ()),
)


class WeekendFixtureTests(unittest.TestCase):
    def test_friday_to_monday(self):
        self.assertEqual(len(TIMELINE), 20)
        times = [case.at_s for _, case, _ in TIMELINE]
        self.assertEqual(times, sorted(times))
        self.assertEqual([sum(not expected for _, case, expected in TIMELINE if case.at_s // 86400 == day)
                          for day in range(4)], [1, 2, 1, 1])
        for label, case, expected in TIMELINE:
            with self.subTest(step=label):
                self.assertEqual(rejection_reasons(case), expected)

    def test_session_evidence_and_mapping_cannot_be_inferred_from_quote(self):
        seed = sample()
        for case, expected in (
            (replace(seed, mode=Mode.UNKNOWN), "session_unknown"),
            (replace(seed, evidence=replace(VERIFIED, session_verified=False)), "session_unknown"),
            (replace(seed, evidence=replace(VERIFIED, full_mapping=False)), "mapping_unverified"),
            (replace(seed, selected="ETHBTC"), "unsupported_fixture"),
            (replace(seed, scope=Scope("fixture-other", "USD")), "unsupported_fixture"),
        ):
            with self.subTest(expected=expected, case=case):
                self.assertEqual(rejection_reasons(case), (expected,))

    def test_quotes_fail_closed(self):
        for age, expected in ((None, ("quote_missing_or_invalid",)), (-1, ("quote_stale_or_future",)),
                              (4, ("quote_stale_or_future",)), (3, ())):
            with self.subTest(age=age):
                self.assertEqual(rejection_reasons(sample(age=age)), expected)

    def test_minimum_is_never_rounded_up(self):
        seed = sample(symbol="ETHUSD")
        for volume, expected in ((seed.grid.min_e6 - 1, "below_minimum_volume"),
                                 (seed.grid.min_e6 + 1, "only_minimum_modeled"), (True, "invalid_volume")):
            with self.subTest(volume=volume):
                self.assertEqual(rejection_reasons(replace(seed, candidate_e6=volume)), (expected,))
        self.assertEqual(rejection_reasons(replace(seed, grid=replace(seed.grid, step_e6=0))), ("invalid_volume_grid",))

    def test_costs_must_belong_to_exact_minimum_and_snapshot(self):
        seed = sample()
        for wrong in (replace(seed.cost, symbol="ETHUSD"), replace(seed.cost, volume_e6=seed.candidate_e6 * 2),
                      replace(seed.cost, at_s=seed.at_s - 1), replace(seed.cost, scope=Scope(SCOPE.fixture_id, "EUR"))):
            with self.subTest(wrong=wrong):
                self.assertEqual(rejection_reasons(replace(seed, cost=wrong)), ("cost_for_different_candidate",))
        self.assertEqual(rejection_reasons(replace(seed, cost=None)), ("cost_missing",))
        self.assertEqual(rejection_reasons(replace(seed, cost=replace(seed.cost, modeled_loss_cents=0))), ("cost_invalid",))

    def test_each_cap_below_equal_above_at_ten_dollars(self):
        for cents in (99, 100, 101):
            expected = ("per_position_limit",) if cents > 100 else ()
            self.assertEqual(rejection_reasons(sample(loss=cents)), expected)
        for cents in (399, 400, 401):
            expected = ("aggregate_risk_limit",) if cents > 400 else ()
            self.assertEqual(rejection_reasons(sample(loss=90, open_risk=cents - 90)), expected)
        for cents in (699, 700, 701):
            expected = ("projected_margin_limit",) if cents > 700 else ()
            self.assertEqual(rejection_reasons(sample(margin=cents)), expected)

    def test_no_rounding_up_fractional_budget_and_all_breaches_are_reported(self):
        self.assertEqual(rejection_reasons(replace(sample(loss=100), equity_cents=999)), ("per_position_limit",))
        self.assertEqual(rejection_reasons(sample(loss=101, open_risk=300, margin=701)),
                         ("per_position_limit", "aggregate_risk_limit", "projected_margin_limit"))
        self.assertEqual(rejection_reasons(replace(sample(), equity_cents=0)), ("account_amounts_invalid",))


if __name__ == "__main__":
    unittest.main()
