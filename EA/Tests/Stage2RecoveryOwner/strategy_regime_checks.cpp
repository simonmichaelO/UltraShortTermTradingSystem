#include <iostream>
static int sr_checked=0, sr_failed=0;
void sr_ok(const bool cond,const char *name)
  {
   sr_checked++;
   if(!cond) { sr_failed++; std::cout<<"FAILED "<<name<<"\n"; }
  }
UstsS2RegimeConfig make_rcfg()
  {
   UstsS2RegimeConfig c; UstsS2InitRegimeConfig(c);
   c.range_efficiency_bps=3000; c.trend_efficiency_bps=6000;
   c.quiet_range_per_bar=5; c.expansion_tr_per_bar=50;
   return c;
  }
UstsS2FeatureReport make_micro(const long s1,const long s5,const long s10,const bool known510=true)
  {
   UstsS2FeatureReport f; UstsS2InitFeatureReport(f);
   f.status=0;
   f.frames[0].known=true; f.frames[0].net=s1;
   f.frames[1].known=known510; f.frames[1].net=s5;
   f.frames[2].known=known510; f.frames[2].net=s10;
   return f;
  }
UstsS2MfReport make_mf(const long m5_net,const long m5_path,const long m5_rsum,const long m5_trsum,
                       const int m5_samples,const int m1_struct,const long m3_net,
                       const bool h1_known=false,const int h1_bias=0)
  {
   UstsS2MfReport m; UstsS2InitMfReport(m);
   m.status=0;
   m.lower_known=true; m.h1_known=h1_known; m.h1_bias=h1_bias;
   m.frames[0].known=true; m.frames[0].structure=m1_struct;
   m.frames[0].prior_low=990; m.frames[0].prior_high=1020;
   m.frames[1].known=true; m.frames[1].net=m3_net; m.frames[1].low=985; m.frames[1].high=1025;
   m.frames[2].known=true; m.frames[2].samples=m5_samples; m.frames[2].net=m5_net; m.frames[2].path=m5_path;
   m.frames[2].range_sum=m5_rsum; m.frames[2].true_range_sum=m5_trsum;
   m.frames[2].low=970; m.frames[2].high=1040;
   m.frames[2].prior_low=980; m.frames[2].prior_high=1030;
   return m;
  }
void init_health(UstsS2StrategyHealth &h)
  {
   UstsS2StrategyPolicy p; UstsS2InitStrategyPolicy(p);
   p.max_consecutive_losses=2; p.window_size=4; p.max_window_losses=3; p.max_window_drawdown_cents=10000;
   for(int s=0;s<USTS_S2_STRAT_MAX;s++) sr_ok(h.ConfigureStrategy(s,p),"health cfg");
  }
UstsS2StrategyOutcome make_loss(const long id,const int s,const int inst,const int reg)
  {
   UstsS2StrategyOutcome o; UstsS2InitStrategyOutcome(o);
   o.outcome_id=id; o.observed_msc=1000*id; o.strategy=s; o.instrument=inst; o.regime=reg;
   o.verified=true; o.counted_as_loss=true; o.pnl_cents=-100;
   return o;
  }
int main()
  {
   // 1. Config validation & math safety
   UstsS2RegimeConfig cfg=make_rcfg();
   sr_ok(UstsS2RegimeConfigValid(cfg),"valid rcfg");
   UstsS2RegimeConfig bad=cfg; bad.trend_efficiency_bps=bad.range_efficiency_bps;
   sr_ok(!UstsS2RegimeConfigValid(bad),"reject trend<=range");
   bad=cfg; bad.expansion_tr_per_bar=bad.quiet_range_per_bar;
   sr_ok(!UstsS2RegimeConfigValid(bad),"reject exp<=quiet");
   bad=cfg; bad.trend_efficiency_bps=10001;
   sr_ok(!UstsS2RegimeConfigValid(bad),"reject trend>10000");
   sr_ok(UstsS2ComputeEfficiencyBps(0,0)==0,"eff zero path");
   sr_ok(UstsS2ComputeEfficiencyBps(-500,500)==10000,"eff full");
   sr_ok(UstsS2ComputeEfficiencyBps(USTS_S2_INGRESS_LONG_MAX/2,USTS_S2_INGRESS_LONG_MAX)==5000,"eff large safe");
   sr_ok(UstsS2RegimeAbs(-USTS_S2_INGRESS_LONG_MAX)==USTS_S2_INGRESS_LONG_MAX,"abs safe");
   // 2. Regime classifications & priority
   UstsS2RegimeReport r;
   UstsS2FeatureReport mic_up=make_micro(5,10,12);
   UstsS2MfReport mf_warm=make_mf(80,100,60,40,4,1,20); mf_warm.lower_known=false;
   UstsS2RegimeConfig bad2=cfg; bad2.expansion_tr_per_bar=cfg.quiet_range_per_bar;
   UstsS2ClassifyRegime(bad2,mic_up,make_mf(70,100,40,60,4,1,15),r);
   sr_ok(!r.valid && r.regime==USTS_S2_REGIME_WARMING,"classify rejects bad cfg");
   UstsS2ClassifyRegime(cfg,mic_up,mf_warm,r);
   sr_ok(!r.valid && r.regime==USTS_S2_REGIME_WARMING && r.entry_blocked && r.uncalibrated_baseline,"warming lower");
   UstsS2MfReport mf_fault=make_mf(80,100,60,40,4,1,20); mf_fault.status=1;
   UstsS2ClassifyRegime(cfg,mic_up,mf_fault,r);
   sr_ok(!r.valid && r.regime==USTS_S2_REGIME_WARMING,"warming fault");
   UstsS2MfReport mf_one=make_mf(80,100,60,40,1,1,20);
   UstsS2ClassifyRegime(cfg,mic_up,mf_one,r);
   sr_ok(!r.valid && r.regime==USTS_S2_REGIME_WARMING,"warming samples<2");
   // EXPANSION priority over QUIET & TREND (avg_tr = 180/3 = 60 >= 50 even if avg_range = 12/4 = 3 <= 5)
   UstsS2MfReport mf_exp=make_mf(80,100,12,180,4,1,20,true,1);
   UstsS2ClassifyRegime(cfg,mic_up,mf_exp,r);
   sr_ok(r.valid && r.regime==USTS_S2_REGIME_EXPANSION && r.avg_true_range_ticks==60 && r.h1_known && r.h1_bias==1
         && r.entry_blocked && r.uncalibrated_baseline,"expansion priority");
   // QUIET priority over TREND/RANGE (avg_range = 20/4 = 5 <= 5, avg_tr = 30/3 = 10 < 50)
   UstsS2MfReport mf_quiet=make_mf(80,100,20,30,4,1,20);
   UstsS2ClassifyRegime(cfg,mic_up,mf_quiet,r);
   sr_ok(r.valid && r.regime==USTS_S2_REGIME_QUIET && r.avg_range_ticks==5,"quiet priority");
   // TREND UP & DOWN (avg_range=40/4=10, avg_tr=60/3=20, eff=7000 >= 6000)
   UstsS2MfReport mf_trend_up=make_mf(70,100,40,60,4,1,15,true,1);
   UstsS2ClassifyRegime(cfg,mic_up,mf_trend_up,r);
   sr_ok(r.valid && r.regime==USTS_S2_REGIME_TREND && r.trend_direction==1 && r.micro_agreement==1
         && r.efficiency_bps==7000,"trend up");
   UstsS2FeatureReport mic_dn=make_micro(-4,-9,-11);
   UstsS2MfReport mf_trend_dn=make_mf(-65,100,40,60,4,-1,-15,true,-1);
   UstsS2ClassifyRegime(cfg,mic_dn,mf_trend_dn,r);
   sr_ok(r.valid && r.regime==USTS_S2_REGIME_TREND && r.trend_direction==-1 && r.micro_agreement==-1,"trend down");
   // RANGE (eff=2000 <= 3000)
   UstsS2MfReport mf_range=make_mf(20,100,40,60,4,0,0,true,-1);
   UstsS2ClassifyRegime(cfg,mic_up,mf_range,r);
   sr_ok(r.valid && r.regime==USTS_S2_REGIME_RANGE && r.efficiency_bps==2000,"range");
   // Mid-band efficiency (4500 between 3000 and 6000) stays WARMING
   UstsS2MfReport mf_mid=make_mf(45,100,40,60,4,1,10);
   UstsS2ClassifyRegime(cfg,mic_up,mf_mid,r);
   sr_ok(!r.valid && r.regime==USTS_S2_REGIME_WARMING && r.efficiency_bps==4500,"mid warming");
   // Micro 1s fallback when 5s/10s unknown, and disagreement gives 0
   UstsS2FeatureReport mic_1s=make_micro(-3,0,0,false);
   UstsS2ClassifyRegime(cfg,mic_1s,mf_trend_up,r);
   sr_ok(r.micro_agreement==-1,"micro 1s fallback");
   UstsS2FeatureReport mic_split=make_micro(5,5,-5,true);
   UstsS2ClassifyRegime(cfg,mic_split,mf_trend_up,r);
   sr_ok(r.micro_agreement==0,"micro split zero");
   // 3. Strategy evaluation + vetoes + health + H1 + conflict + R:R
   UstsS2StrategyHealth health; init_health(health);
   UstsS2StrategyEvalReport er;
   UstsS2RegimeReport reg_trend_up; UstsS2ClassifyRegime(cfg,mic_up,mf_trend_up,reg_trend_up);
   // Bad quote & spread vetoes
   UstsS2EvaluateStrategies(-1,1000,1002,5,6,mic_up,mf_trend_up,reg_trend_up,health,er);
   sr_ok(!er.has_candidate && (er.veto_mask & USTS_S2_STRAT_VETO_QUOTE)!=0
         && er.entry_blocked && er.live_send_blocked && er.uncalibrated_baseline,"bad inst veto");
   UstsS2EvaluateStrategies(0,1000,1010,5,6,mic_up,mf_trend_up,reg_trend_up,health,er);
   sr_ok(!er.has_candidate && (er.veto_mask & USTS_S2_STRAT_VETO_SPREAD)!=0,"wide spread veto");
   UstsS2RegimeReport reg_warm; UstsS2ClassifyRegime(cfg,mic_up,mf_mid,reg_warm);
   UstsS2EvaluateStrategies(0,1000,1002,5,6,mic_up,mf_mid,reg_warm,health,er);
   sr_ok(!er.has_candidate && (er.veto_mask & USTS_S2_STRAT_VETO_REGIME)!=0,"warming regime veto");
   UstsS2RegimeReport reg_quiet; UstsS2ClassifyRegime(cfg,mic_up,mf_quiet,reg_quiet);
   UstsS2EvaluateStrategies(0,1000,1002,5,6,mic_up,mf_quiet,reg_quiet,health,er);
   sr_ok(!er.has_candidate && (er.veto_mask & USTS_S2_STRAT_VETO_NO_SETUP)!=0,"quiet no setup");
   // Strategy 0: BREAKOUT BUY in TREND -> STOP order type, entry=ask=1002, stop=990 (dist 12), target=1026 (2:1)
   UstsS2EvaluateStrategies(0,1000,1002,5,6,mic_up,mf_trend_up,reg_trend_up,health,er);
   sr_ok(er.has_candidate && er.selected.strategy==USTS_S2_STRAT_BREAKOUT && er.selected.direction==1
         && er.selected.order_type==USTS_S2_ORDER_STOP && er.selected.entry_price==1002
         && er.selected.stop_price==990 && er.selected.target_price==1026
         && er.entry_blocked && er.live_send_blocked && er.uncalibrated_baseline,"breakout buy trend");
   // Strategy 1: PULLBACK BUY in TREND (M1 structure=0 != 1, micro=+1), tight spread -> LIMIT, wide spread -> MARKET
   UstsS2MfReport mf_pb=make_mf(70,100,40,60,4,0,15,false,0);
   UstsS2RegimeReport reg_pb; UstsS2ClassifyRegime(cfg,mic_up,mf_pb,reg_pb);
   UstsS2EvaluateStrategies(0,1000,1002,5,6,mic_up,mf_pb,reg_pb,health,er);
   sr_ok(er.has_candidate && er.selected.strategy==USTS_S2_STRAT_PULLBACK && er.selected.direction==1
         && er.selected.order_type==USTS_S2_ORDER_LIMIT && er.selected.stop_price==985
         && er.selected.target_price==1040,"pullback buy limit");
   UstsS2EvaluateStrategies(0,1000,1005,5,6,mic_up,mf_pb,reg_pb,health,er);
   sr_ok(er.has_candidate && er.selected.strategy==USTS_S2_STRAT_PULLBACK
         && er.selected.order_type==USTS_S2_ORDER_MARKET,"pullback wide spread market");
   // Strategy 2: REVERSION BUY in RANGE near lower half -> LIMIT, NOT blocked by opposing H1=-1!
   UstsS2RegimeReport reg_rng; UstsS2ClassifyRegime(cfg,mic_up,mf_range,reg_rng);
   UstsS2EvaluateStrategies(0,995,997,5,6,mic_up,mf_range,reg_rng,health,er);
   sr_ok(er.has_candidate && er.selected.strategy==USTS_S2_STRAT_REVERSION && er.selected.direction==1
         && er.selected.order_type==USTS_S2_ORDER_LIMIT && er.selected.target_price==1030
         && er.h1_blocked==0,"reversion buy ignores H1");
   // Strategy 2 SELL near upper half
   UstsS2RegimeReport reg_rng_s; UstsS2ClassifyRegime(cfg,mic_dn,mf_range,reg_rng_s);
   UstsS2EvaluateStrategies(0,1018,1020,5,6,mic_dn,mf_range,reg_rng_s,health,er);
   sr_ok(er.has_candidate && er.selected.strategy==USTS_S2_STRAT_REVERSION && er.selected.direction==-1
         && er.selected.target_price==980,"reversion sell");
   // H1 conflict veto blocks TREND BREAKOUT BUY when H1=-1
   UstsS2MfReport mf_h1_bad=make_mf(70,100,40,60,4,1,15,true,-1);
   UstsS2RegimeReport reg_h1_bad; UstsS2ClassifyRegime(cfg,mic_up,mf_h1_bad,reg_h1_bad);
   UstsS2EvaluateStrategies(0,1000,1002,5,6,mic_up,mf_h1_bad,reg_h1_bad,health,er);
   sr_ok(!er.has_candidate && er.h1_blocked==1 && (er.veto_mask & USTS_S2_STRAT_VETO_H1_CONFLICT)!=0,"h1 conflict blocks breakout");
   // EXPANSION: both Strategy 0 (2:1) and Strategy 3 (3:1) agree (+1) -> Strategy 3 wins by exact R:R!
   UstsS2RegimeReport reg_exp; UstsS2ClassifyRegime(cfg,mic_up,mf_exp,reg_exp);
   UstsS2EvaluateStrategies(0,1000,1002,5,6,mic_up,mf_exp,reg_exp,health,er);
   sr_ok(er.has_candidate && er.eligible_count==2 && er.selected.strategy==USTS_S2_STRAT_EXPANSION
         && er.selected.order_type==USTS_S2_ORDER_MARKET && er.selected.stop_distance_ticks==60
         && er.selected.expected_gross_ticks==180,"expansion R:R picks strat 3");
   // Pause Strategy 3 via UstsS2StrategyHealth -> falls back to Strategy 0 (BREAKOUT, MARKET on tight spread)
   UstsS2StrategyBucketReport hrep;
   UstsS2StrategyOutcome o1=make_loss(1,USTS_S2_STRAT_EXPANSION,0,USTS_S2_REGIME_EXPANSION);
   UstsS2StrategyOutcome o2=make_loss(2,USTS_S2_STRAT_EXPANSION,0,USTS_S2_REGIME_EXPANSION);
   sr_ok(health.RecordOutcome(o1,hrep)==0,"loss 1");
   sr_ok(health.RecordOutcome(o2,hrep)==0 && hrep.paused,"loss 2 pauses strat 3");
   UstsS2EvaluateStrategies(0,1000,1002,5,6,mic_up,mf_exp,reg_exp,health,er);
   sr_ok(er.has_candidate && er.paused_skipped==1 && (er.veto_mask & USTS_S2_STRAT_VETO_PAUSED)!=0
         && er.selected.strategy==USTS_S2_STRAT_BREAKOUT && er.selected.order_type==USTS_S2_ORDER_MARKET,
         "paused strat 3 falls back to breakout");
   // Wide spread in EXPANSION switches Strategy 0 from MARKET to STOP
   UstsS2EvaluateStrategies(0,1000,1005,5,6,mic_up,mf_exp,reg_exp,health,er);
   sr_ok(er.has_candidate && er.selected.strategy==USTS_S2_STRAT_BREAKOUT
         && er.selected.order_type==USTS_S2_ORDER_STOP,"expansion breakout wide spread stop");
   // Opposing-direction conflict veto: unpause strat 3, give 10s=+12 (strat 0=+1) and 1s=-5, 5s=-5 (strat 3=-1) with no H1
   sr_ok(health.ResumeBucket(USTS_S2_STRAT_EXPANSION,0,USTS_S2_REGIME_EXPANSION,1,hrep) && !hrep.paused,"resume strat 3");
   UstsS2MfReport mf_exp_noh1=make_mf(80,100,12,180,4,1,20,false,0);
   UstsS2FeatureReport mic_conf=make_micro(-5,-5,12,true);
   UstsS2RegimeReport reg_conf; UstsS2ClassifyRegime(cfg,mic_conf,mf_exp_noh1,reg_conf);
   UstsS2EvaluateStrategies(0,1000,1002,5,6,mic_conf,mf_exp_noh1,reg_conf,health,er);
   sr_ok(!er.has_candidate && er.eligible_count==2 && (er.veto_mask & USTS_S2_STRAT_VETO_CONFLICT)!=0,
         "opposing direction conflict veto");
   // Direct BetterRatio & BuildGeometry checks
   sr_ok(UstsS2BetterRatio(7,3,9,4),"7/3 > 9/4");
   sr_ok(!UstsS2BetterRatio(9,4,7,3),"9/4 !> 7/3");
   sr_ok(UstsS2BetterRatio(3,1,2,1),"3/1 > 2/1");
   UstsS2StrategyCandidate gc;
   sr_ok(!UstsS2BuildGeometry(0,1,USTS_S2_ORDER_MARKET,1000,1000,1020,5,gc),"bad buy stop>=entry");
   sr_ok(!UstsS2BuildGeometry(0,-1,USTS_S2_ORDER_MARKET,1000,1003,980,5,gc),"bad sell stop<min");
   sr_ok(UstsS2BuildGeometry(0,-1,USTS_S2_ORDER_STOP,1000,1010,980,5,gc) && gc.stop_distance_ticks==10
         && gc.expected_gross_ticks==20,"valid sell geometry");
   std::cout<<"STRATEGY_REGIME "<<sr_checked<<" checked; "<<sr_failed<<" failed\n";
   return sr_failed==0 ? 0 : 1;
  }
