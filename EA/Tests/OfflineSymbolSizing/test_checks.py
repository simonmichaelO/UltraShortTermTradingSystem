from dataclasses import replace
import json
from pathlib import Path
import unittest

from fixture_oracle import (
    INSTRUMENTS, LOT_E6, Account, Binding, Catalog, HypotheticalCosts, ObservedSymbol,
    Profile, Result, Scope, VolumeGrid, check_fixture,
)

MIN_E6 = LOT_E6 // 100  # exactly 0.01 lot


class OfflineSymbolSizingTests(unittest.TestCase):
    def setUp(self):
        scope = Scope("fixture-plain", "USD")
        # Deliberately invented properties; Market is not inferred from a suffix.
        bindings = tuple(Binding(code, code, "Market") for code in INSTRUMENTS)
        self.profile = Profile(scope, bindings)
        self.catalog = Catalog(scope, tuple(ObservedSymbol(
            item.instrument, item.exact_name, item.execution, VolumeGrid(MIN_E6, 10 * MIN_E6, MIN_E6),
        ) for item in bindings))
        self.account = Account(scope, equity_minor=1000, existing_risk_minor=0)
        self.costs = HypotheticalCosts(scope, "EURUSD", MIN_E6, new_loss_minor=50, projected_used_margin_minor=100)

    def check(self, instrument="EURUSD", wanted_e6=MIN_E6, **changes):
        values = dict(profile=self.profile, catalog=self.catalog, account=self.account, costs=self.costs)
        values.update(changes)
        return check_fixture(instrument, wanted_e6, **values)

    def assert_rejects(self, result, *reasons):
        self.assertEqual(result, Result(reasons))
        self.assertFalse(result.fits_fixture)
        self.assertIsNone(result.tested_volume_e6)

    def catalog_with(self, index=0, **changes):
        rows = list(self.catalog.symbols)
        rows[index] = replace(rows[index], **changes)
        return replace(self.catalog, symbols=tuple(rows))

    def test_only_the_eight_configured_canonical_instruments_are_accepted(self):
        self.assertEqual(INSTRUMENTS, ("EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD", "AUDUSD", "NZDUSD", "XAUUSD"))
        self.assert_rejects(self.check(instrument="BTCUSD"), "unsupported_instrument")
        self.assert_rejects(self.check(instrument="eurusd"), "unsupported_instrument")

    def test_plain_and_suffixed_fixture_profiles_are_both_explicit_mappings(self):
        plain = self.check()
        self.assertTrue(plain.fits_fixture)
        self.assertEqual(plain.matched_fixture_name, "EURUSD")
        scope = Scope("fixture-suffixed", "USD")
        profile = Profile(scope, tuple(replace(item, exact_name=item.exact_name + "m", execution="Instant")
                                       for item in self.profile.bindings))
        # Both lookalike sets are visible. Only the configured exact alias counts.
        suffixed = tuple(replace(row, exact_name=row.exact_name + "m", execution="Instant")
                         for row in self.catalog.symbols)
        catalog = Catalog(scope, self.catalog.symbols + suffixed)
        costs = replace(self.costs, scope=scope, exact_name="EURUSDm")
        result = self.check(profile=profile, catalog=catalog, account=replace(self.account, scope=scope), costs=costs)
        self.assertTrue(result.fits_fixture)
        self.assertEqual(result.matched_fixture_name, "EURUSDm")

    def test_unknown_fixture_scope_is_refused(self):
        profile = replace(self.profile, scope=Scope("not-a-fixture", "USD"))
        self.assert_rejects(self.check(profile=profile), "invalid_fixture_scope")

    def test_other_account_catalog_or_currency_cannot_be_borrowed(self):
        other = replace(self.catalog, scope=Scope("fixture-other", "USD"))
        self.assert_rejects(self.check(catalog=other), "fixture_scope_mismatch")
        other_currency = replace(self.account, scope=replace(self.account.scope, currency="EUR"))
        self.assert_rejects(self.check(account=other_currency), "fixture_scope_mismatch")

    def test_valid_eur_fixture_checks_its_own_minor_units_without_fx_conversion(self):
        scope = Scope("fixture-euro", "EUR")
        result = self.check(profile=replace(self.profile, scope=scope), catalog=replace(self.catalog, scope=scope),
                            account=Account(scope, 1000, 300), costs=HypotheticalCosts(scope, "EURUSD", MIN_E6, 100, 700))
        self.assertTrue(result.fits_fixture)

    def test_all_eight_bindings_are_required(self):
        shorter = replace(self.profile, bindings=self.profile.bindings[:-1])
        self.assert_rejects(self.check(profile=shorter), "invalid_fixture_bindings")
        missing_unselected = replace(self.catalog, symbols=self.catalog.symbols[:-1])
        self.assert_rejects(self.check(catalog=missing_unselected), "missing_exact_symbol")

    def test_duplicate_instruments_and_aliases_are_refused(self):
        first, *rest = self.profile.bindings
        for change in ({"instrument": rest[-1].instrument}, {"exact_name": rest[-1].exact_name}):
            with self.subTest(change=change):
                profile = replace(self.profile, bindings=(replace(first, **change), *rest))
                self.assert_rejects(self.check(profile=profile), "invalid_fixture_bindings")

    def test_no_guessing_suffix_case_or_whitespace(self):
        for name in ("EURUSDm", "eurusd", "EURUSD "):
            with self.subTest(name=name):
                self.assert_rejects(self.check(catalog=self.catalog_with(exact_name=name)), "missing_exact_symbol")

    def test_duplicate_exact_observation_is_not_disambiguated(self):
        duplicate = replace(self.catalog, symbols=(*self.catalog.symbols, self.catalog.symbols[0]))
        self.assert_rejects(self.check(catalog=duplicate), "ambiguous_exact_symbol")

    def test_exact_name_does_not_override_wrong_fixture_instrument(self):
        self.assert_rejects(self.check(catalog=self.catalog_with(instrument="GBPUSD")), "instrument_mismatch")

    def test_missing_or_mismatched_mode_is_not_inferred_from_alias(self):
        for mode in (None, "Instant", "market"):
            with self.subTest(mode=mode):
                self.assert_rejects(self.check(catalog=self.catalog_with(execution=mode)), "execution_missing_or_mismatched")

    def test_malformed_grids_fail_closed(self):
        for grid in (VolumeGrid(0, 100_000, MIN_E6), VolumeGrid(MIN_E6, 100_000, 0),
                     VolumeGrid(MIN_E6, 9_000, MIN_E6), VolumeGrid(9_000, 100_000, MIN_E6),
                     VolumeGrid(MIN_E6, 100_001, MIN_E6)):
            with self.subTest(grid=grid):
                self.assert_rejects(self.check(catalog=self.catalog_with(grid=grid)), "invalid_volume_grid")

    def test_requested_volume_below_minimum_is_never_rounded_up(self):
        self.assert_rejects(self.check(wanted_e6=MIN_E6 - 1), "below_minimum_volume")

    def test_above_grid_ceiling_is_refused_not_silently_clamped(self):
        self.assert_rejects(self.check(wanted_e6=10 * MIN_E6 + 1), "above_maximum_volume")

    def test_floor_stays_at_or_below_request_on_the_exact_grid(self):
        for wanted, expected in ((10_000, 10_000), (15_005, 10_000), (20_000, 20_000),
                                 (20_001, 20_000), (99_999, 90_000), (100_000, 100_000)):
            with self.subTest(wanted=wanted):
                result = self.check(wanted_e6=wanted, costs=replace(self.costs, volume_e6=expected))
                self.assertTrue(result.fits_fixture)
                self.assertEqual(result.tested_volume_e6, expected)
                self.assertLessEqual(result.tested_volume_e6, wanted)
                self.assertLess(wanted - result.tested_volume_e6, MIN_E6)

    def test_allowed_grid_can_be_finer_than_one_hundredth_of_a_lot(self):
        catalog = self.catalog_with(grid=VolumeGrid(2_500, 75_000, 2_500))
        result = self.check(wanted_e6=13_333, catalog=catalog, costs=replace(self.costs, volume_e6=12_500))
        self.assertTrue(result.fits_fixture)
        self.assertEqual(result.tested_volume_e6, 12_500)

    def test_noninteger_or_invalid_volume_is_not_truncated(self):
        for wanted in (True, -1, 0, 10_000.1, "10000", None):
            with self.subTest(wanted=wanted):
                self.assert_rejects(self.check(wanted_e6=wanted), "invalid_requested_volume")

    def test_missing_costs_do_not_default_to_zero(self):
        self.assert_rejects(self.check(costs=None), "missing_candidate_costs")

    def test_costs_must_be_for_exact_floored_volume_name_and_scope(self):
        for costs in (replace(self.costs, volume_e6=15_005), replace(self.costs, exact_name="EURUSDm"),
                      replace(self.costs, scope=Scope("fixture-other", "USD")),
                      replace(self.costs, scope=Scope("fixture-plain", "EUR"))):
            with self.subTest(costs=costs):
                self.assert_rejects(self.check(wanted_e6=15_005, costs=costs), "costs_for_different_candidate")

    def test_invalid_equity_existing_risk_and_cost_amounts_are_refused(self):
        for changes in ({"equity_minor": 0}, {"existing_risk_minor": -1}, {"equity_minor": True},
                        {"equity_minor": float("nan")}):
            with self.subTest(account=changes):
                self.assert_rejects(self.check(account=replace(self.account, **changes)), "invalid_account_amounts")
        for changes in ({"new_loss_minor": 0}, {"new_loss_minor": True}, {"projected_used_margin_minor": -1},
                        {"projected_used_margin_minor": None}, {"new_loss_minor": float("inf")}):
            with self.subTest(costs=changes):
                self.assert_rejects(self.check(costs=replace(self.costs, **changes)), "invalid_candidate_costs")

    def test_risk_budget_is_not_rounded_up_to_next_minor_unit(self):
        # Synthetic $10.05 equity gives a modeled $1.005 cap, not $1.01.
        account = replace(self.account, equity_minor=1005)
        self.assertTrue(self.check(account=account, costs=replace(self.costs, new_loss_minor=100)).fits_fixture)
        self.assert_rejects(self.check(account=account, costs=replace(self.costs, new_loss_minor=101)), "per_position_limit")

    def test_gold_fixture_rejects_minimum_lot_that_exceeds_the_risk_cap(self):
        costs = HypotheticalCosts(self.account.scope, "XAUUSD", MIN_E6, 101, 700)
        self.assert_rejects(self.check(instrument="XAUUSD", costs=costs), "per_position_limit")

    def test_minimum_lot_vector_matrix_covers_below_at_and_above_each_cap(self):
        vectors = json.loads(Path(__file__).with_name("minimum_lot_cases.json").read_text(encoding="utf-8"))
        self.assertEqual(vectors["provenance"], "synthetic_test_vectors")
        self.assertEqual(vectors["schema_version"], 1)
        self.assertEqual(vectors["candidate_e6"], MIN_E6)
        self.assertEqual(vectors["currency"], self.account.scope.currency)
        self.assertEqual(len(vectors["cases"]), 11)
        for case in vectors["cases"]:
            with self.subTest(case=case["name"]):
                account = replace(self.account, equity_minor=vectors["equity_minor"], existing_risk_minor=case["existing_risk_minor"])
                costs = replace(self.costs, new_loss_minor=case["loss_minor"], projected_used_margin_minor=case["projected_margin_minor"])
                result = self.check(account=account, costs=costs)
                if case["reasons"]:
                    self.assert_rejects(result, *case["reasons"])
                else:
                    self.assertTrue(result.fits_fixture)
                    self.assertEqual(result.tested_volume_e6, MIN_E6)


if __name__ == "__main__":
    unittest.main()
