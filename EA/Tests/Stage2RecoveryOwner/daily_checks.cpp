int main(){
 FixtureAuthority a;UstsS2RecoveryOwner o;ProofFixture p;DailyFixture d;UstsS2DailyReport r;UstsS2LifecycleSnapshot s;
 daily_seed(a,o,p,d);request(a,o);auto before=a.head;int w=writes;
 expect("daily peak committed before accepted report",o.ObserveDaily(a,d,r)==USTS_S2_OWNER_COMMITTED&&r.accepted&&r.entry_blocked&&!r.emergency_required&&d.calls==2&&writes>w&&a.head.checkpoint_floor==before.checkpoint_floor+1&&a.head.generation_floor==before.generation_floor+1);
 expect("daily state and audit event share snapshot",o.Read(a,s)&&s.state.recovery.retained.peak_cents==16000&&s.state.events.count==1&&s.state.events.last_msc==3000&&s.state.events.events[s.state.events.head].kind==USTS_S2_EVENT_CHECKPOINT&&UstsS2OwnedStateNonAuthorising(s.state));
 expect("daily revokes Paper but retains management",o.RequestedMode()==USTS_S2_LOCAL_OFF&&o.SelectedInstrument()==-1&&o.MayManage(0)&&o.MayManage(9));
 d.calls=0;d.observation.observed_msc++;d.observation.equity_cents=9600;
 expect("drawdown equality durably latches",o.ObserveDaily(a,d,r)==USTS_S2_OWNER_COMMITTED&&r.accepted&&r.emergency_required&&o.Read(a,s)&&s.state.recovery.retained.drawdown_latched);
 d.calls=0;d.observation.observed_msc++;d.observation.equity_cents=160000;d.observation.flat=true;
 expect("target cannot clear drawdown",o.ObserveDaily(a,d,r)==USTS_S2_OWNER_COMMITTED&&r.accepted&&r.emergency_required&&!r.monitoring_only&&o.Read(a,s)&&s.state.recovery.retained.target_latched&&s.state.recovery.retained.drawdown_latched&&s.state.recovery.retained.peak_cents==160000);
 for(int variant=0;variant<19;variant++){
  UstsS2RecoveryOwner x;DailyFixture f;daily_seed(a,x,p,f);auto root=a.head;
  UstsS2LifecycleSnapshot old;x.Read(a,old);
  switch(variant){case 0:f.fail_at=1;break;case 1:f.fail_at=2;break;case 2:f.observation.complete=false;break;case 3:f.observation.continuity=false;break;case 4:f.observation.cash_complete=false;break;case 5:f.observation.cash_changed=true;break;case 6:f.observation.scope="other";break;case 7:f.observation.config++;break;case 8:f.observation.day++;break;case 9:f.observation.observed_msc=old.state.events.last_msc;break;case 10:f.observation.equity_cents=0;break;default:f.change=variant-10;break;}
  expect("invalid daily source durably holds without checkpoint change",x.ObserveDaily(a,f,r)==USTS_S2_OWNER_COMMITTED&&!r.accepted&&r.entry_blocked&&r.emergency_required&&!r.monitoring_only&&x.Read(a,s)&&s.state.lifecycle_fault&&s.state.recovery.retained.peak_cents==old.state.recovery.retained.peak_cents&&s.state.recovery.retained.target_latched==old.state.recovery.retained.target_latched&&a.head.checkpoint_floor==root.checkpoint_floor&&s.state.events.events[s.state.events.head].kind==USTS_S2_EVENT_REFUSAL);
  f=DailyFixture();f.observation.day=old.state.recovery.retained.server_day;f.observation.observed_msc=4000;
  expect("fresh data cannot clear persisted hold",x.ObserveDaily(a,f,r)==USTS_S2_OWNER_COMMITTED&&!r.accepted&&x.Read(a,s)&&s.state.lifecycle_fault&&a.head.checkpoint_floor==root.checkpoint_floor);
 }
 for(int change=1;change<=10;change++){
  UstsS2RecoveryOwner x;DailyFixture f;daily_seed(a,x,p,f);f.change=change;
  expect("every second-read field checked",x.ObserveDaily(a,f,r)==USTS_S2_OWNER_COMMITTED&&!r.accepted&&r.emergency_required&&x.Read(a,s)&&s.state.lifecycle_fault&&a.head.checkpoint_floor==7);
 }
 for(int mode=1;mode<=4;mode++){
  UstsS2RecoveryOwner x;DailyFixture f;daily_seed(a,x,p,f);auto root=a.head;
  if(mode<=2)a.fail_reserve=mode;else a.fail_commit=mode-2;
  expect("uncertain authority never publishes report",x.ObserveDaily(a,f,r)==USTS_S2_OWNER_FAULT&&!r.accepted&&r.emergency_required&&!r.monitoring_only&&x.Faulted()&&x.RequestedMode()==USTS_S2_LOCAL_OFF);
  if(mode==1)expect("definite reserve refusal retains root",UstsS2SameRecoveryRoot(root,a.head));
  else expect("spent checkpoint floor retained",a.head.checkpoint_floor==8);
 }
 for(int fail=1;fail<=3;fail++){
  UstsS2RecoveryOwner x;DailyFixture f;daily_seed(a,x,p,f);
  if(fail==1)files.erase(files.begin());else if(fail==2)a.fail_read_at=a.reads+1;else a.head.revision++;
  expect("lost root/file refuses daily I/O",x.ObserveDaily(a,f,r)!=USTS_S2_OWNER_COMMITTED&&!r.accepted&&r.emergency_required&&f.calls==0&&x.Faulted());
 }
 {UstsS2RecoveryOwner x;DailyFixture f;int priorwrites=writes;expect("unopened owner no source or writes",x.ObserveDaily(a,f,r)==USTS_S2_OWNER_BLOCKED&&!r.accepted&&f.calls==0&&writes==priorwrites);}
 {UstsS2RecoveryOwner x;DailyFixture f;daily_seed(a,x,p,f);UstsS2DailyEvidenceSource missing;
 expect("default daily provider commits conservative hold",x.ObserveDaily(a,missing,r)==USTS_S2_OWNER_COMMITTED&&!r.accepted&&r.emergency_required&&x.Read(a,s)&&s.state.lifecycle_fault);}
 {UstsS2RecoveryOwner x;DailyFixture f;daily_seed(a,x,p,f);f.observation.equity_cents=160000;f.observation.flat=true;
 expect("target flat requests monitoring after commit",x.ObserveDaily(a,f,r)==USTS_S2_OWNER_COMMITTED&&r.accepted&&r.monitoring_only&&r.manage_existing&&r.entry_blocked&&x.Read(a,s)&&s.state.recovery.retained.target_latched);}

 for(int variant=4;variant<=5;variant++){
  UstsS2RecoveryOwner x;DailyFixture f;daily_seed(a,x,p,f,variant);f.observation.cash_changed=true;
  expect("hold preserves prior retained latches",x.ObserveDaily(a,f,r)==USTS_S2_OWNER_COMMITTED&&!r.accepted&&r.emergency_required&&x.Read(a,s)&&s.state.lifecycle_fault&&(variant==4?s.state.recovery.retained.target_latched:s.state.recovery.retained.drawdown_latched));
 }
 for(int loss=0;loss<=1;loss++){
  UstsS2RecoveryOwner x;DailyFixture f;daily_seed(a,x,p,f);ChangingDaily changed(a,loss!=0);changed.observation=f.observation;int oldwrites=writes;
  expect("post-source root and files rechecked",x.ObserveDaily(a,changed,r)==USTS_S2_OWNER_FAULT&&!r.accepted&&r.emergency_required&&x.Faulted()&&writes==oldwrites);
 }
 std::cout<<"DAILY_OWNER "<<checked<<" checked; "<<failed<<" failed\n";return failed?1:0;
}
