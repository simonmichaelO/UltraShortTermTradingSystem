#ifndef USTS_S2_FEED_MANAGEMENT_CYCLE_MQH
#define USTS_S2_FEED_MANAGEMENT_CYCLE_MQH
#include <USTS\Integration\UstsManagementCycle.mqh>
#include <USTS\Data\UstsQuoteIngress.mqh>
struct UstsS2FeedConfiguration
  {
   string scope; string environment; long config; long context;
   string symbols[10]; long floors[10];
  };
struct UstsS2FeedStatus
  { bool valid; bool fault; string symbol; long cursor; long last_msc; };
struct UstsS2FeedCycleReport
  {
   bool entered; bool entry_blocked; bool feed_attempted; bool selected;
   int instrument;
   UstsS2ManagementCycleReport management;
   UstsS2IngressReport quotes;
  };
void UstsS2InitFeedCycleReport(UstsS2FeedCycleReport &r)
  {
   r.entered=false; r.entry_blocked=true; r.feed_attempted=false; r.selected=false; r.instrument=-1;
   UstsS2InitManagementCycleReport(r.management); UstsS2InitIngressReport(r.quotes);
  }
class UstsS2IndexedQuoteSource : public UstsS2QuoteBatchSource
  {
public:
   virtual bool Select(const int instrument) { return(false); }
  };
class UstsS2FeedManagementCycle
  {
private:
   bool m_used; bool m_ready; bool m_running; int m_next;
   UstsS2FeedConfiguration m_config;
   UstsS2QuoteIngress m_feeds[10];
   UstsS2ManagementCycle m_management;
public:
   UstsS2FeedManagementCycle(void)
     {
      m_used=false; m_ready=false; m_running=false; m_next=0;
      m_config.scope=""; m_config.environment=""; m_config.config=0; m_config.context=0;
      for(int i=0;i<10;i++)
        {
         m_config.symbols[i]=""; m_config.floors[i]=0;
         UstsS2InitQuoteIngress(m_feeds[i],"","","",0,0,0);
        }
     }
   bool Configure(const UstsS2FeedConfiguration &config)
     {
      if(m_used || m_running) return(false);
      m_used=true;
      if(StringLen(config.scope)<1 || StringLen(config.scope)>64
         || (config.environment!="demo" && config.environment!="paper") || config.config<1 || config.context<1) return(false);
      for(int i=0;i<10;i++)
        {
         if(StringLen(config.symbols[i])<1 || StringLen(config.symbols[i])>64 || config.floors[i]<0) return(false);
         for(int j=0;j<i;j++) if(config.symbols[i]==config.symbols[j]) return(false);
        }
      for(int i=0;i<10;i++)
         if(!UstsS2InitQuoteIngress(m_feeds[i],config.scope,config.environment,config.symbols[i],config.config,config.context,config.floors[i])) return(false);
      m_config=config; m_ready=true; return(true);
     }
   bool FeedStatus(const int index,UstsS2FeedStatus &status)
     {
      status.valid=false; status.fault=true; status.symbol=""; status.cursor=0; status.last_msc=0;
      if(!m_ready || index<0 || index>=10) return(false);
      status.valid=true; status.fault=m_feeds[index].fault; status.symbol=m_feeds[index].symbol;
      status.cursor=m_feeds[index].cursor; status.last_msc=m_feeds[index].pipeline.last_msc;
      return(true);
     }
   void Run(UstsS2RecoveryOwner &owner,UstsS2AccountSafetySource &safety,UstsS2ManagementReportSink &sink,
            UstsS2RecoveryAuthority &authority,UstsS2DailyEvidenceSource &daily,UstsS2IndexedQuoteSource &quotes,
            const string scope,const string environment,const long config,const long now,const long age,
            UstsS2FeedCycleReport &report)
     {
      UstsS2InitFeedCycleReport(report);
      if(m_running) return;
      m_running=true; report.entered=true;
      m_management.Run(owner,safety,sink,authority,daily,scope,environment,config,now,age,report.management);
      if(!m_ready || m_config.scope!=scope || m_config.environment!=environment || m_config.config!=config)
        { m_running=false; return; }
      int index=m_next; m_next=(m_next+1)%10; report.instrument=index;
      if(!m_feeds[index].fault)
        {
         report.feed_attempted=true; report.selected=quotes.Select(index);
         if(report.selected) UstsS2IngestQuotes(m_feeds[index],quotes,now,age,report.quotes);
         else UstsS2IngressFault(m_feeds[index]);
        }
      m_running=false;
     }
  };
#endif
