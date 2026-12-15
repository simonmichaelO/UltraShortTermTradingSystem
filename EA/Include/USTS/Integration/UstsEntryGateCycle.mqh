#ifndef USTS_S2_ENTRY_GATE_CYCLE_MQH
#define USTS_S2_ENTRY_GATE_CYCLE_MQH
#include <USTS\Risk\UstsEntryRiskGate.mqh>
struct UstsS2EntryGateCycleReport
  {
   bool entered;
   bool entry_blocked;
   bool live_send_blocked;
   bool gate_attempted;
   UstsS2MarketFeatureReport market;
   UstsS2EntryGateReport gate;
  };
void UstsS2InitEntryGateCycleReport(UstsS2EntryGateCycleReport &r)
  {
   r.entered=false; r.entry_blocked=true; r.live_send_blocked=true; r.gate_attempted=false;
   UstsS2InitMarketFeatureReport(r.market); UstsS2InitEntryGateReport(r.gate);
  }
class UstsS2EntryGateCycle
  {
private:
   bool m_running;
   UstsS2MarketFeatureCycle m_market;
public:
   UstsS2EntryGateCycle(void) { m_running=false; }
   bool Configure(const UstsS2FeedConfiguration &config) { return(m_market.Configure(config)); }
   bool FeedStatus(const int index,UstsS2FeedStatus &status) { return(m_market.FeedStatus(index,status)); }
   bool FeatureState(const int index,UstsS2FeatureState &status) { return(m_market.FeatureState(index,status)); }
   void Run(UstsS2RecoveryOwner &owner,UstsS2AccountSafetySource &safety,UstsS2ManagementReportSink &sink,
            UstsS2RecoveryAuthority &authority,UstsS2DailyEvidenceSource &daily,UstsS2IndexedQuoteSource &quotes,
            UstsS2EntryContextSource &entry_source,const int selected_instrument,
            const string scope,const string environment,const long config,const long now,const long age,
            UstsS2EntryGateCycleReport &report)
     {
      UstsS2InitEntryGateCycleReport(report);
      if(m_running) return;
      m_running=true; report.entered=true;
      m_market.Run(owner,safety,sink,authority,daily,quotes,scope,environment,config,now,age,report.market);
      int active=report.market.feed.instrument;
      if(selected_instrument>=0 && selected_instrument<10 && active==selected_instrument)
        {
         UstsS2FeedStatus feed_status; feed_status.valid=false; feed_status.fault=true;
         feed_status.symbol=""; feed_status.cursor=0; feed_status.last_msc=0;
         m_market.FeedStatus(active,feed_status);
         UstsS2FeatureState feature_state; feature_state.valid=false; feature_state.fault=true;
         feature_state.cursor=0; for(int j=0;j<3;j++) feature_state.counts[j]=0;
         m_market.FeatureState(active,feature_state);
         UstsS2LifecycleSnapshot retained; retained.valid=false; retained.generation=0;
         bool has_snapshot=owner.Read(authority,retained);
         report.gate_attempted=true;
         UstsS2EvaluateEntryRiskGate(report.market,feed_status,feature_state,has_snapshot,retained,
                                    selected_instrument,entry_source,scope,environment,config,now,age,
                                    report.gate);
        }
      m_running=false;
     }
  };
#endif
