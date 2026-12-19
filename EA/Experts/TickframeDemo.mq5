#property strict
#property version   "1.0.0"
#property description "Tickframe Operational Demo-Only EA -- DEMO accounts only; hard-blocks real accounts."

#include <USTS\Integration\UstsBridgeProtocol.mqh>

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
input string InpBridgeBaseUrl           = "http://127.0.0.1:8080";
input string InpDeviceId                = "mt5-demo-ea-01";
input string InpDeviceToken             = "";         // Supplied at runtime only; never stored in Git
input long   InpMagicNumber             = 20261219;

//--- Runtime state (always starts OFF on init/restart -- never auto-restores active entry auth)
bool   g_demo_verified      = false;
bool   g_hedging_verified   = false;
int    g_runtime_mode       = USTS_S2_RT_MODE_OFF;
bool   g_emergency_latched  = false;
bool   g_bridge_connected   = false;
long   g_last_heartbeat_msc = 0;
long   g_command_seq        = 0;
long   g_last_deal_time     = 0;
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
UstsS2BridgeClientState  g_bridge;
int                      g_selected_inst = 0;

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

bool PostBridgeJson(const string path, const string payload, const long msg_id, string &response_out)
  {
   response_out = "";
   if(StringLen(InpBridgeBaseUrl) < 8 || StringLen(InpDeviceToken) < 8) return(false);
   long now_ms = (long)GetTickCount64();
   string url = InpBridgeBaseUrl + path;
   string headers = "Content-Type: application/json\r\n"
                    "X-Tickframe-Device-Id: " + InpDeviceId + "\r\n"
                    "X-Tickframe-Device-Token: " + InpDeviceToken + "\r\n"
                    "X-Tickframe-Protocol: 1\r\n"
                    "X-Tickframe-Message-Id: " + IntegerToString(msg_id) + "\r\n";
   uchar post[], result[];
   string res_headers = "";
   StringToCharArray(payload, post, 0, WHOLE_ARRAY, CP_UTF8);
   if(ArraySize(post) > 0 && post[ArraySize(post)-1] == 0) ArrayResize(post, ArraySize(post)-1);
   int status = WebRequest("POST", url, headers, 3000, post, result, res_headers);
   if(status >= 200 && status < 300)
     {
      response_out = CharArrayToString(result, 0, WHOLE_ARRAY, CP_UTF8);
      UstsS2BridgeRecordSuccess(g_bridge, now_ms);
      g_bridge_connected = true;
      g_last_heartbeat_msc = now_ms;
      return(true);
     }
   UstsS2BridgeRecordFailure(g_bridge, now_ms);
   g_bridge_connected = UstsS2BridgeIsHealthy(g_bridge, now_ms);
   return(false);
  }

void SendBridgeHeartbeat()
  {
   long now_ms = (long)GetTickCount64();
   if(!UstsS2BridgeShouldAttempt(g_bridge, now_ms)) return;
   long eq = EquityCentsNow();
   long bal = (long)MathFloor(AccountInfoDouble(ACCOUNT_BALANCE) * 100.0);
   long margin = (long)MathFloor(AccountInfoDouble(ACCOUNT_MARGIN) * 100.0);
   string body = "";
   if(!UstsS2BuildBridgeHeartbeatJson(g_bridge, g_hedging_verified, g_runtime_mode,
                                      g_selected_inst, bal, eq, margin,
                                      g_daily_peak_cents, g_daily_dd_latched,
                                      g_overall_dd.drawdown_bps, PositionsTotal(), now_ms, body))
      return;
   string resp = "";
   PostBridgeJson("/api/v1/bridge/heartbeat", body, g_bridge.next_message_id - 1, resp);
  }

int SymbolIndexOf(const string sym)
  {
   for(int k = 0; k < 10; k++) if(g_symbols[k] == sym) return(k);
   return(0);
  }

void SendBridgeTelemetry()
  {
   if(!g_bridge.connected) return;
   long mid = UstsS2BridgeNextMessageId(g_bridge);
   long eq = EquityCentsNow();
   long bal = (long)MathFloor(AccountInfoDouble(ACCOUNT_BALANCE) * 100.0);
   long margin = (long)MathFloor(AccountInfoDouble(ACCOUNT_MARGIN) * 100.0);
   int dd_bps = (g_daily_peak_cents > 0 && eq < g_daily_peak_cents)
                ? UstsS2DsRatioBps(g_daily_peak_cents - eq, g_daily_peak_cents) : 0;

   string syms = "[";
   for(int i = 0; i < 10; i++)
     {
      long sp = SymbolInfoInteger(g_symbols[i], SYMBOL_SPREAD);
      double bid = SymbolInfoDouble(g_symbols[i], SYMBOL_BID);
      double ask = SymbolInfoDouble(g_symbols[i], SYMBOL_ASK);
      bool tradable = (SymbolInfoInteger(g_symbols[i], SYMBOL_TRADE_MODE) != SYMBOL_TRADE_MODE_DISABLED);
      if(i > 0) syms += ",";
      syms += "{\"index\":" + IntegerToString(i) + ",\"symbol\":\"" + g_symbols[i]
              + "\",\"spread_points\":" + IntegerToString(sp)
              + ",\"bid\":" + DoubleToString(bid, 5)
              + ",\"ask\":" + DoubleToString(ask, 5)
              + ",\"session_open\":" + (tradable ? "true" : "false") + "}";
     }
   syms += "]";

   // Serialize all open positions (EA and manual explicitly separated)
   string pos_json = "[";
   int total_pos = PositionsTotal();
   int added_pos = 0;
   for(int i = 0; i < total_pos; i++)
     {
      ulong ticket = PositionGetTicket(i);
      if(ticket == 0 || !PositionSelectByTicket(ticket)) continue;
      string sym = PositionGetString(POSITION_SYMBOL);
      int idx = SymbolIndexOf(sym);
      long ptype = PositionGetInteger(POSITION_TYPE);
      string side = (ptype == POSITION_TYPE_BUY ? "BUY" : "SELL");
      bool is_man = (PositionGetInteger(POSITION_MAGIC) != InpMagicNumber);
      double vol = PositionGetDouble(POSITION_VOLUME);
      double op  = PositionGetDouble(POSITION_PRICE_OPEN);
      double cp  = PositionGetDouble(POSITION_PRICE_CURRENT);
      double sl  = PositionGetDouble(POSITION_SL);
      double tp  = PositionGetDouble(POSITION_TP);
      long pnl_c = (long)MathRound((PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP)) * 100.0);
      long ot    = PositionGetInteger(POSITION_TIME);
      if(added_pos > 0) pos_json += ",";
      pos_json += "{\"ticket\":" + IntegerToString((long)ticket)
                  + ",\"instrument_index\":" + IntegerToString(idx)
                  + ",\"symbol\":\"" + sym + "\",\"direction\":\"" + side + "\""
                  + ",\"is_manual\":" + (is_man ? "true" : "false")
                  + ",\"volume_lots\":" + DoubleToString(vol, 2)
                  + ",\"entry_price\":" + DoubleToString(op, 5)
                  + ",\"current_price\":" + DoubleToString(cp, 5)
                  + ",\"sl_price\":" + DoubleToString(sl, 5)
                  + ",\"tp_price\":" + DoubleToString(tp, 5)
                  + ",\"unrealized_pnl_cents\":" + IntegerToString(pnl_c)
                  + ",\"strategy_name\":\"" + (is_man ? "Manual Position" : "Tickframe EA") + "\""
                  + ",\"opened_at\":" + IntegerToString(ot) + "}";
      added_pos++;
     }
   pos_json += "]";

   // Serialize newly closed deals since last sync
   string closed_json = "[";
   datetime now_t = TimeCurrent();
   if(g_last_deal_time == 0) g_last_deal_time = (long)now_t - 3600;
   if(HistorySelect((datetime)g_last_deal_time, now_t))
     {
      int dtotal = HistoryDealsTotal();
      int added_deals = 0;
      long max_dt = g_last_deal_time;
      for(int i = 0; i < dtotal && added_deals < 20; i++)
        {
         ulong dticket = HistoryDealGetTicket(i);
         if(dticket == 0) continue;
         long entry = HistoryDealGetInteger(dticket, DEAL_ENTRY);
         if(entry != DEAL_ENTRY_OUT && entry != DEAL_ENTRY_INOUT) continue;
         long dtime = HistoryDealGetInteger(dticket, DEAL_TIME);
         if(dtime <= g_last_deal_time) continue;
         if(dtime > max_dt) max_dt = dtime;
         string dsym = HistoryDealGetString(dticket, DEAL_SYMBOL);
         long dtype = HistoryDealGetInteger(dticket, DEAL_TYPE);
         string dside = (dtype == DEAL_TYPE_BUY ? "SELL" : "BUY");
         bool is_man = (HistoryDealGetInteger(dticket, DEAL_MAGIC) != InpMagicNumber);
         double dvol = HistoryDealGetDouble(dticket, DEAL_VOLUME);
         double dprc = HistoryDealGetDouble(dticket, DEAL_PRICE);
         long dpnl = (long)MathRound((HistoryDealGetDouble(dticket, DEAL_PROFIT) + HistoryDealGetDouble(dticket, DEAL_SWAP)) * 100.0);
         long dfee = (long)MathRound(MathAbs(HistoryDealGetDouble(dticket, DEAL_COMMISSION)) * 100.0);
         if(added_deals > 0) closed_json += ",";
         closed_json += "{\"ticket\":" + IntegerToString((long)dticket)
                        + ",\"instrument_index\":" + IntegerToString(SymbolIndexOf(dsym))
                        + ",\"symbol\":\"" + dsym + "\",\"direction\":\"" + dside + "\""
                        + ",\"is_manual\":" + (is_man ? "true" : "false")
                        + ",\"volume_lots\":" + DoubleToString(dvol, 2)
                        + ",\"entry_price\":" + DoubleToString(dprc, 5)
                        + ",\"exit_price\":" + DoubleToString(dprc, 5)
                        + ",\"realized_pnl_cents\":" + IntegerToString(dpnl)
                        + ",\"fees_cents\":" + IntegerToString(dfee)
                        + ",\"strategy_name\":\"" + (is_man ? "Manual Position" : "Tickframe EA") + "\""
                        + ",\"exit_reason\":\"MT5_DEMO_DEAL\""
                        + ",\"opened_at\":" + IntegerToString(dtime)
                        + ",\"closed_at\":" + IntegerToString(dtime) + "}";
         added_deals++;
        }
      g_last_deal_time = max_dt;
     }
   closed_json += "]";

   string body = "{\"protocol_version\":1,\"message_id\":" + IntegerToString(mid)
                 + ",\"device_id\":\"" + InpDeviceId + "\",\"source\":\"MT5_DEMO\""
                 + ",\"balance_cents\":" + IntegerToString(bal)
                 + ",\"equity_cents\":" + IntegerToString(eq)
                 + ",\"margin_cents\":" + IntegerToString(margin)
                 + ",\"daily_dd_bps\":" + IntegerToString(dd_bps)
                 + ",\"overall_dd_bps\":" + IntegerToString(g_overall_dd.drawdown_bps)
                 + ",\"selected_instrument\":" + IntegerToString(g_selected_inst)
                 + ",\"runtime_mode\":" + IntegerToString(g_runtime_mode)
                 + ",\"overall_shutdown\":false,\"symbols\":" + syms
                 + ",\"positions\":" + pos_json
                 + ",\"closed_trades\":" + closed_json + "}";
   string resp = "";
   PostBridgeJson("/api/v1/bridge/telemetry", body, mid, resp);
  }

void PollBridgeCommands()
  {
   long now_ms = (long)GetTickCount64();
   if(!g_bridge.connected) return;
   long mid = UstsS2BridgeNextMessageId(g_bridge);
   string body = "{\"protocol_version\":1,\"message_id\":" + IntegerToString(mid)
                 + ",\"device_id\":\"" + InpDeviceId + "\"}";
   string resp = "";
   if(!PostBridgeJson("/api/v1/bridge/commands/poll", body, mid, resp)) return;
   // Extract "wire":"..." section and process each CMD|id|kind|arg_int line safely
   int wpos = StringFind(resp, "\"wire\"");
   if(wpos < 0) return;
   int cpos = StringFind(resp, "CMD|", wpos);
   while(cpos >= 0)
     {
      int end_q = StringFind(resp, "\"", cpos);
      int end_n = StringFind(resp, "\\n", cpos);
      int stop_at = end_q;
      if(end_n >= 0 && (stop_at < 0 || end_n < stop_at)) stop_at = end_n;
      string cmd_line = (stop_at > cpos ? StringSubstr(resp, cpos, stop_at - cpos) : StringSubstr(resp, cpos));
      string parts[];
      if(StringSplit(cmd_line, '|', parts) >= 4)
        {
         UstsS2BridgeCommandWire cw;
         UstsS2InitBridgeCommandWire(cw);
         cw.valid = true; cw.protocol_version = 1;
         cw.command_id = StringToInteger(parts[1]);
         cw.kind       = (int)StringToInteger(parts[2]);
         cw.arg_int    = (int)StringToInteger(parts[3]);
         int rc = UstsS2BridgeValidateCommand(g_bridge, cw);
         int ack_status = USTS_S2_BRIDGE_ACK_REJECTED;
         if(rc == USTS_S2_CMD_OK)
           {
            if(cw.kind == 1) { g_runtime_mode = USTS_S2_RT_MODE_OFF; ack_status = USTS_S2_BRIDGE_ACK_CONFIRMED; }
            else if(cw.kind == 2) { g_runtime_mode = USTS_S2_RT_MODE_MONITOR; ack_status = USTS_S2_BRIDGE_ACK_CONFIRMED; }
            else if(cw.kind == 3) { g_runtime_mode = USTS_S2_RT_MODE_PAPER_SIM; ack_status = USTS_S2_BRIDGE_ACK_CONFIRMED; }
            else if(cw.kind == 6 && cw.arg_int >= 0 && cw.arg_int < 10)
              { g_selected_inst = cw.arg_int; ack_status = USTS_S2_BRIDGE_ACK_CONFIRMED; }
            else if(cw.kind == 7) { g_emergency_latched = true; g_runtime_mode = USTS_S2_RT_MODE_OFF; ack_status = USTS_S2_BRIDGE_ACK_CONFIRMED; }
            else if(cw.kind == 8) { g_emergency_latched = false; g_runtime_mode = USTS_S2_RT_MODE_PAPER_SIM; ack_status = USTS_S2_BRIDGE_ACK_CONFIRMED; }
            else if(cw.kind == 9 && !g_emergency_latched && g_demo_verified)
              { g_runtime_mode = USTS_S2_RT_MODE_DEMO_CONTROLLED; ack_status = USTS_S2_BRIDGE_ACK_CONFIRMED; }
           }
         string ack_json = "";
         if(UstsS2BuildBridgeAckJson(g_bridge, cw.command_id, ack_status, g_runtime_mode, rc, now_ms, ack_json))
           {
            string ack_resp = "";
            PostBridgeJson("/api/v1/bridge/commands/" + IntegerToString(cw.command_id) + "/ack",
                           ack_json, g_bridge.next_message_id - 1, ack_resp);
           }
        }
      cpos = (stop_at >= 0 ? StringFind(resp, "CMD|", stop_at + 1) : -1);
     }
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
   g_selected_inst = (InpSelectedEntryInstrument >= 0 && InpSelectedEntryInstrument < 10 ? InpSelectedEntryInstrument : 0);
   UstsS2ConfigureBridgeClient(g_bridge, InpDeviceId, "mt5-demo-alias", "MT5_DEMO", InpBridgeTimeoutMs);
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
   SendBridgeTelemetry();
   PollBridgeCommands();
   long now_ms = (long)GetTickCount64();
   if(!UstsS2BridgeIsHealthy(g_bridge, now_ms))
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
