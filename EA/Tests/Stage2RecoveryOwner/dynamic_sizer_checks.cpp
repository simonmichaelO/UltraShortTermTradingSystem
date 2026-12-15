#include <iostream>
static int ds_checked=0, ds_failed=0;
void ds_ok(const bool cond,const char *name)
  {
   ds_checked++;
   if(!cond) { ds_failed++; std::cout<<"FAILED "<<name<<"\n"; }
  }
UstsS2DynamicSizerConfig make_cfg()
  {
   UstsS2DynamicSizerConfig c; UstsS2InitDynamicSizerConfig(c);
   c.min_risk_bps=50; c.base_risk_bps=200; c.max_risk_bps=500; // 0.5%, 2%, 5% (<=10%)
   c.max_total_risk_bps=1200; c.max_group_risk_bps=600; c.max_directional_risk_bps=400;
   c.loss_step_bps=50; c.dd_warning_bps=500; c.dd_throttle_bps=1000; c.dd_reduction_bps=5000;
   // 10 instruments -> 6 correlation groups (e.g. 0=Metals, 1=Crypto, 2=USD Majors, 3=JPY, 4=EUR/GBP, 5=Comms)
   int g[10]={0,1,2,2,3,3,4,4,5,5};
   for(int i=0;i<10;i++) c.group_of_instrument[i]=g[i];
   return c;
  }
UstsS2SizingRequest make_req(const int inst=2,const int dir=1,const long eq=100000)
  {
   UstsS2SizingRequest r; UstsS2InitSizingRequest(r);
   r.instrument=inst; r.direction=dir; r.equity_cents=eq; r.free_margin_cents=eq;
   r.stop_distance_ticks=20; r.tick_value_cents_per_step=10; // 200 cents per step
   r.margin_per_step_cents=500;
   r.min_volume_units=10; r.max_volume_units=1000; r.step_volume_units=10;
   r.setup_quality_bps=6000; r.volatility_scale_bps=10000; r.consecutive_losses=0;
   return r;
  }
int main()
  {
   // 1. Config validation (hard 10% ceiling = 1000 bps!)
   UstsS2DynamicSizerConfig cfg=make_cfg();
   ds_ok(UstsS2DynamicSizerConfigValid(cfg),"valid cfg");
   UstsS2DynamicSizerConfig bad=cfg; bad.max_risk_bps=1001;
   ds_ok(!UstsS2DynamicSizerConfigValid(bad),"reject >10% hard cap");
   bad=cfg; bad.group_of_instrument[9]=6;
   ds_ok(!UstsS2DynamicSizerConfigValid(bad),"reject bad corr group");
   // 2. Cumulative lifetime overall-drawdown tracker: NEVER shuts down (overall_shutdown==false)!
   UstsS2OverallDdState dd; UstsS2InitOverallDdState(dd);
   ds_ok(UstsS2UpdateOverallDrawdown(cfg,100000,dd) && dd.peak_equity_cents==100000
         && dd.drawdown_bps==0 && !dd.warning_active && !dd.throttle_active && !dd.overall_shutdown,"dd peak init");
   // Even an extreme 50% cumulative drawdown warns + throttles, NEVER triggers overall_shutdown!
   ds_ok(UstsS2UpdateOverallDrawdown(cfg,50000,dd) && dd.drawdown_cents==50000 && dd.drawdown_bps==5000
         && dd.max_drawdown_bps==5000 && dd.warning_active && dd.throttle_active
         && !dd.overall_shutdown,"50pct dd throttles without shutdown");
   // Recovery to new high updates peak, clears current warning/throttle, keeps historical max_drawdown_bps
   ds_ok(UstsS2UpdateOverallDrawdown(cfg,120000,dd) && dd.peak_equity_cents==120000
         && dd.drawdown_bps==0 && dd.max_drawdown_bps==5000 && !dd.warning_active && !dd.throttle_active
         && !dd.overall_shutdown,"dd recovery keeps max");
   // 3. Baseline sizing: equity=100,000 cents, base=200 bps (2%) -> target=2000 cents, risk_per_step=200 -> 10 steps = 100 units
   UstsS2ExposureSnapshot expo; UstsS2InitExposureSnapshot(expo);
   UstsS2SizingRequest req=make_req(2,1,100000);
   UstsS2SizingReport rep;
   UstsS2ComputeDynamicSize(cfg,dd,expo,req,rep);
   ds_ok(rep.approved && rep.effective_risk_bps==200 && rep.target_risk_cents==2000
         && rep.volume_units==100 && rep.actual_risk_cents==2000
         && rep.advisory_only && rep.live_send_blocked && !rep.overall_shutdown,"baseline sizing");
   // 4. Adaptive compounding: higher equity scales up, lower equity scales down (never blind fixed lots)
   req.equity_cents=200000; req.free_margin_cents=200000;
   UstsS2ComputeDynamicSize(cfg,dd,expo,req,rep);
   ds_ok(rep.approved && rep.volume_units==200 && rep.actual_risk_cents==4000,"compounding up");
   req.equity_cents=50000; req.free_margin_cents=50000;
   UstsS2ComputeDynamicSize(cfg,dd,expo,req,rep);
   ds_ok(rep.approved && rep.volume_units==50 && rep.actual_risk_cents==1000,"compounding down");
   // 5. High setup quality boosts risk toward max_risk_bps (only at 0 DD, 0 losses); elevated vol reduces; loss streak reduces
   req=make_req(2,1,100000); req.setup_quality_bps=10000;
   UstsS2ComputeDynamicSize(cfg,dd,expo,req,rep);
   ds_ok(rep.approved && rep.effective_risk_bps==500 && rep.target_risk_cents==5000
         && rep.allowed_risk_cents==4000 && rep.volume_units==200,"quality boost trimmed by dir cap 400bps");
   // Elevated volatility (20000 = 2x normal) halves risk bps (200 -> 100 bps)
   req=make_req(2,1,100000); req.volatility_scale_bps=20000;
   UstsS2ComputeDynamicSize(cfg,dd,expo,req,rep);
   ds_ok(rep.approved && rep.effective_risk_bps==100 && rep.volume_units==50,"high vol halves risk");
   // Loss streak (2 losses * 50 = 100 bps penalty -> 200 - 100 = 100 bps)
   req=make_req(2,1,100000); req.consecutive_losses=2;
   UstsS2ComputeDynamicSize(cfg,dd,expo,req,rep);
   ds_ok(rep.approved && rep.effective_risk_bps==100 && rep.volume_units==50,"loss streak reduces risk");
   // Active drawdown throttle (15% DD >= 10% throttle -> 50% reduction: 200 -> 100 bps), still approved & overall_shutdown==false!
   UstsS2OverallDdState dd_th; UstsS2InitOverallDdState(dd_th);
   UstsS2UpdateOverallDrawdown(cfg,100000,dd_th);
   UstsS2UpdateOverallDrawdown(cfg,85000,dd_th);
   req=make_req(2,1,85000);
   UstsS2ComputeDynamicSize(cfg,dd_th,expo,req,rep);
   ds_ok(rep.approved && rep.effective_risk_bps==100 && rep.current_drawdown_bps==1500
         && rep.volume_units==40 && rep.actual_risk_cents==800 && !rep.overall_shutdown,"dd throttle scales down floor");
   // 6. Correlation-group & directional concentration caps (never net BUY against SELL!)
   // Instruments 2 & 3 share group 2. Put 3500 BUY + 2000 SELL on inst 3 -> grp=5500 (cap 6000 -> rem 500), dir BUY=3500 (cap 4000 -> rem 500)
   UstsS2InitExposureSnapshot(expo);
   expo.open_buy_risk_cents[3]=3500;
   expo.open_sell_risk_cents[3]=2000;
   req=make_req(2,1,100000);
   UstsS2ComputeDynamicSize(cfg,dd,expo,req,rep);
   ds_ok(rep.approved && rep.group_open_risk_cents==5500 && rep.dir_open_risk_cents==3500
         && rep.allowed_risk_cents==500 && rep.volume_units==20 && rep.actual_risk_cents==400,
         "corr group + gross non-netted trim");
   // Exhaust directional BUY cap (4000) -> VETO_DIR_CAP!
   expo.open_buy_risk_cents[3]=4000; expo.open_sell_risk_cents[3]=0;
   UstsS2ComputeDynamicSize(cfg,dd,expo,req,rep);
   ds_ok(!rep.approved && (rep.veto_mask & USTS_S2_DS_VETO_DIR_CAP)!=0,"dir cap veto");
   // Exhaust correlation group cap (6000 = 3000 BUY + 3000 SELL) -> VETO_GROUP_CAP even though BUY dir < 4000!
   expo.open_buy_risk_cents[3]=3000; expo.open_sell_risk_cents[3]=3000;
   UstsS2ComputeDynamicSize(cfg,dd,expo,req,rep);
   ds_ok(!rep.approved && (rep.veto_mask & USTS_S2_DS_VETO_GROUP_CAP)!=0,"group cap gross veto");
   // Exhaust portfolio total cap (12000 on other groups) -> VETO_TOTAL_CAP!
   UstsS2InitExposureSnapshot(expo);
   expo.open_buy_risk_cents[0]=6000; expo.open_sell_risk_cents[1]=6000;
   UstsS2ComputeDynamicSize(cfg,dd,expo,req,rep);
   ds_ok(!rep.approved && (rep.veto_mask & USTS_S2_DS_VETO_TOTAL_CAP)!=0,"total cap veto");
   // Negative exposure rejected
   UstsS2InitExposureSnapshot(expo); expo.open_buy_risk_cents[0]=-1;
   UstsS2ComputeDynamicSize(cfg,dd,expo,req,rep);
   ds_ok(!rep.approved && (rep.veto_mask & USTS_S2_DS_VETO_EXPOSURE)!=0,"neg exposure veto");
   // 7. Free-margin cap & floor-only exact lot below min_lot
   UstsS2InitExposureSnapshot(expo);
   req=make_req(2,1,100000); req.free_margin_cents=1200; req.margin_per_step_cents=500; // max 2 steps = 20 units
   UstsS2ComputeDynamicSize(cfg,dd,expo,req,rep);
   ds_ok(rep.approved && rep.volume_units==20 && rep.actual_risk_cents==400,"margin clamp");
   req.free_margin_cents=400; // 0 steps < min -> VETO_MARGIN
   UstsS2ComputeDynamicSize(cfg,dd,expo,req,rep);
   ds_ok(!rep.approved && (rep.veto_mask & USTS_S2_DS_VETO_MARGIN)!=0,"margin veto");
   // Risk budget 199 < risk_per_step 200 -> floor=0 < min_lot -> VETO_BELOW_MIN_LOT (NEVER round up!)
   req=make_req(2,1,100000); req.stop_distance_ticks=100; req.tick_value_cents_per_step=25; // 2500/step > 2000 target
   UstsS2ComputeDynamicSize(cfg,dd,expo,req,rep);
   ds_ok(!rep.approved && (rep.veto_mask & USTS_S2_DS_VETO_BELOW_MIN_LOT)!=0,"floor never rounds up");
   // Bad config & bad request vetoes
   UstsS2ComputeDynamicSize(bad,dd,expo,make_req(),rep);
   ds_ok(!rep.approved && (rep.veto_mask & USTS_S2_DS_VETO_CONFIG)!=0,"bad cfg veto");
   UstsS2SizingRequest rbad=make_req(); rbad.min_volume_units=15; // off step=10 grid
   UstsS2ComputeDynamicSize(cfg,dd,expo,rbad,rep);
   ds_ok(!rep.approved && (rep.veto_mask & USTS_S2_DS_VETO_REQUEST)!=0,"bad req off-grid veto");
   std::cout<<"DYNAMIC_SIZER "<<ds_checked<<" checked; "<<ds_failed<<" failed\n";
   return ds_failed==0 ? 0 : 1;
  }
