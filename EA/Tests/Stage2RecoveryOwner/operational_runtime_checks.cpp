UstsS2RuntimeConfig op_rt_cfg(){
 UstsS2RuntimeConfig c;UstsS2InitRuntimeConfig(c);
 c.is_demo_account=true;c.hedging_account=true;c.require_hedging=true;
 c.selected_entry_instrument=0;c.heartbeat_timeout_msc=15000;
 for(int i=0;i<10;i++){
  c.symbols[i].max_spread_ticks=8;c.symbols[i].max_slippage_ticks=3;
  c.symbols[i].stop_level_ticks=5;c.symbols[i].freeze_level_ticks=2;
  c.symbols[i].min_volume_units=10;c.symbols[i].max_volume_units=10000;c.symbols[i].step_volume_units=10;
 }
 return c;
}
struct OpHarness {
 FixtureAuthority a;UstsS2RecoveryOwner owner;ProofFixture pf;DailyFixture day;
 SafetyFixture safety;FeedSink sink;IndexedFixture quotes;
 UstsS2OperationalRuntime rt;AdvExecSource es;AdvPendingSource ps;AdvEntrySource ents;
 UstsS2ExposureSnapshot expo;UstsS2EngineMarketSnapshot mkt;
 long seq0=1,cur_t=10000;
 OpHarness():quotes(sink){
  daily_seed(a,owner,pf,day);
  UstsS2InitExposureSnapshot(expo);mkt=te_mkt();
  rt.Init(op_rt_cfg(),feed_config(),adv_exec_cfg(),adv_strat_cfg(),te_regime_cfg(),te_pm_cfg(),te_sizer_cfg());
  for(int i=1;i<10;i++){quotes.batches[i].before=0;quotes.batches[i].after=0;quotes.batches[i].count=0;}
 }
 void advance_others(UstsS2RuntimeCycleReport &other){
  for(int slot=1;slot<10;slot++){
   quotes.batches[slot].count=0;cur_t+=1;es.s[slot].sequence++;es.s[slot].observed_msc=cur_t;
   day.observation.observed_msc=cur_t;day.observation.equity_cents=10000;
   safety.e.equity_cents=10000;adv_set_safety_time(safety,cur_t);
   rt.OnCycle(owner,safety,sink,a,day,quotes,es,ps,ents,expo,mkt,0,0,"fixture-account","demo",4,cur_t,100,other);
  }
 }
 void warm_slot0(UstsS2RuntimeCycleReport &r){
  UstsS2RuntimeCycleReport other;
  auto &b0=quotes.batches[0];
  b0.before=seq0-1;b0.after=seq0+49;b0.count=50;
  for(int i=0;i<45;i++){long s=seq0+i;b0.rows[i].sequence=s;b0.rows[i].msc=10000+(long)i*10000;b0.rows[i].bid=1000+s;b0.rows[i].ask=b0.rows[i].bid+2;}
  for(int i=0;i<5;i++){long s=seq0+45+i;b0.rows[45+i].sequence=s;b0.rows[45+i].msc=450000+(long)(i+1)*1000;b0.rows[45+i].bid=1000+s;b0.rows[45+i].ask=b0.rows[45+i].bid+2;}
  cur_t=455000;seq0+=50;es.s[0].sequence++;es.s[0].observed_msc=cur_t;
  day.observation.observed_msc=cur_t;day.observation.equity_cents=10000;
  safety.e.equity_cents=10000;adv_set_safety_time(safety,cur_t);
  ents.c.observed_msc=cur_t;ents.c.quote_msc=cur_t;
  rt.OnCycle(owner,safety,sink,a,day,quotes,es,ps,ents,expo,mkt,0,0,"fixture-account","demo",4,cur_t,100,r);
  advance_others(other);
  b0.before=seq0-1;b0.after=seq0+59;b0.count=60;
  for(int i=0;i<55;i++){long s=seq0+i;b0.rows[i].sequence=s;b0.rows[i].msc=460000+(long)i*10000;b0.rows[i].bid=1000+s;b0.rows[i].ask=b0.rows[i].bid+2;}
  for(int i=0;i<5;i++){long s=seq0+55+i;b0.rows[55+i].sequence=s;b0.rows[55+i].msc=1000000+(long)(i+1)*1000;b0.rows[55+i].bid=1000+s;b0.rows[55+i].ask=b0.rows[55+i].bid+2;}
  cur_t=1005000;seq0+=60;es.s[0].sequence++;es.s[0].observed_msc=cur_t;
  day.observation.observed_msc=cur_t;adv_set_safety_time(safety,cur_t);
  ents.c.observed_msc=cur_t;ents.c.quote_msc=cur_t;
  mkt.bid_ticks=1000+seq0-1;mkt.ask_ticks=mkt.bid_ticks+2;
  rt.OnCycle(owner,safety,sink,a,day,quotes,es,ps,ents,expo,mkt,0,0,"fixture-account","demo",4,cur_t,100,r);
 }
 void step_slot0(UstsS2RuntimeCycleReport &r){
  UstsS2RuntimeCycleReport other;advance_others(other);
  long msc0=cur_t+1000;fill_step(quotes.batches[0],seq0,5,msc0,1000);
  cur_t=msc0+4000;seq0+=5;es.s[0].sequence++;es.s[0].observed_msc=cur_t;
  day.observation.observed_msc=cur_t;adv_set_safety_time(safety,cur_t);
  ents.c.observed_msc=cur_t;ents.c.quote_msc=cur_t;
  mkt.bid_ticks=1000+seq0-1;mkt.ask_ticks=mkt.bid_ticks+2;
  rt.OnCycle(owner,safety,sink,a,day,quotes,es,ps,ents,expo,mkt,0,0,"fixture-account","demo",4,cur_t,100,r);
 }
};
int main(){
 // 1. Hard DEMO-ONLY & hedging OnInit gates
 {
  UstsS2OperationalRuntime r1,r2,r3;
  auto live_cfg=op_rt_cfg();live_cfg.is_demo_account=false;
  expect("live account permanently refused at Init",
   !r1.Init(live_cfg,feed_config(),adv_exec_cfg(),adv_strat_cfg(),te_regime_cfg(),te_pm_cfg(),te_sizer_cfg())
   &&r1.InitError()==USTS_S2_RT_ERR_LIVE_FORBIDDEN&&!r1.IsInitialized());
  auto net_cfg=op_rt_cfg();net_cfg.hedging_account=false;net_cfg.require_hedging=true;
  expect("netting account refused when hedging required",
   !r2.Init(net_cfg,feed_config(),adv_exec_cfg(),adv_strat_cfg(),te_regime_cfg(),te_pm_cfg(),te_sizer_cfg())
   &&r2.InitError()==USTS_S2_RT_ERR_HEDGING_REQUIRED);
  expect("valid demo hedging Init starts strictly OFF",
   r3.Init(op_rt_cfg(),feed_config(),adv_exec_cfg(),adv_strat_cfg(),te_regime_cfg(),te_pm_cfg(),te_sizer_cfg())
   &&r3.IsInitialized()&&r3.Mode()==USTS_S2_RT_MODE_OFF);
 }
 // 2. Direct execution adapter safety: risk-token gate, live block, spread/slippage/reject, two-phase confirmation
 {
  UstsS2SimOrderBook book;UstsS2InitSimOrderBook(book);
  UstsS2RiskApprovalToken tok;UstsS2InitRiskToken(tok);
  UstsS2ExecutionAction act,conf;
  // Unapproved token rejected even with valid order_type/prices/vol (strategy cannot bypass central risk gate!)
  tok.order_type=USTS_S2_ORDER_MARKET;tok.direction=1;tok.entry_price=1002;tok.stop_price=980;tok.target_price=1040;
  tok.volume_units=100;tok.min_volume_units=10;tok.max_volume_units=1000;tok.step_volume_units=10;
  tok.max_spread_ticks=8;tok.max_slippage_ticks=3;tok.stop_level_ticks=5;tok.allowed_fill_mask=USTS_S2_FILL_IOC;
  expect("unapproved token rejected",
   !UstsS2SubmitDemoEntry(book,0,tok,1000,1002,1000,act)&&act.state==USTS_S2_EXEC_STATE_REJECTED&&act.error_code==USTS_S2_EXEC_ERR_NO_RISK_TOKEN);
  expect("volume normalization floors never ceils",UstsS2NormalizeVolumeGrid(25,10,100,10)==20);
  // Live book refused even with approved token
  tok.approved=true;tok.token_id=1;tok.instrument=0;tok.strategy=0;
  book.demo_only=false;
  expect("non-demo order book refused",
   !UstsS2SubmitDemoEntry(book,0,tok,1000,1002,1000,act)&&act.error_code==USTS_S2_EXEC_ERR_LIVE_FORBIDDEN);
  book.demo_only=true;
  // Wide spread rejected
  expect("wide spread entry rejected",
   !UstsS2SubmitDemoEntry(book,0,tok,1000,1012,1000,act)&&act.error_code==USTS_S2_EXEC_ERR_SPREAD);
  // Broker rejection on confirmation leaves position unmutated
  expect("broker reject on confirm does not open position",
   UstsS2SubmitDemoEntry(book,0,tok,1000,1002,995,act)
   &&UstsS2ConfirmExecutionAction(book,act.action_id,false,1002,3,998,10,10,5,2,conf)
   &&conf.state==USTS_S2_EXEC_STATE_REJECTED&&conf.error_code==USTS_S2_EXEC_ERR_BROKER_REJECT&&book.pos_count==0);
  // Valid market entry -> SUBMITTED (position NOT open until confirmed!)
  expect("valid market entry submits without assuming fill",
   UstsS2SubmitDemoEntry(book,0,tok,1000,1002,1000,act)&&act.state==USTS_S2_EXEC_STATE_SUBMITTED&&book.pos_count==0);
  // Slippage exceeding max rejects on confirmation
  expect("excessive slippage rejected on confirmation",
   UstsS2ConfirmExecutionAction(book,act.action_id,true,1010,3,1005,10,10,5,2,conf)
   &&conf.state==USTS_S2_EXEC_STATE_REJECTED&&conf.error_code==USTS_S2_EXEC_ERR_SLIPPAGE&&book.pos_count==0);
  // Clean market entry + clean confirmation opens position
  expect("confirmed market fill opens position",
   UstsS2SubmitDemoEntry(book,0,tok,1000,1002,1010,act)
   &&UstsS2ConfirmExecutionAction(book,act.action_id,true,1003,3,1015,10,10,5,2,conf)
   &&conf.state==USTS_S2_EXEC_STATE_CONFIRMED&&book.pos_count==1&&book.positions[0].entry_price==1003);
  // Pending STOP entry + confirmation + pending cancel confirmation
  tok.order_type=USTS_S2_ORDER_STOP;tok.entry_price=1020;tok.stop_price=1000;tok.target_price=1060;
  tok.allowed_fill_mask=USTS_S2_FILL_RETURN;
  UstsS2ExecutionAction pact,pconf,cact,cconf;
  expect("pending stop entry confirms and cancels cleanly",
   UstsS2SubmitDemoEntry(book,0,tok,1000,1002,1020,pact)
   &&UstsS2ConfirmExecutionAction(book,pact.action_id,true,1020,3,1025,10,10,5,2,pconf)
   &&book.pending_count==1
   &&UstsS2SubmitCancelPending(book,pconf.broker_order_id,1030,cact)
   &&book.pending_count==1
   &&UstsS2ConfirmExecutionAction(book,cact.action_id,true,0,3,1035,10,10,5,2,cconf)
   &&cconf.state==USTS_S2_EXEC_STATE_CONFIRMED&&book.pending_count==0);
 }
 // 3. End-to-end Operational Runtime: local protection while disconnected/OFF -> confirmed SL & partial -> DEMO_CONTROLLED entry -> disconnect blocks entry -> shutdown resets OFF
 {
  OpHarness h;UstsS2RuntimeCycleReport r;
  auto batch=te_open_pos();
  expect("seed hedged manual BUY (no SL) + EA SELL",h.rt.SeedPosition(batch.positions[0])&&h.rt.SeedPosition(batch.positions[1]));
  // Bridge disconnected & OFF mode: warm slot 0 -> local position protection STILL runs & submits actions, new entries blocked!
  h.warm_slot0(r);
  UstsS2SimOrderBook ob;h.rt.InspectOrderBook(ob);
  expect("OFF+disconnected runs local protection, blocks entries, does not assume SL attached yet",
   r.initialized&&!r.bridge_healthy&&!r.new_entries_allowed&&!r.entry_submitted
   &&r.pm_actions_submitted>=2&&!ob.positions[0].has_sl&&ob.positions[1].volume_units==100);
  // Confirm broker SL attachment for manual BUY & partial close for EA SELL
  long sl_aid=0,pt_aid=0;
  for(int i=0;i<ob.action_count;i++){
   if(ob.actions[i].state==USTS_S2_EXEC_STATE_SUBMITTED&&ob.actions[i].kind==USTS_S2_EXEC_KIND_ATTACH_SL) sl_aid=ob.actions[i].action_id;
   if(ob.actions[i].state==USTS_S2_EXEC_STATE_SUBMITTED&&ob.actions[i].kind==USTS_S2_EXEC_KIND_PARTIAL_CLOSE) pt_aid=ob.actions[i].action_id;
  }
  UstsS2ExecutionAction c1,c2;
  expect("broker confirmation mutates manual SL and EA partial close",
   sl_aid>0&&pt_aid>0
   &&h.rt.OnTradeConfirmation(sl_aid,true,1005,h.cur_t+1,false,false,0,0,0,0,c1)&&c1.state==USTS_S2_EXEC_STATE_CONFIRMED
   &&h.rt.OnTradeConfirmation(pt_aid,true,1010,h.cur_t+2,false,false,0,0,0,0,c2)&&c2.state==USTS_S2_EXEC_STATE_CONFIRMED);
  h.rt.InspectOrderBook(ob);
  expect("confirmed order book shows manual SL attached & EA partial reduced to 50",
   ob.positions[0].has_sl&&ob.positions[0].sl_price>0&&ob.positions[1].volume_units==50&&ob.positions[1].partial_taken);
  // PAPER_SIM mode blocks demo entries without flattening existing 2 positions!
  expect("switch to PAPER_SIM",h.rt.SetMode(USTS_S2_RT_MODE_PAPER_SIM,1));
  h.rt.UpdateBridgeHeartbeat(true,h.cur_t+5000);
  h.step_slot0(r);
  expect("PAPER_SIM blocks demo entries without flattening positions",
   !r.new_entries_allowed&&!r.entry_submitted&&h.rt.OpenPositionCount()==2);
  // Switch to DEMO_CONTROLLED with healthy bridge -> mints risk token & submits entry!
  expect("switch to DEMO_CONTROLLED",h.rt.SetMode(USTS_S2_RT_MODE_DEMO_CONTROLLED,2));
  h.rt.UpdateBridgeHeartbeat(true,h.cur_t+5000);
  h.step_slot0(r);
  expect("DEMO_CONTROLLED with healthy bridge mints risk token & submits entry",
   r.bridge_healthy&&r.new_entries_allowed&&r.entry_token_minted&&r.entry_submitted&&r.entry_action_id>0);
  UstsS2ExecutionAction econf;
  expect("entry confirmation records pending STOP order",
   h.rt.OnTradeConfirmation(r.entry_action_id,true,r.engine.strategy.selected.entry_price,h.cur_t+10,false,false,0,0,0,0,econf)
   &&econf.state==USTS_S2_EXEC_STATE_CONFIRMED&&h.rt.PendingOrderCount()==1);
  // Bridge disconnect (stale heartbeat > 15s) automatically blocks new entries!
  h.rt.UpdateBridgeHeartbeat(false,h.cur_t);
  h.step_slot0(r);
  expect("bridge disconnect disables new entries while keeping positions intact",
   !r.bridge_healthy&&!r.new_entries_allowed&&!r.entry_submitted&&h.rt.OpenPositionCount()==2);
  // Session closed blocks new entries even with healthy bridge
  h.rt.UpdateBridgeHeartbeat(true,h.cur_t+5000);
  expect("close symbol 0 session",h.rt.SetSymbolSession(0,false));
  h.step_slot0(r);
  expect("closed symbol session blocks new entries",!r.new_entries_allowed&&!r.entry_submitted);
  // Shutdown resets mode to OFF (restart never auto-authorises)
  h.rt.OnShutdown(0);
  expect("OnShutdown resets mode strictly to OFF",h.rt.Mode()==USTS_S2_RT_MODE_OFF);
 }
 std::cout<<"OPERATIONAL_RUNTIME "<<checked<<" checked; "<<failed<<" failed\n";
 return failed==0?0:1;
}
