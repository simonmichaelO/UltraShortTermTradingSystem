int exec_checks=0,exec_failed=0;
void verify(const char *name,bool condition){exec_checks++;if(!condition){exec_failed++;std::cout<<"FAILED "<<name<<'\n';}}
void fresh_exec(UstsPaperSystem &s,UstsDecisionBook &d,UstsExecBook &w){
 UstsPaperInit(s,100000);UstsDecisionInit(d);UstsExecInit(w);std::vector<std::pair<long,long>> c;
 step(s,0,7,10,c);UstsPaperCommand(s,2,0);UstsPaperCommand(s,1,1);w.hold=true;
}
bool submit_exec(UstsPaperSystem &s,UstsExecBook &w,int strategy=0,int side=1,long units=10){
 UstsPaperPosition p=s.positions[0];p.open=true;p.instrument=0;p.side=side;p.entry=side==1?s.ask[0]:s.bid[0];p.stop=p.entry-side*50;p.units=units;
 return UstsExecSubmit(s,w,p,strategy,101,0);
}
void ack_exec(UstsPaperSystem &s,UstsExecBook &w){auto o=w.orders[0];UstsExecAckSubmit(s,w,o.id,o.submit_op,o.context,true);}
void conservation(const UstsPaperSystem &s,const UstsExecBook &w){
 long risk=0,margin=0;int slots=0;
 for(int i=0;i<w.order_count;i++){auto o=w.orders[i];verify("quantity conservation",o.units==o.filled+o.remaining+o.retired);long dist=o.side*(o.worst_entry-o.stop);risk+=(std::max(0L,dist)+5)*o.remaining;margin+=20*o.remaining;if(o.remaining)slots+=2-o.fill_events;}
 verify("reserved risk exact",s.reserved_risk==risk);verify("reserved margin exact",s.reserved_margin==margin);verify("reserved slots exact",UstsExecReservedSlots(w)==slots);verify("slots never exceed five",UstsPaperPositionCount(s)+slots<=5);
}
int main(){
 UstsPaperSystem s;UstsDecisionBook d;UstsExecBook w;
 fresh_exec(s,d,w);verify("submit request",submit_exec(s,w));verify("requested not acknowledged",w.orders[0].state==0&&w.operations[0].state==0&&s.intents.rows[0].state==0);verify("requested not effective exposure",UstsPaperPositionCount(s)==0&&s.cash_cents==100000);conservation(s,w);
 ack_exec(s,w);verify("ack not fill",w.orders[0].state==1&&w.operations[0].state==1&&UstsPaperPositionCount(s)==0&&s.intents.rows[0].state==1);
 long reserve=s.reserved_risk,price=w.orders[0].trigger;
 verify("partial fact",UstsExecFillFact(s,w,1,1,0,1,4,price,s.now_msc));verify("partial fee once",s.cash_cents==99992&&w.orders[0].remaining==6&&w.orders[0].filled==4&&UstsPaperPositionCount(s)==1);verify("partial holds unfilled risk",s.reserved_risk==reserve*6/10&&UstsExecReservedSlots(w)==1);conservation(s,w);
 long cash=s.cash_cents;verify("duplicate fill idempotent",UstsExecFillFact(s,w,1,1,0,1,4,price,s.now_msc)&&s.cash_cents==cash&&w.fill_count==1);verify("conflicting duplicate fault",!UstsExecFillFact(s,w,1,1,0,1,5,price,s.now_msc)&&w.fault&&s.cash_cents==cash&&w.fill_count==1);
 verify("conflicting report retained unquantified",w.report_count==1&&w.held_reports[0].units==5&&s.pending_id!=0);verify("second fill despite entry fault",UstsExecFillFact(s,w,2,1,0,1,6,price,s.now_msc));verify("full fee and children",s.cash_cents==99980&&w.orders[0].state==4&&UstsPaperPositionCount(s)==2&&s.reserved_risk==0&&s.reserved_margin==0);conservation(s,w);
 fresh_exec(s,d,w);submit_exec(s,w);ack_exec(s,w);reserve=s.reserved_risk;verify("cancel request",UstsExecCancel(s,w,1,1));verify("cancel requested not cancelled",w.orders[0].state==3&&s.reserved_risk==reserve);long cancel=w.orders[0].cancel_op;verify("cancel duplicate no extra request",UstsExecCancel(s,w,1,1)&&w.orders[0].cancel_op==cancel&&w.operation_count==2);
 verify("race fill after cancel request",UstsExecFillFact(s,w,1,1,0,1,10,w.orders[0].trigger,s.now_msc));verify("too late cancel acknowledgement",UstsExecAckCancel(s,w,1,cancel,1,10)&&w.orders[0].state==4&&w.operations[1].outcome==2);conservation(s,w);
 fresh_exec(s,d,w);submit_exec(s,w);ack_exec(s,w);UstsExecCancel(s,w,1,1);verify("known cancel releases only remainder",UstsExecAckCancel(s,w,1,w.orders[0].cancel_op,1,0)&&w.orders[0].state==5&&s.reserved_risk==0&&w.orders[0].retired==10);conservation(s,w);
 verify("fill beyond proved cancelled budget held as fault",!UstsExecFillFact(s,w,1,1,0,1,1,w.orders[0].trigger,s.now_msc)&&w.fault&&w.unapplied_reports==1);
 fresh_exec(s,d,w);submit_exec(s,w,2);ack_exec(s,w);price=w.orders[0].trigger;reserve=s.reserved_risk;
 verify("amend request",UstsExecAmend(s,w,1));verify("amend requested not effective",w.orders[0].trigger==price&&s.reserved_risk==reserve&&w.operations[1].price==price-1);long stop=w.orders[0].stop;
 verify("amend acknowledgement",UstsExecAckAmend(s,w,1,w.orders[0].amend_op,1,price-1));verify("amend no stop widening",w.orders[0].trigger==price-1&&w.orders[0].stop==stop&&s.reserved_risk<reserve);conservation(s,w);
 fresh_exec(s,d,w);w.next_unknown=true;submit_exec(s,w);reserve=s.reserved_risk;w.hold=false;s.now_msc+=1000;UstsExecAdapter(s,w);verify("lost submit never auto filled",w.orders[0].state==8&&s.pending_id==1&&s.reserved_risk==reserve&&!w.fill_count);
 verify("never sent inference refused",!UstsExecCommand(s,d,false,w,8,0));UstsExecCommand(s,d,false,w,3,0);verify("restart revokes auth retains unknown",s.requested_mode==0&&s.instruments.active_index==-1&&w.orders[0].context==1&&s.context==2&&s.reserved_risk==reserve);
 verify("explicit supplied observation resolves original context",UstsExecObserve(s,w,1)&&!w.orders[0].uncertain&&s.pending_id==0&&s.requested_mode==0);UstsExecCycle(s,d,false,w);verify("Off pending cancels independently",w.orders[0].cancel_op>0);conservation(s,w);
 fresh_exec(s,d,w);submit_exec(s,w);ack_exec(s,w);UstsExecCancel(s,w,1,1);w.next_lost_cancel=true;w.hold=false;s.now_msc+=500;UstsExecAdapter(s,w);verify("lost cancellation keeps reserve",w.orders[0].state==8&&s.pending_id&&s.reserved_risk>0);verify("explicit cancel observation resolves",UstsExecObserve(s,w,1)&&w.orders[0].state==5&&s.pending_id==0&&s.reserved_risk==0);conservation(s,w);
 fresh_exec(s,d,w);w.next_unknown=true;submit_exec(s,w);UstsExecCancel(s,w,1,1);w.orders[0].venue_state=5;verify("observing cancel also resolves lost submit",UstsExecObserve(s,w,1)&&s.pending_id==0&&w.operations[0].state==1&&w.operations[1].state==1);
 fresh_exec(s,d,w);submit_exec(s,w);ack_exec(s,w);verify("wrong context rejected",!UstsExecAckCancel(s,w,1,w.orders[0].submit_op,999,0)&&w.fault&&s.reserved_risk>0);
 fresh_exec(s,d,w);submit_exec(s,w);ack_exec(s,w);verify("invalid fill context holds risk",!UstsExecFillFact(s,w,1,1,0,2,2,w.orders[0].trigger,s.now_msc)&&w.unapplied_reports==1&&s.reserved_risk>0);
 fresh_exec(s,d,w);submit_exec(s,w);ack_exec(s,w);verify("overslip fact cannot be erased",UstsExecFillFact(s,w,1,1,0,1,10,w.orders[0].trigger+17,s.now_msc)&&w.fault&&w.fill_count==1&&UstsPaperPositionCount(s)==1);verify("overslip keeps original stop",s.positions[0].stop>=w.orders[0].stop);
 fresh_exec(s,d,w);submit_exec(s,w);ack_exec(s,w);UstsExecFillFact(s,w,1,1,0,1,3,w.orders[0].trigger,s.now_msc);verify("third child budget not assumed",!UstsExecFillFact(s,w,2,1,0,1,3,w.orders[0].trigger,s.now_msc)&&w.orders[0].remaining==7&&w.fault);conservation(s,w);
 // Native private fiction adapter: market / limit / stop, both directions, touch-sensitive.
 for(int side=-1;side<=1;side+=2)for(int strategy=0;strategy<=2;strategy++){
  fresh_exec(s,d,w);submit_exec(s,w,strategy,side);w.hold=false;long id=w.orders[0].id;s.now_msc+=500;s.feeds[0].last_msc=s.now_msc;
  long trigger=w.orders[0].trigger;s.bid[0]=trigger-(side==1?2:0);s.ask[0]=s.bid[0]+2;UstsExecAdapter(s,w);
  verify("all order types sides can touch and fill",w.orders[0].state==4&&w.fill_count==1&&!w.fault&&w.fills[0].order_id==id);conservation(s,w);
 }
 fresh_exec(s,d,w);submit_exec(s,w,2);w.hold=false;s.now_msc+=500;s.feeds[0].last_msc=s.now_msc;UstsExecAdapter(s,w);verify("limit not filled without touch",w.orders[0].state==1&&!w.fill_count);
 fresh_exec(s,d,w);submit_exec(s,w,1);w.hold=false;s.now_msc+=500;s.feeds[0].last_msc=s.now_msc;UstsExecAdapter(s,w);verify("stop not filled without touch",w.orders[0].state==1&&!w.fill_count);
 fresh_exec(s,d,w);submit_exec(s,w);s.feed_online=false;UstsExecCycle(s,d,false,w);verify("missing feed requests cancellation",w.orders[0].cancel_op>0&&s.reserved_risk>0);w.hold=false;s.now_msc+=500;UstsExecAdapter(s,w);verify("cancel ack independent of entry feed",w.orders[0].state==5&&!w.fill_count);
 fresh_exec(s,d,w);submit_exec(s,w);s.now_msc=w.orders[0].expires_msc;UstsExecCycle(s,d,false,w);verify("expiry requested not claimed",w.orders[0].state==3&&s.reserved_risk>0);w.hold=false;s.now_msc+=500;UstsExecAdapter(s,w);verify("expiry observed",w.orders[0].state==7&&s.reserved_risk==0);
 fresh_exec(s,d,w);submit_exec(s,w);UstsPaperCommand(s,2,1);UstsExecCycle(s,d,false,w);verify("selection change cancels prior entry pending",w.orders[0].cancel_op>0);
 fresh_exec(s,d,w);submit_exec(s,w);ack_exec(s,w);UstsExecFillFact(s,w,1,1,0,1,10,w.orders[0].trigger,s.now_msc);s.requested_mode=0;s.audit_fault=true;s.storage_fault=true;w.fault=true;UstsPaperCommand(s,2,9);long m=s.now_msc+250;UstsPaperPush(s,0,m,9000,9002);verify("management independent Off selection faults",!UstsPaperPositionCount(s)&&s.trade_count==1&&s.trades[0].reason==1);
 fresh_exec(s,d,w);w.next_reject=true;verify("evaluate rejection fixture",UstsExecEvaluate(s,d,false,w,0,0));w.hold=false;s.now_msc+=500;UstsExecAdapter(s,w);verify("rejection observed releases reserve",w.orders[0].state==6&&s.reserved_risk==0);s.feeds[0].last_msc=s.now_msc;verify("same setup automatic resend refused",!UstsExecEvaluate(s,d,false,w,0,0)&&s.last_gate==34);
 // Refresh current quote without altering setup, then a single explicitly requested retry must re-pass every gate.
 s.feeds[0].last_msc=s.now_msc;w.next_reject=true;verify("bounded retry request",UstsExecCommand(s,d,false,w,17,1)&&w.orders[0].retry_used&&w.orders[1].retry_parent==1&&w.orders[1].retry_count==1);s.now_msc+=500;s.feeds[0].last_msc=s.now_msc;UstsExecAdapter(s,w);verify("retry child cannot retry",!UstsExecCommand(s,d,false,w,17,2));verify("retry parent cannot be reused",!UstsExecCommand(s,d,false,w,17,1));
 fresh_exec(s,d,w);submit_exec(s,w);w.fault=true;verify("fault vetoes entry",UstsExecGate(s,d,false,w,0,false)==30);w.fault=false;verify("one pending per instrument",UstsExecGate(s,d,false,w,0,false)==28);
 fresh_exec(s,d,w);for(int i=0;i<4;i++){s.positions[i].open=true;s.positions[i].instrument=0;}verify("two-child capacity reserved before send",UstsExecGate(s,d,false,w,0,false)==31);
 fresh_exec(s,d,w);w.operation_count=64;verify("bounded operations fail closed",UstsExecOperationStart(s,w,1,2,0)==0&&w.fault);
 fresh_exec(s,d,w);w.event_count=128;UstsExecLog(w,s.now_msc,1,1,0,0,0);verify("event overflow latches fault",w.fault&&w.lost_events==1);
 fresh_exec(s,d,w);verify("excessive risk denied",!submit_exec(s,w,0,1,100000)&&!w.order_count&&s.last_gate!=0);
 std::cout<<"NATIVE_EXECUTION "<<exec_checks<<" checked; "<<exec_failed<<" failed\n";return exec_failed?1:0;
}
