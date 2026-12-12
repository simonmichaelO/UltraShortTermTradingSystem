#property description "Tickframe S2-02 supplied instrument book; compile-only, never attach or run in MT5."
#include <USTS\Instruments\UstsInstrumentManager.mqh>

int g_checked = 0;
int g_failed = 0;
void UstsS2IExpect(const string name, const bool ok)
  {
   g_checked++;
   if(!ok)
     {
      g_failed++;
      Print("FAILED ", name);
     }
  }

void OnStart()
  {
   UstsS2InstrumentBook b;
   UstsS2InitInstrumentBook(b);
   UstsS2IExpect("initially deselected", b.active_index == -1);
   UstsS2IExpect("initially no switches", b.selection_count == 0);
   for(int i = 0; i < USTS_S2_INSTRUMENT_COUNT; i++)
     {
      UstsS2IExpect("canonical roundtrip", UstsS2CanonicalIndex(b.rows[i].canonical) == i);
      UstsS2IExpect("unobserved mapping", b.rows[i].mapping == USTS_S2_MAPPING_UNKNOWN);
      UstsS2IExpect("no entry selection", !UstsS2MayEnter(b, i));
      UstsS2IExpect("management eligibility independent", UstsS2MayManage(b, i));
     }
   UstsS2IExpect("invalid canonical", UstsS2CanonicalName(-1) == "");
   UstsS2IExpect("unknown canonical", UstsS2CanonicalIndex("GOLD") == -1);
   UstsS2IExpect("case sensitive canonical", UstsS2CanonicalIndex("eurusd") == -1);
   UstsS2IExpect("negative index", UstsS2RecordMapping(b, -1, "X") == USTS_S2_BAD_INDEX);
   UstsS2IExpect("upper index", UstsS2RecordMapping(b, 10, "X") == USTS_S2_BAD_INDEX);
   UstsS2IExpect("empty symbol", UstsS2RecordMapping(b, 0, "") == USTS_S2_EMPTY_SYMBOL);
   UstsS2IExpect("mapping", UstsS2RecordMapping(b, 0, "EURUSD.m") == USTS_S2_INSTRUMENT_OK);
   UstsS2IExpect("stored verbatim", b.rows[0].broker_symbol == "EURUSD.m");
   UstsS2IExpect("idempotent mapping", UstsS2RecordMapping(b, 0, "EURUSD.m") == USTS_S2_INSTRUMENT_OK);
   UstsS2IExpect("duplicate", UstsS2RecordMapping(b, 1, "EURUSD.m") == USTS_S2_DUPLICATE_SYMBOL);
   UstsS2IExpect("duplicate leaves row unchanged", b.rows[1].mapping == USTS_S2_MAPPING_UNKNOWN);
   UstsS2IExpect("unmapped selection fails", UstsS2SelectActive(b, 1) == USTS_S2_MAPPING_REQUIRED);
   UstsS2IExpect("observed selection", UstsS2SelectActive(b, 0) == USTS_S2_INSTRUMENT_OK);
   UstsS2IExpect("active may enter", UstsS2MayEnter(b, 0));
   UstsS2IExpect("rebind refused", UstsS2RecordMapping(b, 0, "EURUSDpro") == USTS_S2_MAPPING_LOCKED);
   UstsS2IExpect("binding not redirected", b.rows[0].broker_symbol == "EURUSD.m");
   UstsS2IExpect("cannot erase observed binding", UstsS2RecordMissing(b, 0) == USTS_S2_MAPPING_LOCKED);
   UstsS2IExpect("reselect idempotent", UstsS2SelectActive(b, 0) == USTS_S2_INSTRUMENT_OK);
   UstsS2IExpect("one effective switch", b.selection_count == 1);
   UstsS2IExpect("second mapping", UstsS2RecordMapping(b, 7, "XAUUSD.fixture") == USTS_S2_INSTRUMENT_OK);
   UstsS2IExpect("switch active", UstsS2SelectActive(b, 7) == USTS_S2_INSTRUMENT_OK);
   UstsS2IExpect("two effective switches", b.selection_count == 2);
   for(int i = 0; i < USTS_S2_INSTRUMENT_COUNT; i++)
     {
      UstsS2IExpect("exactly one entry candidate", UstsS2MayEnter(b, i) == (i == 7));
      UstsS2IExpect("all management eligible after switch", UstsS2MayManage(b, i));
     }
   UstsS2IExpect("record unavailable", UstsS2RecordMissing(b, 9) == USTS_S2_INSTRUMENT_OK);
   UstsS2IExpect("restated unavailable", UstsS2RecordMissing(b, 9) == USTS_S2_INSTRUMENT_OK);
   UstsS2IExpect("unavailable refuses entries", UstsS2SelectActive(b, 9) == USTS_S2_MAPPING_REQUIRED);
   UstsS2IExpect("failed selection preserves active", b.active_index == 7);
   UstsS2IExpect("invalid selection", UstsS2SelectActive(b, 10) == USTS_S2_BAD_INDEX);
   UstsS2IExpect("invalid missing", UstsS2RecordMissing(b, -1) == USTS_S2_BAD_INDEX);
   UstsS2IExpect("invalid entry", !UstsS2MayEnter(b, -1));
   UstsS2IExpect("invalid management", !UstsS2MayManage(b, 10));
   UstsS2ClearActive(b);
   UstsS2IExpect("clear selection", b.active_index == -1);
   UstsS2IExpect("clear preserves mapping", b.rows[7].broker_symbol == "XAUUSD.fixture");
   UstsS2IExpect("clear no entry", !UstsS2MayEnter(b, 7));
   UstsS2IExpect("clear preserves management eligibility", UstsS2MayManage(b, 7));
   // A new account/connection must receive a fresh book; no binding or selection survives.
   UstsS2InitInstrumentBook(b);
   UstsS2IExpect("new context deselected", b.active_index == -1);
   UstsS2IExpect("new context unmapped", b.rows[0].mapping == USTS_S2_MAPPING_UNKNOWN);
   Print("INSTRUMENT_MANAGER_MQ5 ", g_checked, " checked; ", g_failed, " failed");
  }
