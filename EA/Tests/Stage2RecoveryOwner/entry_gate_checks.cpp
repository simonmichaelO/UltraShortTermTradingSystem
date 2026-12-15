void set_safety_time(SafetyFixture &s,long t){
 s.e.protection.observed_msc=t;
 for(int i=0;i<s.e.protection.count;i++){
  s.e.protection.positions[i].position_msc=t;
  s.e.protection.positions[i].quote_msc=t;
  s.e.protection.positions[i].candidate_msc=t;
 }
 s.bind();
}
void fill_feed_rows(UstsS2IngressBatch &b,long start_seq,int count,long start_msc){
 b.before=start_seq-1;b.after=start_seq+count-1;b.count=count;
 for(int i=0;i<count;i++){
  long seq=start_seq+i;
  b.rows[i].sequence=seq;b.rows[i].msc=start_msc+i*1000;
  b.rows[i].bid=100+i*10;b.rows[i].ask=b.rows[i].bid+2;
 }
}
class EntryContextFixture : public UstsS2EntryContextSource {
public:
 UstsS2EntryContext c;
 int calls=0,fail_at=0,change=0;
 EntryContextFixture(int idx=0,const string sym="EURUSD.fixture",long now=5000,long eq=10000){
  UstsS2InitEntryContext(c);
  c.valid=true;c.account_scope="fixture-account";c.environment="demo";c.config_version=4;
  c.instrument=idx;c.symbol=sym;c.observed_msc=now;c.quote_msc=now;
  c.session_mode=USTS_S2_SESSION_OPEN;c.session_verified=true;
  c.session_start_msc=1000;c.session_end_msc=100000;
  c.calendar_verified=true;c.calendar_blackout=false;
  c.reliability_ok=true;c.consecutive_rejects=0;c.max_rejects=2;
  c.latency_msc=25;c.max_latency_msc=250;c.slippage_ticks=1;c.max_slippage_ticks=5;
  c.spread_ticks=2;c.max_spread_ticks=8;c.stop_distance_ticks=20;c.min_stop_ticks=10;
  c.min_lot_e6=10000;c.step_lot_e6=10000;c.max_lot_e6=500000;
  c.requested_lot_e6=25000;c.valuation_lot_e6=20000;
  c.equity_cents=eq;c.stop_loss_cents=500;c.spread_cents=10;c.slippage_cents=5;c.fees_cents=5;
  c.expected_gross_cents=120;c.candidate_margin_cents=1000;c.margin_stress_cents=100;
  c.candidate_slots=1;
 }
 virtual bool Observe(UstsS2EntryContext &out){
  calls++;out=c;
  if(calls==fail_at)return false;
  if(calls==2){
   switch(change){
    case 1:out.valid=false;break;case 2:out.account_scope+="x";break;case 3:out.environment="paper";break;
    case 4:out.config_version++;break;case 5:out.instrument++;break;case 6:out.symbol+="x";break;
    case 7:out.observed_msc--;break;case 8:out.quote_msc--;break;case 9:out.session_mode=2;break;
    case 10:out.session_verified=false;break;case 11:out.session_start_msc++;break;case 12:out.session_end_msc--;break;
    case 13:out.calendar_verified=false;break;case 14:out.calendar_blackout=true;break;
    case 15:out.reliability_ok=false;break;case 16:out.consecutive_rejects++;break;case 17:out.max_rejects++;break;
    case 18:out.latency_msc++;break;case 19:out.max_latency_msc++;break;case 20:out.slippage_ticks++;break;
    case 21:out.max_slippage_ticks++;break;case 22:out.spread_ticks++;break;case 23:out.max_spread_ticks++;break;
    case 24:out.stop_distance_ticks++;break;case 25:out.min_stop_ticks++;break;case 26:out.min_lot_e6+=10000;break;
    case 27:out.step_lot_e6+=10000;break;case 28:out.max_lot_e6+=10000;break;case 29:out.requested_lot_e6++;break;
    case 30:out.valuation_lot_e6+=10000;break;case 31:out.equity_cents++;break;case 32:out.stop_loss_cents++;break;
    case 33:out.spread_cents++;break;case 34:out.slippage_cents++;break;case 35:out.fees_cents++;break;
    case 36:out.expected_gross_cents++;break;case 37:out.candidate_margin_cents++;break;
    case 38:out.margin_stress_cents++;break;case 39:out.candidate_slots++;break;
   }
  }
  return true;
 }
};
class ReentrantEntrySource : public EntryContextFixture {
 UstsS2EntryGateCycle &cycle;UstsS2RecoveryOwner &owner;SafetyFixture &safety;FeedSink &sink;
 FixtureAuthority &authority;DailyFixture &daily;IndexedFixture &quotes;
public:
 bool nested_once=false;
 UstsS2EntryGateCycleReport nested;
 ReentrantEntrySource(UstsS2EntryGateCycle &c,UstsS2RecoveryOwner &o,SafetyFixture &s,FeedSink &sk,
                      FixtureAuthority &a,DailyFixture &d,IndexedFixture &q)
   :EntryContextFixture(0,"EURUSD.fixture",5000,10000),cycle(c),owner(o),safety(s),sink(sk),authority(a),daily(d),quotes(q){}
 virtual bool Observe(UstsS2EntryContext &out){
  bool ok=EntryContextFixture::Observe(out);
  if(!nested_once){
   nested_once=true;
   cycle.Run(owner,safety,sink,authority,daily,quotes,*this,0,"fixture-account","demo",4,5000,100,nested);
  }
  return ok;
 }
};
void prepare_clean_cycle(FixtureAuthority &a,UstsS2RecoveryOwner &owner,ProofFixture &pf,DailyFixture &day,
                         SafetyFixture &safety,FeedSink &sink,IndexedFixture &quotes,UstsS2EntryGateCycle &cycle,
                         long now=5000,long equity=10000){
 daily_seed(a,owner,pf,day);
 day.observation.observed_msc=now;day.observation.equity_cents=equity;
 safety.e.equity_cents=equity;set_safety_time(safety,now);
 auto cfg=feed_config();
 if(!cycle.Configure(cfg)){Print("FAILED gate cycle configure");std::exit(1);}
 for(int i=0;i<10;i++) fill_feed_rows(quotes.batches[i],1,5,now-4000);
}
int main(){
 // 1. Clean end-to-end cycle with real durable owner, management, daily, audit, feed, features and gate.
 {
  FixtureAuthority a;UstsS2RecoveryOwner owner;ProofFixture pf;DailyFixture day;
  SafetyFixture safety;FeedSink sink;IndexedFixture quotes(sink);UstsS2EntryGateCycle cycle;
  prepare_clean_cycle(a,owner,pf,day,safety,sink,quotes,cycle,5000,10000);
  EntryContextFixture entry(0,"EURUSD.fixture",5000,10000);
  UstsS2EntryGateCycleReport r;
  cycle.Run(owner,safety,sink,a,day,quotes,entry,0,"fixture-account","demo",4,5000,100,r);
  expect("clean end-to-end advisory fit preserves no-send",r.entered&&r.entry_blocked&&r.live_send_blocked&&r.gate_attempted&&r.gate.evaluated&&r.gate.entry_blocked&&r.gate.live_send_blocked&&r.gate.advisory_fits_caps&&r.gate.veto_mask==0&&r.gate.primary_veto==0&&!r.gate.source_changed);
  expect("clean cycle exact floored lot and projections",r.gate.instrument==0&&r.gate.floored_lot_e6==20000&&r.gate.candidate_risk_cents==520&&r.gate.projected_aggregate_risk_cents==1023&&r.gate.projected_margin_cents==3150&&r.gate.projected_slots==3&&r.gate.individual_cap_cents==1000&&r.gate.aggregate_cap_cents==4000&&r.gate.margin_cap_cents==7000&&entry.calls==2);
  expect("one-shot configure and read-only diagnostics",!cycle.Configure(feed_config()));
  UstsS2FeedStatus fs;UstsS2FeatureState fstate;
  expect("wrapper diagnostics read feed and feature state",cycle.FeedStatus(0,fs)&&fs.valid&&!fs.fault&&fs.cursor==5&&cycle.FeatureState(0,fstate)&&fstate.valid&&!fstate.fault&&fstate.cursor==5&&fstate.counts[0]==3);
 }
 // 2. Ten-instrument monitoring with exactly one selected entry instrument.
 {
  FixtureAuthority a;UstsS2RecoveryOwner owner;ProofFixture pf;DailyFixture day;
  SafetyFixture safety;FeedSink sink;IndexedFixture quotes(sink);UstsS2EntryGateCycle cycle;
  prepare_clean_cycle(a,owner,pf,day,safety,sink,quotes,cycle,5000,10000);
  auto cfg=feed_config();
  EntryContextFixture entry(3,cfg.symbols[3],5000,10000);
  int gate_runs=0;
  for(int slot=0;slot<10;slot++){
   long t=5000+slot*10;day.observation.observed_msc=t;set_safety_time(safety,t);
   entry.c.observed_msc=t;entry.c.quote_msc=t;safety.calls=0;day.calls=0;
   UstsS2EntryGateCycleReport r;
   cycle.Run(owner,safety,sink,a,day,quotes,entry,3,"fixture-account","demo",4,t,100,r);
   expect("management runs on every monitored slot",r.entered&&r.entry_blocked&&r.live_send_blocked&&r.market.feed.management.management_delivered&&r.market.feed.instrument==slot&&quotes.ordered);
   if(slot==3){gate_runs++;expect("selected slot evaluates entry gate",r.gate_attempted&&r.gate.advisory_fits_caps&&r.gate.instrument==3);}
   else expect("non-selected slots skip entry gate",!r.gate_attempted&&!r.gate.evaluated&&!r.gate.advisory_fits_caps);
  }
  expect("entry source read only on selected slot",gate_runs==1&&entry.calls==2);
  // With selected_instrument = -1, zero gate evaluations across a tick.
  long t=5200;day.observation.observed_msc=t;set_safety_time(safety,t);UstsS2EntryGateCycleReport r;
  cycle.Run(owner,safety,sink,a,day,quotes,entry,-1,"fixture-account","demo",4,t,100,r);
  expect("no selected instrument skips gate while managing",r.entered&&r.market.feed.management.management_delivered&&!r.gate_attempted&&entry.calls==2);
 }
 // 3. Exact $10.00 equity and fractional-cent ($10.09) risk/margin/slot boundary matrix + real drawdown test.
 {
  FixtureAuthority a;UstsS2RecoveryOwner owner;ProofFixture pf;DailyFixture day;
  SafetyFixture safety;FeedSink sink;IndexedFixture quotes(sink);UstsS2EntryGateCycle cycle;
  prepare_clean_cycle(a,owner,pf,day,safety,sink,quotes,cycle,5000,10000);
  UstsS2EntryGateCycleReport base;
  EntryContextFixture clean(0,"EURUSD.fixture",5000,10000);
  cycle.Run(owner,safety,sink,a,day,quotes,clean,0,"fixture-account","demo",4,5000,100,base);
  UstsS2FeedStatus fs;UstsS2FeatureState fst;UstsS2LifecycleSnapshot ret;
  cycle.FeedStatus(0,fs);cycle.FeatureState(0,fst);owner.Read(a,ret);
  // Synthetic $10.00 equity boundary base (derived from clean committed market/owner state).
  UstsS2MarketFeatureReport m10=base.market;
  m10.feed.management.safety.equity_cents=1000;
  m10.feed.management.safety.risk_cents=300;
  m10.feed.management.safety.margin_cents=500;
  m10.feed.management.safety.slots=4;
  EntryContextFixture fit(0,"EURUSD.fixture",5000,1000);
  fit.c.requested_lot_e6=10000;fit.c.valuation_lot_e6=10000;
  fit.c.stop_loss_cents=90;fit.c.spread_cents=5;fit.c.slippage_cents=3;fit.c.fees_cents=2;fit.c.expected_gross_cents=11;
  fit.c.candidate_margin_cents=150;fit.c.margin_stress_cents=50;
  auto eval_gate=[&](UstsS2MarketFeatureReport m,EntryContextFixture &src,UstsS2EntryGateReport &out,int sel=0,bool has_ret=true,UstsS2LifecycleSnapshot *snap=nullptr){
   src.calls=0;UstsS2EvaluateEntryRiskGate(m,fs,fst,has_ret,snap?*snap:ret,sel,src,"fixture-account","demo",4,5000,100,out);
  };
  UstsS2EntryGateReport g;
  eval_gate(m10,fit,g);
  expect("exact $10 caps (100/400/700/5 slots) fit",g.advisory_fits_caps&&g.veto_mask==0&&g.candidate_risk_cents==100&&g.projected_aggregate_risk_cents==400&&g.projected_margin_cents==700&&g.projected_slots==5&&g.floored_lot_e6==10000);
  // Individual 10% +1 cent -> veto individual AND aggregate (401 > 400).
  {EntryContextFixture s=fit;s.c.stop_loss_cents=91;eval_gate(m10,s,g);
   expect("individual $1.01 and aggregate $4.01 both vetoed",!g.advisory_fits_caps&&(g.veto_mask&USTS_S2_GATE_VETO_INDIVIDUAL)&&(g.veto_mask&USTS_S2_GATE_VETO_AGGREGATE)&&g.floored_lot_e6==0);}
  // Individual exact 100, aggregate 401 -> aggregate only.
  {UstsS2MarketFeatureReport m=m10;m.feed.management.safety.risk_cents=301;EntryContextFixture s=fit;eval_gate(m,s,g);
   expect("aggregate $4.01 vetoed alone",!g.advisory_fits_caps&&g.veto_mask==USTS_S2_GATE_VETO_AGGREGATE);}
  // Margin 701 -> margin only.
  {EntryContextFixture s=fit;s.c.margin_stress_cents=51;eval_gate(m10,s,g);
   expect("margin $7.01 vetoed",!g.advisory_fits_caps&&g.veto_mask==USTS_S2_GATE_VETO_MARGIN);}
  // Slots 5+1=6 -> slots only even with huge margin/risk headroom.
  {UstsS2MarketFeatureReport m=m10;m.feed.management.safety.slots=5;m.feed.management.safety.risk_cents=0;m.feed.management.safety.margin_cents=0;
   EntryContextFixture s=fit;eval_gate(m,s,g);
   expect("six slots vetoed despite risk/margin headroom",!g.advisory_fits_caps&&g.veto_mask==USTS_S2_GATE_VETO_SLOTS);}
  // Fractional-cent equity $10.09 (1009 cents): floors are 100 / 403 / 706, never rounded up!
  {UstsS2MarketFeatureReport m=m10;m.feed.management.safety.equity_cents=1009;m.feed.management.safety.risk_cents=303;m.feed.management.safety.margin_cents=506;
   EntryContextFixture s=fit;s.c.equity_cents=1009;eval_gate(m,s,g);
   expect("fractional $10.09 exact floored caps fit",g.advisory_fits_caps&&g.individual_cap_cents==100&&g.aggregate_cap_cents==403&&g.margin_cap_cents==706);
   s.c.stop_loss_cents=91;eval_gate(m,s,g);
   expect("fractional $10.09 never rounds 10% up to 101",!g.advisory_fits_caps&&(g.veto_mask&USTS_S2_GATE_VETO_INDIVIDUAL));
   s=fit;s.c.equity_cents=1009;m.feed.management.safety.risk_cents=304;eval_gate(m,s,g);
   expect("fractional $10.09 never rounds 40% up to 404",!g.advisory_fits_caps&&g.veto_mask==USTS_S2_GATE_VETO_AGGREGATE);
   m.feed.management.safety.risk_cents=303;m.feed.management.safety.margin_cents=507;eval_gate(m,s,g);
   expect("fractional $10.09 never rounds 70% up to 707",!g.advisory_fits_caps&&g.veto_mask==USTS_S2_GATE_VETO_MARGIN);}
  // Volume grid exactness and non-rescaling.
  {EntryContextFixture s=fit;s.c.requested_lot_e6=9999;s.c.valuation_lot_e6=10000;eval_gate(m10,s,g);
   expect("below-minimum lot never rounded up",!g.advisory_fits_caps&&g.veto_mask==USTS_S2_GATE_VETO_VOLUME&&g.floored_lot_e6==0);}
  {EntryContextFixture s=fit;s.c.requested_lot_e6=15005;s.c.valuation_lot_e6=10000;eval_gate(m10,s,g);
   expect("between-step lot floors when valuation matches",g.advisory_fits_caps&&g.floored_lot_e6==10000);}
  {EntryContextFixture s=fit;s.c.requested_lot_e6=15005;s.c.valuation_lot_e6=15005;eval_gate(m10,s,g);
   expect("mismatched valuation lot refuses without rescaling",!g.advisory_fits_caps&&g.veto_mask==USTS_S2_GATE_VETO_VOLUME);}
  {EntryContextFixture s=fit;s.c.requested_lot_e6=500001;s.c.valuation_lot_e6=500000;eval_gate(m10,s,g);
   expect("above-maximum lot refused",!g.advisory_fits_caps&&g.veto_mask==USTS_S2_GATE_VETO_VOLUME);}
  {EntryContextFixture s=fit;s.c.min_lot_e6=15000;s.c.step_lot_e6=10000;eval_gate(m10,s,g);
   expect("unaligned min lot grid refused",!g.advisory_fits_caps&&g.veto_mask==USTS_S2_GATE_VETO_VOLUME);}
  {EntryContextFixture s=fit;s.c.max_lot_e6=505000;s.c.step_lot_e6=10000;eval_gate(m10,s,g);
   expect("unaligned max lot grid refused",!g.advisory_fits_caps&&g.veto_mask==USTS_S2_GATE_VETO_VOLUME);}
  // Pre-trade session, calendar, reliability, spread, stop/cost vetoes.
  {EntryContextFixture s=fit;s.c.session_verified=false;eval_gate(m10,s,g);expect("unverified session vetoed",g.veto_mask==USTS_S2_GATE_VETO_SESSION);}
  {EntryContextFixture s=fit;s.c.session_mode=USTS_S2_SESSION_CLOSE_ONLY;eval_gate(m10,s,g);expect("close-only session vetoed",g.veto_mask==USTS_S2_GATE_VETO_SESSION);}
  {EntryContextFixture s=fit;s.c.session_start_msc=5001;eval_gate(m10,s,g);expect("before session start vetoed",g.veto_mask==USTS_S2_GATE_VETO_SESSION);}
  {EntryContextFixture s=fit;s.c.session_end_msc=5000;eval_gate(m10,s,g);expect("at session end vetoed",g.veto_mask==USTS_S2_GATE_VETO_SESSION);}
  {EntryContextFixture s=fit;s.c.calendar_verified=false;eval_gate(m10,s,g);expect("unverified calendar vetoed",g.veto_mask==USTS_S2_GATE_VETO_CALENDAR);}
  {EntryContextFixture s=fit;s.c.calendar_blackout=true;eval_gate(m10,s,g);expect("calendar blackout vetoed",g.veto_mask==USTS_S2_GATE_VETO_CALENDAR);}
  {EntryContextFixture s=fit;s.c.reliability_ok=false;eval_gate(m10,s,g);expect("unreliable broker vetoed",g.veto_mask==USTS_S2_GATE_VETO_RELIABILITY);}
  {EntryContextFixture s=fit;s.c.consecutive_rejects=3;eval_gate(m10,s,g);expect("reject ceiling vetoed",g.veto_mask==USTS_S2_GATE_VETO_RELIABILITY);}
  {EntryContextFixture s=fit;s.c.latency_msc=251;eval_gate(m10,s,g);expect("latency ceiling vetoed",g.veto_mask==USTS_S2_GATE_VETO_RELIABILITY);}
  {EntryContextFixture s=fit;s.c.slippage_ticks=6;eval_gate(m10,s,g);expect("slippage ceiling vetoed",g.veto_mask==USTS_S2_GATE_VETO_RELIABILITY);}
  {EntryContextFixture s=fit;s.c.spread_ticks=8;eval_gate(m10,s,g);expect("exact max spread fits",g.advisory_fits_caps);}
  {EntryContextFixture s=fit;s.c.spread_ticks=9;eval_gate(m10,s,g);expect("spread above max vetoed",g.veto_mask==USTS_S2_GATE_VETO_SPREAD);}
  {EntryContextFixture s=fit;s.c.stop_distance_ticks=9;eval_gate(m10,s,g);expect("stop below min distance vetoed",g.veto_mask==USTS_S2_GATE_VETO_STOP_COST);}
  {EntryContextFixture s=fit;s.c.expected_gross_cents=10;eval_gate(m10,s,g);expect("cost equal to gross vetoed",g.veto_mask==USTS_S2_GATE_VETO_STOP_COST);}
  {EntryContextFixture s=fit;s.c.stop_loss_cents=0;eval_gate(m10,s,g);expect("zero stop loss vetoed",g.veto_mask==USTS_S2_GATE_VETO_STOP_COST);}
  // Multi-veto bitmask reports all simultaneous breaches.
  {EntryContextFixture s=fit;s.c.calendar_blackout=true;s.c.spread_ticks=9;s.c.stop_loss_cents=95;s.c.margin_stress_cents=55;s.c.candidate_slots=2;
   eval_gate(m10,s,g);
   int expected=USTS_S2_GATE_VETO_CALENDAR|USTS_S2_GATE_VETO_SPREAD|USTS_S2_GATE_VETO_INDIVIDUAL|USTS_S2_GATE_VETO_AGGREGATE|USTS_S2_GATE_VETO_MARGIN|USTS_S2_GATE_VETO_SLOTS;
   expect("simultaneous multi-veto bitmask complete",!g.advisory_fits_caps&&g.veto_mask==expected&&g.primary_veto==USTS_S2_GATE_VETO_CALENDAR&&g.floored_lot_e6==0);}
  // Upstream management, safety, daily, lifecycle, instrument, feature vetoes.
  {UstsS2MarketFeatureReport m=m10;m.feed.management.management_delivered=false;EntryContextFixture s=fit;eval_gate(m,s,g);
   expect("undelivered management vetoed",g.veto_mask==USTS_S2_GATE_VETO_MANAGEMENT);}
  {UstsS2MarketFeatureReport m=m10;m.feed.management.audit_ack=0;EntryContextFixture s=fit;eval_gate(m,s,g);
   expect("missing audit ack vetoed",g.veto_mask==USTS_S2_GATE_VETO_MANAGEMENT);}
  {UstsS2MarketFeatureReport m=m10;m.feed.management.safety.risk_complete=false;EntryContextFixture s=fit;eval_gate(m,s,g);
   expect("incomplete risk vetoed",g.veto_mask==USTS_S2_GATE_VETO_SAFETY);}
  {UstsS2MarketFeatureReport m=m10;m.feed.management.safety.margin_complete=false;EntryContextFixture s=fit;eval_gate(m,s,g);
   expect("incomplete margin vetoed",g.veto_mask==USTS_S2_GATE_VETO_SAFETY);}
  {UstsS2MarketFeatureReport m=m10;m.feed.management.safety.slots_complete=false;EntryContextFixture s=fit;eval_gate(m,s,g);
   expect("incomplete slots vetoed",g.veto_mask==USTS_S2_GATE_VETO_SAFETY);}
  {UstsS2MarketFeatureReport m=m10;m.feed.management.safety.emergency_required=true;EntryContextFixture s=fit;eval_gate(m,s,g);
   expect("safety emergency vetoed",g.veto_mask==USTS_S2_GATE_VETO_SAFETY);}
  {UstsS2MarketFeatureReport m=m10;m.feed.management.daily.monitoring_only=true;EntryContextFixture s=fit;eval_gate(m,s,g);
   expect("monitoring-only daily vetoed",g.veto_mask==USTS_S2_GATE_VETO_DAILY);}
  {UstsS2LifecycleSnapshot latched=ret;latched.state.recovery.retained.target_latched=true;EntryContextFixture s=fit;eval_gate(m10,s,g,0,true,&latched);
   expect("target latched while non-flat still vetoed",!g.advisory_fits_caps&&g.veto_mask==USTS_S2_GATE_VETO_LIFECYCLE);}
  {UstsS2LifecycleSnapshot latched=ret;latched.state.recovery.retained.drawdown_latched=true;EntryContextFixture s=fit;eval_gate(m10,s,g,0,true,&latched);
   expect("drawdown latched in snapshot vetoed",!g.advisory_fits_caps&&g.veto_mask==USTS_S2_GATE_VETO_LIFECYCLE);}
  {UstsS2LifecycleSnapshot unres=ret;unres.state.intents.count=1;unres.state.intents.rows[0].state=USTS_S2_INTENT_UNRESOLVED;
   EntryContextFixture s=fit;eval_gate(m10,s,g,0,true,&unres);
   expect("unresolved pending intent vetoed",!g.advisory_fits_caps&&g.veto_mask==USTS_S2_GATE_VETO_LIFECYCLE);}
  {UstsS2MarketFeatureReport m=m10;m.features.fresh=false;EntryContextFixture s=fit;eval_gate(m,s,g);
   expect("stale historical features vetoed",!g.advisory_fits_caps&&g.veto_mask==USTS_S2_GATE_VETO_FEATURES);}
  {EntryContextFixture s=fit;s.c.instrument=1;eval_gate(m10,s,g,1,true,nullptr);
   expect("mismatched active instrument vetoed",!g.advisory_fits_caps&&(g.veto_mask&USTS_S2_GATE_VETO_INSTRUMENT));}
  // Default-refusing source & first/second read failure & all 39 field-level races.
  {UstsS2EntryContextSource base_src;UstsS2EvaluateEntryRiskGate(m10,fs,fst,true,ret,0,base_src,"fixture-account","demo",4,5000,100,g);
   expect("default entry source refuses",!g.advisory_fits_caps&&g.veto_mask==USTS_S2_GATE_VETO_SOURCE);}
  {EntryContextFixture s=fit;s.fail_at=1;eval_gate(m10,s,g);expect("first read failure refused",g.veto_mask==USTS_S2_GATE_VETO_SOURCE&&!g.source_changed);}
  {EntryContextFixture s=fit;s.fail_at=2;eval_gate(m10,s,g);expect("second read failure flags source changed",g.veto_mask==USTS_S2_GATE_VETO_SOURCE&&g.source_changed&&g.floored_lot_e6==0);}
  bool all_races_caught=true;
  for(int ch=1;ch<=39;ch++){
   EntryContextFixture s=fit;s.change=ch;eval_gate(m10,s,g);
   if(g.advisory_fits_caps || !g.source_changed || (g.veto_mask&USTS_S2_GATE_VETO_SOURCE)==0 || g.floored_lot_e6!=0) all_races_caught=false;
  }
  expect("all 39 second-read context mutations caught",all_races_caught);
  // Context & freshness validation.
  {EntryContextFixture s=fit;s.calls=0;UstsS2EvaluateEntryRiskGate(m10,fs,fst,true,ret,0,s,"","demo",4,5000,100,g);
   expect("invalid scope rejected immediately",g.veto_mask==USTS_S2_GATE_VETO_CONTEXT&&s.calls==0);}
  {EntryContextFixture s=fit;s.c.quote_msc=4899;eval_gate(m10,s,g);expect("stale quote in context vetoed",g.veto_mask==USTS_S2_GATE_VETO_SOURCE);}
  {EntryContextFixture s=fit;s.c.quote_msc=5001;eval_gate(m10,s,g);expect("future quote in context vetoed",g.veto_mask==USTS_S2_GATE_VETO_SOURCE);}
  {EntryContextFixture s=fit;s.c.symbol="GBPUSD.fixture";eval_gate(m10,s,g);expect("symbol mismatch vetoed",g.veto_mask==USTS_S2_GATE_VETO_SOURCE);}
  // Checked arithmetic overflows (zero UB!).
  {EntryContextFixture s=fit;s.c.spread_cents=USTS_S2_CHECKPOINT_LONG_MAX;s.c.slippage_cents=1;eval_gate(m10,s,g);
   expect("cost sum overflow sets arithmetic veto",!g.advisory_fits_caps&&(g.veto_mask&USTS_S2_GATE_VETO_ARITHMETIC));}
  {EntryContextFixture s=fit;s.c.stop_loss_cents=USTS_S2_CHECKPOINT_LONG_MAX;eval_gate(m10,s,g);
   expect("candidate risk overflow sets arithmetic veto",!g.advisory_fits_caps&&(g.veto_mask&USTS_S2_GATE_VETO_ARITHMETIC));}
  {UstsS2MarketFeatureReport m=m10;m.feed.management.safety.margin_cents=USTS_S2_CHECKPOINT_LONG_MAX;
   EntryContextFixture s=fit;eval_gate(m,s,g);
   expect("projected margin overflow sets arithmetic veto",!g.advisory_fits_caps&&(g.veto_mask&USTS_S2_GATE_VETO_ARITHMETIC));}
 }
 // 3b. Real end-to-end daily 40% drawdown latch vetoes entry via durable owner.
 {
  FixtureAuthority a;UstsS2RecoveryOwner owner;ProofFixture pf;DailyFixture day;
  SafetyFixture safety;FeedSink sink;IndexedFixture quotes(sink);UstsS2EntryGateCycle cycle;
  prepare_clean_cycle(a,owner,pf,day,safety,sink,quotes,cycle,5000,1000);
  safety.e.protection.count=0;safety.e.valuation_count=0;safety.e.pending_count=0;safety.e.margin_cents=0;
  EntryContextFixture fit(0,"EURUSD.fixture",5000,1000);
  fit.c.requested_lot_e6=10000;fit.c.valuation_lot_e6=10000;fit.c.stop_loss_cents=50;fit.c.candidate_margin_cents=100;fit.c.margin_stress_cents=0;
  UstsS2EntryGateCycleReport r;
  cycle.Run(owner,safety,sink,a,day,quotes,fit,0,"fixture-account","demo",4,5000,100,r);
  expect("real daily drawdown latches and vetoes entry",r.gate_attempted&&!r.gate.advisory_fits_caps&&(r.gate.veto_mask&USTS_S2_GATE_VETO_DAILY)&&(r.gate.veto_mask&USTS_S2_GATE_VETO_LIFECYCLE));
 }
 // 4. Pending order with cancel_requested=true still holds risk/margin/slot in full cycle!
 {
  FixtureAuthority a;UstsS2RecoveryOwner owner;ProofFixture pf;DailyFixture day;
  SafetyFixture safety;FeedSink sink;IndexedFixture quotes(sink);UstsS2EntryGateCycle cycle;
  prepare_clean_cycle(a,owner,pf,day,safety,sink,quotes,cycle,5000,10000);
  safety.e.protection.count=1;safety.e.pending_count=1;safety.e.pending[0].slots=4;
  safety.e.pending[0].cancel_requested=true;safety.bind();
  EntryContextFixture entry(0,"EURUSD.fixture",5000,10000);
  UstsS2EntryGateCycleReport r;
  cycle.Run(owner,safety,sink,a,day,quotes,entry,0,"fixture-account","demo",4,5000,100,r);
  expect("cancel-requested pending still enforces 5-slot cap",r.gate_attempted&&!r.gate.advisory_fits_caps&&(r.gate.veto_mask&USTS_S2_GATE_VETO_SLOTS));
 }
 // 5. Unopened owner: management still delivered first, gate refuses without crashing.
 {
  FixtureAuthority a;UstsS2RecoveryOwner unopened;DailyFixture day;
  SafetyFixture safety;FeedSink sink;IndexedFixture quotes(sink);UstsS2EntryGateCycle cycle;
  set_safety_time(safety,5000);cycle.Configure(feed_config());
  for(int i=0;i<10;i++) fill_feed_rows(quotes.batches[i],1,5,1000);
  EntryContextFixture entry(0,"EURUSD.fixture",5000,10000);
  UstsS2EntryGateCycleReport r;
  cycle.Run(unopened,safety,sink,a,day,quotes,entry,0,"fixture-account","demo",4,5000,100,r);
  expect("unopened owner still delivers management and vetoes entry",r.entered&&r.market.feed.management.management_delivered&&sink.calls==1&&r.gate_attempted&&!r.gate.advisory_fits_caps&&(r.gate.veto_mask&USTS_S2_GATE_VETO_MANAGEMENT)&&(r.gate.veto_mask&USTS_S2_GATE_VETO_LIFECYCLE));
 }
 // 6. Reentrancy guard prevents nested work from inside entry_source.Observe.
 {
  FixtureAuthority a;UstsS2RecoveryOwner owner;ProofFixture pf;DailyFixture day;
  SafetyFixture safety;FeedSink sink;IndexedFixture quotes(sink);UstsS2EntryGateCycle cycle;
  prepare_clean_cycle(a,owner,pf,day,safety,sink,quotes,cycle,5000,10000);
  ReentrantEntrySource src(cycle,owner,safety,sink,a,day,quotes);
  UstsS2EntryGateCycleReport r;
  cycle.Run(owner,safety,sink,a,day,quotes,src,0,"fixture-account","demo",4,5000,100,r);
  expect("reentrant call inside entry source does zero nested work",r.gate_attempted&&r.gate.advisory_fits_caps&&sink.calls==1&&src.nested_once&&!src.nested.entered&&!src.nested.gate_attempted&&src.nested.entry_blocked&&src.nested.live_send_blocked);
 }
 Print("ENTRY_GATE ",checked," checked; ",failed," failed");
 return failed?1:0;
}
