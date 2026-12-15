#ifndef USTS_S2_REGIME_ENGINE_MQH
#define USTS_S2_REGIME_ENGINE_MQH
#include <USTS\Intelligence\UstsMultiFrameContext.mqh>
#define USTS_S2_REGIME_WARMING -1
#define USTS_S2_REGIME_TREND 0
#define USTS_S2_REGIME_RANGE 1
#define USTS_S2_REGIME_QUIET 2
#define USTS_S2_REGIME_EXPANSION 3
// Pure integer market-regime classifier (Engine 8). Explicit caller-supplied
// thresholds only; no calibrated production claim or entry authority.
struct UstsS2RegimeConfig
  {
   int range_efficiency_bps;
   int trend_efficiency_bps;
   long quiet_range_per_bar;
   long expansion_tr_per_bar;
  };
struct UstsS2RegimeReport
  {
   bool valid;
   bool entry_blocked;
   bool uncalibrated_baseline;
   int regime;
   int trend_direction;
   int micro_agreement;
   int efficiency_bps;
   long avg_range_ticks;
   long avg_true_range_ticks;
   bool h1_known;
   int h1_bias;
  };
void UstsS2InitRegimeConfig(UstsS2RegimeConfig &c)
  {
   c.range_efficiency_bps=0; c.trend_efficiency_bps=0;
   c.quiet_range_per_bar=0; c.expansion_tr_per_bar=0;
  }
void UstsS2InitRegimeReport(UstsS2RegimeReport &r)
  {
   r.valid=false; r.entry_blocked=true; r.uncalibrated_baseline=true;
   r.regime=USTS_S2_REGIME_WARMING; r.trend_direction=0; r.micro_agreement=0;
   r.efficiency_bps=0; r.avg_range_ticks=0; r.avg_true_range_ticks=0;
   r.h1_known=false; r.h1_bias=0;
  }
bool UstsS2RegimeConfigValid(const UstsS2RegimeConfig &c)
  {
   return(c.range_efficiency_bps>=1 && c.trend_efficiency_bps>c.range_efficiency_bps
      && c.trend_efficiency_bps<=10000
      && c.quiet_range_per_bar>=1 && c.expansion_tr_per_bar>c.quiet_range_per_bar
      && c.expansion_tr_per_bar<=USTS_S2_INGRESS_LONG_MAX);
  }
int UstsS2RegimeSign(const long v) { return(v>0 ? 1 : v<0 ? -1 : 0); }
long UstsS2RegimeAbs(const long v)
  { return(v<0 ? (v<=-USTS_S2_INGRESS_LONG_MAX ? USTS_S2_INGRESS_LONG_MAX : -v) : v); }
int UstsS2ComputeEfficiencyBps(const long net,const long path)
  {
   if(path<=0) return(0);
   long an=UstsS2RegimeAbs(net);
   if(an>=path) return(10000);
   if(an<=USTS_S2_INGRESS_LONG_MAX/10000) return((int)((an*10000)/path));
   long scaled_path=path/10000;
   if(scaled_path<1) return(0);
   long val=an/scaled_path;
   return(val>10000 ? 10000 : (int)val);
  }
void UstsS2ClassifyRegime(const UstsS2RegimeConfig &cfg,const UstsS2FeatureReport &micro,
                          const UstsS2MfReport &mf,UstsS2RegimeReport &report)
  {
   UstsS2InitRegimeReport(report);
   if(!UstsS2RegimeConfigValid(cfg) || !mf.entry_blocked || !micro.entry_blocked
      || mf.status==1 || micro.status==1 || !mf.lower_known) return;
   UstsS2MfFrame m5=mf.frames[2];
   if(!m5.known || m5.samples<2) return;
   report.trend_direction=UstsS2RegimeSign(m5.net);
   report.efficiency_bps=UstsS2ComputeEfficiencyBps(m5.net,m5.path);
   report.avg_range_ticks=m5.range_sum/(long)m5.samples;
   report.avg_true_range_ticks=m5.true_range_sum/(long)(m5.samples-1);
   report.h1_known=mf.h1_known;
   report.h1_bias=mf.h1_bias;
   if(micro.frames[1].known && micro.frames[2].known)
     {
      int s5=UstsS2RegimeSign(micro.frames[1].net);
      int s10=UstsS2RegimeSign(micro.frames[2].net);
      if(s5!=0 && s5==s10) report.micro_agreement=s5;
     }
   else if(micro.frames[0].known)
      report.micro_agreement=UstsS2RegimeSign(micro.frames[0].net);
   if(report.avg_true_range_ticks>=cfg.expansion_tr_per_bar)
      report.regime=USTS_S2_REGIME_EXPANSION;
   else if(report.avg_range_ticks<=cfg.quiet_range_per_bar)
      report.regime=USTS_S2_REGIME_QUIET;
   else if(report.efficiency_bps>=cfg.trend_efficiency_bps && report.trend_direction!=0)
      report.regime=USTS_S2_REGIME_TREND;
   else if(report.efficiency_bps<=cfg.range_efficiency_bps)
      report.regime=USTS_S2_REGIME_RANGE;
   else
      report.regime=USTS_S2_REGIME_WARMING;
   report.valid=report.regime!=USTS_S2_REGIME_WARMING;
  }
#endif
