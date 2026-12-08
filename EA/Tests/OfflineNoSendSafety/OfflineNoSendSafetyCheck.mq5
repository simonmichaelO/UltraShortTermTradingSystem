#property description "Tickframe v0.3 no-send safety; synthetic compile-only checkpoint."
#include <USTS\Risk\OfflineEntryGate.mqh>

struct UstsV3Fixture
  {
   UstsOfflineProfileV2 profile;
   UstsOfflineCatalog catalog;
   UstsV3Book book;
   UstsV3Day day;
   UstsV3Mark mark;
   UstsV3BookProof proof;
   UstsV3QuoteWindow market;
   UstsV3Cost cost;
  };

struct UstsV3Tally
  {
   int checked;
   int failed;
  };

void UstsV3Check(const string label, const bool ok, UstsV3Tally &tally)
  {
   ++tally.checked;
   if(!ok)
     {
      ++tally.failed;
      Print("FAIL ", label);
     }
  }

void UstsV3FixtureScope(UstsOfflineScope &scope)
  {
   scope.fixture_id = "fixture-safety-three";
   scope.currency = "USD";
  }

void UstsV3FixtureProof(UstsV3Fixture &fixture, const long revision, const long at_s, const long intent_id,
                         const long working_e6, const long filled_e6, const long withdrawn_e6, const bool terminal)
  {
   UstsV3FixtureScope(fixture.proof.scope);
   fixture.proof.revision = revision;
   fixture.proof.at_s = at_s;
   fixture.proof.complete = true;
   fixture.proof.exposure_accounted = true;
   fixture.proof.protection_known_good = true;
   fixture.proof.intent_id = intent_id;
   fixture.proof.working_e6 = working_e6;
   fixture.proof.filled_e6 = filled_e6;
   fixture.proof.withdrawn_e6 = withdrawn_e6;
   fixture.proof.definitive_terminal = terminal;
  }

bool UstsV3FixtureMark(UstsV3Fixture &fixture, const long at_s, const long equity_cents, const bool midnight)
  {
   UstsV3FixtureScope(fixture.mark.scope);
   fixture.mark.at_s = at_s;
   fixture.mark.equity_cents = equity_cents;
   fixture.mark.clock_verified = true;
   fixture.mark.coverage_verified = true;
   fixture.mark.midnight_verified = midnight;
   return UstsV3ObserveMark(fixture.day, fixture.book, fixture.mark);
  }

bool UstsV3LoadFixture(UstsV3Fixture &fixture, const string selected, const long equity_cents)
  {
   const string codes[10] = {"EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD",
                             "AUDUSD", "NZDUSD", "XAUUSD", "BTCUSD", "ETHUSD"};
   UstsV3FixtureScope(fixture.profile.scope);
   UstsV3FixtureScope(fixture.catalog.scope);
   UstsV3FixtureScope(fixture.market.scope);
   UstsV3FixtureScope(fixture.cost.scope);
   fixture.profile.binding_count = 10;
   fixture.catalog.row_count = 10;
   for(int i = 0; i < 10; ++i)
     {
      const string alias = "sim." + codes[i];
      fixture.profile.bindings[i].instrument = codes[i];
      fixture.profile.bindings[i].exact_name = alias;
      fixture.profile.bindings[i].execution = "Instant";
      fixture.catalog.rows[9 - i].instrument = codes[i];
      fixture.catalog.rows[9 - i].exact_name = alias;
      fixture.catalog.rows[9 - i].execution = "Instant";
     }
   const long start = USTS_V3_DAY_SECONDS; // The fictional Saturday boundary.
   const long at_s = start + 3600;
   fixture.market.at_s = at_s;
   fixture.market.quote_s = at_s;
   fixture.market.starts_s = at_s;
   fixture.market.ends_s = at_s + 600;
   fixture.market.exact_name = "sim." + selected;
   fixture.market.mode = USTS_V3_SESSION_OPEN;
   fixture.market.session_verified = true;
   fixture.market.calendar_healthy = true;
   fixture.market.spread_ticks = 4;
   fixture.cost.at_s = at_s;
   fixture.cost.exact_name = fixture.market.exact_name;
   fixture.cost.min_e6 = 30000; // Invented grid, not product specifications.
   fixture.cost.step_e6 = 10000;
   fixture.cost.candidate_e6 = 30000;
   fixture.cost.stop_loss_before_costs_cents = 80;
   fixture.cost.spread_cents = 8;
   fixture.cost.slippage_cents = 7;
   fixture.cost.fees_and_funding_cents = 5;
   fixture.cost.existing_risk_cents = 300;
   fixture.cost.projected_used_margin_cents = 660;
   fixture.cost.extra_margin_stress_cents = 40;
   UstsV3InitBook(fixture.book, fixture.profile.scope, selected);
   UstsV3InitDay(fixture.day, fixture.profile.scope);
   UstsV3FixtureProof(fixture, 1, at_s, 0, 0, 0, 0, false);
   return UstsV3FixtureMark(fixture, start, equity_cents, true)
          && UstsV3FixtureMark(fixture, at_s, equity_cents, false)
          && UstsV3ReconcileMock(fixture.book, fixture.proof);
  }

ENUM_USTS_V3_VETO UstsV3FixtureGate(const UstsV3Fixture &fixture, const string requested)
  {
   return UstsV3Evaluate(requested, fixture.book, fixture.day, fixture.profile,
                        fixture.catalog, fixture.market, fixture.cost);
  }

void UstsV3FixtureExpect(const string label, const UstsV3Fixture &fixture, const string requested,
                          const ENUM_USTS_V3_VETO expected, UstsV3Tally &tally)
  {
   const ENUM_USTS_V3_VETO got = UstsV3FixtureGate(fixture, requested);
   UstsV3Check(label, got == expected, tally);
   if(got != expected)
      Print("expected ", (int)expected, ", got ", (int)got);
  }

void UstsV3CheckPending(UstsV3Tally &tally)
  {
   UstsV3Fixture fixture;
   UstsV3Check("load pending fixture", UstsV3LoadFixture(fixture, "BTCUSD", 1000), tally);
   const long at_s = fixture.market.at_s;
   UstsV3Check("default Off needs no new attempt", UstsV3Phase(fixture.book, at_s) == USTS_V3_OFF_CONFIRMED, tally);
   UstsV3Check("expired book is not confirmed Off", UstsV3Phase(fixture.book, at_s + 4) == USTS_V3_RECOVERY_PENDING, tally);
   UstsV3Check("arm synthetic auto", UstsV3ArmFixture(fixture.book, fixture.day, at_s), tally);
   UstsV3FixtureExpect("candidate fits before mock intent", fixture, "BTCUSD", USTS_V3_FITS_FIXTURE, tally);
   UstsV3Check("record intent once", UstsV3RecordMockIntent(fixture.book, at_s, 10, 30000, 100, 700), tally);
   UstsV3Off(fixture.book);
   UstsV3LoseBook(fixture.book);
   UstsV3Check("Off not falsely confirmed after loss of acknowledgement",
               UstsV3Phase(fixture.book, at_s) == USTS_V3_RECOVERY_PENDING && fixture.book.reserved_loss_cents == 100
               && fixture.book.reserved_projected_margin_cents == 700, tally);
   UstsV3Check("no retry or second intent while unresolved",
               !UstsV3RecordMockIntent(fixture.book, at_s, 10, 30000, 100, 700)
               && !UstsV3RecordMockIntent(fixture.book, at_s, 11, 30000, 100, 700), tally);
   UstsV3FixtureProof(fixture, 2, at_s, 0, 0, 0, 0, false);
   UstsV3Check("an empty working list is not proof of no fill", !UstsV3ReconcileMock(fixture.book, fixture.proof)
               && fixture.book.active_id == 10, tally);
   UstsV3FixtureProof(fixture, 3, at_s, 10, 10000, 15000, 5000, false);
   UstsV3Check("partial fill keeps reservation", UstsV3ReconcileMock(fixture.book, fixture.proof)
               && fixture.book.active_id == 10 && fixture.book.reserved_loss_cents == 100, tally);
   UstsV3FixtureProof(fixture, 3, at_s, 10, 0, 25000, 5000, true);
   UstsV3Check("duplicate revision cannot release", !UstsV3ReconcileMock(fixture.book, fixture.proof), tally);
   UstsV3FixtureProof(fixture, 4, at_s, 10, 30000, 0, 0, false);
   UstsV3Check("agent must not roll back confirmed fills", !UstsV3ReconcileMock(fixture.book, fixture.proof)
               && fixture.book.filled_floor_e6 == 15000, tally);
   UstsV3FixtureProof(fixture, 5, at_s, 10, 10000, 15000, 5000, true);
   UstsV3Check("terminal proof with a working balance refused", !UstsV3ReconcileMock(fixture.book, fixture.proof), tally);
   UstsV3FixtureProof(fixture, 6, at_s, 10, 0, 25000, 4000, true);
   UstsV3Check("quantity must balance exactly", !UstsV3ReconcileMock(fixture.book, fixture.proof), tally);
   UstsV3FixtureProof(fixture, 7, at_s, 10, 0, 25000, 5000, false);
   UstsV3Check("zero working without terminal proof remains unresolved",
               UstsV3ReconcileMock(fixture.book, fixture.proof) && fixture.book.active_id == 10, tally);
   UstsV3FixtureProof(fixture, 8, at_s, 10, 0, 25000, 5000, true);
   fixture.proof.scope.fixture_id = "fixture-foreign";
   UstsV3Check("foreign proof cannot clear intent", !UstsV3ReconcileMock(fixture.book, fixture.proof), tally);
   UstsV3FixtureScope(fixture.proof.scope);
   fixture.proof.protection_known_good = false;
   UstsV3Check("fill racing Off without confirmed protection stays blocked",
               UstsV3ReconcileMock(fixture.book, fixture.proof) && fixture.book.active_id == 10
               && !UstsV3ArmFixture(fixture.book, fixture.day, at_s), tally);
   UstsV3FixtureProof(fixture, 9, at_s, 10, 0, 25000, 5000, true);
   fixture.proof.exposure_accounted = false;
   UstsV3Check("a looked-up fill is not yet included risk", UstsV3ReconcileMock(fixture.book, fixture.proof)
               && fixture.book.reserved_projected_margin_cents == 700, tally);
   UstsV3FixtureProof(fixture, 10, at_s, 10, 0, 25000, 5000, true);
   UstsV3Check("definitive proof with joined protected exposure settles",
               UstsV3ReconcileMock(fixture.book, fixture.proof) && fixture.book.active_id == 0
               && fixture.book.reserved_loss_cents == 0 && fixture.book.reserved_projected_margin_cents == 0, tally);
   UstsV3Check("no rearm merely because exit from hold is known", UstsV3Phase(fixture.book, at_s) == USTS_V3_OFF_CONFIRMED, tally);
   UstsV3FixtureExpect("Off still vetoes after reconcile", fixture, "BTCUSD", USTS_V3_NOT_ARMED, tally);
   UstsV3Check("new arm, but old intent id still refused", UstsV3ArmFixture(fixture.book, fixture.day, at_s)
               && !UstsV3RecordMockIntent(fixture.book, at_s, 10, 30000, 100, 700), tally);
   UstsV3Check("next distinct mock intent", UstsV3RecordMockIntent(fixture.book, at_s, 11, 30000, 100, 700), tally);
   UstsV3LoseCoverage(fixture.day, fixture.book);
   const long next_day = 2 * USTS_V3_DAY_SECONDS;
   UstsV3Check("new broker day cannot discard pending exposure", UstsV3FixtureMark(fixture, next_day, 1000, true)
               && fixture.book.active_id == 11 && fixture.book.reserved_loss_cents == 100, tally);
   UstsV3FixtureProof(fixture, 11, next_day, 0, 0, 0, 0, false);
   UstsV3Check("new day without intent resolution stays off", !UstsV3ReconcileMock(fixture.book, fixture.proof)
               && !UstsV3ArmFixture(fixture.book, fixture.day, next_day), tally);
  }

void UstsV3CheckWindowsAndCost(UstsV3Tally &tally)
  {
   UstsV3Fixture fixture;
   UstsV3Check("load cost fixture", UstsV3LoadFixture(fixture, "ETHUSD", 1000), tally);
   const long at_s = fixture.market.at_s;
   UstsV3Check("arm for window checks", UstsV3ArmFixture(fixture.book, fixture.day, at_s), tally);
   UstsV3FixtureExpect("open edge and all cap equalities fit", fixture, "ETHUSD", USTS_V3_FITS_FIXTURE, tally);
   UstsV3FixtureExpect("no alternate entry symbol", fixture, "BTCUSD", USTS_V3_NOT_SELECTED, tally);
   fixture.catalog.row_count = 9;
   UstsV3FixtureExpect("unselected binding still mandatory", fixture, "ETHUSD", USTS_V3_MAPPING_REJECTED, tally);
   fixture.catalog.row_count = 10;
   fixture.market.exact_name = "Sim.ETHUSD";
   UstsV3FixtureExpect("exact selected quote alias required", fixture, "ETHUSD", USTS_V3_MAPPING_REJECTED, tally);
   fixture.market.exact_name = "sim.ETHUSD";
   fixture.market.ends_s = at_s;
   UstsV3FixtureExpect("window end excluded", fixture, "ETHUSD", USTS_V3_SESSION_BLOCKED, tally);
   fixture.market.ends_s = at_s + 600;
   fixture.market.starts_s = at_s + 1;
   UstsV3FixtureExpect("one second before window", fixture, "ETHUSD", USTS_V3_SESSION_BLOCKED, tally);
   fixture.market.starts_s = at_s;
   fixture.market.quote_s = at_s - 1;
   UstsV3FixtureExpect("one-second-old quote predates reopen", fixture, "ETHUSD", USTS_V3_QUOTE_UNUSABLE, tally);
   fixture.market.starts_s = at_s - 10;
   fixture.market.quote_s = at_s - 3;
   UstsV3FixtureExpect("freshness limit inclusive", fixture, "ETHUSD", USTS_V3_FITS_FIXTURE, tally);
   fixture.market.quote_s = at_s - 4;
   UstsV3FixtureExpect("stale quote refused", fixture, "ETHUSD", USTS_V3_QUOTE_UNUSABLE, tally);
   fixture.market.quote_s = at_s + 1;
   UstsV3FixtureExpect("future quote refused", fixture, "ETHUSD", USTS_V3_QUOTE_UNUSABLE, tally);
   fixture.market.quote_s = at_s;
   fixture.market.mode = USTS_V3_SESSION_CLOSE_ONLY;
   UstsV3FixtureExpect("close only is not open", fixture, "ETHUSD", USTS_V3_SESSION_BLOCKED, tally);
   fixture.market.mode = USTS_V3_SESSION_QUOTE_ONLY;
   UstsV3FixtureExpect("quote only is not open", fixture, "ETHUSD", USTS_V3_SESSION_BLOCKED, tally);
   fixture.market.mode = USTS_V3_SESSION_MAINTENANCE;
   UstsV3FixtureExpect("maintenance despite advancing quotes", fixture, "ETHUSD", USTS_V3_SESSION_BLOCKED, tally);
   fixture.market.mode = USTS_V3_SESSION_CLOSED;
   UstsV3FixtureExpect("closed session despite a quote", fixture, "ETHUSD", USTS_V3_SESSION_BLOCKED, tally);
   fixture.market.mode = USTS_V3_SESSION_OPEN;
   fixture.market.session_verified = false;
   UstsV3FixtureExpect("unknown venue window", fixture, "ETHUSD", USTS_V3_SESSION_BLOCKED, tally);
   fixture.market.session_verified = true;
   fixture.market.calendar_healthy = false;
   UstsV3FixtureExpect("no weekend calendar bypass", fixture, "ETHUSD", USTS_V3_CALENDAR_UNVERIFIED, tally);
   fixture.market.calendar_healthy = true;
   fixture.market.spread_ticks = 9;
   UstsV3FixtureExpect("spread veto", fixture, "ETHUSD", USTS_V3_SPREAD_WIDE, tally);
   fixture.market.spread_ticks = 8;
   fixture.cost.candidate_e6 = 29000;
   UstsV3FixtureExpect("never round up", fixture, "ETHUSD", USTS_V3_VOLUME_REFUSED, tally);
   fixture.cost.candidate_e6 = 30000;
   fixture.cost.at_s = at_s - 1;
   UstsV3FixtureExpect("wrong cost snapshot", fixture, "ETHUSD", USTS_V3_COST_UNVERIFIED, tally);
   fixture.cost.at_s = at_s;
   fixture.cost.slippage_cents = 8;
   UstsV3FixtureExpect("stressed minimum exceeds $1", fixture, "ETHUSD", USTS_V3_SINGLE_RISK, tally);
   fixture.cost.slippage_cents = 7;
   fixture.cost.existing_risk_cents = 301;
   UstsV3FixtureExpect("existing exposure plus candidate exceeds $4", fixture, "ETHUSD", USTS_V3_AGGREGATE_RISK, tally);
   fixture.cost.existing_risk_cents = 300;
   fixture.cost.extra_margin_stress_cents = 41;
   UstsV3FixtureExpect("stress lifts projected margin above $7", fixture, "ETHUSD", USTS_V3_MARGIN_RISK, tally);
   UstsV3Check("two valid partial legs fit the mock grid", UstsV3CloseFitsGrid(60000, 30000, 30000, 10000), tally);
   UstsV3Check("too-small remainder refused", !UstsV3CloseFitsGrid(50000, 30000, 30000, 10000), tally);
   UstsV3Check("off-grid close refused", !UstsV3CloseFitsGrid(70000, 30001, 30000, 10000), tally);
   UstsV3Check("entire fictional volume fits without residual", UstsV3CloseFitsGrid(50000, 50000, 30000, 10000), tally);
  }

void UstsV3CheckDaily(UstsV3Tally &tally)
  {
   UstsV3Fixture fixture;
   UstsV3Check("load daily fixture", UstsV3LoadFixture(fixture, "BTCUSD", 1000), tally);
   const long at_s = fixture.market.at_s;
   UstsV3Check("auto before target", UstsV3ArmFixture(fixture.book, fixture.day, at_s), tally);
   UstsV3Check("$159.99 is below target", UstsV3FixtureMark(fixture, at_s + 1, 15999, false)
               && !fixture.day.target && fixture.book.armed, tally);
   UstsV3Check("$160.00 reaches target and disarms", UstsV3FixtureMark(fixture, at_s + 2, 16000, false)
               && fixture.day.target && !fixture.book.armed, tally);
   UstsV3Check("$96.01 not yet a 40 percent loss", UstsV3FixtureMark(fixture, at_s + 3, 9601, false)
               && !fixture.day.drawdown && fixture.day.target, tally);
   UstsV3Check("$96.00 is 40 percent off peak", UstsV3FixtureMark(fixture, at_s + 4, 9600, false)
               && fixture.day.drawdown && !UstsV3ArmFixture(fixture.book, fixture.day, at_s + 4), tally);
   UstsV3LoseCoverage(fixture.day, fixture.book);
   const long sunday = 2 * USTS_V3_DAY_SECONDS;
   const long monday = 3 * USTS_V3_DAY_SECONDS;
   UstsV3Check("ordinary date change does not clear", !UstsV3FixtureMark(fixture, sunday, 1100, false)
               && fixture.day.drawdown && fixture.day.target, tally);
   UstsV3Check("midday label does not reset", !UstsV3FixtureMark(fixture, sunday + 3, 1100, true)
               && fixture.day.drawdown && fixture.day.target, tally);
   UstsV3Check("backdated boundary refused", !UstsV3FixtureMark(fixture, sunday, 1100, true), tally);
   UstsV3Check("verified next baseline clears daily locks, not the switch",
               UstsV3FixtureMark(fixture, monday, 1200, true) && fixture.day.start_cents == 1200
               && !fixture.day.drawdown && !fixture.day.target && !fixture.book.armed, tally);
   UstsV3FixtureProof(fixture, 2, monday - 1, 0, 0, 0, 0, false);
   UstsV3Check("pre-boundary book cannot arm even within age", UstsV3ReconcileMock(fixture.book, fixture.proof)
               && !UstsV3ArmFixture(fixture.book, fixture.day, monday), tally);
   UstsV3FixtureProof(fixture, 3, monday, 0, 0, 0, 0, false);
   UstsV3Check("new proof does not automatically arm", UstsV3ReconcileMock(fixture.book, fixture.proof)
               && UstsV3Phase(fixture.book, monday) == USTS_V3_OFF_CONFIRMED, tally);
   UstsV3Check("explicit rearm only after verified day and book", UstsV3ArmFixture(fixture.book, fixture.day, monday), tally);
  }

void OnStart()
  {
   UstsV3Tally tally;
   tally.checked = 0;
   tally.failed = 0;
   UstsV3CheckPending(tally);
   UstsV3CheckWindowsAndCost(tally);
   UstsV3CheckDaily(tally);
   Print("OFFLINE_NO_SEND_V3 ", tally.checked, " checked; ", tally.failed, " failed");
  }
