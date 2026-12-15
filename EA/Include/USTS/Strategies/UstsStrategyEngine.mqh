#ifndef USTS_S2_STRATEGY_ENGINE_MQH
#define USTS_S2_STRATEGY_ENGINE_MQH
#include <USTS\Intelligence\UstsRegimeEngine.mqh>
#include <USTS\Intelligence\UstsStrategyHealth.mqh>
#define USTS_S2_STRAT_BREAKOUT 0
#define USTS_S2_STRAT_PULLBACK 1
#define USTS_S2_STRAT_REVERSION 2
#define USTS_S2_STRAT_EXPANSION 3
#define USTS_S2_ORDER_NONE 0
#define USTS_S2_ORDER_MARKET 1
#define USTS_S2_ORDER_LIMIT 2
#define USTS_S2_ORDER_STOP 3
#define USTS_S2_STRAT_VETO_NONE 0
#define USTS_S2_STRAT_VETO_REGIME 1
#define USTS_S2_STRAT_VETO_QUOTE 2
#define USTS_S2_STRAT_VETO_SPREAD 4
#define USTS_S2_STRAT_VETO_H1_CONFLICT 8
#define USTS_S2_STRAT_VETO_PAUSED 16
#define USTS_S2_STRAT_VETO_CONFLICT 32
#define USTS_S2_STRAT_VETO_NO_SETUP 64
#define USTS_S2_STRAT_VETO_GEOMETRY 128
// Pure uncalibrated structural multi-strategy baseline (Engine 7) + hybrid order-type
// selector (Section 11). Zero profitability claim, zero order sending, entry_blocked=true.
struct UstsS2StrategyCandidate
  {
   bool valid;
   int strategy;
   int direction;
   int order_type;
   long entry_price;
   long stop_price;
   long target_price;
   long stop_distance_ticks;
   long expected_gross_ticks;
  };
struct UstsS2StrategyEvalReport
  {
   bool evaluated;
   bool entry_blocked;
   bool live_send_blocked;
   bool uncalibrated_baseline;
   bool has_candidate;
   int veto_mask;
   int eligible_count;
   int paused_skipped;
   int h1_blocked;
   UstsS2StrategyCandidate selected;
   UstsS2StrategyCandidate candidates[USTS_S2_STRAT_MAX];
  };
void UstsS2InitStrategyCandidate(UstsS2StrategyCandidate &c)
  {
   c.valid=false; c.strategy=-1; c.direction=0; c.order_type=USTS_S2_ORDER_NONE;
   c.entry_price=0; c.stop_price=0; c.target_price=0;
   c.stop_distance_ticks=0; c.expected_gross_ticks=0;
  }
void UstsS2InitStrategyEvalReport(UstsS2StrategyEvalReport &r)
  {
   r.evaluated=false; r.entry_blocked=true; r.live_send_blocked=true; r.uncalibrated_baseline=true;
   r.has_candidate=false; r.veto_mask=0; r.eligible_count=0; r.paused_skipped=0; r.h1_blocked=0;
   UstsS2InitStrategyCandidate(r.selected);
   for(int s=0;s<USTS_S2_STRAT_MAX;s++) UstsS2InitStrategyCandidate(r.candidates[s]);
  }
bool UstsS2BetterRatio(const long gross_a,const long stop_a,const long gross_b,const long stop_b)
  {
   if(stop_a<1 || gross_a<1) return(false);
   if(stop_b<1 || gross_b<1) return(true);
   long qa=gross_a/stop_a, qb=gross_b/stop_b;
   if(qa!=qb) return(qa>qb);
   long ra=gross_a%stop_a, rb=gross_b%stop_b;
   if(ra<=USTS_S2_INGRESS_LONG_MAX/stop_b && rb<=USTS_S2_INGRESS_LONG_MAX/stop_a)
      return(ra*stop_b>rb*stop_a);
   return(false);
  }
long UstsS2SafeOffsetTarget(const long entry,const long dist,const long mult,const int dir)
  {
   if(entry<1 || dist<1 || mult<1 || dist>USTS_S2_INGRESS_LONG_MAX/mult) return(0);
   long off=dist*mult;
   if(dir==1) return(entry<=USTS_S2_INGRESS_LONG_MAX-off ? entry+off : 0);
   if(dir==-1) return(entry>off ? entry-off : 0);
   return(0);
  }
bool UstsS2BuildGeometry(const int strategy,const int direction,const int order_type,
                         const long entry,const long stop,const long target,
                         const long min_stop_ticks,UstsS2StrategyCandidate &out)
  {
   UstsS2InitStrategyCandidate(out);
   if(entry<1 || stop<1 || target<1 || min_stop_ticks<1) return(false);
   long stop_dist=0, gross=0;
   if(direction==1)
     {
      if(stop>=entry || target<=entry) return(false);
      stop_dist=entry-stop; gross=target-entry;
     }
   else if(direction==-1)
     {
      if(stop<=entry || target>=entry) return(false);
      stop_dist=stop-entry; gross=entry-target;
     }
   else return(false);
   if(stop_dist<min_stop_ticks || gross<1) return(false);
   out.valid=true; out.strategy=strategy; out.direction=direction; out.order_type=order_type;
   out.entry_price=entry; out.stop_price=stop; out.target_price=target;
   out.stop_distance_ticks=stop_dist; out.expected_gross_ticks=gross;
   return(true);
  }
void UstsS2EvaluateStrategies(const int instrument,const long bid,const long ask,
                              const long min_stop_ticks,const long max_spread_ticks,
                              const UstsS2FeatureReport &micro,const UstsS2MfReport &mf,
                              const UstsS2RegimeReport &regime,UstsS2StrategyHealth &health,
                              UstsS2StrategyEvalReport &report)
  {
   UstsS2InitStrategyEvalReport(report);
   report.evaluated=true;
   if(instrument<0 || instrument>=10 || bid<1 || ask<bid || min_stop_ticks<1 || max_spread_ticks<0)
     { report.veto_mask=report.veto_mask | USTS_S2_STRAT_VETO_QUOTE; return; }
   long spread=ask-bid;
   if(spread>max_spread_ticks)
     { report.veto_mask=report.veto_mask | USTS_S2_STRAT_VETO_SPREAD; return; }
   if(!regime.valid || regime.regime<0 || regime.regime>=USTS_S2_STRAT_REGIMES
      || !mf.lower_known || !mf.entry_blocked || !micro.entry_blocked)
     { report.veto_mask=report.veto_mask | USTS_S2_STRAT_VETO_REGIME; return; }
   UstsS2MfFrame m1=mf.frames[0]; UstsS2MfFrame m3=mf.frames[1]; UstsS2MfFrame m5=mf.frames[2];
   long tr_unit=regime.avg_true_range_ticks>min_stop_ticks ? regime.avg_true_range_ticks : min_stop_ticks;
   int m3_dir=UstsS2RegimeSign(m3.net);
   int s1_dir=micro.frames[0].known ? UstsS2RegimeSign(micro.frames[0].net) : 0;
   int s5_dir=micro.frames[1].known ? UstsS2RegimeSign(micro.frames[1].net) : 0;
   int s10_dir=micro.frames[2].known ? UstsS2RegimeSign(micro.frames[2].net) : 0;
   // Candidate 0: Breakout Continuation (TREND or EXPANSION)
   if((regime.regime==USTS_S2_REGIME_TREND || regime.regime==USTS_S2_REGIME_EXPANSION)
      && regime.trend_direction!=0 && m3_dir==regime.trend_direction
      && m1.structure==regime.trend_direction
      && (regime.micro_agreement==regime.trend_direction || s10_dir==regime.trend_direction))
     {
      int d=regime.trend_direction;
      int ot=(spread<=max_spread_ticks/2 && regime.regime==USTS_S2_REGIME_EXPANSION)
         ? USTS_S2_ORDER_MARKET : USTS_S2_ORDER_STOP;
      long entry=(d==1 ? ask : bid);
      long stop=(d==1 ? (m1.prior_low>0 && m1.prior_low<entry ? m1.prior_low : UstsS2SafeOffsetTarget(entry,tr_unit,1,-1))
                      : (m1.prior_high>entry ? m1.prior_high : UstsS2SafeOffsetTarget(entry,tr_unit,1,1)));
      long dist=(stop>0 ? (d==1 ? entry-stop : stop-entry) : 0);
      if(dist<min_stop_ticks) { dist=min_stop_ticks; stop=UstsS2SafeOffsetTarget(entry,dist,1,-d); }
      long target=UstsS2SafeOffsetTarget(entry,dist,2,d);
      UstsS2BuildGeometry(USTS_S2_STRAT_BREAKOUT,d,ot,entry,stop,target,min_stop_ticks,
                          report.candidates[USTS_S2_STRAT_BREAKOUT]);
     }
   // Candidate 1: Trend Pullback (TREND with M1 pullback/pause + micro turning back into trend)
   if(regime.regime==USTS_S2_REGIME_TREND && regime.trend_direction!=0
      && m1.structure!=regime.trend_direction && regime.micro_agreement==regime.trend_direction)
     {
      int d=regime.trend_direction;
      int ot=(spread<=max_spread_ticks/2 ? USTS_S2_ORDER_LIMIT : USTS_S2_ORDER_MARKET);
      long entry=(d==1 ? ask : bid);
      long stop=(d==1 ? (m3.low>0 && m3.low<entry ? m3.low : UstsS2SafeOffsetTarget(entry,tr_unit,1,-1))
                      : (m3.high>entry ? m3.high : UstsS2SafeOffsetTarget(entry,tr_unit,1,1)));
      long dist=(stop>0 ? (d==1 ? entry-stop : stop-entry) : 0);
      if(dist<min_stop_ticks) { dist=min_stop_ticks; stop=UstsS2SafeOffsetTarget(entry,dist,1,-d); }
      long target=(d==1 ? (m5.high>entry ? m5.high : UstsS2SafeOffsetTarget(entry,dist,2,1))
                        : (m5.low>0 && m5.low<entry ? m5.low : UstsS2SafeOffsetTarget(entry,dist,2,-1)));
      UstsS2BuildGeometry(USTS_S2_STRAT_PULLBACK,d,ot,entry,stop,target,min_stop_ticks,
                          report.candidates[USTS_S2_STRAT_PULLBACK]);
     }
   // Candidate 2: Range Reversion (RANGE near M5 prior low/high with opposing micro bounce)
   if(regime.regime==USTS_S2_REGIME_RANGE && m5.prior_high>m5.prior_low && regime.micro_agreement!=0)
     {
      long mid=m5.prior_low+(m5.prior_high-m5.prior_low)/2;
      int d=0;
      if(bid<=mid && regime.micro_agreement==1) d=1;
      else if(ask>=mid && regime.micro_agreement==-1) d=-1;
      if(d!=0)
        {
         long entry=(d==1 ? ask : bid);
         long stop=(d==1 ? (m5.low>0 && m5.low<entry ? m5.low : UstsS2SafeOffsetTarget(entry,tr_unit,1,-1))
                         : (m5.high>entry ? m5.high : UstsS2SafeOffsetTarget(entry,tr_unit,1,1)));
         long dist=(stop>0 ? (d==1 ? entry-stop : stop-entry) : 0);
         if(dist<min_stop_ticks) { dist=min_stop_ticks; stop=UstsS2SafeOffsetTarget(entry,dist,1,-d); }
         long target=(d==1 ? m5.prior_high : m5.prior_low);
         UstsS2BuildGeometry(USTS_S2_STRAT_REVERSION,d,USTS_S2_ORDER_LIMIT,entry,stop,target,
                             min_stop_ticks,report.candidates[USTS_S2_STRAT_REVERSION]);
        }
     }
   // Candidate 3: Momentum Expansion Scalp (EXPANSION with fast 1s+5s impulse)
   if(regime.regime==USTS_S2_REGIME_EXPANSION && s1_dir!=0 && s1_dir==s5_dir)
     {
      int d=s1_dir;
      long entry=(d==1 ? ask : bid);
      long dist=tr_unit;
      long stop=UstsS2SafeOffsetTarget(entry,dist,1,-d);
      long target=UstsS2SafeOffsetTarget(entry,dist,3,d);
      UstsS2BuildGeometry(USTS_S2_STRAT_EXPANSION,d,USTS_S2_ORDER_MARKET,entry,stop,target,
                          min_stop_ticks,report.candidates[USTS_S2_STRAT_EXPANSION]);
     }
   // Filter by optional H1 context & per-strategy health, then resolve conflicts & pick best R:R.
   int agreed_dir=0; bool conflict=false;
   for(int s=0;s<USTS_S2_STRAT_MAX;s++)
     {
      if(!report.candidates[s].valid) continue;
      int d=report.candidates[s].direction;
      if(s!=USTS_S2_STRAT_REVERSION && regime.h1_known && regime.h1_bias!=0 && d!=regime.h1_bias)
        {
         report.candidates[s].valid=false;
         report.h1_blocked++;
         report.veto_mask=report.veto_mask | USTS_S2_STRAT_VETO_H1_CONFLICT;
         continue;
        }
      UstsS2StrategyBucketReport hr;
      if(!health.Inspect(s,instrument,regime.regime,hr) || !hr.eligible || hr.paused || hr.fault)
        {
         report.candidates[s].valid=false;
         report.paused_skipped++;
         report.veto_mask=report.veto_mask | USTS_S2_STRAT_VETO_PAUSED;
         continue;
        }
      report.eligible_count++;
      if(agreed_dir==0) agreed_dir=d;
      else if(agreed_dir!=d) conflict=true;
     }
   if(conflict)
     {
      report.veto_mask=report.veto_mask | USTS_S2_STRAT_VETO_CONFLICT;
      return;
     }
   if(report.eligible_count==0)
     {
      report.veto_mask=report.veto_mask | USTS_S2_STRAT_VETO_NO_SETUP;
      return;
     }
   for(int s=0;s<USTS_S2_STRAT_MAX;s++)
     {
      if(!report.candidates[s].valid) continue;
      if(!report.has_candidate
         || UstsS2BetterRatio(report.candidates[s].expected_gross_ticks,report.candidates[s].stop_distance_ticks,
                              report.selected.expected_gross_ticks,report.selected.stop_distance_ticks))
        {
         report.selected=report.candidates[s];
         report.has_candidate=true;
        }
     }
  }
#endif
