#ifndef USTS_S2_OPERATIONAL_RUNTIME_MQH
#define USTS_S2_OPERATIONAL_RUNTIME_MQH
#include <USTS\Integration\UstsTradingEngine.mqh>
#include <USTS\Execution\UstsExecutionAdapter.mqh>
#define USTS_S2_RT_MODE_OFF 0
#define USTS_S2_RT_MODE_MONITOR 1
#define USTS_S2_RT_MODE_PAPER_SIM 2
#define USTS_S2_RT_MODE_DEMO_CONTROLLED 3
#define USTS_S2_RT_ERR_NONE 0
#define USTS_S2_RT_ERR_LIVE_FORBIDDEN 1
#define USTS_S2_RT_ERR_HEDGING_REQUIRED 2
#define USTS_S2_RT_ERR_CONFIG_INVALID 3
#define USTS_S2_RT_ERR_NOT_READY 4
// Operational demo-only EA lifecycle controller (Priority One A-F & Priority Two).
// Connects UstsS2TradingEngine + UstsS2ExecutionAdapter + multi-symbol registry +
// bridge heartbeat guard. Never permits live accounts; never auto-authorises on restart.
struct UstsS2SymbolSpec
  {
   string canonical_name;
   string broker_symbol;
   bool enabled;
   bool session_open;
   int allowed_fill_mask;
   long stop_level_ticks;
   long freeze_level_ticks;
   long max_spread_ticks;
   long max_slippage_ticks;
   long min_volume_units;
   long max_volume_units;
   long step_volume_units;
  };
struct UstsS2RuntimeConfig
  {
   bool is_demo_account;
   bool hedging_account;
   bool require_hedging;
   int selected_entry_instrument;
   long heartbeat_timeout_msc;
   UstsS2SymbolSpec symbols[USTS_S2_DS_INSTRUMENTS];
  };
struct UstsS2RuntimeCycleReport
  {
   bool initialized;
   bool demo_only;
   bool live_blocked;
   bool bridge_healthy;
   bool new_entries_allowed;
   int runtime_mode;
   int selected_entry_instrument;
   int pm_actions_submitted;
   int pm_actions_rejected;
   bool entry_token_minted;
   bool entry_submitted;
   long entry_action_id;
   UstsS2TradingEngineReport engine;
  };
void UstsS2InitSymbolSpec(UstsS2SymbolSpec &s)
  {
   s.canonical_name=""; s.broker_symbol=""; s.enabled=false; s.session_open=false;
   s.allowed_fill_mask=USTS_S2_FILL_IOC | USTS_S2_FILL_RETURN;
   s.stop_level_ticks=5; s.freeze_level_ticks=0;
   s.max_spread_ticks=10; s.max_slippage_ticks=3;
   s.min_volume_units=10; s.max_volume_units=10000; s.step_volume_units=10;
  }
void UstsS2InitRuntimeConfig(UstsS2RuntimeConfig &c)
  {
   c.is_demo_account=false; c.hedging_account=false; c.require_hedging=true;
   c.selected_entry_instrument=0; c.heartbeat_timeout_msc=15000;
   string canon[10]={"EURUSD","GBPUSD","USDJPY","USDCHF","USDCAD","AUDUSD","NZDUSD","XAUUSD","BTCUSD","ETHUSD"};
   for(int i=0;i<USTS_S2_DS_INSTRUMENTS;i++)
     {
      UstsS2InitSymbolSpec(c.symbols[i]);
      c.symbols[i].canonical_name=canon[i];
      c.symbols[i].broker_symbol=canon[i];
      c.symbols[i].enabled=true;
      c.symbols[i].session_open=true;
     }
  }
void UstsS2InitRuntimeCycleReport(UstsS2RuntimeCycleReport &r)
  {
   r.initialized=false; r.demo_only=true; r.live_blocked=true;
   r.bridge_healthy=false; r.new_entries_allowed=false;
   r.runtime_mode=USTS_S2_RT_MODE_OFF; r.selected_entry_instrument=-1;
   r.pm_actions_submitted=0; r.pm_actions_rejected=0;
   r.entry_token_minted=false; r.entry_submitted=false; r.entry_action_id=0;
   UstsS2InitTradingEngineReport(r.engine);
  }
class UstsS2OperationalRuntime
  {
private:
   bool m_initialized;
   int m_init_error;
   int m_mode;
   bool m_bridge_connected;
   long m_last_heartbeat_msc;
   long m_next_token_id;
   long m_next_outcome_id;
   UstsS2RuntimeConfig m_cfg;
   UstsS2TradingEngine m_engine;
   UstsS2SimOrderBook m_book;
public:
   UstsS2OperationalRuntime(void)
     {
      m_initialized=false; m_init_error=USTS_S2_RT_ERR_NOT_READY;
      m_mode=USTS_S2_RT_MODE_OFF; m_bridge_connected=false;
      m_last_heartbeat_msc=0; m_next_token_id=1; m_next_outcome_id=1;
      UstsS2InitRuntimeConfig(m_cfg);
      UstsS2InitSimOrderBook(m_book);
     }
   int InitError(void) const { return(m_init_error); }
   bool IsInitialized(void) const { return(m_initialized); }
   int Mode(void) const { return(m_mode); }
   bool Init(const UstsS2RuntimeConfig &rt_cfg,const UstsS2FeedConfiguration &feed_cfg,
             const UstsS2ExecutionConfig &exec_cfg,const UstsS2StrategyPolicySet &strat_cfg,
             const UstsS2RegimeConfig &regime_cfg,const UstsS2PmConfig &pm_cfg,
             const UstsS2DynamicSizerConfig &sizer_cfg)
     {
      if(m_initialized) return(false);
      // Hard DEMO-ONLY gate: live accounts are permanently refused at OnInit.
      if(!rt_cfg.is_demo_account) { m_init_error=USTS_S2_RT_ERR_LIVE_FORBIDDEN; return(false); }
      if(rt_cfg.require_hedging && !rt_cfg.hedging_account)
        { m_init_error=USTS_S2_RT_ERR_HEDGING_REQUIRED; return(false); }
      if(rt_cfg.selected_entry_instrument<0 || rt_cfg.selected_entry_instrument>=USTS_S2_DS_INSTRUMENTS
         || rt_cfg.heartbeat_timeout_msc<1000)
        { m_init_error=USTS_S2_RT_ERR_CONFIG_INVALID; return(false); }
      if(!m_engine.Configure(feed_cfg,exec_cfg,strat_cfg,regime_cfg,pm_cfg,sizer_cfg))
        { m_init_error=USTS_S2_RT_ERR_CONFIG_INVALID; return(false); }
      m_cfg=rt_cfg;
      UstsS2InitSimOrderBook(m_book);
      m_book.demo_only=true;
      m_book.hedging_enabled=rt_cfg.hedging_account;
      // Restart NEVER auto-restores active entry authorisation; always starts OFF.
      m_mode=USTS_S2_RT_MODE_OFF;
      m_bridge_connected=false;
      m_last_heartbeat_msc=0;
      m_init_error=USTS_S2_RT_ERR_NONE;
      m_initialized=true;
      return(true);
     }
   bool SetMode(const int next_mode,const long cmd_id)
     {
      if(!m_initialized) return(false);
      if(next_mode<USTS_S2_RT_MODE_OFF || next_mode>USTS_S2_RT_MODE_DEMO_CONTROLLED) return(false);
      UstsS2OperatorCommand cmd; UstsS2InitOperatorCommand(cmd);
      cmd.command_id=cmd_id;
      if(next_mode==USTS_S2_RT_MODE_OFF) cmd.kind=USTS_S2_CMD_SET_OFF;
      else if(next_mode==USTS_S2_RT_MODE_MONITOR) cmd.kind=USTS_S2_CMD_SET_MONITOR;
      else cmd.kind=USTS_S2_CMD_SET_ADVISORY;
      if(m_engine.ApplyCommand(cmd)!=USTS_S2_CMD_OK) return(false);
      m_mode=next_mode;
      return(true);
     }
   bool SelectEntryInstrument(const int inst)
     {
      if(!m_initialized || inst<0 || inst>=USTS_S2_DS_INSTRUMENTS) return(false);
      m_cfg.selected_entry_instrument=inst;
      return(true);
     }
   bool SetSymbolSession(const int inst,const bool session_open)
     {
      if(!m_initialized || inst<0 || inst>=USTS_S2_DS_INSTRUMENTS) return(false);
      m_cfg.symbols[inst].session_open=session_open;
      return(true);
     }
   void UpdateBridgeHeartbeat(const bool connected,const long now_msc)
     {
      m_bridge_connected=connected;
      if(connected && now_msc>m_last_heartbeat_msc) m_last_heartbeat_msc=now_msc;
     }
   bool SeedPosition(const UstsS2PmPosition &pos)
     {
      if(!m_initialized || m_book.pos_count>=USTS_S2_PM_MAX_POSITIONS) return(false);
      m_book.positions[m_book.pos_count]=pos;
      m_book.pos_count++;
      return(true);
     }
   void SetForceNextReject(const bool v) { m_book.force_next_reject=v; }
   int OpenPositionCount(void) const { return(m_book.pos_count); }
   int PendingOrderCount(void) const { return(m_book.pending_count); }
   void InspectOrderBook(UstsS2SimOrderBook &out) const { out=m_book; }
   void InspectAlerts(UstsS2AlertQueue &out) const { m_engine.InspectAlerts(out); }
   int ApplyOperatorCommand(const UstsS2OperatorCommand &cmd)
     {
      if(!m_initialized) return(USTS_S2_CMD_ERR_INVALID);
      int rc=m_engine.ApplyCommand(cmd);
      if(rc==USTS_S2_CMD_OK && cmd.kind==USTS_S2_CMD_EMERGENCY_STOP) m_mode=USTS_S2_RT_MODE_OFF;
      return(rc);
     }
   // Two-phase broker confirmation handler (OnTradeTransaction equivalent).
   bool OnTradeConfirmation(const long action_id,const bool broker_ok,const long fill_price,
                            const long now_msc,const bool closed_outcome,const bool counted_loss,
                            const long pnl_cents,const int closed_strategy,const int closed_inst,
                            const int closed_regime,UstsS2ExecutionAction &confirmed)
     {
      UstsS2InitExecutionAction(confirmed);
      if(!m_initialized) return(false);
      int idx=UstsS2FindActionById(m_book,action_id);
      if(idx<0) return(false);
      int inst=m_book.actions[idx].instrument;
      if(inst<0 || inst>=USTS_S2_DS_INSTRUMENTS) return(false);
      UstsS2SymbolSpec sp=m_cfg.symbols[inst];
      bool ok=UstsS2ConfirmExecutionAction(m_book,action_id,broker_ok,fill_price,
                                           sp.max_slippage_ticks,now_msc,
                                           sp.min_volume_units,sp.step_volume_units,
                                           sp.stop_level_ticks,sp.freeze_level_ticks,confirmed);
      if(ok && closed_outcome && confirmed.state==USTS_S2_EXEC_STATE_CONFIRMED)
        {
         UstsS2StrategyOutcome so; UstsS2InitStrategyOutcome(so);
         so.outcome_id=m_next_outcome_id; m_next_outcome_id++;
         so.observed_msc=now_msc; so.strategy=closed_strategy;
         so.instrument=closed_inst; so.regime=closed_regime;
         so.verified=true; so.counted_as_loss=counted_loss; so.pnl_cents=pnl_cents;
         UstsS2StrategyBucketReport sr;
         m_engine.RecordStrategyOutcome(so,sr);
        }
      return(ok);
     }
   void OnCycle(UstsS2RecoveryOwner &owner,UstsS2AccountSafetySource &safety,UstsS2ManagementReportSink &sink,
                UstsS2RecoveryAuthority &authority,UstsS2DailyEvidenceSource &daily,
                UstsS2IndexedQuoteSource &quotes,UstsS2ExecutionSampleSource &exec_source,
                UstsS2PendingViewSource &pending_source,UstsS2EntryContextSource &entry_source,
                const UstsS2ExposureSnapshot &exposure,const UstsS2EngineMarketSnapshot &mkt,
                const int candidate_strategy,const int candidate_regime,
                const string scope,const string environment,const long config,const long now,const long age,
                UstsS2RuntimeCycleReport &report)
     {
      UstsS2InitRuntimeCycleReport(report);
      report.initialized=m_initialized;
      report.runtime_mode=m_mode;
      report.selected_entry_instrument=m_cfg.selected_entry_instrument;
      if(!m_initialized) return;
      report.bridge_healthy=m_bridge_connected && (now>=m_last_heartbeat_msc)
                            && ((now-m_last_heartbeat_msc)<=m_cfg.heartbeat_timeout_msc);
      // 1. Build live open-position batch from tracked order book (EA + manual + hedged)
      UstsS2PmBatchInput pm_in; UstsS2InitPmBatchInput(pm_in);
      pm_in.count=m_book.pos_count;
      for(int i=0;i<m_book.pos_count;i++) pm_in.positions[i]=m_book.positions[i];
      // 2. Run unified management-first trading engine
      m_engine.Run(owner,safety,sink,authority,daily,quotes,exec_source,pending_source,entry_source,
                   pm_in,exposure,mkt,m_cfg.selected_entry_instrument,candidate_strategy,candidate_regime,
                   scope,environment,config,now,age,report.engine);
      // 3. ALWAYS execute local position management actions (even if disconnected or OFF/MONITOR/PAPER)
      for(int i=0;i<report.engine.positions.count;i++)
        {
         UstsS2PmDecision dec=report.engine.positions.decisions[i];
         if(dec.action==USTS_S2_PM_ACTION_HOLD || dec.action==USTS_S2_PM_ACTION_NONE
            || dec.action==USTS_S2_PM_ACTION_INVALID) continue;
         UstsS2ExecutionAction act;
         if(UstsS2SubmitPositionAction(m_book,dec,now,act)) report.pm_actions_submitted++;
         else report.pm_actions_rejected++;
        }
      // 4. Gate new entries: ONLY DEMO_CONTROLLED with a live healthy bridge heartbeat may
      //    submit demo entries. OFF / MONITOR / PAPER_SIM block new entries while keeping
      //    local protective position management running without auto-flattening!
      int sel=m_cfg.selected_entry_instrument;
      bool mode_allows=(m_mode==USTS_S2_RT_MODE_DEMO_CONTROLLED && report.bridge_healthy);
      bool sym_ok=(sel>=0 && sel<USTS_S2_DS_INSTRUMENTS
                   && m_cfg.symbols[sel].enabled && m_cfg.symbols[sel].session_open);
      report.new_entries_allowed=mode_allows && sym_ok;
      if(report.new_entries_allowed && report.engine.proposal_ready && report.engine.strategy.has_candidate)
        {
         UstsS2SymbolSpec sp=m_cfg.symbols[sel];
         UstsS2RiskApprovalToken tok;
         bool minted=UstsS2MintRiskApprovalToken(m_cfg.is_demo_account,report.engine.advisory.advisory_ready,
                                                 sel,report.engine.strategy.selected,report.engine.sizing,
                                                 sp.min_volume_units,sp.max_volume_units,sp.step_volume_units,
                                                 sp.max_spread_ticks,sp.max_slippage_ticks,sp.stop_level_ticks,
                                                 sp.allowed_fill_mask,now+60000,m_next_token_id,tok);
         if(minted)
           {
            m_next_token_id++;
            report.entry_token_minted=true;
            UstsS2ExecutionAction eact;
            if(UstsS2SubmitDemoEntry(m_book,sel,tok,mkt.bid_ticks,mkt.ask_ticks,now,eact))
              {
               report.entry_submitted=true;
               report.entry_action_id=eact.action_id;
              }
           }
        }
     }
   void OnShutdown(const int reason)
     {
      // Always de-authorise active entry mode on shutdown; never auto-restore on restart.
      if(reason>=0 || reason<0)
        {
         m_mode=USTS_S2_RT_MODE_OFF;
         m_bridge_connected=false;
        }
     }
  };
#endif
