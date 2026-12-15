#ifndef USTS_S2_ADVISORY_CYCLE_MQH
#define USTS_S2_ADVISORY_CYCLE_MQH
#include <USTS\Integration\UstsEntryGateCycle.mqh>
#include <USTS\Intelligence\UstsMultiFrameContext.mqh>
#include <USTS\Execution\UstsExecutionQuality.mqh>
#include <USTS\Intelligence\UstsStrategyHealth.mqh>
// End-to-end native advisory cycle composing management-first whole-account safety,
// durable daily/owner state, ten-feed ingress, 1s/5s/10s micro features, M1/M3/M5/H1
// context, execution reliability, pending-order reassessment, strategy loss protection
// and exact integer pre-trade risk gating. Zero order sending or live entry authority.
struct UstsS2StrategyPolicySet
  {
   UstsS2StrategyPolicy policies[USTS_S2_STRAT_MAX];
  };
class UstsS2ExecutionSampleSource
  {
public:
   virtual bool Observe(const int instrument,UstsS2ExecutionSample &out)
     { UstsS2InitExecSample(out); return(false); }
  };
class UstsS2PendingViewSource
  {
public:
   virtual bool Observe(UstsS2PendingReassessmentInput &out)
     { UstsS2InitPendingInput(out); return(false); }
  };
struct UstsS2AdvisoryCycleReport
  {
   bool entered;
   bool entry_blocked;
   bool live_send_blocked;
   bool advisory_ready;
   bool mf_attempted;
   bool exec_attempted;
   bool exec_source_changed;
   bool pending_reassessed;
   bool pending_source_changed;
   bool strategy_checked;
   bool gate_attempted;
   UstsS2MarketFeatureReport market;
   UstsS2MfReport multiframe;
   UstsS2ExecutionReport exec;
   UstsS2PendingReassessmentReport pending;
   UstsS2StrategyBucketReport strategy;
   UstsS2EntryGateReport gate;
  };
void UstsS2InitAdvisoryCycleReport(UstsS2AdvisoryCycleReport &r)
  {
   r.entered=false; r.entry_blocked=true; r.live_send_blocked=true; r.advisory_ready=false;
   r.mf_attempted=false; r.exec_attempted=false; r.exec_source_changed=false;
   r.pending_reassessed=false; r.pending_source_changed=false;
   r.strategy_checked=false; r.gate_attempted=false;
   UstsS2InitMarketFeatureReport(r.market);
   UstsS2InitMfReport(r.multiframe);
   UstsS2InitExecReport(r.exec);
   UstsS2InitPendingReport(r.pending);
   UstsS2InitStrategyReport(r.strategy);
   UstsS2InitEntryGateReport(r.gate);
  }
bool UstsS2SameExecSample(const UstsS2ExecutionSample &a,const UstsS2ExecutionSample &b)
  {
   return(a.sequence==b.sequence && a.observed_msc==b.observed_msc && a.connected==b.connected
      && a.spread_ticks==b.spread_ticks && a.latency_msc==b.latency_msc
      && a.slippage_kind==b.slippage_kind && a.slippage_ticks==b.slippage_ticks
      && a.rejected==b.rejected && a.requoted==b.requoted && a.modify_failed==b.modify_failed);
  }
bool UstsS2SamePendingInput(const UstsS2PendingReassessmentInput &a,const UstsS2PendingReassessmentInput &b)
  {
   if(a.count!=b.count || a.count<0 || a.count>USTS_S2_EQ_PENDING_CAP) return(false);
   for(int i=0;i<a.count;i++)
     {
      UstsS2PendingOrderView x=a.orders[i]; UstsS2PendingOrderView y=b.orders[i];
      if(x.order_id!=y.order_id || x.instrument!=y.instrument || x.direction!=y.direction
         || x.created_msc!=y.created_msc || x.expiry_msc!=y.expiry_msc
         || x.setup_valid!=y.setup_valid || x.structure_direction!=y.structure_direction
         || x.spread_ticks!=y.spread_ticks || x.max_spread_ticks!=y.max_spread_ticks)
         return(false);
     }
   return(true);
  }
class UstsS2AdvisoryCycle
  {
private:
   bool m_configured;
   bool m_running;
   UstsS2MarketFeatureCycle m_market;
   UstsS2MultiFrameContext m_mf;
   UstsS2ExecutionMonitor m_exec;
   UstsS2StrategyHealth m_strategy;
public:
   UstsS2AdvisoryCycle(void) { m_configured=false; m_running=false; }
   bool Configure(const UstsS2FeedConfiguration &feed_cfg,const UstsS2ExecutionConfig &exec_cfg,
                  const UstsS2StrategyPolicySet &strat_cfg)
     {
      if(m_configured) return(false);
      for(int i=0;i<10;i++) if(!UstsS2ExecLimitsValid(exec_cfg.limits[i])) return(false);
      for(int s=0;s<USTS_S2_STRAT_MAX;s++) if(!UstsS2StrategyPolicyValid(strat_cfg.policies[s])) return(false);
      if(!m_market.Configure(feed_cfg)) return(false);
      if(!m_exec.Configure(exec_cfg)) return(false);
      for(int s=0;s<USTS_S2_STRAT_MAX;s++)
         if(!m_strategy.ConfigureStrategy(s,strat_cfg.policies[s])) return(false);
      m_configured=true;
      return(true);
     }
   bool FeedStatus(const int index,UstsS2FeedStatus &status) { return(m_market.FeedStatus(index,status)); }
   bool FeatureState(const int index,UstsS2FeatureState &status) { return(m_market.FeatureState(index,status)); }
   bool MultiFrameInspect(const int index,UstsS2MfReport &r) { return(m_mf.Inspect(index,r)); }
   bool ExecutionInspect(const int index,UstsS2ExecutionReport &r) { return(m_exec.Inspect(index,r)); }
   bool StrategyInspect(const int strategy,const int instrument,const int regime,UstsS2StrategyBucketReport &r)
     { return(m_strategy.Inspect(strategy,instrument,regime,r)); }
   int RecordStrategyOutcome(const UstsS2StrategyOutcome &outcome,UstsS2StrategyBucketReport &report)
     {
      if(m_running || !m_configured) { UstsS2InitStrategyReport(report); return(1); }
      return(m_strategy.RecordOutcome(outcome,report));
     }
   bool ResumeStrategyBucket(const int strategy,const int instrument,const int regime,const long approval_id,
                             UstsS2StrategyBucketReport &report)
     {
      if(m_running || !m_configured) { UstsS2InitStrategyReport(report); return(false); }
      return(m_strategy.ResumeBucket(strategy,instrument,regime,approval_id,report));
     }
   void Run(UstsS2RecoveryOwner &owner,UstsS2AccountSafetySource &safety,UstsS2ManagementReportSink &sink,
            UstsS2RecoveryAuthority &authority,UstsS2DailyEvidenceSource &daily,UstsS2IndexedQuoteSource &quotes,
            UstsS2ExecutionSampleSource &exec_source,UstsS2PendingViewSource &pending_source,
            UstsS2EntryContextSource &entry_source,const int selected_instrument,
            const int candidate_strategy,const int candidate_regime,
            const string scope,const string environment,const long config,const long now,const long age,
            UstsS2AdvisoryCycleReport &report)
     {
      UstsS2InitAdvisoryCycleReport(report);
      if(m_running) return;
      m_running=true; report.entered=true;
      // Step 1: Management-first whole-account safety, durable daily/audit, one feed slot & micro features.
      m_market.Run(owner,safety,sink,authority,daily,quotes,scope,environment,config,now,age,report.market);
      if(!m_configured) { m_running=false; return; }
      int active=report.market.feed.instrument;
      // Step 2: M1/M3/M5/H1 completed-bar context on active slot.
      UstsS2FeedStatus feed_status; feed_status.valid=false; feed_status.fault=true;
      feed_status.symbol=""; feed_status.cursor=0; feed_status.last_msc=0;
      if(active>=0 && active<10)
        {
         bool has_feed=m_market.FeedStatus(active,feed_status);
         if(report.market.feed.quotes.status==0 && report.market.feed.selected
            && report.market.feed.feed_attempted && has_feed && feed_status.valid && !feed_status.fault)
           {
            report.mf_attempted=true;
            m_mf.Consume(active,feed_status.cursor,report.market.feed.quotes,report.multiframe);
           }
         else { m_mf.Invalidate(active); m_mf.Inspect(active,report.multiframe); }
         // Step 3a: Twice-read execution quality observation on active slot.
         UstsS2ExecutionSample s1,s2; UstsS2InitExecSample(s1); UstsS2InitExecSample(s2);
         if(exec_source.Observe(active,s1))
           {
            if(exec_source.Observe(active,s2) && UstsS2SameExecSample(s1,s2))
              {
               report.exec_attempted=true;
               m_exec.ObserveExecution(active,s1,report.exec);
              }
            else { report.exec_source_changed=true; }
           }
        }
      // Step 3b: Twice-read no-send pending-order reassessment using live safety & suspension state.
      UstsS2PendingReassessmentInput p1,p2; UstsS2InitPendingInput(p1); UstsS2InitPendingInput(p2);
      if(pending_source.Observe(p1))
        {
         if(pending_source.Observe(p2) && UstsS2SamePendingInput(p1,p2))
           {
            p1.now_msc=now;
            p1.safety_emergency=report.market.feed.management.safety.emergency_required;
            for(int i=0;i<10;i++)
              {
               UstsS2ExecutionReport er;
               if(m_exec.Inspect(i,er)) p1.broker_suspended[i]=er.suspended || er.fault;
               else p1.broker_suspended[i]=true;
              }
            report.pending_reassessed=true;
            UstsS2ReassessPendingOrders(p1,report.pending);
           }
         else { report.pending_source_changed=true; }
        }
      // Step 4: Strategy health & pre-trade entry risk gate strictly on the single selected instrument.
      if(selected_instrument>=0 && selected_instrument<10 && active==selected_instrument)
        {
         report.strategy_checked=m_strategy.Inspect(candidate_strategy,selected_instrument,candidate_regime,report.strategy);
         UstsS2FeatureState fstate; fstate.valid=false; fstate.fault=true;
         fstate.cursor=0; for(int j=0;j<3;j++) fstate.counts[j]=0;
         m_market.FeatureState(active,fstate);
         UstsS2LifecycleSnapshot retained; retained.valid=false; retained.generation=0;
         bool has_snapshot=owner.Read(authority,retained);
         report.gate_attempted=true;
         UstsS2EvaluateEntryRiskGate(report.market,feed_status,fstate,has_snapshot,retained,
                                    selected_instrument,entry_source,scope,environment,config,now,age,
                                    report.gate);
         if(report.gate_attempted && report.gate.advisory_fits_caps && report.gate.veto_mask==0
            && report.exec_attempted && report.exec.reliability_ok && !report.exec.suspended && !report.exec.fault
            && report.multiframe.lower_known
            && report.strategy_checked && report.strategy.eligible && !report.strategy.paused && !report.strategy.fault
            && report.pending_reassessed && !report.pending.emergency_assess && report.pending.invalid_count==0)
            report.advisory_ready=true;
        }
      m_running=false;
     }
  };
#endif
