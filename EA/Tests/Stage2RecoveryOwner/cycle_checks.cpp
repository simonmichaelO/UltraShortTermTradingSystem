void run_cycle(UstsS2ManagementCycle &c,UstsS2RecoveryOwner &o,SafetyFixture &s,CycleSink &sink,FixtureAuthority &a,DailyFixture &d,UstsS2ManagementCycleReport &r){c.Run(o,s,sink,a,d,"fixture-account","demo",4,3000,100,r);}
int main(){
 FixtureAuthority a;UstsS2RecoveryOwner o;ProofFixture p;DailyFixture d;SafetyFixture s;UstsS2ManagementCycle c;UstsS2ManagementCycleReport r;UstsS2LifecycleSnapshot state;
 daily_seed(a,o,p,d);request(a,o);CycleSink sink(a,d,s);auto root=a.head;run_cycle(c,o,s,sink,a,d,r);
 expect("cycle delivers management before all persistence",sink.ordered&&sink.calls==1&&r.management_delivered&&r.safety.risk_cents==503&&sink.delivered.risk_cents==503);
 expect("bounded cycle commits daily and one audit event",r.entered&&r.entry_blocked&&!r.assessment_required&&r.daily_attempted&&r.daily.accepted&&r.daily_result==USTS_S2_OWNER_COMMITTED&&r.audit_attempted&&r.audit_result==USTS_S2_OWNER_COMMITTED&&r.audit_ack==2&&a.head.generation_floor==root.generation_floor+2&&a.head.checkpoint_floor==8&&o.Read(a,state)&&state.state.events.count==0&&state.state.recovery.retained.peak_cents==16000);
 expect("cycle never arms entries",o.RequestedMode()==USTS_S2_LOCAL_OFF&&o.SelectedInstrument()==-1&&o.MayManage(0)&&o.MayManage(9));
 for(int mode=0;mode<8;mode++){
  UstsS2RecoveryOwner x;DailyFixture f;SafetyFixture safe;UstsS2ManagementCycle cycle;
  if(mode!=0)daily_seed(a,x,p,f);else {reset_fs();a=FixtureAuthority();}
  if(mode==1)x.Close(a);
  if(mode==2)a.fail_read_at=a.reads+1;
  if(mode==3){a.head.revision++;}
  if(mode==4){files.erase(files.begin());}
  if(mode==5)a.fail_reserve=2;
  if(mode==6)f.observation.cash_changed=true;
  if(mode==7)safe.e.protection.positions[0].stop=0;
  CycleSink output(a,f,safe);run_cycle(cycle,x,safe,output,a,f,r);
  expect("management independent of storage and safety holds",r.entered&&r.entry_blocked&&output.ordered&&output.calls==1&&r.management_delivered&&r.daily_attempted&&r.assessment_required);
  if(mode<6)expect("failed daily never drains",!r.daily.accepted&&!r.audit_attempted&&r.audit_ack==0);
  if(mode==6)expect("committed hold audited without accepted day",r.daily_result==USTS_S2_OWNER_COMMITTED&&!r.daily.accepted&&r.audit_attempted&&r.audit_result==USTS_S2_OWNER_COMMITTED);
  if(mode==7)expect("safety emergency does not skip daily bookkeeping",r.safety.emergency_required&&r.daily.accepted&&r.audit_attempted&&r.audit_result==USTS_S2_OWNER_COMMITTED);
 }
 for(int fail=1;fail<=2;fail++){
  UstsS2RecoveryOwner x;DailyFixture f;SafetyFixture safe;daily_seed(a,x,p,f);safe.fail_at=fail;UstsS2ManagementCycle cycle;CycleSink output(a,f,safe);
  run_cycle(cycle,x,safe,output,a,f,r);expect("refused safety still delivered and daily attempted",r.management_delivered&&output.calls==1&&r.safety.emergency_required&&r.safety.risk_cents==0&&r.daily.accepted&&r.assessment_required);
 }
 {UstsS2RecoveryOwner x;DailyFixture f;SafetyFixture safe;daily_seed(a,x,p,f);UstsS2ManagementCycle cycle;CycleSink output(a,f,safe);output.accept=false;
 run_cycle(cycle,x,safe,output,a,f,r);expect("sink refusal cannot suppress daily protection",output.ordered&&!r.management_delivered&&r.daily.accepted&&r.audit_attempted&&r.assessment_required);}
 {UstsS2RecoveryOwner x;DailyFixture f;SafetyFixture safe;daily_seed(a,x,p,f);UstsS2ManagementCycle cycle;UstsS2ManagementReportSink absent;
 cycle.Run(x,safe,absent,a,f,"fixture-account","demo",4,3000,100,r);expect("default sink refuses without daily suppression",!r.management_delivered&&r.daily.accepted&&r.assessment_required);}
 {UstsS2RecoveryOwner x;DailyFixture f;SafetyFixture safe;daily_seed(a,x,p,f);UstsS2ManagementCycle cycle;ReentrantSink output(a,f,safe,cycle,x);
 run_cycle(cycle,x,safe,output,a,f,r);expect("reentrant call has no work or authority",output.ordered&&output.calls==1&&safe.calls==2&&f.calls==2&&r.daily.accepted&&!output.nested.entered&&output.nested.entry_blocked&&output.nested.assessment_required&&!output.nested.daily_attempted&&!output.nested.audit_attempted);}
 {UstsS2RecoveryOwner x;DailyFixture f;SafetyFixture safe;daily_seed(a,x,p,f);UstsS2ManagementCycle cycle;CycleSink output(a,f,safe);
 cycle.Run(x,safe,output,a,f,"wrong-scope","demo",4,3000,100,r);expect("context mismatch cannot update another owner",r.entered&&r.entry_blocked&&r.assessment_required&&!r.daily_attempted&&!r.audit_attempted&&f.calls==0&&a.head.checkpoint_floor==7);}
 {UstsS2RecoveryOwner x;DailyFixture f;SafetyFixture safe;daily_seed(a,x,p,f);UstsS2ManagementCycle cycle;CycleSink output(a,f,safe);
 int decision=0;x.AppendEvent(a,2500,USTS_S2_EVENT_CONNECTION,0,-1,decision);output.arm();auto generation=a.head.generation_floor;
 run_cycle(cycle,x,safe,output,a,f,r);expect("one drain never empties backlog in a hidden loop",output.ordered&&r.daily.accepted&&r.audit_ack==2&&x.Read(a,state)&&state.state.events.count==1&&a.head.generation_floor==generation+2);}
 {UstsS2RecoveryOwner x;DailyFixture f;SafetyFixture safe;daily_seed(a,x,p,f);UstsS2ManagementCycle cycle;CycleSink output(a,f,safe);
 for(int step=0;step<65;step++){
  f.calls=0;f.observation.observed_msc=3000+step;safe.calls=0;output.arm();run_cycle(cycle,x,safe,output,a,f,r);
  expect("bounded repeated cycles always deliver management first",output.ordered&&r.management_delivered&&r.entry_blocked);
 }
 expect("audit capacity freezes not silently resets",x.Faulted()&&r.assessment_required&&!r.daily.accepted&&output.calls==65&&x.MayManage(9));}
 Print("MANAGEMENT_CYCLE ",checked," checked; ",failed," failed");return failed?1:0;
}
