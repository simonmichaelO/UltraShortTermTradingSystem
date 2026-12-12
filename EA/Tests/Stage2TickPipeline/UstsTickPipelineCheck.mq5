#property description "Tickframe S2-03 supplied quote aggregation; compile-only, never run in MT5."
#include <USTS\Data\UstsTickPipeline.mqh>

int g_checked = 0;
int g_failed = 0;
void UstsS2TExpect(const string name, const bool ok)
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
   UstsS2TickPipeline p;
   UstsS2InitTickPipeline(p);
   UstsS2TExpect("zero time refused", UstsS2PushQuote(p, 0, 100, 101) == USTS_S2_TICK_INVALID);
   UstsS2TExpect("zero price refused", UstsS2PushQuote(p, 1, 0, 101) == USTS_S2_TICK_INVALID);
   UstsS2TExpect("crossed quote refused", UstsS2PushQuote(p, 1, 101, 100) == USTS_S2_TICK_INVALID);
   UstsS2TExpect("first observation", UstsS2PushQuote(p, 1000, 100, 102) == USTS_S2_TICK_ACCEPTED);
   for(int i = 0; i < 3; i++)
     {
      UstsS2TExpect("no future bucket", !p.windows[i].completed.present);
      UstsS2TExpect("one actual quote", p.windows[i].forming.ticks == 1);
      UstsS2TExpect("no completion pulse", !p.windows[i].completed_now);
     }
   UstsS2TExpect("within bucket", UstsS2PushQuote(p, 1500, 105, 108) == USTS_S2_TICK_ACCEPTED);
   UstsS2TExpect("timestamp ties are observations", UstsS2PushQuote(p, 1500, 98, 99) == USTS_S2_TICK_ACCEPTED);
   UstsS2TExpect("observed high", p.windows[0].forming.high_bid == 105);
   UstsS2TExpect("observed low", p.windows[0].forming.low_bid == 98);
   UstsS2TExpect("observed open", p.windows[0].forming.open_bid == 100);
   UstsS2TExpect("observed close", p.windows[0].forming.close_bid == 98);
   UstsS2TExpect("observed spread", p.windows[0].forming.max_spread == 3);
   UstsS2TExpect("three quotes not inferred flow", p.windows[0].forming.ticks == 3);
   UstsS2TExpect("rollback refused", UstsS2PushQuote(p, 1499, 100, 101) == USTS_S2_TICK_OUT_OF_ORDER);
   UstsS2TExpect("rollback unchanged", p.last_msc == 1500 && p.windows[0].forming.ticks == 3);
   UstsS2TExpect("one millisecond before edge", UstsS2PushQuote(p, 1999, 99, 100) == USTS_S2_TICK_ACCEPTED);
   UstsS2TExpect("still no close before edge", !p.windows[0].completed.present);
   UstsS2TExpect("edge accepted", UstsS2PushQuote(p, 2000, 200, 204) == USTS_S2_TICK_ACCEPTED);
   UstsS2TExpect("one-second completion", p.windows[0].completed_now);
   UstsS2TExpect("completed excludes boundary quote", p.windows[0].completed.close_bid == 99);
   UstsS2TExpect("completed count", p.windows[0].completed.ticks == 4);
   UstsS2TExpect("new forming opens at boundary", p.windows[0].forming.open_bid == 200);
   UstsS2TExpect("five-second still forming", !p.windows[1].completed.present);
   UstsS2TExpect("next quote", UstsS2PushQuote(p, 2001, 201, 203) == USTS_S2_TICK_ACCEPTED);
   UstsS2TExpect("completion pulse reset", !p.windows[0].completed_now);
   UstsS2TExpect("last completed retained", p.windows[0].completed.close_bid == 99);
   UstsS2TExpect("large gap", UstsS2PushQuote(p, 10000, 300, 306) == USTS_S2_TICK_ACCEPTED);
   UstsS2TExpect("gap counted not filled", p.windows[0].skipped_now == 7);
   UstsS2TExpect("last real bucket retained", p.windows[0].completed.interval_number == 2);
   UstsS2TExpect("gap current has one actual quote", p.windows[0].forming.ticks == 1);
   UstsS2TExpect("five-second missing bucket", p.windows[1].skipped_now == 1);
   UstsS2TExpect("ten-second adjacent bucket", p.windows[2].skipped_now == 0);
   for(int i = 0; i < 3; i++)
     {
      UstsS2TExpect("all windows completed now", p.windows[i].completed_now);
      UstsS2TExpect("no current quote in completed high", p.windows[i].completed.high_bid < 300);
     }
   // Capacity refusal is atomic across all three windows, even if only the
   // last one is full. Counter test is synthetic, not two billion real ticks.
   p.windows[2].forming.ticks = USTS_S2_TICK_COUNT_MAX;
   UstsS2TExpect("capacity refused", UstsS2PushQuote(p, 10001, 301, 302) == USTS_S2_TICK_CAPACITY);
   UstsS2TExpect("atomic time on refusal", p.last_msc == 10000);
   UstsS2TExpect("atomic first window on refusal", p.windows[0].forming.ticks == 1);
   UstsS2TExpect("refusal keeps outputs unchanged", p.windows[0].completed_now);
   UstsS2TExpect("new interval frees capacity", UstsS2PushQuote(p, 20000, 400, 400) == USTS_S2_TICK_ACCEPTED);
   UstsS2TExpect("locked quote valid", p.windows[0].forming.max_spread == 0);
   UstsS2InitTickPipeline(p);
   UstsS2TExpect("restart cold", p.last_msc == 0 && !p.windows[0].completed.present);
   p.ready = false;
   UstsS2TExpect("unready refused", UstsS2PushQuote(p, 1000, 1, 2) == USTS_S2_TICK_INVALID);
   Print("TICK_PIPELINE_MQ5 ", g_checked, " checked; ", g_failed, " failed");
  }
