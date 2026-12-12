#ifndef USTS_S2_INSTRUMENT_MANAGER_MQH
#define USTS_S2_INSTRUMENT_MANAGER_MQH

// Stage 2 foundation, increment 2: the instrument book.
//
// NON-SENDING BY CONSTRUCTION: no order, terminal, network or file call. The
// book is filled from SUPPLIED facts — later, from observed T2 mappings whose
// evidence lives in Documentation/Testing/DemoSymbolInventory.csv. Nothing here
// guesses a broker symbol, a suffix or a substitution: a canonical instrument
// whose broker symbol has not been OBSERVED stays unmapped, and an unmapped
// instrument can never be selected for entries.
//
// Authoritative rules encoded (MasterSpecification / directive §4):
//   * the ten canonical instruments are fixed;
//   * all supported instruments are monitored, but only ONE user-selected
//     instrument may generate new entries at a time;
//   * existing positions on other instruments continue to be managed after a
//     switch — management never depends on the selection;
//   * exact broker symbol names come from verified account evidence only.
//
// Fixed refusal order (first mismatch wins, each names its own gate):
//   1 bad_index        — outside the ten canonical instruments
//   2 empty_symbol     — a mapping needs a non-empty broker symbol
//   3 duplicate_symbol — two canonical instruments may not share one symbol
//   4 mapping_locked   — a previously observed binding cannot be changed
// Selection requires an OBSERVED mapping; otherwise mapping_missing.
// A MISSING mapping (T2 records unavailable fields as MISSING; a valid result)
// is a state, not an error: it blocks selection and nothing else.

#define USTS_S2_INSTRUMENT_COUNT 10
#define USTS_S2_SYMBOL_MAX 31

enum ENUM_USTS_S2_MAPPING
  {
   USTS_S2_MAPPING_UNKNOWN = 0,   // never observed, never recorded
   USTS_S2_MAPPING_OBSERVED,      // broker symbol verified from the terminal
   USTS_S2_MAPPING_MISSING        // looked for and not available: valid T2 result
  };

enum ENUM_USTS_S2_INSTRUMENT_VERDICT
  {
   USTS_S2_INSTRUMENT_OK = 0,
   USTS_S2_BAD_INDEX,
   USTS_S2_EMPTY_SYMBOL,
   USTS_S2_DUPLICATE_SYMBOL,
   USTS_S2_MAPPING_REQUIRED,
   USTS_S2_MAPPING_LOCKED
  };

struct UstsS2InstrumentRow
  {
   string                 canonical;     // fixed canonical name
   string                 broker_symbol; // observed name; "" until observed
   ENUM_USTS_S2_MAPPING   mapping;
  };

struct UstsS2InstrumentBook
  {
   UstsS2InstrumentRow rows[USTS_S2_INSTRUMENT_COUNT];
   int                 active_index;     // -1: nothing selected for entries
   int                 selection_count;  // how many times a selection landed
  };

string UstsS2CanonicalName(const int index)
  {
   switch(index)
     {
      case 0:  return("EURUSD");
      case 1:  return("GBPUSD");
      case 2:  return("USDJPY");
      case 3:  return("USDCHF");
      case 4:  return("USDCAD");
      case 5:  return("AUDUSD");
      case 6:  return("NZDUSD");
      case 7:  return("XAUUSD");
      case 8:  return("BTCUSD");
      case 9:  return("ETHUSD");
     }
   return("");
  }

void UstsS2InitInstrumentBook(UstsS2InstrumentBook &b)
  {
   b.active_index    = -1;
   b.selection_count = 0;
   for(int i = 0; i < USTS_S2_INSTRUMENT_COUNT; i++)
     {
      b.rows[i].canonical     = UstsS2CanonicalName(i);
      b.rows[i].broker_symbol = "";
      b.rows[i].mapping       = USTS_S2_MAPPING_UNKNOWN;
     }
  }

int UstsS2CanonicalIndex(const string name)
  {
   for(int i = 0; i < USTS_S2_INSTRUMENT_COUNT; i++)
      if(UstsS2CanonicalName(i) == name)
         return(i);
   return(-1);
  }

// Record an OBSERVED mapping. Exact-name policy: the broker symbol is stored
// as supplied — no suffix stripping, no upper-casing, no substitution. Two
// canonical instruments may not share one broker symbol.
ENUM_USTS_S2_INSTRUMENT_VERDICT UstsS2RecordMapping(UstsS2InstrumentBook &b,
                                                    const int index,
                                                    const string broker_symbol)
  {
   if(index < 0 || index >= USTS_S2_INSTRUMENT_COUNT)
      return(USTS_S2_BAD_INDEX);
   if(StringLen(broker_symbol) == 0 || StringLen(broker_symbol) > USTS_S2_SYMBOL_MAX)
      return(USTS_S2_EMPTY_SYMBOL);
   for(int i = 0; i < USTS_S2_INSTRUMENT_COUNT; i++)
     {
      if(i == index)
         continue;
      if(b.rows[i].mapping == USTS_S2_MAPPING_OBSERVED
         && b.rows[i].broker_symbol == broker_symbol)
         return(USTS_S2_DUPLICATE_SYMBOL);
     }
   // A binding is immutable within this book. Reinitialise on account change;
   // never silently redirect a selected canonical instrument to a new symbol.
   if(b.rows[index].mapping == USTS_S2_MAPPING_OBSERVED
      && b.rows[index].broker_symbol != broker_symbol)
      return(USTS_S2_MAPPING_LOCKED);
   b.rows[index].broker_symbol = broker_symbol;
   b.rows[index].mapping       = USTS_S2_MAPPING_OBSERVED;
   return(USTS_S2_INSTRUMENT_OK);
  }

// Record the valid T2 result "not available on this account". A missing
// mapping blocks selection but never blocks management of an existing
// position and never contaminates another instrument.
ENUM_USTS_S2_INSTRUMENT_VERDICT UstsS2RecordMissing(UstsS2InstrumentBook &b,
                                                    const int index)
  {
   if(index < 0 || index >= USTS_S2_INSTRUMENT_COUNT)
      return(USTS_S2_BAD_INDEX);
   // A switch away from an observed mapping must be explicit, not accidental:
   // re-recording only moves UNKNOWN -> MISSING or restates MISSING.
   if(b.rows[index].mapping == USTS_S2_MAPPING_OBSERVED)
      return(USTS_S2_MAPPING_LOCKED);
   b.rows[index].broker_symbol = "";
   b.rows[index].mapping       = USTS_S2_MAPPING_MISSING;
   return(USTS_S2_INSTRUMENT_OK);
  }

// Select the ONE instrument allowed to generate new entries. Requires an
// OBSERVED mapping. Re-selecting the same instrument is idempotent and does
// not consume a selection. Switching moves the entry right only: positions on
// the previously active instrument keep being managed (MayManage below).
ENUM_USTS_S2_INSTRUMENT_VERDICT UstsS2SelectActive(UstsS2InstrumentBook &b,
                                                   const int index)
  {
   if(index < 0 || index >= USTS_S2_INSTRUMENT_COUNT)
      return(USTS_S2_BAD_INDEX);
   if(b.rows[index].mapping != USTS_S2_MAPPING_OBSERVED)
      return(USTS_S2_MAPPING_REQUIRED);
   if(b.active_index == index)
      return(USTS_S2_INSTRUMENT_OK);
   b.active_index = index;
   b.selection_count++;
   return(USTS_S2_INSTRUMENT_OK);
  }

// Drop the entry selection without touching mappings (e.g. on disarm).
void UstsS2ClearActive(UstsS2InstrumentBook &b)
  {
   b.active_index = -1;
  }

// Entry CANDIDACY only: selected instrument with a supplied observed mapping.
// This does not check arming, sessions, freshness, risk or unresolved orders.
bool UstsS2MayEnter(const UstsS2InstrumentBook &b, const int index)
  {
   if(index < 0 || index >= USTS_S2_INSTRUMENT_COUNT)
      return(false);
   if(b.active_index != index)
      return(false);
   return(b.rows[index].mapping == USTS_S2_MAPPING_OBSERVED);
  }

// Management ELIGIBILITY only, not an implementation of position protection.
// Every canonical instrument remains eligible regardless of
// the selection — an unknown or missing mapping blocks NEW entries, never the
// care of a position already on the book.
bool UstsS2MayManage(const UstsS2InstrumentBook &b, const int index)
  {
   if(index < 0 || index >= USTS_S2_INSTRUMENT_COUNT)
      return(false);
   return(true);
  }

#endif // USTS_S2_INSTRUMENT_MANAGER_MQH
