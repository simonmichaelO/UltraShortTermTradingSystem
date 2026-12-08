#ifndef USTS_OFFLINE_SYMBOL_MAP_V2_MQH
#define USTS_OFFLINE_SYMBOL_MAP_V2_MQH

#include <USTS\Instruments\OfflineSymbolMap.mqh>

// Ten-instrument synthetic schema. This is not a terminal symbol selector.
#define USTS_OFFLINE_V2_INSTRUMENT_COUNT 10

struct UstsOfflineProfileV2
  {
   UstsOfflineScope scope;
   int binding_count;
   UstsOfflineSymbolRow bindings[USTS_OFFLINE_V2_INSTRUMENT_COUNT];
  };

bool UstsOfflineV2Canonical(const string instrument)
  {
   return UstsOfflineCanonical(instrument) || UstsOfflineExact(instrument, "BTCUSD")
          || UstsOfflineExact(instrument, "ETHUSD");
  }

bool UstsOfflineV2BindingsValid(const UstsOfflineProfileV2 &profile)
  {
   if(profile.binding_count != USTS_OFFLINE_V2_INSTRUMENT_COUNT)
      return false;
   // Ten distinct members of the ten-name allowlist imply the full set is present.
   for(int i = 0; i < USTS_OFFLINE_V2_INSTRUMENT_COUNT; ++i)
     {
      if(!UstsOfflineV2Canonical(profile.bindings[i].instrument)
         || !UstsOfflineAliasValid(profile.bindings[i].exact_name)
         || !(UstsOfflineExact(profile.bindings[i].execution, "Market")
              || UstsOfflineExact(profile.bindings[i].execution, "Instant")))
         return false;
      for(int j = 0; j < i; ++j)
         if(UstsOfflineExact(profile.bindings[i].instrument, profile.bindings[j].instrument)
            || UstsOfflineExact(profile.bindings[i].exact_name, profile.bindings[j].exact_name))
            return false;
     }
   return true;
  }

UstsOfflineMapResult UstsResolveOfflineSymbolV2(const string requested, const UstsOfflineProfileV2 &profile,
                                                const UstsOfflineCatalog &catalog)
  {
   if(!UstsOfflineV2Canonical(requested))
      return UstsOfflineOutcome(USTS_OFFLINE_UNSUPPORTED_INSTRUMENT);
   if(!UstsOfflineScopeValid(profile.scope) || !UstsOfflineScopeValid(catalog.scope))
      return UstsOfflineOutcome(USTS_OFFLINE_INVALID_SCOPE);
   if(!UstsOfflineExact(profile.scope.fixture_id, catalog.scope.fixture_id)
      || !UstsOfflineExact(profile.scope.currency, catalog.scope.currency))
      return UstsOfflineOutcome(USTS_OFFLINE_SCOPE_MISMATCH);
   if(!UstsOfflineV2BindingsValid(profile))
      return UstsOfflineOutcome(USTS_OFFLINE_INVALID_BINDINGS);
   if(catalog.row_count < 0 || catalog.row_count > USTS_OFFLINE_CATALOG_CAPACITY)
      return UstsOfflineOutcome(USTS_OFFLINE_INVALID_CATALOG_SIZE);

   int selected_index = -1;
   for(int i = 0; i < USTS_OFFLINE_V2_INSTRUMENT_COUNT; ++i)
     {
      int match = -1;
      for(int row = 0; row < catalog.row_count; ++row)
        {
         if(!UstsOfflineExact(profile.bindings[i].exact_name, catalog.rows[row].exact_name))
            continue;
         if(match >= 0)
            return UstsOfflineOutcome(USTS_OFFLINE_AMBIGUOUS_EXACT_NAME);
         match = row;
        }
      if(match < 0)
         return UstsOfflineOutcome(USTS_OFFLINE_MISSING_EXACT_NAME);
      if(!UstsOfflineExact(profile.bindings[i].instrument, catalog.rows[match].instrument))
         return UstsOfflineOutcome(USTS_OFFLINE_INSTRUMENT_MISMATCH);
      if(!UstsOfflineExact(profile.bindings[i].execution, catalog.rows[match].execution))
         return UstsOfflineOutcome(USTS_OFFLINE_EXECUTION_MISMATCH);
      if(UstsOfflineExact(profile.bindings[i].instrument, requested))
         selected_index = match;
     }
   // Do not publish a partial match or fall back to the eight-name contract.
   if(selected_index < 0)
      return UstsOfflineOutcome(USTS_OFFLINE_INVALID_BINDINGS);
   return UstsOfflineOutcome(USTS_OFFLINE_MAPPED, selected_index);
  }
#endif
