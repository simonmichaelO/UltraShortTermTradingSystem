#property strict
#property version   "1.0.0"
#property description "Tickframe Operational Demo-Only EA -- DEMO accounts only; hard-blocks real accounts."

#include <USTS\Integration\UstsOperationalRuntime.mqh>

//--- Authoritative Demo-Only Safety & Mode Controls
input bool   InpRequireHedging          = true;       // Require Retail Hedging account mode
input bool   InpEnableDemoOrderRouting  = false;      // Must stay false until guarded demo phase; NEVER works on REAL
input int    InpSelectedEntryInstrument = 0;          // Single active entry instrument index (0..9)
input int    InpTimerSeconds            = 1;          // Management/heartbeat timer interval (seconds)
input long   InpBridgeTimeoutMs         = 15000;      // Disable new entries if bridge silent > timeout

//--- Authoritative Risk Parameters (MasterSpecification defaults)
input int    InpMaxSingleTradeRiskBps   = 1000;       // Max 10.00% individual trade risk (hard ceiling)
input int    InpBaseTradeRiskBps        = 200;        // Base 2.00% risk per trade
input int    InpMaxAggregateRiskBps     = 4000;       // Max 40.00% aggregate open risk
input int    InpMaxMarginUtilBps        = 7000;       // Max 70.00% margin utilisation
input int    InpDailyDrawdownLimitBps   = 4000;       // 40.00% daily drawdown shutdown from intraday HWM
input int    InpDailyProfitTargetBps    = 150000;     // 1,500% daily profit target
input int    InpMaxSimultaneousPos      = 5;          // Default 5 simultaneous positions

//--- Configurable 10-Instrument Symbol Mapping (Broker-Independent)
input string InpSymbolSuffix            = "";         // Optional broker suffix (e.g. "m", ".r", "")
input string InpSym0                    = "EURUSD";
input string InpSym1                    = "GBPUSD";
input string InpSym2                    = "USDJPY";
input string InpSym3                    = "USDCHF";
input string InpSym4                    = "USDCAD";
input string InpSym5                    = "AUDUSD";
input string InpSym6                    = "NZDUSD";
input string InpSym7                    = "XAUUSD";
input string InpSym8                    = "BTCUSD";
input string InpSym9                    = "ETHUSD";

//--- Backend Communication Bridge Settings (Protocol v1; never commit real secrets)
input string InpBridgeBaseUrl           = "http://127.0.0.1:8000";
input string InpDeviceId                = "mt5-demo-ea-01";
input string InpDeviceToken             = "";         // Supplied at runtime only; never stored in Git
input long   InpMagicNumber             = 20261219;

//--- Runtime state (always starts OFF on init/restart -- never auto-restores active entry auth)
bool   g_demo_verified      = false;
bool   g_hedging_verified   = false;
int    g_runtime_mode       = USTS_S2_RT_MODE_OFF;
bool   g_bridge_connected   = false;
long   g_last_heartbeat_msc = 0;
long   g_command_seq        = 0;
string g_symbols[10];
long   g_daily_day_id       = 0;
long   g_daily_start_cents  = 0;
long   g_daily_peak_cents   = 0;
bool   g_daily_dd_latched   = false;
bool   g_daily_tp_latched   = false;
UstsS2PmConfig           g_pm_cfg;
UstsS2DynamicSizerConfig g_sizer_cfg;
UstsS2OverallDdState     g_overall_dd;
UstsS2AlertQueue         g_alerts;

string ResolveBrokerSymbol(const string base_name)
  {
   string mapped = base_name + InpSymbolSuffix;
   if(SymbolSelect(mapped, true)) return(mapped);
   if(SymbolSelect(base_name, true)) return(base_name);
   return(mapped);
  }

long EquityCentsNow()
  {
   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   if(eq <= 0.0) return(0);
   return((long)MathFloor(eq * 100.0));
  }

long CurrentServerDayId()
  {
   MqlDateTime dt;
   TimeToStruct(TimeCurrent(), dt);
   return((long)dt.year * 10000 + (long)dt.mon * 100 + (long)dt.day);
  }

void PersistDailyCheckpoint()
  {
   string fname = "tickframe_demo_daily_" + InpDeviceId + ".txt";
   int h = FileOpen(fname, FILE_WRITE | FILE_TXT | FILE_ANSI);
   if(h == INVALID_HANDLE) return;
   FileWriteString(h, IntegerToString(g_daily_day_id) + "|"
                    + IntegerToString(g_daily_start_cents) + "|"
                    + IntegerToString(g_daily_peak_cents) + "|"
                    + (g_daily_dd_latched ? "1" : "0") + "|"
                    + (g_daily_tp_latched ? "1" : "0") + "\n");
   FileFlush(h);
   FileClose(h);
  }

void LoadDailyCheckpoint()
  {
   string fname = "tickframe_demo_daily_" + InpDeviceId + ".txt";
   if(!FileIsExist(fname)) return;
   int h = FileOpen(fname, FILE_READ | FILE_TXT | FILE_ANSI);
   if(h == INVALID_HANDLE) return;
   string line = FileReadString(h);
   FileClose(h);
   string parts[];
   if(StringSplit(line, '|', parts) == 5)
     {
      g_daily_day_id      = StringToInteger(parts[0]);
      g_daily_start_cents = StringToInteger(parts[1]);
      g_daily_peak_cents  = StringToInteger(parts[2]);
      g_daily_dd_latched  = (parts[3] == "1");
      g_daily_tp_latched  = (parts[4] == "1");
     }
  }

void UpdateDailySafetyState()
  {
   long today = CurrentServerDayId();
   long eq    = EquityCentsNow();
   if(eq <= 0) return;
   if(today != g_daily_day_id || g_daily_start_cents <= 0)
     {
      g_daily_day_id      = today;
      g_daily_start_cents = eq;
      g_daily_peak_cents  = eq;
      g_daily_dd_latched  = false;
      g_daily_tp_latched  = false;
      PersistDailyCheckpoint();
      return;
     }
   if(eq > g_daily_peak_cents)
     {
      g_daily_peak_cents = eq;
      PersistDailyCheckpoint();
     }
   // 40% intraday drawdown shutdown from high-water mark (includes floating P/L via Equity)
   long dd_cents = g_daily_peak_cents - eq;
   int  dd_bps   = UstsS2DsRatioBps(dd_cents, g_daily_peak_cents);
   if(dd_bps >= InpDailyDrawdownLimitBps && !g_daily_dd_latched)
     {
      g_daily_dd_latched = true;
      PersistDailyCheckpoint();
      Print("TickframeDemo: Daily 40% drawdown shutdown latched (dd_bps=", dd_bps, ").");
     }
   // 1,500% daily profit target from starting daily equity
   long gain_cents = eq - g_daily_start_cents;
   if(gain_cents > 0)
     {
      long target_cents = (g_daily_start_cents / 10000) * (long)InpDailyProfitTargetBps;
      if(gain_cents >= target_cents && !g_daily_tp_latched)
        {
         g_daily_tp_latched = true;
         PersistDailyCheckpoint();
         Print("TickframeDemo: Daily profit target latched.");
        }
     }
   // Lifetime cumulative overall drawdown tracker -- explicitly NEVER sets overall_shutdown=true!
   UstsS2UpdateOverallDrawdown(g_sizer_cfg, eq, g_overall_dd);
  }

void RunLocalPositionProtection()
  {
   int total = PositionsTotal();
   if(total <= 0) return;
   UstsS2PmBatchInput batch;
   UstsS2InitPmBatchInput(batch);
   batch.account_emergency = g_daily_dd_latched;
   int idx = 0;
   for(int i = 0; i < total && idx < USTS_S2_PM_MAX_POSITIONS; i++)
     {
      ulong ticket = PositionGetTicket(i);
      if(ticket == 0 || !PositionSelectByTicket(ticket)) continue;
      string sym = PositionGetString(POSITION_SYMBOL);
      int inst = -1;
      for(int k = 0; k < 10; k++) if(g_symbols[k] == sym) { inst = k; break; }
      if(inst < 0) inst = 0;
      double pt = SymbolInfoDouble(sym, SYMBOL_POINT);
      if(pt <= 0.0) continue;
      long ptype = PositionGetInteger(POSITION_TYPE);
      int dir = (ptype == POSITION_TYPE_BUY ? 1 : -1);
      double open_p  = PositionGetDouble(POSITION_PRICE_OPEN);
      double cur_p   = PositionGetDouble(POSITION_PRICE_CURRENT);
      double sl_p    = PositionGetDouble(POSITION_SL);
      double vol     = PositionGetDouble(POSITION_VOLUME);
      double vmin    = SymbolInfoDouble(sym, SYMBOL_VOLUME_MIN);
      double vstep   = SymbolInfoDouble(sym, SYMBOL_VOLUME_STEP);
      double pnl     = PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
      long   magic   = PositionGetInteger(POSITION_MAGIC);
      long   open_t  = PositionGetInteger(POSITION_TIME);
      if(vmin <= 0.0 || vstep <= 0.0) continue;
      UstsS2PmPosition p;
      UstsS2InitPmPosition(p);
      p.ticket             = (long)ticket;
      p.instrument         = inst;
      p.direction          = dir;
      p.is_manual          = (magic != InpMagicNumber);
      p.has_sl             = (sl_p > 0.0);
      p.entry_price        = (long)MathRound(open_p / pt);
      p.close_price        = (long)MathRound(cur_p / pt);
      p.sl_price           = (sl_p > 0.0 ? (long)MathRound(sl_p / pt) : 0);
      p.atr_ticks          = 20;
      p.stop_level_ticks   = SymbolInfoInteger(sym, SYMBOL_TRADE_STOPS_LEVEL);
      p.freeze_level_ticks = SymbolInfoInteger(sym, SYMBOL_TRADE_FREEZE_LEVEL);
      p.volume_units       = (long)MathRound(vol / vstep);
      p.min_volume_units   = (long)MathRound(vmin / vstep);
      p.step_volume_units  = 1;
      p.unrealized_pnl_cents = (long)MathRound(pnl * 100.0);
      p.hold_sec           = (long)(TimeCurrent() - open_t);
      batch.positions[idx] = p;
      idx++;
     }
   batch.count = idx;
   UstsS2PmBatchReport rep;
   UstsS2EvaluatePositionBatch(g_pm_cfg, batch, rep);
   for(int i = 0; i < rep.count; i++)
     {
      UstsS2PmDecision dec = rep.decisions[i];
      if(dec.action == USTS_S2_PM_ACTION_ATTACH_SL && dec.is_manual)
         UstsS2PushAlert(g_alerts, USTS_S2_SEV_URGENT, USTS_S2_ALERT_MANUAL_NO_SL, dec.instrument, dec.ticket, dec.proposed_sl);
      if(dec.action == USTS_S2_PM_ACTION_EMERGENCY_EXIT)
         UstsS2PushAlert(g_alerts, USTS_S2_SEV_CRITICAL, USTS_S2_ALERT_EMERGENCY_EXIT, dec.instrument, dec.ticket, dec.close_volume_units);
      // Demo-only position modification routing (ONLY if DEMO verified AND explicitly enabled)
      if(!g_demo_verified || !InpEnableDemoOrderRouting) continue;
      if(AccountInfoInteger(ACCOUNT_TRADE_MODE) != ACCOUNT_TRADE_MODE_DEMO) continue;
      if(dec.action == USTS_S2_PM_ACTION_ATTACH_SL || dec.action == USTS_S2_PM_ACTION_TRAIL_SL)
        {
         if(!PositionSelectByTicket((ulong)dec.ticket)) continue;
         string sym = PositionGetString(POSITION_SYMBOL);
         double pt  = SymbolInfoDouble(sym, SYMBOL_POINT);
         int    dg  = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);
         MqlTradeRequest req; MqlTradeResult res;
         ZeroMemory(req); ZeroMemory(res);
         req.action   = TRADE_ACTION_SLTP;
         req.position = (ulong)dec.ticket;
         req.symbol   = sym;
         req.sl       = NormalizeDouble((double)dec.proposed_sl * pt, dg);
         req.tp       = PositionGetDouble(POSITION_TP);
         if(!OrderSend(req, res))
            Print("TickframeDemo: SL modify failed ticket=", dec.ticket, " ret=", res.retcode);
        }
     }
  }

bool PostBridgeJson(const string path, const string payload, string &response_out)
  {
   response_out = "";
   if(StringLen(InpBridgeBaseUrl) < 8 || StringLen(InpDeviceToken) < 8) return(false);
   string url = InpBridgeBaseUrl + path;
   string headers = "Content-Type: application/json\r\n"
                    "X-Tickframe-Device-Id: " + InpDeviceId + "\r\n"
                    "X-Tickframe-Device-Token: " + InpDeviceToken + "\r\n"
                    "X-Tickframe-Protocol: 1\r\n";
   uchar post[], result[];
   string res_headers = "";
   StringToCharArray(payload, post, 0, WHOLE_ARRAY, CP_UTF8);
   if(ArraySize(post) > 0 && post[ArraySize(post)-1] == 0) ArrayResize(post, ArraySize(post)-1);
   int status = WebRequest("POST", url, headers, 3000, post, result, res_headers);
   if(status >= 200 && status < 300)
     {
      response_out = CharArrayToString(result, 0, WHOLE_ARRAY, CP_UTF8);
      g_bridge_connected = true;
      g_last_heartbeat_msc = (long)GetTickCount64();
      return(true);
     }
   g_bridge_connected = false;
   return(false);
  }

void SendBridgeHeartbeat()
  {
   long eq = EquityCentsNow();
   long bal = (long)MathFloor(AccountInfoDouble(ACCOUNT_BALANCE) * 100.0);
   long margin = (long)MathFloor(AccountInfoDouble(ACCOUNT_MARGIN) * 100.0);
   string body = "{\"protocol_version\":1,\"device_id\":\"" + InpDeviceId + "\","
                 "\"account_mode\":\"DEMO\",\"hedging\":" + (g_hedging_verified ? "true" : "false") + ","
                 "\"runtime_mode\":" + IntegerToString(g_runtime_mode) + ","
                 "\"selected_instrument\":" + IntegerToString(InpSelectedEntryInstrument) + ","
                 "\"balance_cents\":" + IntegerToString(bal) + ","
                 "\"equity_cents\":" + IntegerToString(eq) + ","
                 "\"margin_cents\":" + IntegerToString(margin) + ","
                 "\"daily_peak_cents\":" + IntegerToString(g_daily_peak_cents) + ","
                 "\"daily_dd_latched\":" + (g_daily_dd_latched ? "true" : "false") + ","
                 "\"overall_dd_bps\":" + IntegerToString(g_overall_dd.drawdown_bps) + ","
                 "\"overall_shutdown\":false,"
                 "\"open_positions\":" + IntegerToString(PositionsTotal()) + "}";
   string resp = "";
   PostBridgeJson("/api/v1/bridge/heartbeat", body, resp);
  }

int OnInit()
  {
   // HARD SAFETY GATE: permanently refuse REAL/LIVE accounts!
   long trade_mode = AccountInfoInteger(ACCOUNT_TRADE_MODE);
   if(trade_mode != ACCOUNT_TRADE_MODE_DEMO)
     {
      Print("TickframeDemo FATAL: Non-DEMO account detected (", trade_mode, "). Refusing to start.");
      return(INIT_FAILED);
     }
   g_demo_verified = true;

   long margin_mode = AccountInfoInteger(ACCOUNT_MARGIN_MODE);
   g_hedging_verified = (margin_mode == ACCOUNT_MARGIN_MODE_RETAIL_HEDGING);
   if(InpRequireHedging && !g_hedging_verified)
     {
      Print("TickframeDemo FATAL: Retail Hedging account required per specification.");
      return(INIT_FAILED);
     }

   if(InpMaxSingleTradeRiskBps > 1000 || InpMaxSingleTradeRiskBps < 1)
     {
      Print("TickframeDemo FATAL: Max single trade risk exceeds hard 10% (1000 bps) ceiling.");
      return(INIT_FAILED);
     }

   // Always start OFF on init/restart -- never auto-restore active execution authorisation!
   g_runtime_mode = USTS_S2_RT_MODE_OFF;
   g_bridge_connected = false;

   g_symbols[0] = ResolveBrokerSymbol(InpSym0);
   g_symbols[1] = ResolveBrokerSymbol(InpSym1);
   g_symbols[2] = ResolveBrokerSymbol(InpSym2);
   g_symbols[3] = ResolveBrokerSymbol(InpSym3);
   g_symbols[4] = ResolveBrokerSymbol(InpSym4);
   g_symbols[5] = ResolveBrokerSymbol(InpSym5);
   g_symbols[6] = ResolveBrokerSymbol(InpSym6);
   g_symbols[7] = ResolveBrokerSymbol(InpSym7);
   g_symbols[8] = ResolveBrokerSymbol(InpSym8);
   g_symbols[9] = ResolveBrokerSymbol(InpSym9);

   UstsS2InitPmConfig(g_pm_cfg);
   g_pm_cfg.min_stop_ticks = 10; g_pm_cfg.breakeven_trigger_ticks = 20; g_pm_cfg.breakeven_offset_ticks = 2;
   g_pm_cfg.trail_start_ticks = 30; g_pm_cfg.trail_step_ticks = 5; g_pm_cfg.partial_trigger_ticks = 25;
   g_pm_cfg.partial_close_bps = 5000; g_pm_cfg.early_exit_loss_ticks = 15;
   g_pm_cfg.emergency_loss_cents = 5000; g_pm_cfg.max_hold_sec = 300;

   UstsS2InitDynamicSizerConfig(g_sizer_cfg);
   UstsS2ApplyIntensityPreset(USTS_S2_PRESET_BALANCED, g_sizer_cfg);
   g_sizer_cfg.max_risk_bps = InpMaxSingleTradeRiskBps;
   g_sizer_cfg.base_risk_bps = MathMin(InpBaseTradeRiskBps, InpMaxSingleTradeRiskBps);
   g_sizer_cfg.max_total_risk_bps = MathMin(InpMaxAggregateRiskBps, 4000);
   int grp[10] = {2, 2, 3, 2, 5, 5, 5, 0, 1, 1};
   for(int i = 0; i < 10; i++) g_sizer_cfg.group_of_instrument[i] = grp[i];

   UstsS2InitOverallDdState(g_overall_dd);
   UstsS2InitAlertQueue(g_alerts);
   LoadDailyCheckpoint();
   UpdateDailySafetyState();

   EventSetTimer(MathMax(1, InpTimerSeconds));
   Print("TickframeDemo initialised on DEMO account in safe OFF mode (hedging=", g_hedging_verified, ").");
   return(INIT_SUCCEEDED);
  }

void OnDeinit(const int reason)
  {
   EventKillTimer();
   PersistDailyCheckpoint();
   // Always reset mode to OFF on shutdown -- restart never restores execution authorisation.
   g_runtime_mode = USTS_S2_RT_MODE_OFF;
   g_bridge_connected = false;
   Print("TickframeDemo deinitialised (reason=", reason, "); runtime mode reset to OFF.");
  }

void OnTick()
  {
   if(!g_demo_verified) return;
   UpdateDailySafetyState();
   // Management-first: ALWAYS protect existing positions locally even when disconnected or OFF!
   RunLocalPositionProtection();
  }

void OnTimer()
  {
   if(!g_demo_verified) return;
   UpdateDailySafetyState();
   RunLocalPositionProtection();
   SendBridgeHeartbeat();
   long now_ms = (long)GetTickCount64();
   if(!g_bridge_connected || (now_ms - g_last_heartbeat_msc) > InpBridgeTimeoutMs)
     {
      // Communication lost: automatically disable new entries while keeping local protection active.
      if(g_runtime_mode == USTS_S2_RT_MODE_DEMO_CONTROLLED)
         g_runtime_mode = USTS_S2_RT_MODE_MONITOR;
     }
  }

void OnTradeTransaction(const MqlTradeTransaction &trans,
                        const MqlTradeRequest &request,
                        const MqlTradeResult &result)
  {
   if(!g_demo_verified) return;
   if(trans.type == TRADE_TRANSACTION_DEAL_ADD || trans.type == TRADE_TRANSACTION_ORDER_UPDATE)
     {
      UpdateDailySafetyState();
      Print("TickframeDemo tx type=", (int)trans.type, " symbol=", trans.symbol, " order=", trans.order, " deal=", trans.deal);
     }
  }
