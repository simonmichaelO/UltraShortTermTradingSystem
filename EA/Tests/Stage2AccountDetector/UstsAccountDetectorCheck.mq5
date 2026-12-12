#property description "Tickframe S2-01 account detector; synthetic compile-only check, non-sending."
#include <USTS\Data\UstsAccountDetector.mqh>

int g_checked = 0;
int g_failed  = 0;

void UstsS2Expect(const string name, const int got, const int want)
  {
   g_checked++;
   if(got != want)
     {
      g_failed++;
      Print("FAILED ", name, ": got ", got, " want ", want);
     }
  }

UstsS2AccountFacts UstsS2DemoHedging()
  {
   UstsS2AccountFacts f;
   UstsS2InitFacts(f);
   f.trade_mode        = USTS_S2_TRADE_DEMO;
   f.margin_mode       = USTS_S2_MARGIN_RETAIL_HEDGING;
   f.opposite_allowed  = 1;
   f.leverage          = 500;
   f.balance_cents     = 100000;
   f.equity_cents      = 100000;
   f.free_margin_cents = 99000;
   f.currency          = "USD";
   f.currency_observed = true;
   return(f);
  }

void OnStart()
  {
   UstsS2AccountVerdict v;
   UstsS2AccountFacts f;

   // approved baseline and figure edges
   f = UstsS2DemoHedging();
   UstsS2Expect("approved baseline", UstsS2ClassifyAccount(f, v), USTS_S2_ACCOUNT_APPROVED);
   UstsS2Expect("approved flags hedging_with_opposite", v.hedging_with_opposite ? 1 : 0, 1);
   f.leverage = 1;
   UstsS2Expect("approved leverage 1", UstsS2ClassifyAccount(f, v), USTS_S2_ACCOUNT_APPROVED);
   f.leverage = USTS_S2_MAX_LEVERAGE;
   UstsS2Expect("approved leverage max", UstsS2ClassifyAccount(f, v), USTS_S2_ACCOUNT_APPROVED);
   f = UstsS2DemoHedging();
   f.free_margin_cents = f.equity_cents;
   UstsS2Expect("approved free margin equals equity", UstsS2ClassifyAccount(f, v), USTS_S2_ACCOUNT_APPROVED);
   f.currency_observed = false;
   UstsS2Expect("approved currency unobserved", UstsS2ClassifyAccount(f, v), USTS_S2_ACCOUNT_APPROVED);
   UstsS2Expect("currency gap travels with verdict", v.currency_is_observed ? 1 : 0, 0);

   // 1 unknown facts are never a pass
   f = UstsS2DemoHedging();
   f.trade_mode = USTS_S2_MODE_UNKNOWN;
   UstsS2Expect("unknown trade mode", UstsS2ClassifyAccount(f, v), USTS_S2_FACTS_INCOMPLETE);
   f = UstsS2DemoHedging();
   f.margin_mode = USTS_S2_MODE_UNKNOWN;
   UstsS2Expect("unknown margin mode", UstsS2ClassifyAccount(f, v), USTS_S2_FACTS_INCOMPLETE);
   f = UstsS2DemoHedging();
   f.opposite_allowed = USTS_S2_MODE_UNKNOWN;
   UstsS2Expect("unknown opposite permission", UstsS2ClassifyAccount(f, v), USTS_S2_FACTS_INCOMPLETE);
   f = UstsS2DemoHedging();
   f.margin_mode = 9;
   UstsS2Expect("out-of-range margin mode", UstsS2ClassifyAccount(f, v), USTS_S2_FACTS_INCOMPLETE);
   f = UstsS2DemoHedging();
   f.trade_mode = USTS_S2_MODE_UNKNOWN;
   f.margin_mode = USTS_S2_MARGIN_RETAIL_NETTING;
   UstsS2Expect("unknown beats bad margin mode", UstsS2ClassifyAccount(f, v), USTS_S2_FACTS_INCOMPLETE);

   // 2 margin mode
   f = UstsS2DemoHedging();
   f.margin_mode = USTS_S2_MARGIN_RETAIL_NETTING;
   UstsS2Expect("netting refused", UstsS2ClassifyAccount(f, v), USTS_S2_MARGIN_MODE_REFUSED);
   f.margin_mode = USTS_S2_MARGIN_EXCHANGE;
   UstsS2Expect("exchange refused", UstsS2ClassifyAccount(f, v), USTS_S2_MARGIN_MODE_REFUSED);

   // 3 trade mode: non-live by default
   f = UstsS2DemoHedging();
   f.trade_mode = USTS_S2_TRADE_REAL;
   UstsS2Expect("real money refused", UstsS2ClassifyAccount(f, v), USTS_S2_TRADE_MODE_REFUSED);
   f.trade_mode = USTS_S2_TRADE_CONTEST;
   UstsS2Expect("contest refused", UstsS2ClassifyAccount(f, v), USTS_S2_TRADE_MODE_REFUSED);
   f = UstsS2DemoHedging();
   f.trade_mode = USTS_S2_TRADE_REAL;
   f.margin_mode = USTS_S2_MARGIN_RETAIL_NETTING;
   UstsS2Expect("margin order before trade order", UstsS2ClassifyAccount(f, v), USTS_S2_MARGIN_MODE_REFUSED);

   // 4 opposite-position permission
   f = UstsS2DemoHedging();
   f.opposite_allowed = 0;
   UstsS2Expect("hedging without permission refused", UstsS2ClassifyAccount(f, v), USTS_S2_OPPOSITE_NOT_PERMITTED);
   f.trade_mode = USTS_S2_TRADE_REAL;
   UstsS2Expect("trade order before opposite order", UstsS2ClassifyAccount(f, v), USTS_S2_TRADE_MODE_REFUSED);

   // 5 figures
   f = UstsS2DemoHedging();
   f.leverage = 0;
   UstsS2Expect("leverage zero refused", UstsS2ClassifyAccount(f, v), USTS_S2_FIGURES_REFUSED);
   f.leverage = USTS_S2_MAX_LEVERAGE + 1;
   UstsS2Expect("leverage above max refused", UstsS2ClassifyAccount(f, v), USTS_S2_FIGURES_REFUSED);
   f = UstsS2DemoHedging();
   f.equity_cents = -1;
   UstsS2Expect("negative equity refused", UstsS2ClassifyAccount(f, v), USTS_S2_FIGURES_REFUSED);
   f = UstsS2DemoHedging();
   f.free_margin_cents = f.equity_cents + 1;
   UstsS2Expect("free margin above equity refused", UstsS2ClassifyAccount(f, v), USTS_S2_FIGURES_REFUSED);
   f = UstsS2DemoHedging();
   f.opposite_allowed = 0;
   f.leverage = 0;
   UstsS2Expect("opposite order before figures", UstsS2ClassifyAccount(f, v), USTS_S2_OPPOSITE_NOT_PERMITTED);

   Print("ACCOUNT_DETECTOR_MQ5 ", g_checked, " checked; ", g_failed, " failed");
  }
