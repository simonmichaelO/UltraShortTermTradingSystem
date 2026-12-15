#ifndef USTS_S2_TRADING_ENGINE_MQH
#define USTS_S2_TRADING_ENGINE_MQH
#include <USTS\Integration\UstsAdvisoryCycle.mqh>
#include <USTS\Strategies\UstsStrategyEngine.mqh>
#include <USTS\PositionManagement\UstsPositionManager.mqh>
#include <USTS\Integration\UstsDashboardBridge.mqh>
// Unified top-level native advisory orchestrator composing durable recovery, whole-account
// safety, daily safety, 10-feed quote ingress, micro + multi-frame context, market-regime
// intelligence, uncalibrated multi-strategy baseline, adaptive EA+manual+hedged position
// management, dynamic correlation/directional risk sizing, cumulative drawdown tracking
// (overall_shutdown=false), safe operator controls, alert queue, and checksummed telemetry.
// Permanently advisory-only: entry_blocked=true, live_send_blocked=true, zero order sending.
struct UstsS2EngineMarketSnapshot
  {
   long equity_cents;
   long free_margin_cents;
   long bid_ticks;
   long ask_ticks;
   long min_stop_ticks;
   long max_spread_ticks;
   long tick_value_cents_per_step;
   long margin_per_step_cents;
   long min_volume_units;
   long max_volume_units;
   long step_volume_units;
   int setup_quality_bps;
   int volatility_scale_bps;
   int consecutive_losses;
  };
struct UstsS2TradingEngineReport
  {
   bool entered;
   bool configured;
   bool entry_blocked;
   bool live_send_blocked;
   bool overall_shutdown;
   bool uncalibrated_baseline;
   bool position_mgmt_ran;
   bool regime_attempted;
   bool strategy_attempted;
   bool sizing_attempted;
   bool proposal_ready;
   bool telemetry_valid;
   int operator_mode;
   int operator_preset;
   UstsS2AdvisoryCycleReport advisory;
   UstsS2PmBatchReport positions;
   UstsS2OverallDdState overall_dd;
   UstsS2RegimeReport regime;
   UstsS2StrategyEvalReport strategy;
   UstsS2SizingReport sizing;
   string telemetry;
  };
void UstsS2InitEngineMarketSnapshot(UstsS2EngineMarketSnapshot &m)
  {
   m.equity_cents=0; m.free_margin_cents=0; m.bid_ticks=0; m.ask_ticks=0;
   m.min_stop_ticks=0; m.max_spread_ticks=0;
   m.tick_value_cents_per_step=0; m.margin_per_step_cents=0;
   m.min_volume_units=0; m.max_volume_units=0; m.step_volume_units=0;
   m.setup_quality_bps=5000; m.volatility_scale_bps=10000; m.consecutive_losses=0;
  }
void UstsS2InitTradingEngineReport(UstsS2TradingEngineReport &r)
  {
   r.entered=false; r.configured=false; r.entry_blocked=true;
   r.live_send_blocked=true; r.overall_shutdown=false; r.uncalibrated_baseline=true;
   r.position_mgmt_ran=false; r.regime_attempted=false; r.strategy_attempted=false;
   r.sizing_attempted=false; r.proposal_ready=false; r.telemetry_valid=false;
   r.operator_mode=USTS_S2_OP_OFF; r.operator_preset=USTS_S2_PRESET_BALANCED;
   UstsS2InitAdvisoryCycleReport(r.advisory);
   UstsS2InitPmBatchReport(r.positions);
   UstsS2InitOverallDdState(r.overall_dd);
   UstsS2InitRegimeReport(r.regime);
   UstsS2InitStrategyEvalReport(r.strategy);
   UstsS2InitSizingReport(r.sizing);
   r.telemetry="";
  }
class UstsS2TradingEngine
  {
private:
   bool m_configured;
   bool m_running;
   UstsS2AdvisoryCycle m_advisory;
   UstsS2StrategyHealth m_strategy_health;
   UstsS2RegimeConfig m_regime_cfg;
   UstsS2PmConfig m_pm_cfg;
   UstsS2DynamicSizerConfig m_sizer_cfg;
   UstsS2OverallDdState m_overall_dd;
   UstsS2OperatorState m_operator;
   UstsS2AlertQueue m_alerts;
public:
   UstsS2TradingEngine(void)
     {
      m_configured=false; m_running=false;
      UstsS2InitRegimeConfig(m_regime_cfg);
      UstsS2InitPmConfig(m_pm_cfg);
      UstsS2InitDynamicSizerConfig(m_sizer_cfg);
      UstsS2InitOverallDdState(m_overall_dd);
      UstsS2InitOperatorState(m_operator);
      UstsS2InitAlertQueue(m_alerts);
     }
   bool Configure(const UstsS2FeedConfiguration &feed_cfg,const UstsS2ExecutionConfig &exec_cfg,
                  const UstsS2StrategyPolicySet &strat_cfg,const UstsS2RegimeConfig &regime_cfg,
                  const UstsS2PmConfig &pm_cfg,const UstsS2DynamicSizerConfig &sizer_cfg)
     {
      if(m_configured || m_running) return(false);
      if(!UstsS2RegimeConfigValid(regime_cfg) || !UstsS2PmConfigValid(pm_cfg)
         || !UstsS2DynamicSizerConfigValid(sizer_cfg)) return(false);
      for(int s=0;s<USTS_S2_STRAT_MAX;s++)
         if(!UstsS2StrategyPolicyValid(strat_cfg.policies[s])) return(false);
      if(!m_advisory.Configure(feed_cfg,exec_cfg,strat_cfg)) return(false);
      for(int s=0;s<USTS_S2_STRAT_MAX;s++)
         if(!m_strategy_health.ConfigureStrategy(s,strat_cfg.policies[s])) return(false);
      m_regime_cfg=regime_cfg; m_pm_cfg=pm_cfg; m_sizer_cfg=sizer_cfg;
      UstsS2InitOverallDdState(m_overall_dd);
      UstsS2InitOperatorState(m_operator);
      UstsS2InitAlertQueue(m_alerts);
      m_configured=true;
      return(true);
     }
   int ApplyCommand(const UstsS2OperatorCommand &cmd)
     {
      if(m_running || !m_configured) return(USTS_S2_CMD_ERR_INVALID);
      return(UstsS2ApplyOperatorCommand(cmd,m_operator,m_sizer_cfg,m_alerts));
     }
   int RecordStrategyOutcome(const UstsS2StrategyOutcome &outcome,UstsS2StrategyBucketReport &report)
     {
      if(m_running || !m_configured) { UstsS2InitStrategyReport(report); return(1); }
      int rc1=m_advisory.RecordStrategyOutcome(outcome,report);
      if(rc1!=0) return(rc1);
      UstsS2StrategyBucketReport mirror;
      return(m_strategy_health.RecordOutcome(outcome,mirror)==0 ? 0 : 1);
     }
   bool ResumeStrategyBucket(const int strategy,const int instrument,const int regime,
                             const long approval_id,UstsS2StrategyBucketReport &report)
     {
      if(m_running || !m_configured) { UstsS2InitStrategyReport(report); return(false); }
      if(!m_advisory.ResumeStrategyBucket(strategy,instrument,regime,approval_id,report)) return(false);
      UstsS2StrategyBucketReport mirror;
      return(m_strategy_health.ResumeBucket(strategy,instrument,regime,approval_id,mirror));
     }
   void InspectOperator(UstsS2OperatorState &out) const { out=m_operator; }
   void InspectAlerts(UstsS2AlertQueue &out) const { out=m_alerts; }
   void InspectOverallDrawdown(UstsS2OverallDdState &out) const { out=m_overall_dd; }
   void Run(UstsS2RecoveryOwner &owner,UstsS2AccountSafetySource &safety,UstsS2ManagementReportSink &sink,
            UstsS2RecoveryAuthority &authority,UstsS2DailyEvidenceSource &daily,UstsS2IndexedQuoteSource &quotes,
            UstsS2ExecutionSampleSource &exec_source,UstsS2PendingViewSource &pending_source,
            UstsS2EntryContextSource &entry_source,const UstsS2PmBatchInput &open_positions,
            const UstsS2ExposureSnapshot &exposure,const UstsS2EngineMarketSnapshot &mkt,
            const int selected_instrument,const int candidate_strategy,const int candidate_regime,
            const string scope,const string environment,const long config,const long now,const long age,
            UstsS2TradingEngineReport &report)
     {
      UstsS2InitTradingEngineReport(report);
      if(m_running) return;
      m_running=true; report.entered=true; report.configured=m_configured;
      report.operator_mode=m_operator.mode; report.operator_preset=m_operator.preset;
      // 1. Advisory cycle (management-first whole-account safety, durable daily/audit, feed, features, MF, exec, pending, gate)
      m_advisory.Run(owner,safety,sink,authority,daily,quotes,exec_source,pending_source,entry_source,
                     selected_instrument,candidate_strategy,candidate_regime,scope,environment,
                     config,now,age,report.advisory);
      if(!m_configured) { m_running=false; return; }
      bool acct_emerg=report.advisory.market.feed.management.safety.emergency_required
                      || (m_operator.mode==USTS_S2_OP_EMERGENCY_STOP);
      // 2. Always-on EA + manual + hedged position management (even in OFF / MONITOR / ESTOP)
      UstsS2PmBatchInput pm_in=open_positions;
      pm_in.account_emergency=acct_emerg;
      report.position_mgmt_ran=true;
      UstsS2EvaluatePositionBatch(m_pm_cfg,pm_in,report.positions);
      for(int i=0;i<report.positions.count;i++)
        {
         UstsS2PmDecision dec=report.positions.decisions[i];
         if(dec.action==USTS_S2_PM_ACTION_EMERGENCY_EXIT)
            UstsS2PushAlert(m_alerts,USTS_S2_SEV_CRITICAL,USTS_S2_ALERT_EMERGENCY_EXIT,
                            dec.instrument,dec.ticket,dec.close_volume_units);
         else if(dec.action==USTS_S2_PM_ACTION_ATTACH_SL && dec.is_manual)
            UstsS2PushAlert(m_alerts,USTS_S2_SEV_URGENT,USTS_S2_ALERT_MANUAL_NO_SL,
                            dec.instrument,dec.ticket,dec.proposed_sl);
        }
      // 3. Cumulative lifetime overall drawdown update (explicitly overall_shutdown=false)
      bool prev_warn=m_overall_dd.warning_active;
      bool prev_thr=m_overall_dd.throttle_active;
      if(mkt.equity_cents>0)
        {
         UstsS2UpdateOverallDrawdown(m_sizer_cfg,mkt.equity_cents,m_overall_dd);
         if(m_overall_dd.throttle_active && !prev_thr)
            UstsS2PushAlert(m_alerts,USTS_S2_SEV_URGENT,USTS_S2_ALERT_DD_THROTTLE,-1,0,m_overall_dd.drawdown_bps);
         else if(m_overall_dd.warning_active && !prev_warn)
            UstsS2PushAlert(m_alerts,USTS_S2_SEV_WARNING,USTS_S2_ALERT_DD_WARNING,-1,0,m_overall_dd.drawdown_bps);
        }
      report.overall_dd=m_overall_dd;
      report.overall_shutdown=false;
      // 4. Market-regime intelligence on active instrument
      int active=report.advisory.market.feed.instrument;
      if(active>=0 && active<USTS_S2_DS_INSTRUMENTS)
        {
         report.regime_attempted=true;
         UstsS2ClassifyRegime(m_regime_cfg,report.advisory.market.features,report.advisory.multiframe,report.regime);
        }
      // 5. Advisory multi-strategy + dynamic sizing (ONLY in ADVISORY mode, enabled slot, no emergency, advisory_ready)
      if(m_operator.mode==USTS_S2_OP_ADVISORY && !acct_emerg && report.advisory.advisory_ready
         && active>=0 && active<USTS_S2_DS_INSTRUMENTS && active==selected_instrument
         && m_operator.instrument_enabled[active])
        {
         report.strategy_attempted=true;
         UstsS2EvaluateStrategies(active,mkt.bid_ticks,mkt.ask_ticks,mkt.min_stop_ticks,mkt.max_spread_ticks,
                                  report.advisory.market.features,report.advisory.multiframe,report.regime,
                                  m_strategy_health,report.strategy);
         if(report.strategy.has_candidate)
           {
            UstsS2SizingRequest sreq; UstsS2InitSizingRequest(sreq);
            sreq.instrument=active;
            sreq.direction=report.strategy.selected.direction;
            sreq.equity_cents=mkt.equity_cents;
            sreq.free_margin_cents=mkt.free_margin_cents;
            sreq.stop_distance_ticks=report.strategy.selected.stop_distance_ticks;
            sreq.tick_value_cents_per_step=mkt.tick_value_cents_per_step;
            sreq.margin_per_step_cents=mkt.margin_per_step_cents;
            sreq.min_volume_units=mkt.min_volume_units;
            sreq.max_volume_units=mkt.max_volume_units;
            sreq.step_volume_units=mkt.step_volume_units;
            sreq.setup_quality_bps=mkt.setup_quality_bps;
            sreq.volatility_scale_bps=mkt.volatility_scale_bps;
            sreq.consecutive_losses=mkt.consecutive_losses;
            report.sizing_attempted=true;
            UstsS2ComputeDynamicSize(m_sizer_cfg,m_overall_dd,exposure,sreq,report.sizing);
            if(report.sizing.approved)
              {
               report.proposal_ready=true;
               UstsS2PushAlert(m_alerts,USTS_S2_SEV_INFO,USTS_S2_ALERT_PROPOSAL_READY,
                               active,0,report.sizing.volume_units);
              }
           }
        }
      // 6. Canonical Adler-32 checksummed ASCII telemetry snapshot
      UstsS2TelemetrySnapshot snap; UstsS2InitTelemetrySnapshot(snap);
      snap.mode=m_operator.mode; snap.preset=m_operator.preset;
      snap.live_send_blocked=true; snap.overall_shutdown=false;
      snap.equity_cents=(mkt.equity_cents>0 ? mkt.equity_cents : 0);
      snap.drawdown_bps=m_overall_dd.drawdown_bps;
      snap.max_drawdown_bps=m_overall_dd.max_drawdown_bps;
      snap.active_instrument=active;
      snap.regime=report.regime.regime;
      snap.proposal_ready=report.proposal_ready;
      snap.pm_actions=report.positions.action_count;
      snap.pm_emergencies=report.positions.emergency_count;
      snap.alert_seq=m_alerts.next_seq-1;
      report.telemetry_valid=UstsS2EncodeDashboardTelemetry(snap,report.telemetry);
      m_running=false;
     }
  };
#endif
