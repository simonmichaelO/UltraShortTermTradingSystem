#property description "Tickframe v0.2 ten-symbol mapping; synthetic fixtures only."
#include <USTS\Instruments\OfflineSymbolMapV2.mqh>

// Compile only on Windows. The portable host harness runs the synthetic checks.
struct UstsV2FixtureTally
  {
   int checked;
   int failed;
  };

void UstsV2FixtureRow(UstsOfflineSymbolRow &row, const string instrument,
                      const string name, const string execution)
  {
   row.instrument = instrument;
   row.exact_name = name;
   row.execution = execution;
  }

void UstsV2FixtureLoad(const bool alternate, UstsOfflineProfileV2 &profile, UstsOfflineCatalog &catalog)
  {
   // Independent expected list; do not source coverage from the resolver's own allowlist.
   const string codes[10] = {"EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD",
                             "AUDUSD", "NZDUSD", "XAUUSD", "BTCUSD", "ETHUSD"};
   profile.scope.fixture_id = alternate ? "fixture-ten-alt" : "fixture-ten-main";
   profile.scope.currency = alternate ? "EUR" : "USD";
   profile.binding_count = 10;
   catalog.scope.fixture_id = profile.scope.fixture_id;
   catalog.scope.currency = profile.scope.currency;
   catalog.row_count = 20;
   for(int i = 0; i < 10; ++i)
     {
      const string main_name = "sim." + codes[i];
      const string alt_name = main_name + ".alt";
      UstsV2FixtureRow(catalog.rows[9 - i], codes[i], main_name, "Market");
      UstsV2FixtureRow(catalog.rows[10 + i], codes[i], alt_name, "Instant");
      UstsV2FixtureRow(profile.bindings[i], codes[i], alternate ? alt_name : main_name,
                       alternate ? "Instant" : "Market");
     }
  }

void UstsV2FixtureExpect(const string label, const string requested, const UstsOfflineProfileV2 &profile,
                         const UstsOfflineCatalog &catalog, const ENUM_USTS_OFFLINE_MAP_STATUS expected,
                         const int expected_index, UstsV2FixtureTally &tally)
  {
   const UstsOfflineMapResult actual = UstsResolveOfflineSymbolV2(requested, profile, catalog);
   ++tally.checked;
   if(actual.status != expected || actual.catalog_index != expected_index)
     {
      ++tally.failed;
      Print("FAIL ", label, ": expected ", (int)expected, "/", expected_index,
            ", got ", (int)actual.status, "/", actual.catalog_index);
     }
  }

void UstsV2FixtureReject(const string label, const UstsOfflineProfileV2 &profile, const UstsOfflineCatalog &catalog,
                         const ENUM_USTS_OFFLINE_MAP_STATUS expected, UstsV2FixtureTally &tally)
  {
   // A good first binding must not make other required bindings optional.
   UstsV2FixtureExpect(label, "EURUSD", profile, catalog, expected, -1, tally);
  }

void UstsV2FixtureMatches(UstsV2FixtureTally &tally)
  {
   UstsOfflineProfileV2 profile;
   UstsOfflineCatalog catalog;
   UstsV2FixtureLoad(false, profile, catalog);
   for(int i = 0; i < 10; ++i)
      UstsV2FixtureExpect("main name " + profile.bindings[i].instrument, profile.bindings[i].instrument,
                          profile, catalog, USTS_OFFLINE_MAPPED, 9 - i, tally);
   UstsV2FixtureLoad(true, profile, catalog);
   for(int i = 0; i < 10; ++i)
      UstsV2FixtureExpect("alternate name " + profile.bindings[i].instrument, profile.bindings[i].instrument,
                          profile, catalog, USTS_OFFLINE_MAPPED, 10 + i, tally);

   UstsV2FixtureLoad(false, profile, catalog);
   UstsV2FixtureRow(profile.bindings[0], "ETHUSD", "sim.ETHUSD", "Market");
   UstsV2FixtureRow(profile.bindings[9], "EURUSD", "sim.EURUSD", "Market");
   UstsV2FixtureExpect("reordered profile", "ETHUSD", profile, catalog, USTS_OFFLINE_MAPPED, 0, tally);
   for(int i = 20; i < USTS_OFFLINE_CATALOG_CAPACITY; ++i)
      UstsV2FixtureRow(catalog.rows[i], "", "unrelated.fixture.row", "");
   catalog.row_count = USTS_OFFLINE_CATALOG_CAPACITY;
   UstsV2FixtureExpect("catalog at bound", "BTCUSD", profile, catalog, USTS_OFFLINE_MAPPED, 1, tally);
  }

void UstsV2FixtureProfileChecks(UstsV2FixtureTally &tally)
  {
   UstsOfflineProfileV2 profile;
   UstsOfflineCatalog catalog;
   UstsV2FixtureLoad(false, profile, catalog);
   UstsV2FixtureExpect("not BTCUSDT", "BTCUSDT", profile, catalog, USTS_OFFLINE_UNSUPPORTED_INSTRUMENT, -1, tally);
   UstsV2FixtureExpect("not ETHBTC", "ETHBTC", profile, catalog, USTS_OFFLINE_UNSUPPORTED_INSTRUMENT, -1, tally);
   UstsV2FixtureExpect("no case folding of request", "btcusd", profile, catalog, USTS_OFFLINE_UNSUPPORTED_INSTRUMENT, -1, tally);
   UstsV2FixtureExpect("no trimming of request", "ETHUSD ", profile, catalog, USTS_OFFLINE_UNSUPPORTED_INSTRUMENT, -1, tally);

   profile.scope.fixture_id = "not-a-fixture";
   UstsV2FixtureReject("non-fixture id", profile, catalog, USTS_OFFLINE_INVALID_SCOPE, tally);
   UstsV2FixtureLoad(false, profile, catalog);
   catalog.scope.fixture_id = "fixture-ten-foreign";
   UstsV2FixtureReject("foreign fixture", profile, catalog, USTS_OFFLINE_SCOPE_MISMATCH, tally);
   catalog.scope.fixture_id = profile.scope.fixture_id;
   catalog.scope.currency = "EUR";
   UstsV2FixtureReject("foreign currency", profile, catalog, USTS_OFFLINE_SCOPE_MISMATCH, tally);
   catalog.scope.currency = "usd";
   UstsV2FixtureReject("invalid currency syntax", profile, catalog, USTS_OFFLINE_INVALID_SCOPE, tally);

   UstsV2FixtureLoad(false, profile, catalog);
   profile.binding_count = 8;
   UstsV2FixtureReject("eight-name fallback refused", profile, catalog, USTS_OFFLINE_INVALID_BINDINGS, tally);
   profile.binding_count = 9;
   UstsV2FixtureReject("incomplete ten-name profile", profile, catalog, USTS_OFFLINE_INVALID_BINDINGS, tally);
   profile.binding_count = 11;
   UstsV2FixtureReject("too many bindings", profile, catalog, USTS_OFFLINE_INVALID_BINDINGS, tally);
   profile.binding_count = 10;
   profile.bindings[9].instrument = "BTCUSDT";
   UstsV2FixtureReject("unapproved instrument in profile", profile, catalog, USTS_OFFLINE_INVALID_BINDINGS, tally);
   profile.bindings[9].instrument = "BTCUSD";
   UstsV2FixtureReject("duplicate crypto canonical", profile, catalog, USTS_OFFLINE_INVALID_BINDINGS, tally);
   profile.bindings[9].instrument = "ETHUSD";
   profile.bindings[9].exact_name = "sim.EURUSD";
   UstsV2FixtureReject("duplicate alias across asset classes", profile, catalog, USTS_OFFLINE_INVALID_BINDINGS, tally);
   profile.bindings[9].exact_name = "";
   UstsV2FixtureReject("empty alias", profile, catalog, USTS_OFFLINE_INVALID_BINDINGS, tally);
   profile.bindings[9].exact_name = "sim.ETHUSD ";
   UstsV2FixtureReject("invalid configured name", profile, catalog, USTS_OFFLINE_INVALID_BINDINGS, tally);
   profile.bindings[9].exact_name = "sim.ETHUSD";
   profile.bindings[9].execution = "market";
   UstsV2FixtureReject("unrecognised execution label", profile, catalog, USTS_OFFLINE_INVALID_BINDINGS, tally);
  }

void UstsV2FixtureCatalogChecks(UstsV2FixtureTally &tally)
  {
   UstsOfflineProfileV2 profile;
   UstsOfflineCatalog catalog;
   UstsV2FixtureLoad(false, profile, catalog);
   catalog.row_count = -1;
   UstsV2FixtureReject("negative catalog size", profile, catalog, USTS_OFFLINE_INVALID_CATALOG_SIZE, tally);
   catalog.row_count = USTS_OFFLINE_CATALOG_CAPACITY + 1;
   UstsV2FixtureReject("catalog above bound", profile, catalog, USTS_OFFLINE_INVALID_CATALOG_SIZE, tally);
   catalog.row_count = 0;
   UstsV2FixtureReject("empty catalog", profile, catalog, USTS_OFFLINE_MISSING_EXACT_NAME, tally);

   UstsV2FixtureLoad(false, profile, catalog);
   for(int i = 0; i < 10; ++i)
     {
      const string exact = catalog.rows[i].exact_name;
      catalog.rows[i].exact_name = "unrelated.fixture.row";
      UstsV2FixtureReject("missing " + exact, profile, catalog, USTS_OFFLINE_MISSING_EXACT_NAME, tally);
      catalog.rows[i].exact_name = exact;
     }
   catalog.rows[1].exact_name = "sim.BTCUSD.extra";
   UstsV2FixtureExpect("no suffix guess", "BTCUSD", profile, catalog, USTS_OFFLINE_MISSING_EXACT_NAME, -1, tally);
   catalog.rows[1].exact_name = "SIM.BTCUSD";
   UstsV2FixtureExpect("no case guess", "BTCUSD", profile, catalog, USTS_OFFLINE_MISSING_EXACT_NAME, -1, tally);
   catalog.rows[1].exact_name = "sim.BTCUSD ";
   UstsV2FixtureExpect("no whitespace guess", "BTCUSD", profile, catalog, USTS_OFFLINE_MISSING_EXACT_NAME, -1, tally);
   catalog.rows[1].exact_name = "sim.BTCUSD";

   catalog.rows[19].exact_name = "sim.ETHUSD";
   UstsV2FixtureReject("duplicate ETHUSD alias despite differing metadata", profile, catalog,
                        USTS_OFFLINE_AMBIGUOUS_EXACT_NAME, tally);
   catalog.rows[19].exact_name = "sim.ETHUSD.alt";
   catalog.rows[0].instrument = "BTCUSD";
   UstsV2FixtureReject("exact ETHUSD alias with wrong canonical", profile, catalog,
                        USTS_OFFLINE_INSTRUMENT_MISMATCH, tally);
   catalog.rows[0].instrument = "ETHUSD";
   catalog.rows[0].execution = "";
   UstsV2FixtureReject("missing ETHUSD execution", profile, catalog, USTS_OFFLINE_EXECUTION_MISMATCH, tally);
   catalog.rows[0].execution = "Instant";
   UstsV2FixtureReject("mismatched ETHUSD execution", profile, catalog, USTS_OFFLINE_EXECUTION_MISMATCH, tally);
  }

void OnStart()
  {
   UstsV2FixtureTally tally;
   tally.checked = 0;
   tally.failed = 0;
   UstsV2FixtureMatches(tally);
   UstsV2FixtureProfileChecks(tally);
   UstsV2FixtureCatalogChecks(tally);
   Print("OFFLINE_SYMBOL_MAP_V2 ", tally.checked, " checked; ", tally.failed, " failed");
  }
