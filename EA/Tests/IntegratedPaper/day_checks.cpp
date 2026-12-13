int day_checks=0,day_failed=0;
void day_expect(const char *label,bool yes){day_checks++;if(!yes){day_failed++;std::cout<<"FAILED "<<label<<'\n';}}
void day_fresh(UstsPaperSystem &s,UstsDecisionBook &d,UstsExecBook &x,UstsDayBook &b){UstsPaperInit(s,100000);UstsDecisionInit(d);UstsExecInit(x);UstsDayInit(s,b);}
void day_time(UstsPaperSystem &s,long now){s.now_msc=now;for(int i=0;i<10;i++){s.feeds[i].last_msc=now;s.bid[i]=10000+i*1000;s.ask[i]=s.bid[i]+2;}UstsPaperMark(s);}
bool day_observe(UstsPaperSystem &s,UstsExecBook &x,UstsDayBook &b,long now){day_time(s,now);return UstsDayObserve(s,b,x,86340000+now,now,1);}
void day_establish(UstsPaperSystem &s,UstsDecisionBook &d,UstsExecBook &x,UstsDayBook &b){day_fresh(s,d,x,b);day_observe(s,x,b,59750);day_observe(s,x,b,60000);}
int main(){
 UstsPaperSystem s;UstsDecisionBook d;UstsExecBook x;UstsDayBook b;std::vector<std::pair<long,long>> curve;
 day_fresh(s,d,x,b);day_expect("mid-day install not known",!s.day_known&&!b.coverage_known&&b.day_key==-1);UstsDayCommand(s,d,false,x,b,2,0);UstsDayCommand(s,d,false,x,b,1,1);step(s,0,7,59,curve,nullptr,&x,&b);
 day_expect("entries refused before first boundary",!s.accepted&&x.order_count==0&&!s.day_known);step(s,0,7,1,curve,nullptr,&x,&b);
 day_expect("contiguous exact midnight establishes baseline",s.day_known&&b.coverage_known&&b.day_key==1&&b.reason==0);day_expect("midnight revokes authorisation",s.requested_mode==0&&s.instruments.active_index==-1);day_expect("baseline uses marked equity",s.day_start_cents==s.equity_cents&&s.peak_cents==s.equity_cents);day_expect("first incomplete day disclosed",b.history_count==1&&!b.history[0].known&&b.history[0].day_key==-1);
 step(s,0,7,1,curve,nullptr,&x,&b);day_expect("ordinary new day does not auto arm",!s.accepted&&s.requested_mode==0);
 UstsDayCommand(s,d,false,x,b,2,0);UstsDayCommand(s,d,false,x,b,1,1);step(s,0,7,10,curve,nullptr,&x,&b);day_expect("fresh request permits eligible entry",s.accepted>0&&x.order_count>0);
 long peak=s.peak_cents,start=s.day_start_cents,cash=s.cash_cents;int fills=x.fill_count;
 UstsDayCommand(s,d,false,x,b,3,0);day_expect("restart retains baseline and high water",s.day_start_cents==start&&s.peak_cents==peak&&s.cash_cents==cash&&x.fill_count==fills);day_expect("restart withdraws coverage and authority",!s.day_known&&!b.coverage_known&&b.reason==4&&s.requested_mode==0&&s.instruments.active_index==-1);
 step(s,0,7,2,curve,nullptr,&x,&b);day_expect("same-day restart cannot restore coverage",!s.day_known&&b.day_key==1);
 day_establish(s,d,x,b);s.cash_cents=1600000;UstsPaperMark(s);day_expect("16x target inclusive",s.target_latched);s.cash_cents=960000;UstsPaperMark(s);day_expect("40 percent from floating-inclusive peak inclusive",s.drawdown_latched&&s.peak_cents==1600000);s.cash_cents=1500000;UstsPaperMark(s);day_expect("equity recovery never unlatches",s.target_latched&&s.drawdown_latched);
 UstsDayCommand(s,d,false,x,b,1,1);day_expect("On never clears daily locks",s.target_latched&&s.drawdown_latched);UstsDayCommand(s,d,false,x,b,3,0);day_expect("restart never clears daily locks",s.target_latched&&s.drawdown_latched&&s.peak_cents==1600000);
 day_observe(s,x,b,86459750);day_expect("arbitrary elapsed interval not a reset",s.target_latched&&s.drawdown_latched&&b.day_key==1);day_expect("next verified midnight resets day only",day_observe(s,x,b,86460000)&&!s.target_latched&&!s.drawdown_latched&&s.day_start_cents==1500000&&s.peak_cents==1500000&&b.day_key==2&&s.requested_mode==0);day_expect("old daily locks retained in history",b.history[1].target&&b.history[1].drawdown&&!b.history[1].known&&b.history[1].peak==1600000);
 day_fresh(s,d,x,b);day_observe(s,x,b,59750);day_time(s,60000);s.feeds[9].last_msc=59750;day_expect("one stale instrument prevents baseline",!UstsDayObserve(s,b,x,86400000,60000,1)&&!s.day_known&&b.history_count==0);
 day_fresh(s,d,x,b);day_observe(s,x,b,59750);day_expect("late observation cannot infer midnight",!day_observe(s,x,b,60250)&&!s.day_known&&b.history_count==0);
 day_fresh(s,d,x,b);day_time(s,60000);day_expect("first observation at midnight insufficient",!UstsDayObserve(s,b,x,86400000,60000,1)&&!s.day_known);
 day_fresh(s,d,x,b);day_observe(s,x,b,59500);day_expect("missed quarter second crossing held",!day_observe(s,x,b,60000)&&!s.day_known);
 day_fresh(s,d,x,b);day_observe(s,x,b,59750);day_time(s,60000);day_expect("local clock alone insufficient",!UstsDayObserve(s,b,x,86399750,60000,1)&&b.clock_fault&&!s.day_known);
 for(int fault=1;fault<=5;fault++){
  day_fresh(s,d,x,b);day_observe(s,x,b,59750);day_time(s,60000);b.next_fault=fault;UstsDayCycle(s,b,x,86400000);
  day_expect("clock fault never resets",b.clock_fault&&!s.day_known&&b.history_count==0);day_time(s,60250);UstsDayCycle(s,b,x,86400250);day_expect("clock contradiction is not auto repaired",b.clock_fault&&!s.day_known);
 }
 day_fresh(s,d,x,b);step(s,0,7,59,curve,nullptr,&x,&b);UstsDayCommand(s,d,false,x,b,18,0);step(s,0,7,2,curve,nullptr,&x,&b);UstsDayCommand(s,d,false,x,b,18,1);step(s,0,7,10,curve,nullptr,&x,&b);day_expect("clock reconnect past midnight does not reset",!s.day_known&&b.day_key==-1&&!b.history_count&&!b.clock_fault);
 day_fresh(s,d,x,b);step(s,0,7,59,curve,nullptr,&x,&b);UstsDayCommand(s,d,false,x,b,4,0);step(s,0,7,2,curve,nullptr,&x,&b);UstsDayCommand(s,d,false,x,b,4,1);step(s,0,7,10,curve,nullptr,&x,&b);day_expect("feed reconnect past midnight does not reset",!s.day_known&&!b.history_count);
 day_establish(s,d,x,b);s.target_latched=true;s.drawdown_latched=true;UstsDayCommand(s,d,false,x,b,18,0);day_expect("clock loss retains latches",s.target_latched&&s.drawdown_latched&&!s.day_known);UstsDayCommand(s,d,false,x,b,18,1);day_observe(s,x,b,60250);day_expect("same-day reconnect retains latches",s.target_latched&&s.drawdown_latched&&!s.day_known);
 day_establish(s,d,x,b);cash=s.cash_cents;start=s.day_start_cents;peak=s.peak_cents;long realised=s.realised_cents;day_expect("deposit report recorded",UstsDayCash(s,b,1,1,1000,s.now_msc));day_expect("unapproved cash policy segregates not profit",b.policy_hold&&b.deposits_reported==1000&&s.cash_cents==cash&&s.equity_cents==cash&&s.day_start_cents==start&&s.peak_cents==peak&&s.realised_cents==realised&&!s.day_known);day_expect("withdrawal report recorded",UstsDayCash(s,b,2,-1,2000,s.now_msc)&&b.withdrawals_reported==2000&&s.cash_cents==cash);day_expect("cash report duplicate idempotent",UstsDayCash(s,b,1,1,1000,s.now_msc)&&b.cash_count==2&&b.deposits_reported==1000);day_expect("cash report conflict fails closed",!UstsDayCash(s,b,1,1,2000,s.now_msc)&&b.audit_fault&&!s.day_known);UstsDayCommand(s,d,false,x,b,3,0);day_expect("cash policy hold survives restart",b.policy_hold&&b.cash_count==2&&s.cash_cents==cash);day_observe(s,x,b,86459750);day_expect("midnight cannot approve cash policy",!day_observe(s,x,b,86460000)&&b.day_key==1&&b.policy_hold&&!s.day_known);
 day_establish(s,d,x,b);day_expect("invalid zero cash report unchanged",!UstsDayCash(s,b,1,1,0,s.now_msc)&&!b.policy_hold&&!b.cash_count);day_expect("invalid cash direction unchanged",!UstsDayCash(s,b,1,0,100,s.now_msc)&&!b.policy_hold);day_expect("future cash report unchanged",!UstsDayCash(s,b,1,1,100,s.now_msc+1)&&!b.policy_hold);
 day_establish(s,d,x,b);for(int i=1;i<=16;i++)day_expect("bounded cash rows retained",UstsDayCash(s,b,i,1,1,s.now_msc));day_expect("cash overflow blocks without overwrite",!UstsDayCash(s,b,17,1,1,s.now_msc)&&b.cash_count==16&&b.cash[0].nonce==1&&b.audit_fault);
 // Verify unresolved requests/operations, faults and report holds cannot clear old daily locks.
 for(int gate=0;gate<7;gate++){
  day_establish(s,d,x,b);s.target_latched=true;s.drawdown_latched=true;
  if(gate==0) { s.pending_id=1; }
  if(gate==1){x.order_count=1;x.orders[0].remaining=1;}if(gate==2){x.operation_count=1;x.operations[0].state=2;}
  if(gate==3) { s.audit_fault=true; }
  if(gate==4) { s.storage_fault=true; }
  if(gate==5) { x.fault=true; }
  if(gate==6) { x.unapplied_reports=1; }
  day_observe(s,x,b,86459750);day_expect("unresolved/fault boundary refused",!day_observe(s,x,b,86460000)&&s.target_latched&&s.drawdown_latched&&b.day_key==1&&!s.day_known);
 }
 day_establish(s,d,x,b);s.target_latched=true;b.history_count=16;day_observe(s,x,b,86459750);day_expect("history full cannot clear locks",!day_observe(s,x,b,86460000)&&s.target_latched&&b.day_key==1&&b.audit_fault);
 day_establish(s,d,x,b);s.target_latched=true;day_observe(s,x,b,86459750);b.event_count=64;day_expect("audit full cannot clear locks",!day_observe(s,x,b,86460000)&&s.target_latched&&b.day_key==1&&b.audit_fault);
 day_establish(s,d,x,b);UstsPaperPosition p=s.positions[0];p.open=true;p.id=1001;p.instrument=0;p.side=1;p.entry=10000;p.stop=9900;p.target=11000;p.initial_distance=100;p.units=10;p.margin=200;s.positions[0]=p;s.cash_cents=99980;day_time(s,60000);day_expect("floating included in baseline marks",s.equity_cents==99980);UstsDayCommand(s,d,false,x,b,18,0);s.audit_fault=true;s.storage_fault=true;x.fault=true;UstsPaperPush(s,0,60250,9800,9802);day_expect("clock/fault/Off do not block stop management",!s.positions[0].open&&s.trade_count==1&&s.trades[0].reason==1);
 day_establish(s,d,x,b);s.positions[0]=p;s.cash_cents=99980;day_observe(s,x,b,86459750);day_expect("open marked positions do not forbid genuine new day",day_observe(s,x,b,86460000)&&s.positions[0].open&&s.day_start_cents==99980&&s.positions[0].stop==9900);
 std::cout<<"NATIVE_DAY "<<day_checks<<" checked; "<<day_failed<<" failed\n";return day_failed?1:0;
}
