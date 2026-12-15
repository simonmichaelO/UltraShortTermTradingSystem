#ifndef USTS_S2_DYNAMIC_SIZER_MQH
#define USTS_S2_DYNAMIC_SIZER_MQH
#define USTS_S2_DS_INSTRUMENTS 10
#define USTS_S2_DS_GROUPS 6
#define USTS_S2_DS_HARD_MAX_RISK_BPS 1000
#define USTS_S2_DS_LONG_MAX 9223372036854775807
#define USTS_S2_DS_VETO_NONE 0
#define USTS_S2_DS_VETO_CONFIG 1
#define USTS_S2_DS_VETO_REQUEST 2
#define USTS_S2_DS_VETO_EXPOSURE 4
#define USTS_S2_DS_VETO_TOTAL_CAP 8
#define USTS_S2_DS_VETO_GROUP_CAP 16
#define USTS_S2_DS_VETO_DIR_CAP 32
#define USTS_S2_DS_VETO_OVERFLOW 64
#define USTS_S2_DS_VETO_MARGIN 128
#define USTS_S2_DS_VETO_BELOW_MIN_LOT 256
// Pure integer dynamic risk sizer, 10-instrument correlation/directional cap engine,
// and lifetime cumulative overall-drawdown tracker (Section 14).
// Explicitly NEVER enforces an overall-drawdown shutdown (overall_shutdown=false).
struct UstsS2OverallDdState
  {
   bool initialized;
   bool overall_shutdown;
   bool warning_active;
   bool throttle_active;
   long peak_equity_cents;
   long current_equity_cents;
   long drawdown_cents;
   int drawdown_bps;
   int max_drawdown_bps;
   long updates;
  };
struct UstsS2DynamicSizerConfig
  {
   int min_risk_bps;
   int base_risk_bps;
   int max_risk_bps;
   int max_total_risk_bps;
   int max_group_risk_bps;
   int max_directional_risk_bps;
   int loss_step_bps;
   int dd_warning_bps;
   int dd_throttle_bps;
   int dd_reduction_bps;
   int group_of_instrument[USTS_S2_DS_INSTRUMENTS];
  };
struct UstsS2ExposureSnapshot
  {
   long open_buy_risk_cents[USTS_S2_DS_INSTRUMENTS];
   long open_sell_risk_cents[USTS_S2_DS_INSTRUMENTS];
  };
struct UstsS2SizingRequest
  {
   int instrument;
   int direction;
   long equity_cents;
   long free_margin_cents;
   long stop_distance_ticks;
   long tick_value_cents_per_step;
   long margin_per_step_cents;
   long min_volume_units;
   long max_volume_units;
   long step_volume_units;
   int setup_quality_bps;
   int volatility_scale_bps;
   int consecutive_losses;
  };
struct UstsS2SizingReport
  {
   bool evaluated;
   bool advisory_only;
   bool live_send_blocked;
   bool overall_shutdown;
   bool approved;
   int veto_mask;
   int group_id;
   int effective_risk_bps;
   long target_risk_cents;
   long allowed_risk_cents;
   long actual_risk_cents;
   long volume_units;
   long total_open_risk_cents;
   long group_open_risk_cents;
   long dir_open_risk_cents;
   int current_drawdown_bps;
  };
void UstsS2InitOverallDdState(UstsS2OverallDdState &s)
  {
   s.initialized=false; s.overall_shutdown=false;
   s.warning_active=false; s.throttle_active=false;
   s.peak_equity_cents=0; s.current_equity_cents=0; s.drawdown_cents=0;
   s.drawdown_bps=0; s.max_drawdown_bps=0; s.updates=0;
  }
void UstsS2InitDynamicSizerConfig(UstsS2DynamicSizerConfig &c)
  {
   c.min_risk_bps=0; c.base_risk_bps=0; c.max_risk_bps=0;
   c.max_total_risk_bps=0; c.max_group_risk_bps=0; c.max_directional_risk_bps=0;
   c.loss_step_bps=0; c.dd_warning_bps=0; c.dd_throttle_bps=0; c.dd_reduction_bps=0;
   for(int i=0;i<USTS_S2_DS_INSTRUMENTS;i++) c.group_of_instrument[i]=-1;
  }
void UstsS2InitExposureSnapshot(UstsS2ExposureSnapshot &e)
  {
   for(int i=0;i<USTS_S2_DS_INSTRUMENTS;i++)
     { e.open_buy_risk_cents[i]=0; e.open_sell_risk_cents[i]=0; }
  }
void UstsS2InitSizingRequest(UstsS2SizingRequest &r)
  {
   r.instrument=-1; r.direction=0; r.equity_cents=0; r.free_margin_cents=0;
   r.stop_distance_ticks=0; r.tick_value_cents_per_step=0; r.margin_per_step_cents=0;
   r.min_volume_units=0; r.max_volume_units=0; r.step_volume_units=0;
   r.setup_quality_bps=5000; r.volatility_scale_bps=10000; r.consecutive_losses=0;
  }
void UstsS2InitSizingReport(UstsS2SizingReport &r)
  {
   r.evaluated=false; r.advisory_only=true; r.live_send_blocked=true;
   r.overall_shutdown=false; r.approved=false; r.veto_mask=USTS_S2_DS_VETO_NONE;
   r.group_id=-1; r.effective_risk_bps=0; r.target_risk_cents=0;
   r.allowed_risk_cents=0; r.actual_risk_cents=0; r.volume_units=0;
   r.total_open_risk_cents=0; r.group_open_risk_cents=0; r.dir_open_risk_cents=0;
   r.current_drawdown_bps=0;
  }
long UstsS2DsFloorBps(const long amount,const int bps)
  {
   if(amount<=0 || bps<=0) return(0);
   if(amount<=USTS_S2_DS_LONG_MAX/(long)bps) return((amount*(long)bps)/10000);
   return((amount/10000)*(long)bps);
  }
int UstsS2DsRatioBps(const long num,const long den)
  {
   if(num<=0 || den<=0) return(0);
   if(num>=den) return(10000);
   if(num<=USTS_S2_DS_LONG_MAX/10000) return((int)((num*10000)/den));
   long sd=den/10000;
   if(sd<1) return(0);
   long v=num/sd;
   return(v>10000 ? 10000 : (int)v);
  }
bool UstsS2DynamicSizerConfigValid(const UstsS2DynamicSizerConfig &c)
  {
   if(c.min_risk_bps<1 || c.base_risk_bps<c.min_risk_bps || c.max_risk_bps<c.base_risk_bps) return(false);
   if(c.max_risk_bps>USTS_S2_DS_HARD_MAX_RISK_BPS) return(false);
   if(c.max_total_risk_bps<c.min_risk_bps || c.max_total_risk_bps>5000) return(false);
   if(c.max_group_risk_bps<1 || c.max_group_risk_bps>c.max_total_risk_bps) return(false);
   if(c.max_directional_risk_bps<1 || c.max_directional_risk_bps>c.max_total_risk_bps) return(false);
   if(c.loss_step_bps<0 || c.loss_step_bps>1000) return(false);
   if(c.dd_warning_bps<1 || c.dd_throttle_bps<c.dd_warning_bps || c.dd_throttle_bps>10000) return(false);
   if(c.dd_reduction_bps<0 || c.dd_reduction_bps>9000) return(false);
   for(int i=0;i<USTS_S2_DS_INSTRUMENTS;i++)
      if(c.group_of_instrument[i]<0 || c.group_of_instrument[i]>=USTS_S2_DS_GROUPS) return(false);
   return(true);
  }
bool UstsS2UpdateOverallDrawdown(const UstsS2DynamicSizerConfig &cfg,const long equity_cents,
                                 UstsS2OverallDdState &state)
  {
   state.overall_shutdown=false;
   if(!UstsS2DynamicSizerConfigValid(cfg) || equity_cents<=0) return(false);
   if(!state.initialized || equity_cents>state.peak_equity_cents)
     {
      state.initialized=true;
      state.peak_equity_cents=equity_cents;
     }
   state.current_equity_cents=equity_cents;
   state.drawdown_cents=state.peak_equity_cents-equity_cents;
   state.drawdown_bps=UstsS2DsRatioBps(state.drawdown_cents,state.peak_equity_cents);
   if(state.drawdown_bps>state.max_drawdown_bps) state.max_drawdown_bps=state.drawdown_bps;
   state.warning_active=(state.drawdown_bps>=cfg.dd_warning_bps);
   state.throttle_active=(state.drawdown_bps>=cfg.dd_throttle_bps);
   state.updates++;
   state.overall_shutdown=false;
   return(true);
  }
bool UstsS2SizingRequestValid(const UstsS2SizingRequest &req)
  {
   if(req.instrument<0 || req.instrument>=USTS_S2_DS_INSTRUMENTS) return(false);
   if(req.direction!=1 && req.direction!=-1) return(false);
   if(req.equity_cents<1 || req.free_margin_cents<0) return(false);
   if(req.stop_distance_ticks<1 || req.tick_value_cents_per_step<1 || req.margin_per_step_cents<0) return(false);
   if(req.step_volume_units<1 || req.min_volume_units<1 || req.max_volume_units<req.min_volume_units) return(false);
   if((req.min_volume_units%req.step_volume_units)!=0 || (req.max_volume_units%req.step_volume_units)!=0) return(false);
   if(req.setup_quality_bps<0 || req.setup_quality_bps>10000) return(false);
   if(req.volatility_scale_bps<1000 || req.volatility_scale_bps>20000) return(false);
   if(req.consecutive_losses<0) return(false);
   return(true);
  }
void UstsS2ComputeDynamicSize(const UstsS2DynamicSizerConfig &cfg,const UstsS2OverallDdState &dd,
                              const UstsS2ExposureSnapshot &expo,const UstsS2SizingRequest &req,
                              UstsS2SizingReport &report)
  {
   UstsS2InitSizingReport(report);
   report.evaluated=true;
   report.overall_shutdown=false;
   if(!UstsS2DynamicSizerConfigValid(cfg))
     { report.veto_mask=report.veto_mask | USTS_S2_DS_VETO_CONFIG; return; }
   if(!UstsS2SizingRequestValid(req))
     { report.veto_mask=report.veto_mask | USTS_S2_DS_VETO_REQUEST; return; }
   report.group_id=cfg.group_of_instrument[req.instrument];
   report.current_drawdown_bps=(dd.initialized ? dd.drawdown_bps : 0);
   // 1. Validate & sum gross open risk (never net BUY against SELL)
   long tot=0, grp=0, dir=0;
   for(int i=0;i<USTS_S2_DS_INSTRUMENTS;i++)
     {
      long b=expo.open_buy_risk_cents[i], s=expo.open_sell_risk_cents[i];
      if(b<0 || s<0 || b>USTS_S2_DS_LONG_MAX-s)
        { report.veto_mask=report.veto_mask | USTS_S2_DS_VETO_EXPOSURE; return; }
      long both=b+s;
      if(both>0 && tot>USTS_S2_DS_LONG_MAX-both)
        { report.veto_mask=report.veto_mask | USTS_S2_DS_VETO_EXPOSURE; return; }
      tot+=both;
      if(cfg.group_of_instrument[i]==report.group_id)
        {
         grp+=both;
         dir+=(req.direction==1 ? b : s);
        }
     }
   report.total_open_risk_cents=tot;
   report.group_open_risk_cents=grp;
   report.dir_open_risk_cents=dir;
   // 2. Adaptive risk bps (setup quality, volatility scaling, loss streak, drawdown throttle)
   int rbps=cfg.base_risk_bps;
   if(req.setup_quality_bps>=8000 && req.consecutive_losses==0 && !dd.throttle_active && dd.drawdown_bps==0)
     {
      int extra=(cfg.max_risk_bps-cfg.base_risk_bps);
      int bonus=(extra*(req.setup_quality_bps-8000))/2000;
      rbps=cfg.base_risk_bps+bonus;
     }
   else if(req.setup_quality_bps<5000)
     {
      rbps=(rbps*(5000+req.setup_quality_bps))/10000;
     }
   if(req.volatility_scale_bps>10000)
      rbps=(int)(((long)rbps*10000)/(long)req.volatility_scale_bps);
   if(req.consecutive_losses>0 && cfg.loss_step_bps>0)
     {
      long penalty=(long)req.consecutive_losses*(long)cfg.loss_step_bps;
      rbps=(penalty>=(long)rbps ? cfg.min_risk_bps : (int)((long)rbps-penalty));
     }
   if(dd.initialized && dd.throttle_active && cfg.dd_reduction_bps>0)
      rbps=rbps-(int)(((long)rbps*(long)cfg.dd_reduction_bps)/10000);
   if(rbps<cfg.min_risk_bps) rbps=cfg.min_risk_bps;
   if(rbps>cfg.max_risk_bps) rbps=cfg.max_risk_bps;
   if(rbps>USTS_S2_DS_HARD_MAX_RISK_BPS) rbps=USTS_S2_DS_HARD_MAX_RISK_BPS;
   report.effective_risk_bps=rbps;
   report.target_risk_cents=UstsS2DsFloorBps(req.equity_cents,rbps);
   // 3. Portfolio, correlation-group, and directional headroom caps
   long cap_tot=UstsS2DsFloorBps(req.equity_cents,cfg.max_total_risk_bps);
   long cap_grp=UstsS2DsFloorBps(req.equity_cents,cfg.max_group_risk_bps);
   long cap_dir=UstsS2DsFloorBps(req.equity_cents,cfg.max_directional_risk_bps);
   long rem_tot=cap_tot-tot;
   long rem_grp=cap_grp-grp;
   long rem_dir=cap_dir-dir;
   if(rem_tot<=0) report.veto_mask=report.veto_mask | USTS_S2_DS_VETO_TOTAL_CAP;
   if(rem_grp<=0) report.veto_mask=report.veto_mask | USTS_S2_DS_VETO_GROUP_CAP;
   if(rem_dir<=0) report.veto_mask=report.veto_mask | USTS_S2_DS_VETO_DIR_CAP;
   if(report.veto_mask!=USTS_S2_DS_VETO_NONE) return;
   long allowed=report.target_risk_cents;
   if(rem_tot<allowed) allowed=rem_tot;
   if(rem_grp<allowed) allowed=rem_grp;
   if(rem_dir<allowed) allowed=rem_dir;
   report.allowed_risk_cents=allowed;
   // 4. Exact integer floor-only on-grid lot calculation & free-margin bound
   if(req.stop_distance_ticks>USTS_S2_DS_LONG_MAX/req.tick_value_cents_per_step)
     { report.veto_mask=report.veto_mask | USTS_S2_DS_VETO_OVERFLOW; return; }
   long risk_per_step=req.stop_distance_ticks*req.tick_value_cents_per_step;
   long max_steps=req.max_volume_units/req.step_volume_units;
   long steps=allowed/risk_per_step;
   if(steps>max_steps) steps=max_steps;
   if(req.margin_per_step_cents>0)
     {
      long m_steps=req.free_margin_cents/req.margin_per_step_cents;
      if(m_steps<steps)
        {
         steps=m_steps;
         if(steps*req.step_volume_units<req.min_volume_units)
           { report.veto_mask=report.veto_mask | USTS_S2_DS_VETO_MARGIN; return; }
        }
     }
   long vol=steps*req.step_volume_units;
   if(vol<req.min_volume_units)
     { report.veto_mask=report.veto_mask | USTS_S2_DS_VETO_BELOW_MIN_LOT; return; }
   report.volume_units=vol;
   report.actual_risk_cents=steps*risk_per_step;
   report.approved=true;
  }
#endif
