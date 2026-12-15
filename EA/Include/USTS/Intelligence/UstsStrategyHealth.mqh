#ifndef USTS_S2_STRATEGY_HEALTH_MQH
#define USTS_S2_STRATEGY_HEALTH_MQH
#define USTS_S2_STRAT_MAX 4
#define USTS_S2_STRAT_REGIMES 4
#define USTS_S2_STRAT_BUCKETS 160
#define USTS_S2_STRAT_WINDOW_MAX 16
#define USTS_S2_STRAT_CASH_MAX 1000000000000
#define USTS_S2_STRAT_REASON_STREAK 1
#define USTS_S2_STRAT_REASON_WINDOW_LOSSES 2
#define USTS_S2_STRAT_REASON_WINDOW_DRAWDOWN 4
#define USTS_S2_STRAT_REASON_FAULT 8
// Per-(strategy, instrument, regime) consecutive-loss & performance-deterioration monitor.
// Pure supplied reconciled outcomes only. No calibrated parameters or entry authority.
struct UstsS2StrategyPolicy
  {
   int max_consecutive_losses;
   int window_size;
   int max_window_losses;
   long max_window_drawdown_cents;
  };
struct UstsS2StrategyOutcome
  {
   long outcome_id;
   long observed_msc;
   int strategy;
   int instrument;
   int regime;
   bool verified;
   bool counted_as_loss;
   long pnl_cents;
  };
struct UstsS2StrategyBucketReport
  {
   int status;
   bool entry_blocked;
   bool eligible;
   bool paused;
   bool fault;
   int pause_reason_mask;
   int consecutive_losses;
   int window_count;
   int window_losses;
   long window_net_loss_cents;
   long total_trades;
   long total_losses;
   int pause_count;
   long last_outcome_id;
   long last_approval_id;
  };
struct UstsS2StrategyBucket
  {
   bool fault;
   bool paused;
   int pause_reason_mask;
   int consecutive_losses;
   int window_count;
   bool window_loss[USTS_S2_STRAT_WINDOW_MAX];
   long window_pnl[USTS_S2_STRAT_WINDOW_MAX];
   long total_trades;
   long total_losses;
   int pause_count;
   long last_outcome_id;
   long last_msc;
   long last_approval_id;
  };
void UstsS2InitStrategyPolicy(UstsS2StrategyPolicy &p)
  {
   p.max_consecutive_losses=0; p.window_size=0; p.max_window_losses=0;
   p.max_window_drawdown_cents=0;
  }
void UstsS2InitStrategyOutcome(UstsS2StrategyOutcome &o)
  {
   o.outcome_id=0; o.observed_msc=0; o.strategy=-1; o.instrument=-1; o.regime=-1;
   o.verified=false; o.counted_as_loss=true; o.pnl_cents=0;
  }
void UstsS2InitStrategyReport(UstsS2StrategyBucketReport &r)
  {
   r.status=1; r.entry_blocked=true; r.eligible=false; r.paused=true; r.fault=true;
   r.pause_reason_mask=USTS_S2_STRAT_REASON_FAULT;
   r.consecutive_losses=0; r.window_count=0; r.window_losses=0; r.window_net_loss_cents=0;
   r.total_trades=0; r.total_losses=0; r.pause_count=0; r.last_outcome_id=0; r.last_approval_id=0;
  }
bool UstsS2StrategyPolicyValid(const UstsS2StrategyPolicy &p)
  {
   return(p.max_consecutive_losses>=1 && p.max_consecutive_losses<=20
      && p.window_size>=2 && p.window_size<=USTS_S2_STRAT_WINDOW_MAX
      && p.max_window_losses>=1 && p.max_window_losses<=p.window_size
      && p.max_window_drawdown_cents>=1 && p.max_window_drawdown_cents<=USTS_S2_STRAT_CASH_MAX);
  }
int UstsS2StrategyBucketIndex(const int strategy,const int instrument,const int regime)
  {
   if(strategy<0 || strategy>=USTS_S2_STRAT_MAX || instrument<0 || instrument>=10
      || regime<0 || regime>=USTS_S2_STRAT_REGIMES) return(-1);
   return((strategy*10+instrument)*USTS_S2_STRAT_REGIMES+regime);
  }
class UstsS2StrategyHealth
  {
private:
   bool m_configured[USTS_S2_STRAT_MAX];
   UstsS2StrategyPolicy m_policies[USTS_S2_STRAT_MAX];
   UstsS2StrategyBucket m_buckets[USTS_S2_STRAT_BUCKETS];
   void ClearWindow(UstsS2StrategyBucket &b)
     {
      b.consecutive_losses=0; b.window_count=0;
      for(int k=0;k<USTS_S2_STRAT_WINDOW_MAX;k++) { b.window_loss[k]=false; b.window_pnl[k]=0; }
     }
   void FillReport(const int idx,const int status,UstsS2StrategyBucketReport &r)
     {
      UstsS2StrategyBucket b=m_buckets[idx];
      int wloss=0; long wsum=0;
      for(int k=0;k<b.window_count;k++)
        {
         if(b.window_loss[k]) wloss++;
         wsum=wsum+b.window_pnl[k];
        }
      r.status=status; r.entry_blocked=true;
      r.fault=b.fault; r.paused=b.paused || b.fault;
      r.eligible=!r.paused && !r.fault;
      r.pause_reason_mask=b.pause_reason_mask;
      r.consecutive_losses=b.consecutive_losses;
      r.window_count=b.window_count; r.window_losses=wloss;
      r.window_net_loss_cents=wsum<0 ? -wsum : 0;
      r.total_trades=b.total_trades; r.total_losses=b.total_losses;
      r.pause_count=b.pause_count; r.last_outcome_id=b.last_outcome_id;
      r.last_approval_id=b.last_approval_id;
     }
   int LatchFault(const int idx,UstsS2StrategyBucketReport &r)
     {
      m_buckets[idx].fault=true; m_buckets[idx].paused=true;
      m_buckets[idx].pause_reason_mask=m_buckets[idx].pause_reason_mask | USTS_S2_STRAT_REASON_FAULT;
      FillReport(idx,1,r);
      return(1);
     }
public:
   UstsS2StrategyHealth(void)
     {
      for(int s=0;s<USTS_S2_STRAT_MAX;s++)
        { m_configured[s]=false; UstsS2InitStrategyPolicy(m_policies[s]); }
      for(int i=0;i<USTS_S2_STRAT_BUCKETS;i++)
        {
         m_buckets[i].fault=false; m_buckets[i].paused=false; m_buckets[i].pause_reason_mask=0;
         m_buckets[i].total_trades=0; m_buckets[i].total_losses=0; m_buckets[i].pause_count=0;
         m_buckets[i].last_outcome_id=0; m_buckets[i].last_msc=0; m_buckets[i].last_approval_id=0;
         ClearWindow(m_buckets[i]);
        }
     }
   bool ConfigureStrategy(const int strategy,const UstsS2StrategyPolicy &policy)
     {
      if(strategy<0 || strategy>=USTS_S2_STRAT_MAX || m_configured[strategy]
         || !UstsS2StrategyPolicyValid(policy)) return(false);
      m_policies[strategy]=policy; m_configured[strategy]=true; return(true);
     }
   bool Inspect(const int strategy,const int instrument,const int regime,UstsS2StrategyBucketReport &r)
     {
      UstsS2InitStrategyReport(r);
      int idx=UstsS2StrategyBucketIndex(strategy,instrument,regime);
      if(idx<0 || !m_configured[strategy]) return(false);
      FillReport(idx,3,r); return(true);
     }
   int RecordOutcome(const UstsS2StrategyOutcome &outcome,UstsS2StrategyBucketReport &report)
     {
      UstsS2InitStrategyReport(report);
      int idx=UstsS2StrategyBucketIndex(outcome.strategy,outcome.instrument,outcome.regime);
      if(idx<0 || !m_configured[outcome.strategy]) return(1);
      if(m_buckets[idx].fault) { FillReport(idx,1,report); return(1); }
      if(!outcome.verified || outcome.outcome_id<1 || outcome.observed_msc<1
         || outcome.pnl_cents<-USTS_S2_STRAT_CASH_MAX || outcome.pnl_cents>USTS_S2_STRAT_CASH_MAX
         || outcome.outcome_id<m_buckets[idx].last_outcome_id
         || outcome.observed_msc<m_buckets[idx].last_msc)
         return(LatchFault(idx,report));
      if(outcome.outcome_id==m_buckets[idx].last_outcome_id)
        { FillReport(idx,2,report); return(2); }
      UstsS2StrategyPolicy pol=m_policies[outcome.strategy];
      UstsS2StrategyBucket cand=m_buckets[idx];
      bool is_loss=outcome.pnl_cents<0 || outcome.counted_as_loss;
      cand.last_outcome_id=outcome.outcome_id; cand.last_msc=outcome.observed_msc;
      cand.total_trades++;
      if(is_loss) { cand.total_losses++; cand.consecutive_losses++; }
      else cand.consecutive_losses=0;
      if(cand.window_count==pol.window_size)
        {
         for(int k=1;k<pol.window_size;k++)
           { cand.window_loss[k-1]=cand.window_loss[k]; cand.window_pnl[k-1]=cand.window_pnl[k]; }
         cand.window_count--;
        }
      cand.window_loss[cand.window_count]=is_loss;
      cand.window_pnl[cand.window_count]=outcome.pnl_cents;
      cand.window_count++;
      int wloss=0; long wsum=0;
      for(int k=0;k<cand.window_count;k++)
        {
         if(cand.window_loss[k]) wloss++;
         wsum=wsum+cand.window_pnl[k];
        }
      long wdd=wsum<0 ? -wsum : 0;
      int trigger=0;
      if(cand.consecutive_losses>=pol.max_consecutive_losses) trigger=trigger | USTS_S2_STRAT_REASON_STREAK;
      if(wloss>=pol.max_window_losses) trigger=trigger | USTS_S2_STRAT_REASON_WINDOW_LOSSES;
      if(wdd>=pol.max_window_drawdown_cents) trigger=trigger | USTS_S2_STRAT_REASON_WINDOW_DRAWDOWN;
      if(trigger!=0)
        {
         if(!cand.paused) cand.pause_count++;
         cand.paused=true;
         cand.pause_reason_mask=cand.pause_reason_mask | trigger;
        }
      m_buckets[idx]=cand;
      FillReport(idx,0,report);
      return(0);
     }
   bool ResumeBucket(const int strategy,const int instrument,const int regime,const long approval_id,
                     UstsS2StrategyBucketReport &report)
     {
      UstsS2InitStrategyReport(report);
      int idx=UstsS2StrategyBucketIndex(strategy,instrument,regime);
      if(idx<0 || !m_configured[strategy] || m_buckets[idx].fault) return(false);
      if(!m_buckets[idx].paused || approval_id<1 || approval_id<=m_buckets[idx].last_approval_id)
        { FillReport(idx,1,report); return(false); }
      m_buckets[idx].paused=false;
      m_buckets[idx].pause_reason_mask=0;
      m_buckets[idx].last_approval_id=approval_id;
      ClearWindow(m_buckets[idx]);
      FillReport(idx,0,report);
      return(true);
     }
  };
#endif
