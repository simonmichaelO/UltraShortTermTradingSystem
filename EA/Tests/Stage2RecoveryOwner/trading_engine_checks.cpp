UstsS2RegimeConfig te_regime_cfg(){
 UstsS2RegimeConfig c;UstsS2InitRegimeConfig(c);
 c.range_efficiency_bps=3000;c.trend_efficiency_bps=6000;
 c.quiet_range_per_bar=2;c.expansion_tr_per_bar=500;
 return c;
}
UstsS2PmConfig te_pm_cfg(){
 UstsS2PmConfig c;UstsS2InitPmConfig(c);
 c.min_stop_ticks=10;c.breakeven_trigger_ticks=20;c.breakeven_offset_ticks=2;
 c.trail_start_ticks=30;c.trail_step_ticks=5;c.partial_trigger_ticks=25;
 c.partial_close_bps=5000;c.early_exit_loss_ticks=15;c.emergency_loss_cents=5000;
 c.max_hold_sec=300;
 return c;
}
UstsS2DynamicSizerConfig te_sizer_cfg(){
 UstsS2DynamicSizerConfig c;UstsS2InitDynamicSizerConfig(c);
 UstsS2ApplyIntensityPreset(USTS_S2_PRESET_BALANCED,c);
 int g[10]={0,1,2,2,3,3,4,4,5,5};
 for(int i=0;i<10;i++) c.group_of_instrument[i]=g[i];
 return c;
}
UstsS2EngineMarketSnapshot te_mkt(long eq=100000,long bid=1110){
 UstsS2EngineMarketSnapshot m;UstsS2InitEngineMarketSnapshot(m);
 m.equity_cents=eq;m.free_margin_cents=eq;m.bid_ticks=bid;m.ask_ticks=bid+2;
 m.min_stop_ticks=5;m.max_spread_ticks=8;
 m.tick_value_cents_per_step=1;m.margin_per_step_cents=100;
 m.min_volume_units=10;m.max_volume_units=10000;m.step_volume_units=10;
 m.setup_quality_bps=6000;m.volatility_scale_bps=10000;m.consecutive_losses=0;
 return m;
}
UstsS2PmBatchInput te_open_pos(){
 UstsS2PmBatchInput b;UstsS2InitPmBatchInput(b);b.count=2;
 auto &p0=b.positions[0];
 p0.ticket=901;p0.instrument=0;p0.direction=1;p0.is_manual=true;p0.has_sl=false;
 p0.entry_price=1000;p0.close_price=1005;p0.atr_ticks=12;p0.stop_level_ticks=5;
 p0.volume_units=50;p0.min_volume_units=10;p0.step_volume_units=10;p0.unrealized_pnl_cents=50;p0.hold_sec=30;
 auto &p1=b.positions[1];
 p1.ticket=902;p1.instrument=0;p1.direction=-1;p1.is_manual=false;p1.has_sl=true;p1.sl_price=1045;
 p1.entry_price=1050;p1.close_price=1010;p1.atr_ticks=12;p1.stop_level_ticks=5;
 p1.volume_units=100;p1.min_volume_units=10;p1.step_volume_units=10;p1.unrealized_pnl_cents=400;p1.hold_sec=40;
 return b;
}
class ReentrantTeExec : public AdvExecSource {
 UstsS2TradingEngine &eng;UstsS2RecoveryOwner &owner;SafetyFixture &safety;FeedSink &sink;
 FixtureAuthority &auth;DailyFixture &day;IndexedFixture &quotes;AdvPendingSource &pend;AdvEntrySource &ent;
 UstsS2PmBatchInput &pm;UstsS2ExposureSnapshot &expo;UstsS2EngineMarketSnapshot &mkt;
public:
 bool ran=false;
 UstsS2TradingEngineReport nested;
 int nested_cmd=0,nested_rec=0;bool nested_res=true;
 ReentrantTeExec(UstsS2TradingEngine &en,UstsS2RecoveryOwner &o,SafetyFixture &s,FeedSink &sk,
                 FixtureAuthority &a,DailyFixture &d,IndexedFixture &q,AdvPendingSource &p,AdvEntrySource &e,
                 UstsS2PmBatchInput &pb,UstsS2ExposureSnapshot &ex,UstsS2EngineMarketSnapshot &mk)
  :eng(en),owner(o),safety(s),sink(sk),auth(a),day(d),quotes(q),pend(p),ent(e),pm(pb),expo(ex),mkt(mk){}
 virtual bool Observe(const int inst,UstsS2ExecutionSample &out){
  bool ok=AdvExecSource::Observe(inst,out);
  if(!ran){
   ran=true;
   eng.Run(owner,safety,sink,auth,day,quotes,*this,pend,ent,pm,expo,mkt,0,0,0,"fixture-account","demo",4,out.observed_msc,100,nested);
   UstsS2OperatorCommand cmd;UstsS2InitOperatorCommand(cmd);cmd.command_id=999;cmd.kind=USTS_S2_CMD_SET_OFF;
   nested_cmd=eng.ApplyCommand(cmd);
   UstsS2StrategyOutcome so;UstsS2InitStrategyOutcome(so);so.outcome_id=9;so.observed_msc=out.observed_msc;
   so.strategy=0;so.instrument=0;so.regime=0;so.verified=true;so.pnl_cents=-10;
   UstsS2StrategyBucketReport sr;
   nested_rec=eng.RecordStrategyOutcome(so,sr);
   nested_res=eng.ResumeStrategyBucket(0,0,0,9,sr);
  }
  return ok;
 }
};
struct TeHarness {
 FixtureAuthority a;UstsS2RecoveryOwner owner;ProofFixture pf;DailyFixture day;
 SafetyFixture safety;FeedSink sink;IndexedFixture quotes;
 UstsS2TradingEngine eng;AdvExecSource es;AdvPendingSource ps;AdvEntrySource ents;
 UstsS2ExposureSnapshot expo;UstsS2PmBatchInput pm;UstsS2EngineMarketSnapshot mkt;
 long seq0=1,cur_t=10000;
 TeHarness():quotes(sink){
  daily_seed(a,owner,pf,day);
  UstsS2InitExposureSnapshot(expo);pm=te_open_pos();mkt=te_mkt();
  eng.Configure(feed_config(),adv_exec_cfg(),adv_strat_cfg(),te_regime_cfg(),te_pm_cfg(),te_sizer_cfg());
  for(int i=1;i<10;i++){quotes.batches[i].before=0;quotes.batches[i].after=0;quotes.batches[i].count=0;}
 }
 void advance_others(UstsS2TradingEngineReport &other){
  for(int slot=1;slot<10;slot++){
   quotes.batches[slot].count=0;cur_t+=1;es.s[slot].sequence++;es.s[slot].observed_msc=cur_t;
   day.observation.observed_msc=cur_t;day.observation.equity_cents=10000;
   safety.e.equity_cents=10000;adv_set_safety_time(safety,cur_t);
   eng.Run(owner,safety,sink,a,day,quotes,es,ps,ents,pm,expo,mkt,0,0,0,"fixture-account","demo",4,cur_t,100,other);
  }
 }
 void warm_slot0(UstsS2TradingEngineReport &r){
  UstsS2TradingEngineReport other;
  auto &b0=quotes.batches[0];
  b0.before=seq0-1;b0.after=seq0+49;b0.count=50;
  for(int i=0;i<45;i++){long s=seq0+i;b0.rows[i].sequence=s;b0.rows[i].msc=10000+(long)i*10000;b0.rows[i].bid=1000+s;b0.rows[i].ask=b0.rows[i].bid+2;}
  for(int i=0;i<5;i++){long s=seq0+45+i;b0.rows[45+i].sequence=s;b0.rows[45+i].msc=450000+(long)(i+1)*1000;b0.rows[45+i].bid=1000+s;b0.rows[45+i].ask=b0.rows[45+i].bid+2;}
  cur_t=455000;seq0+=50;es.s[0].sequence++;es.s[0].observed_msc=cur_t;
  day.observation.observed_msc=cur_t;day.observation.equity_cents=10000;
  safety.e.equity_cents=10000;adv_set_safety_time(safety,cur_t);
  ents.c.observed_msc=cur_t;ents.c.quote_msc=cur_t;
  eng.Run(owner,safety,sink,a,day,quotes,es,ps,ents,pm,expo,mkt,0,0,0,"fixture-account","demo",4,cur_t,100,r);
  advance_others(other);
  b0.before=seq0-1;b0.after=seq0+59;b0.count=60;
  for(int i=0;i<55;i++){long s=seq0+i;b0.rows[i].sequence=s;b0.rows[i].msc=460000+(long)i*10000;b0.rows[i].bid=1000+s;b0.rows[i].ask=b0.rows[i].bid+2;}
  for(int i=0;i<5;i++){long s=seq0+55+i;b0.rows[55+i].sequence=s;b0.rows[55+i].msc=1000000+(long)(i+1)*1000;b0.rows[55+i].bid=1000+s;b0.rows[55+i].ask=b0.rows[55+i].bid+2;}
  cur_t=1005000;seq0+=60;es.s[0].sequence++;es.s[0].observed_msc=cur_t;
  day.observation.observed_msc=cur_t;adv_set_safety_time(safety,cur_t);
  ents.c.observed_msc=cur_t;ents.c.quote_msc=cur_t;
  mkt.bid_ticks=1000+seq0-1;mkt.ask_ticks=mkt.bid_ticks+2;
  eng.Run(owner,safety,sink,a,day,quotes,es,ps,ents,pm,expo,mkt,0,0,0,"fixture-account","demo",4,cur_t,100,r);
 }
 void step_slot0(UstsS2TradingEngineReport &r){
  UstsS2TradingEngineReport other;advance_others(other);
  long msc0=cur_t+1000;
  fill_step(quotes.batches[0],seq0,5,msc0,1000);
  cur_t=msc0+4000;seq0+=5;es.s[0].sequence++;es.s[0].observed_msc=cur_t;
  day.observation.observed_msc=cur_t;adv_set_safety_time(safety,cur_t);
  ents.c.observed_msc=cur_t;ents.c.quote_msc=cur_t;
  mkt.bid_ticks=1000+seq0-1;mkt.ask_ticks=mkt.bid_ticks+2;
  eng.Run(owner,safety,sink,a,day,quotes,es,ps,ents,pm,expo,mkt,0,0,0,"fixture-account","demo",4,cur_t,100,r);
 }
};
int main(){
 // 1. Dashboard bridge presets, safe operator commands, priority alert queue, and telemetry codec
 {
  UstsS2DynamicSizerConfig sc=te_sizer_cfg();
  expect("presets valid within 10pct cap",
   UstsS2ApplyIntensityPreset(USTS_S2_PRESET_CONSERVATIVE,sc)&&UstsS2DynamicSizerConfigValid(sc)
   &&UstsS2ApplyIntensityPreset(USTS_S2_PRESET_ACTIVE,sc)&&UstsS2DynamicSizerConfigValid(sc)
   &&!UstsS2ApplyIntensityPreset(9,sc));
  UstsS2OperatorState op;UstsS2InitOperatorState(op);
  UstsS2AlertQueue aq;UstsS2InitAlertQueue(aq);
  UstsS2OperatorCommand cmd;UstsS2InitOperatorCommand(cmd);
  cmd.command_id=1;cmd.kind=USTS_S2_CMD_SET_LIVE_AUTO;
  expect("live auto permanently refused",
   UstsS2ApplyOperatorCommand(cmd,op,sc,aq)==USTS_S2_CMD_REFUSED_LIVE_LOCKED&&!op.live_execution_enabled&&op.live_refusal_count==1&&aq.count==1);
  expect("replay command rejected",UstsS2ApplyOperatorCommand(cmd,op,sc,aq)==USTS_S2_CMD_ERR_REPLAY);
  cmd.command_id=2;cmd.kind=USTS_S2_CMD_EMERGENCY_STOP;
  expect("estop latches",UstsS2ApplyOperatorCommand(cmd,op,sc,aq)==USTS_S2_CMD_OK&&op.mode==USTS_S2_OP_EMERGENCY_STOP);
  cmd.command_id=3;cmd.kind=USTS_S2_CMD_SET_ADVISORY;
  expect("advisory blocked while estop latched",UstsS2ApplyOperatorCommand(cmd,op,sc,aq)==USTS_S2_CMD_ERR_ESTOP_LATCHED);
  cmd.command_id=4;cmd.kind=USTS_S2_CMD_CLEAR_EMERGENCY;cmd.approval_id=0;
  expect("clear estop requires monotonic approval",UstsS2ApplyOperatorCommand(cmd,op,sc,aq)==USTS_S2_CMD_ERR_APPROVAL);
  cmd.command_id=5;cmd.approval_id=1;
  expect("clear estop returns strictly to OFF",UstsS2ApplyOperatorCommand(cmd,op,sc,aq)==USTS_S2_CMD_OK&&op.mode==USTS_S2_OP_OFF);
  // Priority alert queue never drops CRITICAL for INFO
  UstsS2AlertQueue pq;UstsS2InitAlertQueue(pq);
  for(int i=0;i<USTS_S2_ALERT_MAX;i++) UstsS2PushAlert(pq,USTS_S2_SEV_CRITICAL,USTS_S2_ALERT_EMERGENCY_EXIT,0,i+1,1);
  expect("full critical queue rejects info without evicting critical",!UstsS2PushAlert(pq,USTS_S2_SEV_INFO,USTS_S2_ALERT_PROPOSAL_READY,0,0,1)&&pq.dropped_count==1&&pq.items[0].severity==USTS_S2_SEV_CRITICAL);
  // Telemetry codec & Adler-32 tamper detection
  UstsS2TelemetrySnapshot ts;UstsS2InitTelemetrySnapshot(ts);ts.mode=USTS_S2_OP_ADVISORY;ts.equity_cents=100000;
  string wire="";
  expect("telemetry encodes and verifies",UstsS2EncodeDashboardTelemetry(ts,wire)&&UstsS2VerifyDashboardTelemetry(wire));
  string bad_wire=wire;bad_wire[12]='9';
  expect("tampered telemetry rejected",!UstsS2VerifyDashboardTelemetry(bad_wire));
  ts.overall_shutdown=true;
  expect("encoder refuses overall_shutdown=true",!UstsS2EncodeDashboardTelemetry(ts,wire));
  ts.overall_shutdown=false;ts.live_send_blocked=false;
  expect("encoder refuses live_send_blocked=false",!UstsS2EncodeDashboardTelemetry(ts,wire));
 }
 // 2. Atomic Configure & unconfigured management-first behavior
 {
  UstsS2TradingEngine eng;
  auto bad_r=te_regime_cfg();bad_r.trend_efficiency_bps=bad_r.range_efficiency_bps;
  expect("invalid regime config fails atomically",!eng.Configure(feed_config(),adv_exec_cfg(),adv_strat_cfg(),bad_r,te_pm_cfg(),te_sizer_cfg()));
  auto bad_s=te_sizer_cfg();bad_s.max_risk_bps=1001;
  expect("invalid >10pct sizer config fails atomically",!eng.Configure(feed_config(),adv_exec_cfg(),adv_strat_cfg(),te_regime_cfg(),te_pm_cfg(),bad_s));
  FixtureAuthority a;UstsS2RecoveryOwner owner;ProofFixture pf;DailyFixture day;
  SafetyFixture safety;FeedSink sink;IndexedFixture quotes(sink);
  AdvExecSource es;AdvPendingSource ps;AdvEntrySource ents;UstsS2ExposureSnapshot expo;UstsS2InitExposureSnapshot(expo);
  UstsS2PmBatchInput pm=te_open_pos();UstsS2EngineMarketSnapshot mkt=te_mkt();UstsS2TradingEngineReport r;
  daily_seed(a,owner,pf,day);day.observation.observed_msc=3000;day.observation.equity_cents=10000;
  safety.e.equity_cents=10000;adv_set_safety_time(safety,3000);
  eng.Run(owner,safety,sink,a,day,quotes,es,ps,ents,pm,expo,mkt,0,0,0,"fixture-account","demo",4,3000,100,r);
  expect("unconfigured engine delivers management first and blocks entries",
   r.entered&&!r.configured&&r.entry_blocked&&r.live_send_blocked&&!r.overall_shutdown&&r.uncalibrated_baseline
   &&r.advisory.market.feed.management.management_delivered&&!r.position_mgmt_ran&&!r.proposal_ready);
  UstsS2OperatorCommand cmd;UstsS2InitOperatorCommand(cmd);cmd.command_id=1;cmd.kind=USTS_S2_CMD_SET_ADVISORY;
  expect("unconfigured command refused",eng.ApplyCommand(cmd)==USTS_S2_CMD_ERR_INVALID);
  expect("valid one-shot configure succeeds once",
   eng.Configure(feed_config(),adv_exec_cfg(),adv_strat_cfg(),te_regime_cfg(),te_pm_cfg(),te_sizer_cfg())
   &&!eng.Configure(feed_config(),adv_exec_cfg(),adv_strat_cfg(),te_regime_cfg(),te_pm_cfg(),te_sizer_cfg()));
 }
 // 3. End-to-end OFF management-first -> ADVISORY proposal_ready -> instrument disable -> DD throttle (no shutdown) -> ESTOP
 {
  TeHarness h;UstsS2TradingEngineReport r;
  // Starts in OFF mode: warming runs management + EA/manual/hedged position manager, skips strategy/sizing!
  h.warm_slot0(r);
  UstsS2AlertQueue aq;h.eng.InspectAlerts(aq);
  expect("OFF mode runs always-on manual+hedged position mgmt, alerts missing SL, skips entry",
   r.configured&&r.position_mgmt_ran&&r.positions.manual_count==1&&r.positions.missing_sl_count==1
   &&r.positions.decisions[0].action==USTS_S2_PM_ACTION_ATTACH_SL&&r.positions.decisions[1].action==USTS_S2_PM_ACTION_PARTIAL_AND_TRAIL
   &&!r.strategy_attempted&&!r.proposal_ready&&r.telemetry_valid&&UstsS2VerifyDashboardTelemetry(r.telemetry)
   &&aq.count>=1&&r.entry_blocked&&r.live_send_blocked&&!r.overall_shutdown);
  // Switch operator to ADVISORY -> full end-to-end regime + strategy + dynamic sizing proposal!
  UstsS2OperatorCommand cmd;UstsS2InitOperatorCommand(cmd);cmd.command_id=1;cmd.kind=USTS_S2_CMD_SET_ADVISORY;
  expect("switch to ADVISORY",h.eng.ApplyCommand(cmd)==USTS_S2_CMD_OK);
  h.step_slot0(r);
  expect("ADVISORY mode produces full sized uncalibrated proposal with live send blocked",
   r.regime_attempted&&r.regime.valid&&r.regime.regime==USTS_S2_REGIME_TREND
   &&r.strategy_attempted&&r.strategy.has_candidate&&r.strategy.selected.strategy==USTS_S2_STRAT_BREAKOUT
   &&r.sizing_attempted&&r.sizing.approved&&r.sizing.volume_units>0
   &&r.proposal_ready&&r.entry_blocked&&r.live_send_blocked&&!r.overall_shutdown&&r.uncalibrated_baseline
   &&r.telemetry_valid&&UstsS2VerifyDashboardTelemetry(r.telemetry));
  long base_vol=r.sizing.volume_units;
  // Disable instrument 0 -> skips strategy/sizing while still managing open positions!
  cmd.command_id=2;cmd.kind=USTS_S2_CMD_SET_INSTRUMENT;cmd.arg_int=0;cmd.arg_bool=false;
  expect("disable instrument 0",h.eng.ApplyCommand(cmd)==USTS_S2_CMD_OK);
  h.step_slot0(r);
  expect("disabled instrument skips entry proposal while still managing positions",
   r.position_mgmt_ran&&!r.strategy_attempted&&!r.proposal_ready);
  // Re-enable instrument 0 & simulate 20% cumulative equity drawdown -> throttles size, NEVER shuts down!
  cmd.command_id=3;cmd.arg_bool=true;
  expect("re-enable instrument 0",h.eng.ApplyCommand(cmd)==USTS_S2_CMD_OK);
  h.mkt.equity_cents=80000;h.mkt.free_margin_cents=80000;
  h.step_slot0(r);
  expect("20pct cumulative drawdown throttles dynamic lot size with overall_shutdown=false",
   r.overall_dd.drawdown_bps==2000&&r.overall_dd.throttle_active&&!r.overall_dd.overall_shutdown
   &&!r.overall_shutdown&&r.sizing_attempted&&r.sizing.approved&&r.sizing.volume_units<base_vol);
  // Operator EMERGENCY_STOP forces EMERGENCY_EXIT on open tickets and blocks entry!
  cmd.command_id=4;cmd.kind=USTS_S2_CMD_EMERGENCY_STOP;
  expect("operator estop accepted",h.eng.ApplyCommand(cmd)==USTS_S2_CMD_OK);
  h.step_slot0(r);
  expect("operator estop injects emergency exit on positions and blocks entry",
   r.positions.emergency_count==2&&!r.strategy_attempted&&!r.proposal_ready&&r.telemetry_valid);
 }
 // 4. Strategy health lockstep pause/resume + same-thread reentrancy guard
 {
  TeHarness h;UstsS2TradingEngineReport r;
  UstsS2OperatorCommand cmd;UstsS2InitOperatorCommand(cmd);cmd.command_id=1;cmd.kind=USTS_S2_CMD_SET_ADVISORY;
  h.eng.ApplyCommand(cmd);
  h.warm_slot0(r);
  // Pause strategy 0 on (0,0,TREND=0) via 2 consecutive losses -> blocks proposal!
  UstsS2StrategyBucketReport sr;UstsS2StrategyOutcome so;UstsS2InitStrategyOutcome(so);
  so.strategy=0;so.instrument=0;so.regime=0;so.verified=true;so.counted_as_loss=true;so.pnl_cents=-50;
  so.outcome_id=1;so.observed_msc=h.cur_t;h.eng.RecordStrategyOutcome(so,sr);
  so.outcome_id=2;so.observed_msc=h.cur_t+1;h.eng.RecordStrategyOutcome(so,sr);
  expect("2 losses pause strategy 0 bucket",sr.paused);
  h.step_slot0(r);
  expect("paused strategy blocks advisory & proposal",!r.proposal_ready&&!r.advisory.advisory_ready);
  // Same-thread reentrancy test while paused (so nested ResumeStrategyBucket would succeed if unguarded!)
  ReentrantTeExec re(h.eng,h.owner,h.safety,h.sink,h.a,h.day,h.quotes,h.ps,h.ents,h.pm,h.expo,h.mkt);
  UstsS2TradingEngineReport other;h.advance_others(other);
  long msc0=h.cur_t+1000;fill_step(h.quotes.batches[0],h.seq0,5,msc0,1000);
  h.cur_t=msc0+4000;h.seq0+=5;h.es.s[0].sequence++;re.s[0].sequence=h.es.s[0].sequence;re.s[0].observed_msc=h.cur_t;
  h.day.observation.observed_msc=h.cur_t;adv_set_safety_time(h.safety,h.cur_t);
  h.ents.c.observed_msc=h.cur_t;h.ents.c.quote_msc=h.cur_t;
  h.mkt.bid_ticks=1000+h.seq0-1;h.mkt.ask_ticks=h.mkt.bid_ticks+2;
  h.eng.Run(h.owner,h.safety,h.sink,h.a,h.day,h.quotes,re,h.ps,h.ents,h.pm,h.expo,h.mkt,0,0,0,"fixture-account","demo",4,h.cur_t,100,r);
  expect("reentrant Run/ApplyCommand/RecordOutcome/Resume blocked",
   re.ran&&!re.nested.entered&&re.nested_cmd==USTS_S2_CMD_ERR_INVALID&&re.nested_rec==1&&!re.nested_res);
  // Resume strategy bucket restores proposal!
  expect("resume restores strategy eligibility",h.eng.ResumeStrategyBucket(0,0,0,1,sr)&&!sr.paused);
  h.step_slot0(r);
  expect("resumed strategy produces proposal_ready again",r.proposal_ready&&r.entry_blocked&&r.live_send_blocked);
 }
 std::cout<<"TRADING_ENGINE "<<checked<<" checked; "<<failed<<" failed\n";
 return failed==0?0:1;
}
