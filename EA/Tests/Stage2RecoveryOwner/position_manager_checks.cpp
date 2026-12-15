#include <iostream>
static int pm_checked=0, pm_failed=0;
void pm_ok(const bool cond,const char *name)
  {
   pm_checked++;
   if(!cond) { pm_failed++; std::cout<<"FAILED "<<name<<"\n"; }
  }
UstsS2PmConfig make_cfg()
  {
   UstsS2PmConfig c; UstsS2InitPmConfig(c);
   c.min_stop_ticks=10; c.breakeven_trigger_ticks=20; c.breakeven_offset_ticks=2;
   c.trail_start_ticks=30; c.trail_step_ticks=5; c.partial_trigger_ticks=25;
   c.partial_close_bps=5000; c.early_exit_loss_ticks=15; c.emergency_loss_cents=5000;
   c.max_hold_sec=300;
   return c;
  }
UstsS2PmPosition make_pos(const long ticket,const int inst,const int dir,const bool manual,
                          const long entry,const long close_p,const bool has_sl,const long sl,
                          const long vol=100,const long min_v=10,const long step_v=10)
  {
   UstsS2PmPosition p; UstsS2InitPmPosition(p);
   p.ticket=ticket; p.instrument=inst; p.direction=dir; p.is_manual=manual;
   p.has_sl=has_sl; p.entry_price=entry; p.close_price=close_p; p.sl_price=sl;
   p.atr_ticks=15; p.stop_level_ticks=5; p.freeze_level_ticks=3;
   p.volume_units=vol; p.min_volume_units=min_v; p.step_volume_units=step_v;
   p.unrealized_pnl_cents=(dir==1 ? (close_p-entry) : (entry-close_p))*10;
   p.hold_sec=60;
   return p;
  }
int main()
  {
   UstsS2PmConfig cfg=make_cfg();
   pm_ok(UstsS2PmConfigValid(cfg),"valid cfg");
   UstsS2PmConfig bad=cfg; bad.breakeven_offset_ticks=cfg.breakeven_trigger_ticks;
   pm_ok(!UstsS2PmConfigValid(bad),"reject be_offset>=be_trigger");
   bad=cfg; bad.partial_close_bps=10000;
   pm_ok(!UstsS2PmConfigValid(bad),"reject bps>9999");
   // Batch rejects bad config & out-of-range count, preserves advisory_only & live_send_blocked
   UstsS2PmBatchInput in; UstsS2InitPmBatchInput(in);
   UstsS2PmBatchReport rep;
   UstsS2EvaluatePositionBatch(bad,in,rep);
   pm_ok(rep.evaluated && !rep.config_valid && rep.advisory_only && rep.live_send_blocked,"batch bad cfg");
   in.count=USTS_S2_PM_MAX_POSITIONS+1;
   UstsS2EvaluatePositionBatch(cfg,in,rep);
   pm_ok(rep.config_valid && rep.invalid_count==1,"batch bad count");
   // Invalid position grid rejected
   UstsS2PmDecision dec;
   UstsS2PmPosition pbad=make_pos(1,0,1,false,1000,1010,true,985,15,10,10); // 15 % 10 != 0
   UstsS2EvaluatePosition(cfg,false,pbad,dec);
   pm_ok(dec.action==USTS_S2_PM_ACTION_INVALID,"reject off-grid vol");
   // 1. Manual BUY missing SL -> ATTACH_SL with structural support tightening + urgent alert
   UstsS2PmPosition pm_man=make_pos(101,0,1,true,1000,1005,false,0);
   pm_man.support_price=993; // dist=12 >= min_legal(10) and > 1005-15=990
   UstsS2EvaluatePosition(cfg,false,pm_man,dec);
   pm_ok(dec.action==USTS_S2_PM_ACTION_ATTACH_SL && dec.proposed_sl==993 && dec.alert_urgent
         && (dec.note_mask & USTS_S2_PM_NOTE_MANUAL_MISSING_SL)!=0,"manual missing sl support");
   // EA SELL wrong-side SL (sl <= close) -> ATTACH_SL without urgent manual alert, resistance tightening
   UstsS2PmPosition pm_ea_sell=make_pos(102,0,-1,false,1000,995,true,990);
   pm_ea_sell.resistance_price=1007; // dist=12 >= 10 and < 995+15=1010
   UstsS2EvaluatePosition(cfg,false,pm_ea_sell,dec);
   pm_ok(dec.action==USTS_S2_PM_ACTION_ATTACH_SL && dec.proposed_sl==1007 && !dec.alert_urgent
         && (dec.note_mask & USTS_S2_PM_NOTE_EA_MISSING_SL)!=0,"ea wrong-side sl sell");
   // Missing SL where close_price <= req_dist (cannot place positive stop) -> EMERGENCY_EXIT
   UstsS2PmPosition pm_impos=make_pos(103,0,1,true,10,10,false,0);
   UstsS2EvaluatePosition(cfg,false,pm_impos,dec);
   pm_ok(dec.action==USTS_S2_PM_ACTION_EMERGENCY_EXIT && dec.alert_urgent && dec.remaining_volume_units==0,
         "impossible sl emergency exit");
   // 2. Account emergency & per-position emergency loss override even with valid SL
   UstsS2PmPosition pm_ok_pos=make_pos(104,1,1,false,1000,1010,true,985);
   UstsS2EvaluatePosition(cfg,true,pm_ok_pos,dec);
   pm_ok(dec.action==USTS_S2_PM_ACTION_EMERGENCY_EXIT && dec.alert_urgent
         && (dec.note_mask & USTS_S2_PM_NOTE_ACCOUNT_EMERGENCY)!=0,"account emergency exit");
   pm_ok_pos.unrealized_pnl_cents=-5000;
   UstsS2EvaluatePosition(cfg,false,pm_ok_pos,dec);
   pm_ok(dec.action==USTS_S2_PM_ACTION_EMERGENCY_EXIT && dec.alert_urgent
         && (dec.note_mask & USTS_S2_PM_NOTE_EMERGENCY_LOSS)!=0,"loss emergency exit");
   // 3. Time-stop exit on flat/losing position, NOT on profitable position
   UstsS2PmPosition pm_time=make_pos(105,2,1,false,1000,998,true,980);
   pm_time.hold_sec=300; pm_time.unrealized_pnl_cents=-20;
   UstsS2EvaluatePosition(cfg,false,pm_time,dec);
   pm_ok(dec.action==USTS_S2_PM_ACTION_EXIT && (dec.note_mask & USTS_S2_PM_NOTE_TIME_STOP)!=0,"time stop losing");
   pm_time.close_price=1010; pm_time.unrealized_pnl_cents=100;
   UstsS2EvaluatePosition(cfg,false,pm_time,dec);
   pm_ok(dec.action==USTS_S2_PM_ACTION_HOLD,"time stop ignores winner");
   // Adverse momentum early exit
   UstsS2PmPosition pm_mom=make_pos(106,2,-1,false,1000,1016,true,1030);
   pm_mom.momentum_against=true;
   UstsS2EvaluatePosition(cfg,false,pm_mom,dec);
   pm_ok(dec.action==USTS_S2_PM_ACTION_EXIT && (dec.note_mask & USTS_S2_PM_NOTE_MOMENTUM_EXIT)!=0,"momentum exit");
   // 4. Grid-safe partial close: vol=100 min=10 step=10 50% -> close 50 rem 50; vol=10 min=10 -> skipped!
   pm_ok(UstsS2PmComputePartialUnits(100,10,10,5000)==50,"partial 100->50");
   pm_ok(UstsS2PmComputePartialUnits(10,10,10,5000)==0,"partial min stub rejected");
   pm_ok(UstsS2PmComputePartialUnits(30,20,10,7000)==0,"partial rem<min rejected");
   pm_ok(UstsS2PmComputePartialUnits(50,10,10,5000)==20,"partial floors on grid 25->20 rem 30");
   // 5. Partial + break-even combined (profit=25 >= partial 25 and >= be 20, < trail 30)
   UstsS2PmPosition pm_pt=make_pos(107,3,1,false,1000,1025,true,985,100,10,10);
   UstsS2EvaluatePosition(cfg,false,pm_pt,dec);
   pm_ok(dec.action==USTS_S2_PM_ACTION_PARTIAL_AND_TRAIL && dec.close_volume_units==50
         && dec.remaining_volume_units==50 && dec.proposed_sl==1002
         && (dec.note_mask & USTS_S2_PM_NOTE_BREAKEVEN)!=0,"partial + breakeven buy");
   // Already partial_taken + profit=40 -> VOL_TRAIL ONLY (1040 - 15 = 1025 > 1002)
   pm_pt.partial_taken=true; pm_pt.sl_price=1002; pm_pt.close_price=1040;
   UstsS2EvaluatePosition(cfg,false,pm_pt,dec);
   pm_ok(dec.action==USTS_S2_PM_ACTION_TRAIL_SL && dec.proposed_sl==1025
         && (dec.note_mask & USTS_S2_PM_NOTE_VOL_TRAIL)!=0,"vol trail buy");
   // Strictly one-way: if current SL is already tighter (1023, improvement only 2 < trail_step 5, or 1030 > 1025) -> HOLD!
   pm_pt.sl_price=1023;
   UstsS2EvaluatePosition(cfg,false,pm_pt,dec);
   pm_ok(dec.action==USTS_S2_PM_ACTION_HOLD,"trail step enforced");
   pm_pt.sl_price=1030;
   UstsS2EvaluatePosition(cfg,false,pm_pt,dec);
   pm_ok(dec.action==USTS_S2_PM_ACTION_HOLD,"never widen buy sl");
   // SELL volatility trail + strictly one-way check
   UstsS2PmPosition pm_s_tr=make_pos(108,3,-1,false,1000,960,true,998,10,10,10); // vol=10 skips partial cleanly!
   UstsS2EvaluatePosition(cfg,false,pm_s_tr,dec);
   pm_ok(dec.action==USTS_S2_PM_ACTION_TRAIL_SL && dec.proposed_sl==975
         && (dec.note_mask & USTS_S2_PM_NOTE_PARTIAL_SKIPPED_GRID)!=0
         && (dec.note_mask & USTS_S2_PM_NOTE_VOL_TRAIL)!=0,"sell trail + grid skip partial");
   pm_s_tr.sl_price=970; // already tighter than 975 -> never widen!
   UstsS2EvaluatePosition(cfg,false,pm_s_tr,dec);
   pm_ok(dec.action==USTS_S2_PM_ACTION_HOLD,"never widen sell sl");
   // Freeze level blocks trail modification when current SL is within freeze_level_ticks of close_price
   UstsS2PmPosition pm_frz=make_pos(109,4,1,false,1000,1035,true,1032,10,10,10);
   pm_frz.partial_taken=true; pm_frz.freeze_level_ticks=3; // cur_dist = 3 <= 3
   UstsS2EvaluatePosition(cfg,false,pm_frz,dec);
   pm_ok(dec.action==USTS_S2_PM_ACTION_HOLD && (dec.note_mask & USTS_S2_PM_NOTE_FROZEN)!=0,"freeze level blocks trail");
   // 6. Hedging independence: simultaneous BUY + SELL on same instrument=0 (one manual missing SL, one EA trailing)
   UstsS2InitPmBatchInput(in);
   in.count=2;
   in.positions[0]=make_pos(201,0,1,true,1000,1005,false,0);
   in.positions[1]=make_pos(202,0,-1,false,1050,1010,true,1045,100,10,10);
   UstsS2EvaluatePositionBatch(cfg,in,rep);
   pm_ok(rep.config_valid && rep.count==2 && rep.invalid_count==0 && rep.manual_count==1
         && rep.missing_sl_count==1 && rep.action_count==2
         && rep.decisions[0].action==USTS_S2_PM_ACTION_ATTACH_SL && rep.decisions[0].direction==1
         && rep.decisions[1].action==USTS_S2_PM_ACTION_PARTIAL_AND_TRAIL && rep.decisions[1].direction==-1
         && rep.advisory_only && rep.live_send_blocked,"hedging buy+sell independent");
   std::cout<<"POSITION_MANAGER "<<pm_checked<<" checked; "<<pm_failed<<" failed\n";
   return pm_failed==0 ? 0 : 1;
  }
