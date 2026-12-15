#ifndef USTS_S2_ENTRY_RISK_GATE_MQH
#define USTS_S2_ENTRY_RISK_GATE_MQH
#include <USTS\Integration\UstsMarketFeatureCycle.mqh>
#define USTS_S2_GATE_MAX_SLOTS 5
#define USTS_S2_GATE_LOT_MAX 1000000000000
#define USTS_S2_GATE_VETO_CONTEXT 1
#define USTS_S2_GATE_VETO_MANAGEMENT 2
#define USTS_S2_GATE_VETO_SAFETY 4
#define USTS_S2_GATE_VETO_DAILY 8
#define USTS_S2_GATE_VETO_LIFECYCLE 16
#define USTS_S2_GATE_VETO_INSTRUMENT 32
#define USTS_S2_GATE_VETO_FEATURES 64
#define USTS_S2_GATE_VETO_SOURCE 128
#define USTS_S2_GATE_VETO_SESSION 256
#define USTS_S2_GATE_VETO_CALENDAR 512
#define USTS_S2_GATE_VETO_RELIABILITY 1024
#define USTS_S2_GATE_VETO_SPREAD 2048
#define USTS_S2_GATE_VETO_STOP_COST 4096
#define USTS_S2_GATE_VETO_VOLUME 8192
#define USTS_S2_GATE_VETO_INDIVIDUAL 16384
#define USTS_S2_GATE_VETO_AGGREGATE 32768
#define USTS_S2_GATE_VETO_MARGIN 65536
#define USTS_S2_GATE_VETO_SLOTS 131072
#define USTS_S2_GATE_VETO_ARITHMETIC 262144
#define USTS_S2_SESSION_UNKNOWN 0
#define USTS_S2_SESSION_OPEN 1
#define USTS_S2_SESSION_CLOSED 2
#define USTS_S2_SESSION_CLOSE_ONLY 3
#define USTS_S2_SESSION_QUOTE_ONLY 4
#define USTS_S2_SESSION_MAINTENANCE 5
// Advisory pre-trade risk and sizing gate only. No order sender, broker connection,
// calibrated strategy or entry permission. entry_blocked and live_send_blocked stay true.
struct UstsS2EntryContext
  {
   bool valid;
   string account_scope;
   string environment;
   long config_version;
   int instrument;
   string symbol;
   long observed_msc;
   long quote_msc;
   int session_mode;
   bool session_verified;
   long session_start_msc;
   long session_end_msc;
   bool calendar_verified;
   bool calendar_blackout;
   bool reliability_ok;
   int consecutive_rejects;
   int max_rejects;
   long latency_msc;
   long max_latency_msc;
   long slippage_ticks;
   long max_slippage_ticks;
   long spread_ticks;
   long max_spread_ticks;
   long stop_distance_ticks;
   long min_stop_ticks;
   long min_lot_e6;
   long step_lot_e6;
   long max_lot_e6;
   long requested_lot_e6;
   long valuation_lot_e6;
   long equity_cents;
   long stop_loss_cents;
   long spread_cents;
   long slippage_cents;
   long fees_cents;
   long expected_gross_cents;
   long candidate_margin_cents;
   long margin_stress_cents;
   int candidate_slots;
  };
struct UstsS2EntryGateReport
  {
   bool evaluated;
   bool entry_blocked;
   bool live_send_blocked;
   bool advisory_fits_caps;
   bool source_changed;
   int veto_mask;
   int primary_veto;
   int instrument;
   long floored_lot_e6;
   long candidate_risk_cents;
   long projected_aggregate_risk_cents;
   long projected_margin_cents;
   long projected_slots;
   long individual_cap_cents;
   long aggregate_cap_cents;
   long margin_cap_cents;
  };
void UstsS2InitEntryContext(UstsS2EntryContext &c)
  {
   c.valid=false; c.account_scope=""; c.environment=""; c.config_version=0;
   c.instrument=-1; c.symbol=""; c.observed_msc=0; c.quote_msc=0;
   c.session_mode=USTS_S2_SESSION_UNKNOWN; c.session_verified=false;
   c.session_start_msc=0; c.session_end_msc=0;
   c.calendar_verified=false; c.calendar_blackout=true;
   c.reliability_ok=false; c.consecutive_rejects=0; c.max_rejects=0;
   c.latency_msc=0; c.max_latency_msc=0; c.slippage_ticks=0; c.max_slippage_ticks=0;
   c.spread_ticks=0; c.max_spread_ticks=0; c.stop_distance_ticks=0; c.min_stop_ticks=0;
   c.min_lot_e6=0; c.step_lot_e6=0; c.max_lot_e6=0; c.requested_lot_e6=0; c.valuation_lot_e6=0;
   c.equity_cents=0; c.stop_loss_cents=0; c.spread_cents=0; c.slippage_cents=0;
   c.fees_cents=0; c.expected_gross_cents=0; c.candidate_margin_cents=0; c.margin_stress_cents=0;
   c.candidate_slots=0;
  }
void UstsS2InitEntryGateReport(UstsS2EntryGateReport &r)
  {
   r.evaluated=false; r.entry_blocked=true; r.live_send_blocked=true;
   r.advisory_fits_caps=false; r.source_changed=false;
   r.veto_mask=0; r.primary_veto=0; r.instrument=-1; r.floored_lot_e6=0;
   r.candidate_risk_cents=0; r.projected_aggregate_risk_cents=0;
   r.projected_margin_cents=0; r.projected_slots=0;
   r.individual_cap_cents=0; r.aggregate_cap_cents=0; r.margin_cap_cents=0;
  }
class UstsS2EntryContextSource
  {
public:
   virtual bool Observe(UstsS2EntryContext &out)
     { UstsS2InitEntryContext(out); return(false); }
  };
bool UstsS2SameEntryContext(const UstsS2EntryContext &a,const UstsS2EntryContext &b)
  {
   return(a.valid==b.valid && a.account_scope==b.account_scope && a.environment==b.environment
      && a.config_version==b.config_version && a.instrument==b.instrument && a.symbol==b.symbol
      && a.observed_msc==b.observed_msc && a.quote_msc==b.quote_msc
      && a.session_mode==b.session_mode && a.session_verified==b.session_verified
      && a.session_start_msc==b.session_start_msc && a.session_end_msc==b.session_end_msc
      && a.calendar_verified==b.calendar_verified && a.calendar_blackout==b.calendar_blackout
      && a.reliability_ok==b.reliability_ok && a.consecutive_rejects==b.consecutive_rejects
      && a.max_rejects==b.max_rejects && a.latency_msc==b.latency_msc
      && a.max_latency_msc==b.max_latency_msc && a.slippage_ticks==b.slippage_ticks
      && a.max_slippage_ticks==b.max_slippage_ticks && a.spread_ticks==b.spread_ticks
      && a.max_spread_ticks==b.max_spread_ticks && a.stop_distance_ticks==b.stop_distance_ticks
      && a.min_stop_ticks==b.min_stop_ticks && a.min_lot_e6==b.min_lot_e6
      && a.step_lot_e6==b.step_lot_e6 && a.max_lot_e6==b.max_lot_e6
      && a.requested_lot_e6==b.requested_lot_e6 && a.valuation_lot_e6==b.valuation_lot_e6
      && a.equity_cents==b.equity_cents && a.stop_loss_cents==b.stop_loss_cents
      && a.spread_cents==b.spread_cents && a.slippage_cents==b.slippage_cents
      && a.fees_cents==b.fees_cents && a.expected_gross_cents==b.expected_gross_cents
      && a.candidate_margin_cents==b.candidate_margin_cents
      && a.margin_stress_cents==b.margin_stress_cents && a.candidate_slots==b.candidate_slots);
  }
void UstsS2AddGateVeto(UstsS2EntryGateReport &r,const int veto)
  {
   if((r.veto_mask & veto)==0) r.veto_mask=r.veto_mask | veto;
   if(r.primary_veto==0) r.primary_veto=veto;
  }
bool UstsS2GateFeaturesReady(const UstsS2FeatureReport &f)
  {
   if(f.status!=0 || !f.entry_blocked || !f.consumed || !f.fresh) return(false);
   for(int j=0;j<3;j++)
      if(f.frames[j].known && f.frames[j].fresh) return(true);
   return(false);
  }
void UstsS2EvaluateEntryRiskGate(const UstsS2MarketFeatureReport &cycle,const UstsS2FeedStatus &feed_status,
                                 const UstsS2FeatureState &feature_state,const bool has_owner_snapshot,
                                 const UstsS2LifecycleSnapshot &retained,const int selected_instrument,
                                 UstsS2EntryContextSource &source,const string scope,const string environment,
                                 const long config,const long now,const long age,UstsS2EntryGateReport &report)
  {
   UstsS2InitEntryGateReport(report);
   report.evaluated=true;
   if(!UstsS2CheckpointScopeValid(scope) || (environment!="demo" && environment!="paper")
      || config<1 || now<1 || age<1 || age>60000)
     { UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_CONTEXT); return; }
   if(!cycle.entered || !cycle.entry_blocked || !cycle.feed.entered || !cycle.feed.entry_blocked
      || !cycle.feed.management.entered || !cycle.feed.management.entry_blocked
      || !cycle.feed.management.management_delivered
      || cycle.feed.management.daily_result!=USTS_S2_OWNER_COMMITTED
      || cycle.feed.management.audit_result!=USTS_S2_OWNER_COMMITTED
      || cycle.feed.management.audit_ack<1 || cycle.feed.management.assessment_required)
      UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_MANAGEMENT);
   UstsS2AccountSafetyReport safety=cycle.feed.management.safety;
   if(safety.status!=USTS_S2_PROTECTION_REVIEWED || !safety.entry_blocked || safety.emergency_required
      || safety.arithmetic_fault || !safety.risk_complete || !safety.margin_complete || !safety.slots_complete
      || safety.individual_breaches!=0 || safety.aggregate_breach || safety.margin_breach || safety.slots_breach
      || safety.equity_cents<1 || safety.equity_cents>USTS_S2_SAFETY_CASH_MAX
      || safety.risk_cents<0 || safety.margin_cents<0 || safety.slots<0)
      UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_SAFETY);
   UstsS2DailyReport daily=cycle.feed.management.daily;
   if(!daily.accepted || !daily.entry_blocked || daily.emergency_required || daily.monitoring_only)
      UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_DAILY);
   if(!has_owner_snapshot || !retained.valid
      || retained.state.recovery.account_scope!=scope || retained.state.recovery.environment!=environment
      || retained.state.intents.config_version!=config
      || retained.state.lifecycle_fault || retained.state.storage_fault || retained.state.storage_pending
      || !retained.state.recovery.has_retained
      || retained.state.recovery.retained.target_latched
      || retained.state.recovery.retained.drawdown_latched
      || UstsS2UnresolvedIntents(retained.state.intents)!=0)
      UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_LIFECYCLE);
   if(selected_instrument<0 || selected_instrument>9 || cycle.feed.instrument!=selected_instrument
      || !cycle.feed.selected || !cycle.feed.feed_attempted || !feed_status.valid || feed_status.fault
      || feed_status.symbol=="")
      UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_INSTRUMENT);
   else report.instrument=selected_instrument;
   if(!cycle.features_attempted || !feature_state.valid || feature_state.fault
      || !UstsS2GateFeaturesReady(cycle.features))
      UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_FEATURES);
   UstsS2EntryContext ctx; UstsS2InitEntryContext(ctx);
   if(!source.Observe(ctx) || !ctx.valid || ctx.account_scope!=scope || ctx.environment!=environment
      || ctx.config_version!=config || ctx.instrument!=selected_instrument
      || (feed_status.valid && ctx.symbol!=feed_status.symbol) || ctx.symbol==""
      || !UstsS2ProtectionFresh(ctx.observed_msc,now,age)
      || !UstsS2ProtectionFresh(ctx.quote_msc,now,age) || ctx.quote_msc>ctx.observed_msc)
     { UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_SOURCE); return; }
   if(!ctx.session_verified || ctx.session_mode!=USTS_S2_SESSION_OPEN
      || ctx.session_start_msc<1 || ctx.session_end_msc<=ctx.session_start_msc
      || ctx.observed_msc<ctx.session_start_msc || ctx.observed_msc>=ctx.session_end_msc)
      UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_SESSION);
   if(!ctx.calendar_verified || ctx.calendar_blackout)
      UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_CALENDAR);
   if(!ctx.reliability_ok || ctx.max_rejects<0 || ctx.consecutive_rejects<0
      || ctx.consecutive_rejects>ctx.max_rejects || ctx.max_latency_msc<1
      || ctx.latency_msc<0 || ctx.latency_msc>ctx.max_latency_msc
      || ctx.max_slippage_ticks<0 || ctx.slippage_ticks<0 || ctx.slippage_ticks>ctx.max_slippage_ticks)
      UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_RELIABILITY);
   if(ctx.max_spread_ticks<0 || ctx.spread_ticks<0 || ctx.spread_ticks>ctx.max_spread_ticks)
      UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_SPREAD);
   long cost_sum=0, cost_tmp=0;
   bool cost_ok=UstsS2SafetyAdd(ctx.spread_cents,ctx.slippage_cents,cost_tmp)
      && UstsS2SafetyAdd(cost_tmp,ctx.fees_cents,cost_sum);
   if(!cost_ok) UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_ARITHMETIC);
   if(ctx.min_stop_ticks<1 || ctx.stop_distance_ticks<ctx.min_stop_ticks
      || ctx.stop_loss_cents<1 || ctx.spread_cents<0 || ctx.slippage_cents<0 || ctx.fees_cents<0
      || ctx.expected_gross_cents<1 || !cost_ok || cost_sum>=ctx.expected_gross_cents)
      UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_STOP_COST);
   long floored=0;
   bool grid_ok=ctx.min_lot_e6>=1 && ctx.step_lot_e6>=1 && ctx.max_lot_e6>=ctx.min_lot_e6
      && ctx.max_lot_e6<=USTS_S2_GATE_LOT_MAX
      && (ctx.min_lot_e6 % ctx.step_lot_e6)==0 && (ctx.max_lot_e6 % ctx.step_lot_e6)==0
      && ctx.requested_lot_e6>=ctx.min_lot_e6 && ctx.requested_lot_e6<=ctx.max_lot_e6;
   if(grid_ok) floored=(ctx.requested_lot_e6 / ctx.step_lot_e6) * ctx.step_lot_e6;
   if(!grid_ok || floored<ctx.min_lot_e6 || ctx.valuation_lot_e6!=floored)
      UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_VOLUME);
   else report.floored_lot_e6=floored;
   if(ctx.equity_cents<1 || ctx.equity_cents>USTS_S2_SAFETY_CASH_MAX
      || (safety.equity_cents>=1 && ctx.equity_cents!=safety.equity_cents))
      UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_SAFETY);
   long equity=ctx.equity_cents;
   long cap10=UstsS2SafetyCeiling(equity,10);
   long cap40=UstsS2SafetyCeiling(equity,40);
   long cap70=UstsS2SafetyCeiling(equity,70);
   report.individual_cap_cents=cap10;
   report.aggregate_cap_cents=cap40;
   report.margin_cap_cents=cap70;
   long cand_risk=0;
   if(cost_ok && ctx.stop_loss_cents>=1)
     {
      if(!UstsS2SafetyAdd(ctx.stop_loss_cents,cost_sum,cand_risk))
         UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_ARITHMETIC);
      else
        {
         report.candidate_risk_cents=cand_risk;
         if(cap10<1 || cand_risk>cap10) UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_INDIVIDUAL);
         long proj_agg=0;
         if(safety.risk_cents<0 || !UstsS2SafetyAdd(safety.risk_cents,cand_risk,proj_agg))
            UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_ARITHMETIC);
         else
           {
            report.projected_aggregate_risk_cents=proj_agg;
            if(cap40<1 || proj_agg>cap40) UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_AGGREGATE);
           }
        }
     }
   long marg_tmp=0, proj_marg=0;
   if(ctx.candidate_margin_cents<1 || ctx.margin_stress_cents<0)
      UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_MARGIN);
   else if(safety.margin_cents<0
      || !UstsS2SafetyAdd(safety.margin_cents,ctx.candidate_margin_cents,marg_tmp)
      || !UstsS2SafetyAdd(marg_tmp,ctx.margin_stress_cents,proj_marg))
      UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_ARITHMETIC);
   else
     {
      report.projected_margin_cents=proj_marg;
      if(cap70<1 || proj_marg>cap70) UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_MARGIN);
     }
   long proj_slots=0;
   if(ctx.candidate_slots!=1) UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_SLOTS);
   else if(safety.slots<0 || !UstsS2SafetyAdd(safety.slots,(long)ctx.candidate_slots,proj_slots))
      UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_ARITHMETIC);
   else
     {
      report.projected_slots=proj_slots;
      if(proj_slots>USTS_S2_GATE_MAX_SLOTS) UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_SLOTS);
     }
   UstsS2EntryContext confirmed; UstsS2InitEntryContext(confirmed);
   if(!source.Observe(confirmed) || !UstsS2SameEntryContext(ctx,confirmed))
     {
      report.source_changed=true;
      report.floored_lot_e6=0;
      UstsS2AddGateVeto(report,USTS_S2_GATE_VETO_SOURCE);
      return;
     }
   if(report.veto_mask==0) report.advisory_fits_caps=true;
   else report.floored_lot_e6=0;
  }
#endif
