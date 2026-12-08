#ifndef USTS_OFFLINE_SYMBOL_MAP_MQH
#define USTS_OFFLINE_SYMBOL_MAP_MQH

// Synthetic inputs only. This module neither discovers nor selects terminal symbols.
#define USTS_OFFLINE_INSTRUMENT_COUNT 8
#define USTS_OFFLINE_CATALOG_CAPACITY 64

enum ENUM_USTS_OFFLINE_MAP_STATUS
  {
   USTS_OFFLINE_MAPPED = 0,
   USTS_OFFLINE_UNSUPPORTED_INSTRUMENT,
   USTS_OFFLINE_INVALID_SCOPE,
   USTS_OFFLINE_SCOPE_MISMATCH,
   USTS_OFFLINE_INVALID_BINDINGS,
   USTS_OFFLINE_INVALID_CATALOG_SIZE,
   USTS_OFFLINE_MISSING_EXACT_NAME,
   USTS_OFFLINE_AMBIGUOUS_EXACT_NAME,
   USTS_OFFLINE_INSTRUMENT_MISMATCH,
   USTS_OFFLINE_EXECUTION_MISMATCH
  };

struct UstsOfflineScope
  {
   string fixture_id;
   string currency;
  };

struct UstsOfflineSymbolRow
  {
   string instrument;
   string exact_name;
   string execution;
  };

struct UstsOfflineProfile
  {
   UstsOfflineScope scope;
   int binding_count;
   UstsOfflineSymbolRow bindings[USTS_OFFLINE_INSTRUMENT_COUNT];
  };

struct UstsOfflineCatalog
  {
   UstsOfflineScope scope;
   int row_count;
   UstsOfflineSymbolRow rows[USTS_OFFLINE_CATALOG_CAPACITY];
  };

struct UstsOfflineMapResult
  {
   ENUM_USTS_OFFLINE_MAP_STATUS status;
   int catalog_index;  // -1 on every rejection; valid only for this fixture catalog.
  };

bool UstsOfflineExact(const string left, const string right)
  {
   const int size = StringLen(left);
   if(size != StringLen(right))
      return false;
   for(int i = 0; i < size; ++i)
      if(StringGetCharacter(left, i) != StringGetCharacter(right, i))
         return false;
   return true;
  }

bool UstsOfflineCanonical(const string instrument)
  {
   return UstsOfflineExact(instrument, "EURUSD") || UstsOfflineExact(instrument, "GBPUSD")
          || UstsOfflineExact(instrument, "USDJPY") || UstsOfflineExact(instrument, "USDCHF")
          || UstsOfflineExact(instrument, "USDCAD") || UstsOfflineExact(instrument, "AUDUSD")
          || UstsOfflineExact(instrument, "NZDUSD") || UstsOfflineExact(instrument, "XAUUSD");
  }

bool UstsOfflineAliasValid(const string name)
  {
   const int size = StringLen(name);
   if(size < 1 || size > 32)
      return false;
   for(int i = 0; i < size; ++i)
     {
      const int ch = StringGetCharacter(name, i);
      if(!((ch >= 'A' && ch <= 'Z') || (ch >= 'a' && ch <= 'z')
           || (ch >= '0' && ch <= '9') || ch == '_' || ch == '.' || ch == '-'))
         return false;
     }
   return true;
  }

bool UstsOfflineScopeValid(const UstsOfflineScope &scope)
  {
   const int size = StringLen(scope.fixture_id);
   // Same fixture-only identifier grammar as the offline Python oracle.
   if(size < 9 || size > 40 || !UstsOfflineExact(StringSubstr(scope.fixture_id, 0, 8), "fixture-"))
      return false;
   for(int i = 8; i < size; ++i)
     {
      const int ch = StringGetCharacter(scope.fixture_id, i);
      if(!((ch >= 'a' && ch <= 'z') || (ch >= '0' && ch <= '9') || ch == '-'))
         return false;
     }
   if(StringLen(scope.currency) != 3)
      return false;
   for(int i = 0; i < 3; ++i)
     {
      const int ch = StringGetCharacter(scope.currency, i);
      if(ch < 'A' || ch > 'Z')
         return false;
     }
   return true;
  }

bool UstsOfflineBindingsValid(const UstsOfflineProfile &profile)
  {
   if(profile.binding_count != USTS_OFFLINE_INSTRUMENT_COUNT)
      return false;
   for(int i = 0; i < USTS_OFFLINE_INSTRUMENT_COUNT; ++i)
     {
      if(!UstsOfflineCanonical(profile.bindings[i].instrument)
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

UstsOfflineMapResult UstsOfflineOutcome(const ENUM_USTS_OFFLINE_MAP_STATUS status, const int index = -1)
  {
   UstsOfflineMapResult result;
   result.status = status;
   result.catalog_index = (status == USTS_OFFLINE_MAPPED) ? index : -1;
   return result;
  }

UstsOfflineMapResult UstsResolveOfflineSymbol(const string requested, const UstsOfflineProfile &profile,
                                              const UstsOfflineCatalog &catalog)
  {
   if(!UstsOfflineCanonical(requested))
      return UstsOfflineOutcome(USTS_OFFLINE_UNSUPPORTED_INSTRUMENT);
   if(!UstsOfflineScopeValid(profile.scope) || !UstsOfflineScopeValid(catalog.scope))
      return UstsOfflineOutcome(USTS_OFFLINE_INVALID_SCOPE);
   if(!UstsOfflineExact(profile.scope.fixture_id, catalog.scope.fixture_id)
      || !UstsOfflineExact(profile.scope.currency, catalog.scope.currency))
      return UstsOfflineOutcome(USTS_OFFLINE_SCOPE_MISMATCH);
   if(!UstsOfflineBindingsValid(profile))
      return UstsOfflineOutcome(USTS_OFFLINE_INVALID_BINDINGS);
   if(catalog.row_count < 0 || catalog.row_count > USTS_OFFLINE_CATALOG_CAPACITY)
      return UstsOfflineOutcome(USTS_OFFLINE_INVALID_CATALOG_SIZE);

   int selected_index = -1;
   for(int i = 0; i < USTS_OFFLINE_INSTRUMENT_COUNT; ++i)
     {
      int match = -1;
      for(int row = 0; row < catalog.row_count; ++row)
        {
         if(!UstsOfflineExact(profile.bindings[i].exact_name, catalog.rows[row].exact_name))
            continue;
         // Reject duplicates before considering metadata, even if one row looks valid.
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
   // Return no partial match if any other binding failed validation.
   if(selected_index < 0)
      return UstsOfflineOutcome(USTS_OFFLINE_INVALID_BINDINGS);
   return UstsOfflineOutcome(USTS_OFFLINE_MAPPED, selected_index);
  }
#endif
