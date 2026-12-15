#ifndef USTS_S2_POSITION_MANAGER_MQH
#define USTS_S2_POSITION_MANAGER_MQH
#define USTS_S2_PM_MAX_POSITIONS 32
#define USTS_S2_PM_LONG_MAX 9223372036854775807
#define USTS_S2_PM_ACTION_NONE 0
#define USTS_S2_PM_ACTION_HOLD 1
#define USTS_S2_PM_ACTION_ATTACH_SL 2
#define USTS_S2_PM_ACTION_TRAIL_SL 3
#define USTS_S2_PM_ACTION_PARTIAL_CLOSE 4
#define USTS_S2_PM_ACTION_PARTIAL_AND_TRAIL 5
#define USTS_S2_PM_ACTION_EXIT 6
#define USTS_S2_PM_ACTION_EMERGENCY_EXIT 7
#define USTS_S2_PM_ACTION_INVALID 8
#define USTS_S2_PM_NOTE_NONE 0
#define USTS_S2_PM_NOTE_MANUAL_MISSING_SL 1
#define USTS_S2_PM_NOTE_EA_MISSING_SL 2
#define USTS_S2_PM_NOTE_FROZEN 4
#define USTS_S2_PM_NOTE_PARTIAL_SKIPPED_GRID 8
#define USTS_S2_PM_NOTE_BREAKEVEN 16
#define USTS_S2_PM_NOTE_VOL_TRAIL 32
#define USTS_S2_PM_NOTE_TIME_STOP 64
#define USTS_S2_PM_NOTE_MOMENTUM_EXIT 128
#define USTS_S2_PM_NOTE_EMERGENCY_LOSS 256
#define USTS_S2_PM_NOTE_ACCOUNT_EMERGENCY 512
// Pure integer advisory position manager (Sections 12, 13, 15).
// Manages EA + manual + hedged positions independently; zero live order mutation.
struct UstsS2PmConfig
  {
   long min_stop_ticks;
   long breakeven_trigger_ticks;
   long breakeven_offset_ticks;
   long trail_start_ticks;
   long trail_step_ticks;
   long partial_trigger_ticks;
   int partial_close_bps;
   long early_exit_loss_ticks;
   long emergency_loss_cents;
   long max_hold_sec;
  };
struct UstsS2PmPosition
  {
   long ticket;
   int instrument;
   int direction;
   bool is_manual;
   bool has_sl;
   bool partial_taken;
   bool momentum_against;
   long entry_price;
   long close_price;
   long sl_price;
   long atr_ticks;
   long support_price;
   long resistance_price;
   long stop_level_ticks;
   long freeze_level_ticks;
   long volume_units;
   long min_volume_units;
   long step_volume_units;
   long unrealized_pnl_cents;
   long hold_sec;
  };
struct UstsS2PmDecision
  {
   long ticket;
   int instrument;
   int direction;
   bool is_manual;
   int action;
   int note_mask;
   bool alert_urgent;
   long proposed_sl;
   long close_volume_units;
   long remaining_volume_units;
  };
struct UstsS2PmBatchInput
  {
   bool account_emergency;
   int count;
   UstsS2PmPosition positions[USTS_S2_PM_MAX_POSITIONS];
  };
struct UstsS2PmBatchReport
  {
   bool evaluated;
   bool advisory_only;
   bool live_send_blocked;
   bool config_valid;
   int count;
   int invalid_count;
   int missing_sl_count;
   int manual_count;
   int emergency_count;
   int action_count;
   UstsS2PmDecision decisions[USTS_S2_PM_MAX_POSITIONS];
  };
void UstsS2InitPmConfig(UstsS2PmConfig &c)
  {
   c.min_stop_ticks=0; c.breakeven_trigger_ticks=0; c.breakeven_offset_ticks=0;
   c.trail_start_ticks=0; c.trail_step_ticks=0; c.partial_trigger_ticks=0;
   c.partial_close_bps=0; c.early_exit_loss_ticks=0; c.emergency_loss_cents=0; c.max_hold_sec=0;
  }
void UstsS2InitPmPosition(UstsS2PmPosition &p)
  {
   p.ticket=0; p.instrument=-1; p.direction=0; p.is_manual=false;
   p.has_sl=false; p.partial_taken=false; p.momentum_against=false;
   p.entry_price=0; p.close_price=0; p.sl_price=0; p.atr_ticks=0;
   p.support_price=0; p.resistance_price=0; p.stop_level_ticks=0; p.freeze_level_ticks=0;
   p.volume_units=0; p.min_volume_units=0; p.step_volume_units=0;
   p.unrealized_pnl_cents=0; p.hold_sec=0;
  }
void UstsS2InitPmDecision(UstsS2PmDecision &d)
  {
   d.ticket=0; d.instrument=-1; d.direction=0; d.is_manual=false;
   d.action=USTS_S2_PM_ACTION_NONE; d.note_mask=USTS_S2_PM_NOTE_NONE; d.alert_urgent=false;
   d.proposed_sl=0; d.close_volume_units=0; d.remaining_volume_units=0;
  }
void UstsS2InitPmBatchInput(UstsS2PmBatchInput &in)
  {
   in.account_emergency=false; in.count=0;
   for(int i=0;i<USTS_S2_PM_MAX_POSITIONS;i++) UstsS2InitPmPosition(in.positions[i]);
  }
void UstsS2InitPmBatchReport(UstsS2PmBatchReport &r)
  {
   r.evaluated=false; r.advisory_only=true; r.live_send_blocked=true; r.config_valid=false;
   r.count=0; r.invalid_count=0; r.missing_sl_count=0; r.manual_count=0;
   r.emergency_count=0; r.action_count=0;
   for(int i=0;i<USTS_S2_PM_MAX_POSITIONS;i++) UstsS2InitPmDecision(r.decisions[i]);
  }
bool UstsS2PmConfigValid(const UstsS2PmConfig &c)
  {
   return(c.min_stop_ticks>=1 && c.breakeven_trigger_ticks>=1 && c.breakeven_offset_ticks>=0
      && c.breakeven_offset_ticks<c.breakeven_trigger_ticks
      && c.trail_start_ticks>=1 && c.trail_step_ticks>=1
      && c.partial_trigger_ticks>=1 && c.partial_close_bps>=1 && c.partial_close_bps<=9999
      && c.early_exit_loss_ticks>=1 && c.emergency_loss_cents>=1 && c.max_hold_sec>=0);
  }
bool UstsS2PmPositionValid(const UstsS2PmPosition &p)
  {
   if(p.ticket<=0 || p.instrument<0 || p.instrument>=10) return(false);
   if(p.direction!=1 && p.direction!=-1) return(false);
   if(p.entry_price<1 || p.close_price<1 || p.atr_ticks<0) return(false);
   if(p.stop_level_ticks<0 || p.freeze_level_ticks<0 || p.hold_sec<0) return(false);
   if(p.min_volume_units<1 || p.step_volume_units<1) return(false);
   if(p.volume_units<p.min_volume_units || (p.volume_units%p.step_volume_units)!=0) return(false);
   if((p.min_volume_units%p.step_volume_units)!=0) return(false);
   return(true);
  }
long UstsS2PmMax3(const long a,const long b,const long c)
  {
   long m=(a>b ? a : b);
   return(m>c ? m : c);
  }
long UstsS2PmComputePartialUnits(const long vol,const long min_vol,const long step,const int bps)
  {
   if(vol<min_vol || min_vol<1 || step<1 || bps<1 || bps>9999) return(0);
   long raw=0;
   if(vol<=USTS_S2_PM_LONG_MAX/bps) raw=(vol*(long)bps)/10000;
   else raw=(vol/10000)*(long)bps;
   long close_u=(raw/step)*step;
   if(close_u<min_vol) return(0);
   long rem=vol-close_u;
   if(rem<min_vol || (rem%step)!=0) return(0);
   return(close_u);
  }
void UstsS2EvaluatePosition(const UstsS2PmConfig &cfg,const bool account_emergency,
                            const UstsS2PmPosition &p,UstsS2PmDecision &d)
  {
   UstsS2InitPmDecision(d);
   d.ticket=p.ticket; d.instrument=p.instrument; d.direction=p.direction; d.is_manual=p.is_manual;
   if(!UstsS2PmPositionValid(p))
     { d.action=USTS_S2_PM_ACTION_INVALID; return; }
   d.remaining_volume_units=p.volume_units;
   long profit_ticks=(p.direction==1 ? (p.close_price-p.entry_price) : (p.entry_price-p.close_price));
   bool sl_missing=!p.has_sl || (p.direction==1 ? (p.sl_price<=0 || p.sl_price>=p.close_price)
                                                : (p.sl_price<=p.close_price));
   if(sl_missing)
      d.note_mask=d.note_mask | (p.is_manual ? USTS_S2_PM_NOTE_MANUAL_MISSING_SL : USTS_S2_PM_NOTE_EA_MISSING_SL);
   // 1. Account-level or per-position emergency loss takes absolute priority
   if(account_emergency || p.unrealized_pnl_cents<=-cfg.emergency_loss_cents)
     {
      if(account_emergency) d.note_mask=d.note_mask | USTS_S2_PM_NOTE_ACCOUNT_EMERGENCY;
      if(p.unrealized_pnl_cents<=-cfg.emergency_loss_cents)
         d.note_mask=d.note_mask | USTS_S2_PM_NOTE_EMERGENCY_LOSS;
      d.action=USTS_S2_PM_ACTION_EMERGENCY_EXIT;
      d.alert_urgent=true;
      d.close_volume_units=p.volume_units;
      d.remaining_volume_units=0;
      return;
     }
   // 2. Missing or wrong-side SL attachment (manual & EA positions)
   if(sl_missing)
     {
      long req_dist=UstsS2PmMax3(cfg.min_stop_ticks,p.stop_level_ticks,p.atr_ticks);
      long min_legal=(cfg.min_stop_ticks>p.stop_level_ticks ? cfg.min_stop_ticks : p.stop_level_ticks);
      long proposed=0;
      if(p.direction==1)
        {
         if(p.close_price>req_dist) proposed=p.close_price-req_dist;
         if(p.support_price>0 && p.support_price<p.close_price
            && (p.close_price-p.support_price)>=min_legal && p.support_price>proposed)
            proposed=p.support_price;
        }
      else
        {
         if(p.close_price<=USTS_S2_PM_LONG_MAX-req_dist) proposed=p.close_price+req_dist;
         if(p.resistance_price>p.close_price && (p.resistance_price-p.close_price)>=min_legal
            && (proposed==0 || p.resistance_price<proposed))
            proposed=p.resistance_price;
        }
      if(proposed<1)
        {
         d.action=USTS_S2_PM_ACTION_EMERGENCY_EXIT;
         d.alert_urgent=true;
         d.close_volume_units=p.volume_units;
         d.remaining_volume_units=0;
         return;
        }
      d.action=USTS_S2_PM_ACTION_ATTACH_SL;
      d.proposed_sl=proposed;
      d.alert_urgent=p.is_manual;
      return;
     }
   // 3. Intelligent early exit (time-stop on losing/flat stall or adverse momentum invalidation)
   if(cfg.max_hold_sec>0 && p.hold_sec>=cfg.max_hold_sec && p.unrealized_pnl_cents<=0)
     {
      d.action=USTS_S2_PM_ACTION_EXIT;
      d.note_mask=d.note_mask | USTS_S2_PM_NOTE_TIME_STOP;
      d.close_volume_units=p.volume_units;
      d.remaining_volume_units=0;
      return;
     }
   if(p.momentum_against && profit_ticks<=0 && (-profit_ticks)>=cfg.early_exit_loss_ticks)
     {
      d.action=USTS_S2_PM_ACTION_EXIT;
      d.note_mask=d.note_mask | USTS_S2_PM_NOTE_MOMENTUM_EXIT;
      d.close_volume_units=p.volume_units;
      d.remaining_volume_units=0;
      return;
     }
   // 4. Grid-safe partial profit-taking
   bool want_partial=false;
   if(!p.partial_taken && profit_ticks>=cfg.partial_trigger_ticks)
     {
      long cu=UstsS2PmComputePartialUnits(p.volume_units,p.min_volume_units,
                                          p.step_volume_units,cfg.partial_close_bps);
      if(cu>0)
        {
         want_partial=true;
         d.close_volume_units=cu;
         d.remaining_volume_units=p.volume_units-cu;
        }
      else
         d.note_mask=d.note_mask | USTS_S2_PM_NOTE_PARTIAL_SKIPPED_GRID;
     }
   // 5. Strictly one-way break-even & volatility trailing stop (respecting freeze & stop levels)
   bool want_trail=false;
   long cur_dist=(p.direction==1 ? (p.close_price-p.sl_price) : (p.sl_price-p.close_price));
   if(p.freeze_level_ticks>0 && cur_dist<=p.freeze_level_ticks)
      d.note_mask=d.note_mask | USTS_S2_PM_NOTE_FROZEN;
   else
     {
      long best_sl=0;
      bool used_be=false, used_tr=false;
      if(profit_ticks>=cfg.breakeven_trigger_ticks)
        {
         long be=(p.direction==1 ? (p.entry_price<=USTS_S2_PM_LONG_MAX-cfg.breakeven_offset_ticks
                                    ? p.entry_price+cfg.breakeven_offset_ticks : 0)
                                 : (p.entry_price>cfg.breakeven_offset_ticks
                                    ? p.entry_price-cfg.breakeven_offset_ticks : 0));
         if(be>0 && ((p.direction==1 && be<p.close_price && (p.close_price-be)>=p.stop_level_ticks)
                  || (p.direction==-1 && be>p.close_price && (be-p.close_price)>=p.stop_level_ticks)))
           { best_sl=be; used_be=true; }
        }
      if(profit_ticks>=cfg.trail_start_ticks)
        {
         long tdist=UstsS2PmMax3(cfg.min_stop_ticks,p.stop_level_ticks,p.atr_ticks);
         long tr=(p.direction==1 ? (p.close_price>tdist ? p.close_price-tdist : 0)
                                 : (p.close_price<=USTS_S2_PM_LONG_MAX-tdist ? p.close_price+tdist : 0));
         if(tr>0 && (best_sl==0 || (p.direction==1 ? tr>best_sl : tr<best_sl)))
           { best_sl=tr; used_tr=true; used_be=false; }
        }
      if(best_sl>0)
        {
         long improvement=(p.direction==1 ? (best_sl-p.sl_price) : (p.sl_price-best_sl));
         if(improvement>=cfg.trail_step_ticks)
           {
            want_trail=true;
            d.proposed_sl=best_sl;
            if(used_be) d.note_mask=d.note_mask | USTS_S2_PM_NOTE_BREAKEVEN;
            if(used_tr) d.note_mask=d.note_mask | USTS_S2_PM_NOTE_VOL_TRAIL;
           }
        }
     }
   if(want_partial && want_trail) d.action=USTS_S2_PM_ACTION_PARTIAL_AND_TRAIL;
   else if(want_partial) d.action=USTS_S2_PM_ACTION_PARTIAL_CLOSE;
   else if(want_trail) d.action=USTS_S2_PM_ACTION_TRAIL_SL;
   else d.action=USTS_S2_PM_ACTION_HOLD;
  }
void UstsS2EvaluatePositionBatch(const UstsS2PmConfig &cfg,const UstsS2PmBatchInput &batch,
                                 UstsS2PmBatchReport &report)
  {
   UstsS2InitPmBatchReport(report);
   report.evaluated=true;
   if(!UstsS2PmConfigValid(cfg)) return;
   report.config_valid=true;
   if(batch.count<0 || batch.count>USTS_S2_PM_MAX_POSITIONS)
     { report.invalid_count=1; return; }
   report.count=batch.count;
   for(int i=0;i<batch.count;i++)
     {
      UstsS2EvaluatePosition(cfg,batch.account_emergency,batch.positions[i],report.decisions[i]);
      UstsS2PmDecision dec=report.decisions[i];
      if(dec.action==USTS_S2_PM_ACTION_INVALID) { report.invalid_count++; continue; }
      if(dec.is_manual) report.manual_count++;
      if((dec.note_mask & (USTS_S2_PM_NOTE_MANUAL_MISSING_SL | USTS_S2_PM_NOTE_EA_MISSING_SL))!=0)
         report.missing_sl_count++;
      if(dec.action==USTS_S2_PM_ACTION_EMERGENCY_EXIT) report.emergency_count++;
      if(dec.action!=USTS_S2_PM_ACTION_HOLD) report.action_count++;
     }
  }
#endif
