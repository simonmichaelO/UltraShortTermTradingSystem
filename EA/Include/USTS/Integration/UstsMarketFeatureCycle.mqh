#ifndef USTS_S2_MARKET_FEATURE_CYCLE_MQH
#define USTS_S2_MARKET_FEATURE_CYCLE_MQH
#include <USTS\Integration\UstsFeedManagementCycle.mqh>
#include <USTS\Intelligence\UstsCompletedFeatures.mqh>
struct UstsS2MarketFeatureReport
  {
   bool entered; bool entry_blocked; bool features_attempted;
   UstsS2FeedCycleReport feed;
   UstsS2FeatureReport features;
  };
void UstsS2InitMarketFeatureReport(UstsS2MarketFeatureReport &r)
  {
   r.entered=false; r.entry_blocked=true; r.features_attempted=false;
   UstsS2InitFeedCycleReport(r.feed); UstsS2InitFeatureReport(r.features);
  }
class UstsS2MarketFeatureCycle
  {
private:
   bool m_running;
   UstsS2FeedManagementCycle m_feed;
   UstsS2CompletedFeatures m_features;
public:
   UstsS2MarketFeatureCycle(void) { m_running=false; }
   bool Configure(const UstsS2FeedConfiguration &config) { return(m_feed.Configure(config)); }
   bool FeedStatus(const int index,UstsS2FeedStatus &status) { return(m_feed.FeedStatus(index,status)); }
   bool FeatureState(const int index,UstsS2FeatureState &status) { return(m_features.State(index,status)); }
   void Run(UstsS2RecoveryOwner &owner,UstsS2AccountSafetySource &safety,UstsS2ManagementReportSink &sink,
            UstsS2RecoveryAuthority &authority,UstsS2DailyEvidenceSource &daily,UstsS2IndexedQuoteSource &quotes,
            const string scope,const string environment,const long config,const long now,const long age,
            UstsS2MarketFeatureReport &report)
     {
      UstsS2InitMarketFeatureReport(report);
      if(m_running) return;
      m_running=true; report.entered=true;
      m_feed.Run(owner,safety,sink,authority,daily,quotes,scope,environment,config,now,age,report.feed);
      int index=report.feed.instrument;
      if(index>=0 && index<10)
        {
         if(report.feed.quotes.status==0 && report.feed.selected && report.feed.feed_attempted)
           {
            UstsS2FeedStatus status;
            if(m_feed.FeedStatus(index,status) && status.valid && !status.fault)
              {
               report.features_attempted=true;
               m_features.Consume(index,status.cursor,report.feed.quotes,report.features);
              }
           }
         else { m_features.Invalidate(index); m_features.Inspect(index,report.features); }
        }
      m_running=false;
     }
  };
#endif
