UstsS2ExecutionConfig make_exec_cfg(){
 UstsS2ExecutionConfig c;
 for(int i=0;i<10;i++){
  auto &l=c.limits[i];
  l.max_spread_ticks=8;
  l.max_entry_slippage_ticks=3;
  l.max_exit_slippage_ticks=5;
  l.max_partial_slippage_ticks=4;
  l.max_latency_msc=200;
  l.max_consecutive_rejects=1;
  l.max_consecutive_requotes=2;
  l.max_consecutive_mod_fails=1;
  l.recovery_clean_required=3;
 }
 return c;
}
UstsS2ExecutionSample clean_sample(long seq,long msc,long spread=2){
 UstsS2ExecutionSample s;UstsS2InitExecSample(s);
 s.sequence=seq;s.observed_msc=msc;s.connected=true;s.spread_ticks=spread;s.latency_msc=50;
 return s;
}
int main(){
 // === Part A: Execution-quality & broker-reliability monitor ===
 {
  UstsS2ExecutionMonitor mon;UstsS2ExecutionReport r;
  expect("unconfigured monitor refuses inspect and observe",!mon.Inspect(0,r)&&mon.ObserveExecution(0,clean_sample(1,1000),r)==1&&r.entry_blocked&&r.manage_existing);
  auto bad=make_exec_cfg();bad.limits[4].recovery_clean_required=0;
  expect("invalid recovery_clean_required refused",!mon.Configure(bad));
  bad=make_exec_cfg();bad.limits[2].max_latency_msc=0;
  expect("zero max latency refused",!mon.Configure(bad));
  bad=make_exec_cfg();bad.limits[9].max_spread_ticks=-1;
  expect("negative max spread refused",!mon.Configure(bad));
  auto cfg=make_exec_cfg();
  expect("one-shot configure succeeds once",mon.Configure(cfg)&&!mon.Configure(cfg));
  expect("initial inspect has reliability_ok false until observed",mon.Inspect(0,r)&&r.status==3&&!r.reliability_ok&&!r.fault&&r.entry_blocked&&r.manage_existing);
  // Rolling median spread across 5 values {6,2,8,4,2} -> sorted {2,2,4,6,8} -> index 2 = 4.
  long sp[]={6,2,8,4,2};
  for(int i=0;i<5;i++){
   expect("clean sample accepted",mon.ObserveExecution(0,clean_sample(i+1,1000+i*100,sp[i]),r)==0&&r.reliability_ok&&!r.suspended&&!r.alert_required&&r.entry_blocked&&r.manage_existing);
  }
  expect("exact integer median spread computed",r.spread_samples==5&&r.median_spread_ticks==4&&r.last_spread_ticks==2);
  // Rolling eviction beyond 16 samples.
  for(int i=5;i<22;i++) mon.ObserveExecution(0,clean_sample(i+1,1000+i*100,1),r);
  expect("rolling spread window bounded at 16",r.spread_samples==16&&r.median_spread_ticks==1);
  // Exact replay returns 2 without changing state.
  expect("duplicate sequence returns replay status 2",mon.ObserveExecution(0,clean_sample(22,3100,1),r)==2&&r.last_sequence==22);
  // Exact ceiling boundary passes (spread=8, latency=200, entry_slip=3, reject=1 <= max_rejects=1).
  auto edge=clean_sample(23,3200,8);edge.latency_msc=200;edge.slippage_kind=USTS_S2_SLIP_ENTRY;edge.slippage_ticks=3;edge.rejected=true;
  expect("exact ceilings remain reliable",mon.ObserveExecution(0,edge,r)==0&&r.reliability_ok&&r.consecutive_rejects==1);
  // Second consecutive reject (2 > 1) suspends!
  auto rej2=clean_sample(24,3300,2);rej2.rejected=true;
  expect("exceeding consecutive rejects suspends",mon.ObserveExecution(0,rej2,r)==0&&r.suspended&&!r.reliability_ok&&r.alert_required&&r.manage_existing&&r.entry_blocked&&r.suspend_reason_mask==USTS_S2_EQ_REASON_REJECTS);
  // Recovery requires 3 consecutive clean samples; replay cannot advance clean streak!
  expect("clean 1/3 stays suspended",mon.ObserveExecution(0,clean_sample(25,3400,2),r)==0&&r.suspended&&r.clean_streak==1&&r.consecutive_rejects==0);
  expect("replay cannot advance clean streak",mon.ObserveExecution(0,clean_sample(25,3400,2),r)==2&&r.suspended&&r.clean_streak==1);
  expect("clean 2/3 stays suspended",mon.ObserveExecution(0,clean_sample(26,3500,2),r)==0&&r.suspended&&r.clean_streak==2);
  // A breach at 2/3 resets clean streak to 0!
  auto wide=clean_sample(27,3600,9);
  expect("breach resets clean streak and adds reason bit",mon.ObserveExecution(0,wide,r)==0&&r.suspended&&r.clean_streak==0&&r.suspend_reason_mask==(USTS_S2_EQ_REASON_REJECTS|USTS_S2_EQ_REASON_SPREAD));
  // Three consecutive clean samples resume!
  mon.ObserveExecution(0,clean_sample(28,3700,2),r);
  mon.ObserveExecution(0,clean_sample(29,3800,2),r);
  expect("2/3 still suspended",r.suspended&&r.clean_streak==2);
  mon.ObserveExecution(0,clean_sample(30,3900,2),r);
  expect("3/3 clean samples resume reliability",!r.suspended&&r.reliability_ok&&!r.alert_required&&r.suspend_reason_mask==0&&r.clean_streak==3);
  // Test every remaining breach type on isolated slots 1..6.
  {auto s=clean_sample(1,1000,2);s.connected=false;mon.ObserveExecution(1,s,r);expect("disconnect suspends",r.suspended&&r.suspend_reason_mask==USTS_S2_EQ_REASON_DISCONNECTED);}
  {auto s=clean_sample(1,1000,2);s.latency_msc=201;mon.ObserveExecution(2,s,r);expect("latency breach suspends",r.suspended&&r.suspend_reason_mask==USTS_S2_EQ_REASON_LATENCY);}
  {auto s=clean_sample(1,1000,2);s.slippage_kind=USTS_S2_SLIP_ENTRY;s.slippage_ticks=4;mon.ObserveExecution(3,s,r);expect("entry slippage breach suspends",r.suspended&&r.suspend_reason_mask==USTS_S2_EQ_REASON_ENTRY_SLIP);}
  {auto s=clean_sample(1,1000,2);s.slippage_kind=USTS_S2_SLIP_EXIT;s.slippage_ticks=6;mon.ObserveExecution(4,s,r);expect("exit slippage breach suspends",r.suspended&&r.suspend_reason_mask==USTS_S2_EQ_REASON_EXIT_SLIP);}
  {auto s=clean_sample(1,1000,2);s.slippage_kind=USTS_S2_SLIP_PARTIAL;s.slippage_ticks=5;mon.ObserveExecution(5,s,r);expect("partial slippage breach suspends",r.suspended&&r.suspend_reason_mask==USTS_S2_EQ_REASON_PARTIAL_SLIP);}
  {
   for(int k=1;k<=3;k++){auto s=clean_sample(k,1000+k*10,2);s.requoted=true;mon.ObserveExecution(6,s,r);}
   expect("3rd consecutive requote suspends",r.suspended&&r.suspend_reason_mask==USTS_S2_EQ_REASON_REQUOTES);
   for(int k=1;k<=2;k++){auto s=clean_sample(k,1000+k*10,2);s.modify_failed=true;mon.ObserveExecution(7,s,r);}
   expect("2nd consecutive modify fail suspends",r.suspended&&r.suspend_reason_mask==USTS_S2_EQ_REASON_MOD_FAILS);
  }
  // Instrument 0 remains unaffected by suspensions on 1..7!
  expect("healthy slot 0 isolated from other slots",mon.Inspect(0,r)&&r.reliability_ok&&!r.suspended);
  // Sticky faults on malformed inputs never self-heal.
  {
   auto bads=clean_sample(1,1000,2);mon.ObserveExecution(8,bads,r);
   bads=clean_sample(0,1100,2); // seq rollback / <1
   expect("malformed sample latches sticky fault",mon.ObserveExecution(8,bads,r)==1&&r.fault&&r.suspended&&!r.reliability_ok&&(r.suspend_reason_mask&USTS_S2_EQ_REASON_FAULT));
   for(int k=2;k<=10;k++) mon.ObserveExecution(8,clean_sample(k,1000+k*100,1),r);
   expect("sticky execution fault never self-heals",r.fault&&r.suspended&&!r.reliability_ok);
  }
  {
   auto bads=clean_sample(1,1000,2);bads.slippage_kind=USTS_S2_SLIP_NONE;bads.slippage_ticks=1;
   expect("slippage without kind latches fault",mon.ObserveExecution(9,bads,r)==1&&r.fault);
  }
  expect("out-of-range monitor indices refused",!mon.Inspect(-1,r)&&!mon.Inspect(10,r)&&mon.ObserveExecution(-1,clean_sample(1,1000),r)==1&&mon.ObserveExecution(10,clean_sample(1,1000),r)==1);
 }
 // === Part B: No-send pending-order reassessment ===
 {
  UstsS2PendingReassessmentInput in;UstsS2InitPendingInput(in);
  in.now_msc=5000;in.safety_emergency=false;
  for(int i=0;i<10;i++) in.broker_suspended[i]=false;
  in.broker_suspended[2]=true;
  in.count=7;
  auto make_order=[](long id,int inst,int dir,long exp,bool valid,int st,long sp){
   UstsS2PendingOrderView v;UstsS2InitPendingView(v);
   v.order_id=id;v.instrument=inst;v.direction=dir;v.created_msc=1000;v.expiry_msc=exp;
   v.setup_valid=valid;v.structure_direction=st;v.spread_ticks=sp;v.max_spread_ticks=8;
   return v;
  };
  in.orders[0]=make_order(101,0,1,5001,true,1,8);   // clean retain (exp-1, exact max spread, aligned structure)
  in.orders[1]=make_order(102,1,-1,5000,true,0,2);  // expired (now == expiry)
  in.orders[2]=make_order(103,1,1,6000,true,1,9);   // wide spread
  in.orders[3]=make_order(104,2,1,6000,true,1,2);   // broker suspended on slot 2
  in.orders[4]=make_order(105,3,1,6000,false,1,2);  // setup invalidated
  in.orders[5]=make_order(106,4,1,6000,true,-1,2);  // structure flipped against buy
  in.orders[6]=make_order(107,5,-1,6000,true,0,2);  // neutral structure retains
  UstsS2PendingReassessmentReport r;
  UstsS2ReassessPendingOrders(in,r);
  expect("pending reassessment preserves no-send and counts",r.evaluated&&r.entry_blocked&&r.live_send_blocked&&!r.emergency_assess&&r.count==7&&r.retain_count==2&&r.cancel_count==5&&r.invalid_count==0);
  expect("exact per-row pending decisions and reason masks",
   r.rows[0].decision==USTS_S2_PEND_RETAIN&&r.rows[0].reason_mask==0
   &&r.rows[1].decision==USTS_S2_PEND_CANCEL_ADVISORY&&r.rows[1].reason_mask==USTS_S2_PEND_REASON_EXPIRY
   &&r.rows[2].decision==USTS_S2_PEND_CANCEL_ADVISORY&&r.rows[2].reason_mask==USTS_S2_PEND_REASON_SPREAD
   &&r.rows[3].decision==USTS_S2_PEND_CANCEL_ADVISORY&&r.rows[3].reason_mask==USTS_S2_PEND_REASON_RELIABILITY
   &&r.rows[4].decision==USTS_S2_PEND_CANCEL_ADVISORY&&r.rows[4].reason_mask==USTS_S2_PEND_REASON_SETUP
   &&r.rows[5].decision==USTS_S2_PEND_CANCEL_ADVISORY&&r.rows[5].reason_mask==USTS_S2_PEND_REASON_STRUCTURE
   &&r.rows[6].decision==USTS_S2_PEND_RETAIN&&r.rows[6].reason_mask==0);
  // Safety emergency cancels every valid order and sets emergency_assess.
  in.safety_emergency=true;UstsS2ReassessPendingOrders(in,r);
  expect("safety emergency cancels all pending orders",r.emergency_assess&&r.retain_count==0&&r.cancel_count==7&&(r.rows[0].reason_mask&USTS_S2_PEND_REASON_SAFETY));
  // Duplicate order_id marks both invalid and sets emergency_assess.
  in.safety_emergency=false;in.count=2;in.orders[0]=make_order(200,0,1,6000,true,1,2);in.orders[1]=make_order(200,1,-1,6000,true,-1,2);
  UstsS2ReassessPendingOrders(in,r);
  expect("duplicate pending order_id flagged invalid + emergency",r.emergency_assess&&r.invalid_count==2&&(r.rows[0].reason_mask&USTS_S2_PEND_REASON_DUPLICATE)&&(r.rows[1].reason_mask&USTS_S2_PEND_REASON_DUPLICATE));
  // Bad batch bounds rejected safely.
  in.count=33;UstsS2ReassessPendingOrders(in,r);
  expect("oversized pending batch sets emergency_assess",r.evaluated&&r.emergency_assess&&r.count==0);
 }
 // === Part C: Strategy-level consecutive-loss protection ===
 {
  UstsS2StrategyHealth sh;UstsS2StrategyBucketReport r;
  UstsS2StrategyPolicy p0,p1,bad;
  UstsS2InitStrategyPolicy(p0);p0.max_consecutive_losses=2;p0.window_size=4;p0.max_window_losses=3;p0.max_window_drawdown_cents=300;
  UstsS2InitStrategyPolicy(p1);p1.max_consecutive_losses=4;p1.window_size=6;p1.max_window_losses=5;p1.max_window_drawdown_cents=1000;
  UstsS2InitStrategyPolicy(bad);bad.max_consecutive_losses=2;bad.window_size=4;bad.max_window_losses=5;bad.max_window_drawdown_cents=100;
  expect("invalid policy max_window_losses > window_size refused",!sh.ConfigureStrategy(0,bad));
  expect("unconfigured strategy refuses inspect",!sh.Inspect(0,0,0,r));
  expect("distinct per-strategy policies configure one-shot",sh.ConfigureStrategy(0,p0)&&!sh.ConfigureStrategy(0,p0)&&sh.ConfigureStrategy(1,p1));
  auto mk=[](long id,long msc,int s,int inst,int reg,long pnl,bool loss=false){
   UstsS2StrategyOutcome o;UstsS2InitStrategyOutcome(o);
   o.outcome_id=id;o.observed_msc=msc;o.strategy=s;o.instrument=inst;o.regime=reg;
   o.verified=true;o.pnl_cents=pnl;o.counted_as_loss=loss;return o;
  };
  // Strategy 0, inst 2, regime 1: 2 consecutive losses pause with REASON_STREAK!
  expect("1st loss stays eligible",sh.RecordOutcome(mk(1,1000,0,2,1,-50),r)==0&&r.eligible&&!r.paused&&r.consecutive_losses==1&&r.entry_blocked);
  expect("replay outcome_id returns 2 without double-counting",sh.RecordOutcome(mk(1,1000,0,2,1,-50),r)==2&&r.consecutive_losses==1&&r.total_trades==1);
  expect("2nd consecutive loss pauses strategy 0 bucket",sh.RecordOutcome(mk(2,2000,0,2,1,-50),r)==0&&r.paused&&!r.eligible&&r.pause_reason_mask==USTS_S2_STRAT_REASON_STREAK&&r.pause_count==1&&r.entry_blocked);
  // Isolation: strategy 1 same inst/regime, strategy 0 other inst, strategy 0 other regime stay eligible!
  UstsS2StrategyBucketReport r1,r2,r3;
  expect("healthy strategy/instrument/regime buckets stay isolated and eligible",
   sh.Inspect(1,2,1,r1)&&r1.eligible&&sh.Inspect(0,3,1,r2)&&r2.eligible&&sh.Inspect(0,2,2,r3)&&r3.eligible);
  // Strategy 1 takes 2 consecutive losses and stays eligible (its policy is 4, NOT 2!).
  sh.RecordOutcome(mk(1,1000,1,2,1,-50),r);
  sh.RecordOutcome(mk(2,2000,1,2,1,-50),r);
  expect("strategy 1 uses its own 4-loss policy, not strategy 0 threshold",r.eligible&&!r.paused&&r.consecutive_losses==2);
  // Winning outcome on paused bucket does NOT auto-unlatch!
  sh.RecordOutcome(mk(3,3000,0,2,1,500),r);
  expect("winning outcome never auto-unlatches paused bucket",r.paused&&!r.eligible&&r.consecutive_losses==0&&r.total_trades==3);
  // Explicit ResumeBucket requires strictly increasing approval_id and preserves lifetime totals!
  expect("zero approval_id rejected",!sh.ResumeBucket(0,2,1,0,r)&&r.paused);
  expect("valid approval_id resumes bucket and clears window",sh.ResumeBucket(0,2,1,10,r)&&r.eligible&&!r.paused&&r.window_count==0&&r.total_trades==3&&r.total_losses==2&&r.pause_count==1&&r.last_approval_id==10);
  // Re-pause bucket (0,2,1) and confirm reused approval_id=10 is rejected while 11 succeeds.
  sh.RecordOutcome(mk(4,4000,0,2,1,-50),r);sh.RecordOutcome(mk(5,5000,0,2,1,-50),r);
  expect("re-paused bucket increments pause_count",r.paused&&r.pause_count==2);
  expect("reused approval_id rejected after re-pause",!sh.ResumeBucket(0,2,1,10,r)&&r.paused);
  expect("higher approval_id resumes again",sh.ResumeBucket(0,2,1,11,r)&&r.eligible&&!r.paused&&r.last_approval_id==11);
  // Window-losses trigger WITHOUT hitting streak (L, W, L, L -> streak=2? Wait: L, L? Use W between: L, W, L -> streak=1, need 3 losses in 4 -> L, W, L, L has streak=2! Test on strategy 1: streak=4, window=6/5: L,L,W,L,L,L -> streak=3<4, window_losses=5 -> WINDOW_LOSSES alone!).
  {
   long pnls[]={-20,-20,100,-20,-20,-20};
   for(int i=0;i<6;i++) sh.RecordOutcome(mk(i+1,1000+i*100,1,0,0,pnls[i]),r);
   expect("rolling window losses trigger independently of streak",r.paused&&r.pause_reason_mask==USTS_S2_STRAT_REASON_WINDOW_LOSSES&&r.consecutive_losses==3&&r.window_losses==5);
  }
  // Window-drawdown trigger on a single large loss (streak=1<2, window_losses=1<3, wdd=300>=300)!
  {
   sh.RecordOutcome(mk(1,1000,0,5,3,-300),r);
   expect("rolling window drawdown triggers independently",r.paused&&r.pause_reason_mask==USTS_S2_STRAT_REASON_WINDOW_DRAWDOWN&&r.window_net_loss_cents==300);
  }
  // Breakeven trade flagged counted_as_loss=true increments streak.
  {
   sh.RecordOutcome(mk(1,1000,0,6,0,0,true),r);
   expect("breakeven counted_as_loss increments streak",r.consecutive_losses==1&&r.total_losses==1);
  }
  // Unverified outcome latches sticky fault that ResumeBucket CANNOT clear!
  {
   auto unv=mk(1,1000,0,7,0,-10);unv.verified=false;
   expect("unverified outcome latches sticky fault",sh.RecordOutcome(unv,r)==1&&r.fault&&r.paused&&!r.eligible&&(r.pause_reason_mask&USTS_S2_STRAT_REASON_FAULT)&&r.total_trades==0);
   expect("ResumeBucket cannot clear sticky fault",!sh.ResumeBucket(0,7,0,99,r));
  }
  // Rollback outcome_id latches sticky fault atomically!
  {
   sh.RecordOutcome(mk(5,5000,0,8,0,10),r);
   expect("rollback outcome_id latches sticky fault atomically",sh.RecordOutcome(mk(4,6000,0,8,0,10),r)==1&&r.fault&&r.total_trades==1&&r.last_outcome_id==5);
  }
 }
 Print("EXEC_HEALTH ",checked," checked; ",failed," failed");
 return failed?1:0;
}
