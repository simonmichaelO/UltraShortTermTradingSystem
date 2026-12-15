void adv_set_safety_time(SafetyFixture &s,long t){
 s.e.protection.observed_msc=t;
 for(int i=0;i<s.e.protection.count;i++){
  s.e.protection.positions[i].position_msc=t;
  s.e.protection.positions[i].quote_msc=t;
  s.e.protection.positions[i].candidate_msc=t;
 }
 s.bind();
}
UstsS2ExecutionConfig adv_exec_cfg(){
 UstsS2ExecutionConfig c;
 for(int i=0;i<10;i++){
  auto &l=c.limits[i];
  l.max_spread_ticks=8;l.max_entry_slippage_ticks=3;l.max_exit_slippage_ticks=5;
  l.max_partial_slippage_ticks=4;l.max_latency_msc=200;
  l.max_consecutive_rejects=1;l.max_consecutive_requotes=2;
  l.max_consecutive_mod_fails=1;l.recovery_clean_required=2;
 }
 return c;
}
UstsS2StrategyPolicySet adv_strat_cfg(){
 UstsS2StrategyPolicySet s;
 for(int i=0;i<USTS_S2_STRAT_MAX;i++){
  auto &p=s.policies[i];UstsS2InitStrategyPolicy(p);
  p.max_consecutive_losses=(i==0?2:4);p.window_size=6;p.max_window_losses=5;p.max_window_drawdown_cents=500;
 }
 return s;
}
class AdvExecSource : public UstsS2ExecutionSampleSource {
public:
 UstsS2ExecutionSample s[10];
 int calls=0,fail_at=0,mutate_second=0;
 AdvExecSource(){
  for(int i=0;i<10;i++){
   UstsS2InitExecSample(s[i]);s[i].sequence=0;s[i].observed_msc=1000;
   s[i].connected=true;s[i].spread_ticks=2;s[i].latency_msc=30;
  }
 }
 virtual bool Observe(const int inst,UstsS2ExecutionSample &out){
  calls++;if(calls==fail_at||inst<0||inst>=10)return false;
  out=s[inst];
  if(mutate_second&&calls%2==0) out.spread_ticks++;
  return true;
 }
};
class AdvPendingSource : public UstsS2PendingViewSource {
public:
 UstsS2PendingReassessmentInput batch;
 int calls=0,fail_at=0,mutate_second=0;
 AdvPendingSource(){
  UstsS2InitPendingInput(batch);batch.count=1;
  auto &v=batch.orders[0];v.order_id=501;v.instrument=0;v.direction=1;
  v.created_msc=1000;v.expiry_msc=9999999;v.setup_valid=true;v.structure_direction=1;
  v.spread_ticks=2;v.max_spread_ticks=8;
 }
 virtual bool Observe(UstsS2PendingReassessmentInput &out){
  calls++;if(calls==fail_at)return false;
  out=batch;
  if(mutate_second&&calls%2==0&&out.count>0) out.orders[0].spread_ticks++;
  return true;
 }
};
class AdvEntrySource : public UstsS2EntryContextSource {
public:
 UstsS2EntryContext c;
 int calls=0;
 AdvEntrySource(){
  UstsS2InitEntryContext(c);
  c.valid=true;c.account_scope="fixture-account";c.environment="demo";c.config_version=4;
  c.instrument=0;c.symbol="EURUSD.fixture";c.observed_msc=1000;c.quote_msc=1000;
  c.session_mode=USTS_S2_SESSION_OPEN;c.session_verified=true;
  c.session_start_msc=1;c.session_end_msc=9999999;
  c.calendar_verified=true;c.calendar_blackout=false;
  c.reliability_ok=true;c.consecutive_rejects=0;c.max_rejects=2;
  c.latency_msc=25;c.max_latency_msc=250;c.slippage_ticks=1;c.max_slippage_ticks=5;
  c.spread_ticks=2;c.max_spread_ticks=8;c.stop_distance_ticks=20;c.min_stop_ticks=10;
  c.min_lot_e6=10000;c.step_lot_e6=10000;c.max_lot_e6=500000;
  c.requested_lot_e6=20000;c.valuation_lot_e6=20000;
  c.equity_cents=10000;c.stop_loss_cents=500;c.spread_cents=10;c.slippage_cents=5;c.fees_cents=5;
  c.expected_gross_cents=120;c.candidate_margin_cents=1000;c.margin_stress_cents=100;
  c.candidate_slots=1;
 }
 virtual bool Observe(UstsS2EntryContext &out){calls++;out=c;return true;}
};
class ReentrantAdvExec : public AdvExecSource {
 UstsS2AdvisoryCycle &cyc;UstsS2RecoveryOwner &owner;SafetyFixture &safety;FeedSink &sink;
 FixtureAuthority &auth;DailyFixture &day;IndexedFixture &quotes;AdvPendingSource &pend;AdvEntrySource &ent;
public:
 bool ran=false;
 UstsS2AdvisoryCycleReport nested;
 UstsS2StrategyBucketReport nested_rec,nested_res;
 int rec_status=0;bool res_ok=true;
 ReentrantAdvExec(UstsS2AdvisoryCycle &c,UstsS2RecoveryOwner &o,SafetyFixture &s,FeedSink &sk,
                  FixtureAuthority &a,DailyFixture &d,IndexedFixture &q,AdvPendingSource &p,AdvEntrySource &e)
  :cyc(c),owner(o),safety(s),sink(sk),auth(a),day(d),quotes(q),pend(p),ent(e){}
 virtual bool Observe(const int inst,UstsS2ExecutionSample &out){
  bool ok=AdvExecSource::Observe(inst,out);
  if(!ran){
   ran=true;
   cyc.Run(owner,safety,sink,auth,day,quotes,*this,pend,ent,0,0,1,"fixture-account","demo",4,out.observed_msc,100,nested);
   UstsS2StrategyOutcome so;UstsS2InitStrategyOutcome(so);so.outcome_id=3;so.observed_msc=out.observed_msc;
   so.strategy=0;so.instrument=0;so.regime=1;so.verified=true;so.pnl_cents=-10;
   rec_status=cyc.RecordStrategyOutcome(so,nested_rec);
   res_ok=cyc.ResumeStrategyBucket(0,0,1,1,nested_res);
  }
  return ok;
 }
};
void fill_step(UstsS2IngressBatch &b,long start_seq,int count,long start_msc,long step_msc){
 b.before=start_seq-1;b.after=start_seq+count-1;b.count=count;
 for(int i=0;i<count;i++){
  long seq=start_seq+i;b.rows[i].sequence=seq;b.rows[i].msc=start_msc+(long)i*step_msc;
  b.rows[i].bid=1000+seq;b.rows[i].ask=b.rows[i].bid+2;
 }
}
struct AdvHarness {
 FixtureAuthority a;UstsS2RecoveryOwner owner;ProofFixture pf;DailyFixture day;
 SafetyFixture safety;FeedSink sink;IndexedFixture quotes;
 UstsS2AdvisoryCycle cyc;AdvExecSource es;AdvPendingSource ps;AdvEntrySource ents;
 long seq0=1,msc0=10000,cur_t=10000;
 AdvHarness():quotes(sink){
  daily_seed(a,owner,pf,day);
  cyc.Configure(feed_config(),adv_exec_cfg(),adv_strat_cfg());
  for(int i=1;i<10;i++){quotes.batches[i].before=0;quotes.batches[i].after=0;quotes.batches[i].count=0;}
 }
 void step_slot0_1s(int strat,int reg,long spread_exec,UstsS2AdvisoryCycleReport &r){
  msc0=cur_t+1000;
  fill_step(quotes.batches[0],seq0,5,msc0,1000);
  cur_t=msc0+4000;seq0+=5;msc0=cur_t+1000;
  es.s[0].sequence++;es.s[0].observed_msc=cur_t;es.s[0].spread_ticks=spread_exec;
  day.observation.observed_msc=cur_t;day.observation.equity_cents=10000;
  safety.e.equity_cents=10000;adv_set_safety_time(safety,cur_t);
  ents.c.observed_msc=cur_t;ents.c.quote_msc=cur_t;
  cyc.Run(owner,safety,sink,a,day,quotes,es,ps,ents,0,strat,reg,"fixture-account","demo",4,cur_t,100,r);
 }
 void advance_others(UstsS2AdvisoryCycleReport &last_other){
  for(int slot=1;slot<10;slot++){
   quotes.batches[slot].count=0;cur_t+=1;es.s[slot].sequence++;es.s[slot].observed_msc=cur_t;
   day.observation.observed_msc=cur_t;day.observation.equity_cents=10000;
   safety.e.equity_cents=10000;adv_set_safety_time(safety,cur_t);
   cyc.Run(owner,safety,sink,a,day,quotes,es,ps,ents,0,0,1,"fixture-account","demo",4,cur_t,100,last_other);
  }
 }
 void warm_to_ready(UstsS2AdvisoryCycleReport &r,bool &saw_warming_block,bool &saw_non_selected_skip){
  UstsS2AdvisoryCycleReport other;
  // Batch 1 (call 1): 45 10s quotes (10s ints 1..45) + 5 1s quotes -> 1s fresh & gate fits, yet M5 < 2 bars!
  auto &b0=quotes.batches[0];
  b0.before=seq0-1;b0.after=seq0+49;b0.count=50;
  for(int i=0;i<45;i++){long s=seq0+i;b0.rows[i].sequence=s;b0.rows[i].msc=10000+(long)i*10000;b0.rows[i].bid=1000+s;b0.rows[i].ask=b0.rows[i].bid+2;}
  for(int i=0;i<5;i++){long s=seq0+45+i;b0.rows[45+i].sequence=s;b0.rows[45+i].msc=450000+(long)(i+1)*1000;b0.rows[45+i].bid=1000+s;b0.rows[45+i].ask=b0.rows[45+i].bid+2;}
  cur_t=455000;seq0+=50;
  es.s[0].sequence++;es.s[0].observed_msc=cur_t;
  day.observation.observed_msc=cur_t;day.observation.equity_cents=10000;
  safety.e.equity_cents=10000;adv_set_safety_time(safety,cur_t);
  ents.c.observed_msc=cur_t;ents.c.quote_msc=cur_t;
  cyc.Run(owner,safety,sink,a,day,quotes,es,ps,ents,0,0,1,"fixture-account","demo",4,cur_t,100,r);
  if(r.gate.advisory_fits_caps&&!r.multiframe.lower_known&&!r.advisory_ready) saw_warming_block=true;
  advance_others(other); // calls 2..10
  if(!other.gate_attempted&&!other.strategy_checked&&!other.advisory_ready) saw_non_selected_skip=true;
  // Batch 2 (call 11): 55 10s quotes (460000..1000000 -> completes M5 bar 2!) + 5 1s quotes -> 1s fresh + lower_known=true!
  b0.before=seq0-1;b0.after=seq0+59;b0.count=60;
  for(int i=0;i<55;i++){long s=seq0+i;b0.rows[i].sequence=s;b0.rows[i].msc=460000+(long)i*10000;b0.rows[i].bid=1000+s;b0.rows[i].ask=b0.rows[i].bid+2;}
  for(int i=0;i<5;i++){long s=seq0+55+i;b0.rows[55+i].sequence=s;b0.rows[55+i].msc=1000000+(long)(i+1)*1000;b0.rows[55+i].bid=1000+s;b0.rows[55+i].ask=b0.rows[55+i].bid+2;}
  cur_t=1005000;seq0+=60;
  es.s[0].sequence++;es.s[0].observed_msc=cur_t;
  day.observation.observed_msc=cur_t;adv_set_safety_time(safety,cur_t);
  ents.c.observed_msc=cur_t;ents.c.quote_msc=cur_t;
  cyc.Run(owner,safety,sink,a,day,quotes,es,ps,ents,0,0,1,"fixture-account","demo",4,cur_t,100,r);
 }
};
int main(){
 // 1. Atomic one-shot Configure & unconfigured management-first behavior.
 {
  UstsS2AdvisoryCycle cyc;
  auto fcfg=feed_config();auto ecfg=adv_exec_cfg();auto scfg=adv_strat_cfg();
  auto bad_e=ecfg;bad_e.limits[5].max_latency_msc=0;
  expect("invalid exec config fails atomically",!cyc.Configure(fcfg,bad_e,scfg));
  auto bad_s=scfg;bad_s.policies[2].max_window_losses=99;
  expect("invalid strategy config fails atomically without half-configuring feeds",!cyc.Configure(fcfg,ecfg,bad_s));
  FixtureAuthority a;UstsS2RecoveryOwner owner;ProofFixture pf;DailyFixture day;
  SafetyFixture safety;FeedSink sink;IndexedFixture quotes(sink);
  AdvExecSource es;AdvPendingSource ps;AdvEntrySource ents;UstsS2AdvisoryCycleReport r;
  daily_seed(a,owner,pf,day);day.observation.observed_msc=3000;day.observation.equity_cents=10000;
  safety.e.equity_cents=10000;adv_set_safety_time(safety,3000);
  cyc.Run(owner,safety,sink,a,day,quotes,es,ps,ents,0,0,1,"fixture-account","demo",4,3000,100,r);
  expect("unconfigured cycle still delivers management first and blocks entry",r.entered&&r.entry_blocked&&r.live_send_blocked&&!r.advisory_ready&&r.market.feed.management.management_delivered&&sink.calls==1&&es.calls==0&&ps.calls==0&&ents.calls==0);
  UstsS2StrategyBucketReport sr;UstsS2StrategyOutcome so;UstsS2InitStrategyOutcome(so);
  expect("unconfigured outcome/resume refused",cyc.RecordStrategyOutcome(so,sr)==1&&!cyc.ResumeStrategyBucket(0,0,0,1,sr));
  expect("valid atomic one-shot configure succeeds once",cyc.Configure(fcfg,ecfg,scfg)&&!cyc.Configure(fcfg,ecfg,scfg));
 }
 // 2A. Warm-up -> clean advisory_ready -> broker suspension & 2/2 clean recovery (41 total owner calls).
 {
  AdvHarness h;UstsS2AdvisoryCycleReport r,other;
  bool saw_warming_block=false,saw_non_selected_skip=false;
  h.warm_to_ready(r,saw_warming_block,saw_non_selected_skip);
  expect("warming M1/M3/M5 blocks advisory_ready even when risk gate fits",saw_warming_block);
  expect("non-selected slots run management/exec/pending but skip strategy/entry gate",saw_non_selected_skip);
  expect("clean end-to-end advisory_ready with optional H1 unknown and no-send preserved",
   r.entered&&r.entry_blocked&&r.live_send_blocked&&r.advisory_ready
   &&r.mf_attempted&&r.multiframe.lower_known&&!r.multiframe.h1_known
   &&r.exec_attempted&&r.exec.reliability_ok&&!r.exec.suspended
   &&r.pending_reassessed&&r.pending.retain_count==1&&!r.pending.emergency_assess
   &&r.strategy_checked&&r.strategy.eligible
   &&r.gate_attempted&&r.gate.advisory_fits_caps&&r.gate.veto_mask==0);
  h.advance_others(other);h.step_slot0_1s(0,1,9,r); // spread 9 > max 8
  expect("broker suspension vetoes advisory_ready and advises pending cancel",
   !r.advisory_ready&&r.exec.suspended&&r.pending_reassessed&&r.pending.cancel_count==1&&(r.pending.rows[0].reason_mask&USTS_S2_PEND_REASON_RELIABILITY)&&r.entry_blocked&&r.live_send_blocked);
  h.advance_others(other);h.step_slot0_1s(0,1,2,r); // clean 1/2
  expect("partial recovery 1/2 remains suspended",!r.advisory_ready&&r.exec.suspended);
  h.advance_others(other);h.step_slot0_1s(0,1,2,r); // clean 2/2
  expect("2/2 clean execution restores advisory_ready and pending retain",r.advisory_ready&&r.exec.reliability_ok&&r.pending.retain_count==1);
 }
 // 2B. Strategy pause, cross-strategy isolation, and explicit monotone resume (41 total owner calls).
 {
  AdvHarness h;UstsS2AdvisoryCycleReport r,other;bool w=false,sk=false;
  h.warm_to_ready(r,w,sk);
  UstsS2StrategyBucketReport sr;UstsS2StrategyOutcome so;UstsS2InitStrategyOutcome(so);
  so.strategy=0;so.instrument=0;so.regime=1;so.verified=true;so.pnl_cents=-50;
  so.outcome_id=1;so.observed_msc=h.cur_t;h.cyc.RecordStrategyOutcome(so,sr);
  so.outcome_id=2;so.observed_msc=h.cur_t+1;h.cyc.RecordStrategyOutcome(so,sr);
  expect("strategy 0 paused after 2 losses",sr.paused);
  h.advance_others(other);h.step_slot0_1s(0,1,2,r);
  expect("paused strategy 0 blocks advisory_ready even when risk gate fits",r.gate.advisory_fits_caps&&r.strategy.paused&&!r.advisory_ready);
  h.advance_others(other);h.step_slot0_1s(1,1,2,r);
  expect("healthy strategy 1 remains advisory_ready on same slot/regime",r.advisory_ready&&r.strategy.eligible);
  expect("explicit resume restores strategy 0",h.cyc.ResumeStrategyBucket(0,0,1,42,sr)&&sr.eligible);
  h.advance_others(other);h.step_slot0_1s(0,1,2,r);
  expect("resumed strategy 0 returns advisory_ready",r.advisory_ready);
 }
 // 2C. Invalid pending order, entry risk gate veto, and exec/pending second-read races (51 total owner calls).
 {
  AdvHarness h;UstsS2AdvisoryCycleReport r,other;bool w=false,sk=false;
  h.warm_to_ready(r,w,sk);
  h.ps.batch.orders[0].order_id=0;
  h.advance_others(other);h.step_slot0_1s(0,1,2,r);
  expect("invalid pending order blocks advisory_ready",!r.advisory_ready&&r.pending.emergency_assess&&r.pending.invalid_count==1);
  h.ps.batch.orders[0].order_id=501;
  h.ents.c.calendar_blackout=true;
  h.advance_others(other);h.step_slot0_1s(0,1,2,r);
  expect("entry risk gate veto blocks advisory_ready",!r.advisory_ready&&!r.gate.advisory_fits_caps&&(r.gate.veto_mask&USTS_S2_GATE_VETO_CALENDAR));
  h.ents.c.calendar_blackout=false;
  h.es.mutate_second=1;h.es.calls=0;
  h.advance_others(other);h.step_slot0_1s(0,1,2,r);
  expect("exec source second-read race caught and blocks advisory_ready",!r.advisory_ready&&r.exec_source_changed&&!r.exec_attempted);
  h.es.mutate_second=0;h.ps.mutate_second=1;h.ps.calls=0;
  h.advance_others(other);h.step_slot0_1s(0,1,2,r);
  expect("pending source second-read race caught and blocks advisory_ready",!r.advisory_ready&&r.pending_source_changed&&!r.pending_reassessed);
 }
 // 2D. Read-only diagnostics and same-thread reentrancy refusal (21 total owner calls).
 {
  AdvHarness h;UstsS2AdvisoryCycleReport r,other;bool w=false,sk=false;
  h.warm_to_ready(r,w,sk);
  UstsS2FeedStatus fs;UstsS2FeatureState fst;UstsS2MfReport mfr;UstsS2ExecutionReport exr;UstsS2StrategyBucketReport sr;
  expect("all read-only diagnostics succeed",h.cyc.FeedStatus(0,fs)&&h.cyc.FeatureState(0,fst)&&h.cyc.MultiFrameInspect(0,mfr)&&mfr.lower_known&&!mfr.fresh&&h.cyc.ExecutionInspect(0,exr)&&h.cyc.StrategyInspect(0,0,1,sr)&&sr.eligible);
  // Pause bucket (0,0,1) so nested ResumeStrategyBucket inside Run is genuinely guarded by m_running!
  {UstsS2StrategyOutcome so;UstsS2InitStrategyOutcome(so);so.strategy=0;so.instrument=0;so.regime=1;so.verified=true;so.pnl_cents=-50;
   so.outcome_id=1;so.observed_msc=h.cur_t;h.cyc.RecordStrategyOutcome(so,sr);
   so.outcome_id=2;so.observed_msc=h.cur_t+1;h.cyc.RecordStrategyOutcome(so,sr);}
  h.advance_others(other);
  ReentrantAdvExec re(h.cyc,h.owner,h.safety,h.sink,h.a,h.day,h.quotes,h.ps,h.ents);
  h.msc0=h.cur_t+1000;fill_step(h.quotes.batches[0],h.seq0,5,h.msc0,1000);
  h.cur_t=h.msc0+4000;h.seq0+=5;
  re.s[0].sequence=h.es.s[0].sequence+1;re.s[0].observed_msc=h.cur_t;
  h.day.observation.observed_msc=h.cur_t;adv_set_safety_time(h.safety,h.cur_t);
  h.ents.c.observed_msc=h.cur_t;h.ents.c.quote_msc=h.cur_t;
  int sink_before=h.sink.calls;
  h.cyc.Run(h.owner,h.safety,h.sink,h.a,h.day,h.quotes,re,h.ps,h.ents,0,0,1,"fixture-account","demo",4,h.cur_t,100,r);
  expect("reentrant nested Run/RecordOutcome/Resume refused cleanly",
   r.entered&&re.ran&&h.sink.calls==sink_before+1&&!re.nested.entered&&!re.nested.advisory_ready
   &&re.nested.entry_blocked&&re.nested.live_send_blocked&&re.rec_status==1&&!re.res_ok);
 }
 // 3. Default-refusing base sources refuse cleanly.
 {
  UstsS2ExecutionSampleSource base_es;UstsS2PendingViewSource base_ps;
  UstsS2ExecutionSample es;UstsS2PendingReassessmentInput pi;
  expect("default base exec and pending sources refuse",!base_es.Observe(0,es)&&!base_ps.Observe(pi));
 }
 Print("ADVISORY_CYCLE ",checked," checked; ",failed," failed");
 return failed?1:0;
}
