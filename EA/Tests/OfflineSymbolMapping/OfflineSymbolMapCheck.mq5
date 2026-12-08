#property description "Tickframe offline symbol mapping check; synthetic fixtures only."
#include <USTS\Instruments\OfflineSymbolMap.mqh>

// Windows acceptance for this handoff is compilation only. No chart attachment.
struct UstsOfflineTally
  {
   int checked;
   int failed;
  };

void UstsFixtureSetRow(UstsOfflineSymbolRow &row, const string instrument,
                       const string name, const string execution)
  {
   row.instrument = instrument;
   row.exact_name = name;
   row.execution = execution;
  }

void UstsFixtureLoad(const bool alternate, UstsOfflineProfile &profile, UstsOfflineCatalog &catalog)
  {
   // Independently enumerate the required set so a resolver typo cannot change these fixtures.
   const string codes[8] = {"EURUSD", "GBPUSD", "USDJPY", "USDCHF", "USDCAD", "AUDUSD", "NZDUSD", "XAUUSD"};
   profile.scope.fixture_id = alternate ? "fixture-alternate" : "fixture-primary";
   profile.scope.currency = "USD";
   profile.binding_count = 8;
   catalog.scope.fixture_id = profile.scope.fixture_id;
   catalog.scope.currency = profile.scope.currency;
   catalog.row_count = 16;
   for(int i = 0; i < 8; ++i)
     {
      const string plain = "sim." + codes[i];
      const string variant = plain + ".alt";
      // Two sets of lookalikes share the catalog. Neither suffix nor order determines the match.
      UstsFixtureSetRow(catalog.rows[7 - i], codes[i], plain, "Market");
      UstsFixtureSetRow(catalog.rows[8 + i], codes[i], variant, "Instant");
      UstsFixtureSetRow(profile.bindings[i], codes[i], alternate ? variant : plain,
                        alternate ? "Instant" : "Market");
     }
  }

void UstsFixtureExpect(const string label, const string requested, const UstsOfflineProfile &profile,
                        const UstsOfflineCatalog &catalog, const ENUM_USTS_OFFLINE_MAP_STATUS expected,
                        const int expected_index, UstsOfflineTally &tally)
  {
   const UstsOfflineMapResult actual = UstsResolveOfflineSymbol(requested, profile, catalog);
   ++tally.checked;
   if(actual.status != expected || actual.catalog_index != expected_index)
     {
      ++tally.failed;
      Print("FAIL ", label, ": expected ", (int)expected, "/", expected_index,
            ", got ", (int)actual.status, "/", actual.catalog_index);
     }
  }

void UstsFixtureReject(const string label, const UstsOfflineProfile &profile, const UstsOfflineCatalog &catalog,
                        const ENUM_USTS_OFFLINE_MAP_STATUS expected, UstsOfflineTally &tally)
  {
   UstsFixtureExpect(label, "EURUSD", profile, catalog, expected, -1, tally);
  }

void UstsFixtureCheckMatches(UstsOfflineTally &tally)
  {
   UstsOfflineProfile profile;
   UstsOfflineCatalog catalog;
   UstsFixtureLoad(false, profile, catalog);
   for(int i = 0; i < 8; ++i)
      UstsFixtureExpect("primary " + profile.bindings[i].instrument, profile.bindings[i].instrument,
                        profile, catalog, USTS_OFFLINE_MAPPED, 7 - i, tally);

   UstsFixtureLoad(true, profile, catalog);
   for(int i = 0; i < 8; ++i)
      UstsFixtureExpect("alternate " + profile.bindings[i].instrument, profile.bindings[i].instrument,
                        profile, catalog, USTS_OFFLINE_MAPPED, 8 + i, tally);

   UstsFixtureLoad(false, profile, catalog);
   UstsFixtureSetRow(profile.bindings[0], "XAUUSD", "sim.XAUUSD", "Market");
   UstsFixtureSetRow(profile.bindings[7], "EURUSD", "sim.EURUSD", "Market");
   UstsFixtureExpect("reordered bindings", "EURUSD", profile, catalog, USTS_OFFLINE_MAPPED, 7, tally);
  }

void UstsFixtureCheckScopeAndBindings(UstsOfflineTally &tally)
  {
   UstsOfflineProfile profile;
   UstsOfflineCatalog catalog;
   UstsFixtureLoad(false, profile, catalog);
   UstsFixtureExpect("ninth instrument", "BTCUSD", profile, catalog, USTS_OFFLINE_UNSUPPORTED_INSTRUMENT, -1, tally);
   UstsFixtureExpect("lowercase instrument", "eurusd", profile, catalog, USTS_OFFLINE_UNSUPPORTED_INSTRUMENT, -1, tally);

   profile.scope.fixture_id = "production";
   UstsFixtureReject("non-fixture profile", profile, catalog, USTS_OFFLINE_INVALID_SCOPE, tally);
   profile.scope.fixture_id = "fixture-";
   UstsFixtureReject("empty fixture id body", profile, catalog, USTS_OFFLINE_INVALID_SCOPE, tally);
   profile.scope.fixture_id = "fixture-Upper";
   UstsFixtureReject("invalid fixture id characters", profile, catalog, USTS_OFFLINE_INVALID_SCOPE, tally);
   profile.scope.fixture_id = "fixture-123456789012345678901234567890123";
   UstsFixtureReject("fixture id too long", profile, catalog, USTS_OFFLINE_INVALID_SCOPE, tally);

   UstsFixtureLoad(false, profile, catalog);
   catalog.scope.currency = "usd";
   UstsFixtureReject("invalid catalog currency", profile, catalog, USTS_OFFLINE_INVALID_SCOPE, tally);
   catalog.scope.currency = "EUR";
   UstsFixtureReject("different currency", profile, catalog, USTS_OFFLINE_SCOPE_MISMATCH, tally);
   catalog.scope.currency = "USD";
   catalog.scope.fixture_id = "fixture-other";
   UstsFixtureReject("foreign fixture catalog", profile, catalog, USTS_OFFLINE_SCOPE_MISMATCH, tally);

   UstsFixtureLoad(false, profile, catalog);
   profile.binding_count = 7;
   UstsFixtureReject("incomplete profile", profile, catalog, USTS_OFFLINE_INVALID_BINDINGS, tally);
   profile.binding_count = 9;
   UstsFixtureReject("too many bindings", profile, catalog, USTS_OFFLINE_INVALID_BINDINGS, tally);
   profile.binding_count = 8;
   profile.bindings[1].instrument = "EURUSD";
   UstsFixtureReject("duplicate canonical", profile, catalog, USTS_OFFLINE_INVALID_BINDINGS, tally);
   profile.bindings[1].instrument = "GBPUSD";
   profile.bindings[1].exact_name = "sim.EURUSD";
   UstsFixtureReject("duplicate configured alias", profile, catalog, USTS_OFFLINE_INVALID_BINDINGS, tally);
   profile.bindings[1].exact_name = "";
   UstsFixtureReject("empty configured alias", profile, catalog, USTS_OFFLINE_INVALID_BINDINGS, tally);
   profile.bindings[1].exact_name = "sim.GBPUSD ";
   UstsFixtureReject("invalid alias character", profile, catalog, USTS_OFFLINE_INVALID_BINDINGS, tally);
   profile.bindings[1].exact_name = "123456789012345678901234567890123";
   UstsFixtureReject("configured alias too long", profile, catalog, USTS_OFFLINE_INVALID_BINDINGS, tally);
   profile.bindings[1].exact_name = "sim.GBPUSD";
   profile.bindings[1].execution = "market";
   UstsFixtureReject("unknown configured execution label", profile, catalog, USTS_OFFLINE_INVALID_BINDINGS, tally);
  }

void UstsFixtureCheckCatalog(UstsOfflineTally &tally)
  {
   UstsOfflineProfile profile;
   UstsOfflineCatalog catalog;
   UstsFixtureLoad(false, profile, catalog);
   catalog.row_count = -1;
   UstsFixtureReject("negative catalog size", profile, catalog, USTS_OFFLINE_INVALID_CATALOG_SIZE, tally);
   catalog.row_count = USTS_OFFLINE_CATALOG_CAPACITY + 1;
   UstsFixtureReject("catalog exceeds bound", profile, catalog, USTS_OFFLINE_INVALID_CATALOG_SIZE, tally);
   catalog.row_count = 0;
   UstsFixtureReject("empty catalog", profile, catalog, USTS_OFFLINE_MISSING_EXACT_NAME, tally);
   for(int i = 16; i < USTS_OFFLINE_CATALOG_CAPACITY; ++i)
      UstsFixtureSetRow(catalog.rows[i], "", "unrelated.fixture.row", "");
   catalog.row_count = USTS_OFFLINE_CATALOG_CAPACITY;
   UstsFixtureExpect("catalog at bound", "EURUSD", profile, catalog, USTS_OFFLINE_MAPPED, 7, tally);

   UstsFixtureLoad(false, profile, catalog);
   catalog.rows[7].exact_name = "sim.EURUSD.extra";
   UstsFixtureReject("no suffix fallback", profile, catalog, USTS_OFFLINE_MISSING_EXACT_NAME, tally);
   catalog.rows[7].exact_name = "Sim.EURUSD";
   UstsFixtureReject("no case fallback", profile, catalog, USTS_OFFLINE_MISSING_EXACT_NAME, tally);
   catalog.rows[7].exact_name = "sim.EURUSD ";
   UstsFixtureReject("no whitespace fallback", profile, catalog, USTS_OFFLINE_MISSING_EXACT_NAME, tally);
   catalog.rows[7].exact_name = "sim.EURUSD";
   catalog.rows[0].exact_name = "sim.XAUUSD.extra";
   UstsFixtureReject("missing unselected binding", profile, catalog, USTS_OFFLINE_MISSING_EXACT_NAME, tally);

   UstsFixtureLoad(false, profile, catalog);
   // The alternate row still has Instant metadata. It cannot disambiguate the duplicated name.
   catalog.rows[8].exact_name = "sim.EURUSD";
   UstsFixtureReject("duplicate exact name", profile, catalog, USTS_OFFLINE_AMBIGUOUS_EXACT_NAME, tally);
   catalog.rows[8].exact_name = "sim.EURUSD.alt";
   catalog.rows[7].instrument = "GBPUSD";
   UstsFixtureReject("exact name but wrong instrument", profile, catalog, USTS_OFFLINE_INSTRUMENT_MISMATCH, tally);
   catalog.rows[7].instrument = "EURUSD";
   catalog.rows[7].execution = "";
   UstsFixtureReject("execution missing", profile, catalog, USTS_OFFLINE_EXECUTION_MISMATCH, tally);
   catalog.rows[7].execution = "Instant";
   UstsFixtureReject("execution mismatch", profile, catalog, USTS_OFFLINE_EXECUTION_MISMATCH, tally);
  }

void OnStart()
  {
   UstsOfflineTally tally;
   tally.checked = 0;
   tally.failed = 0;
   UstsFixtureCheckMatches(tally);
   UstsFixtureCheckScopeAndBindings(tally);
   UstsFixtureCheckCatalog(tally);
   Print("OFFLINE_SYMBOL_MAP ", tally.checked, " checked; ", tally.failed, " failed");
  }
