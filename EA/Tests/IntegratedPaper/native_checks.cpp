int checks=0,failed=0;
void expect(const string& name,bool ok){checks++;if(!ok){failed++;Print("FAILED ",name);}}
void init(UstsPaperSystem &s,long money=100000){if(!UstsPaperInit(s,money))throw std::runtime_error("Fixture init");UstsPaperCommand(s,2,0);UstsPaperCommand(s,1,1);}
int main(){
 UstsPaperSystem s;std::vector<std::pair<long,long>> curve;
 expect("reject invalid capital",!UstsPaperInit(s,99));init(s);
 expect("only Off/Paper",!UstsPaperCommand(s,1,2) && s.requested_mode==1);
 expect("one selection",UstsPaperCommand(s,2,9) && s.instruments.active_index==9);UstsPaperCommand(s,2,0);
 step(s,0,7,5,curve);expect("forming bars never entry inputs",s.accepted==0 && s.features[0].samples<6);
 step(s,0,7,5,curve);expect("closed bars drive entries",s.accepted>0 && UstsPaperPositionCount(s)>0 && s.features[0].regime==2);
 expect("whole account count cap",UstsPaperPositionCount(s)<=5);
 expect("source identity scoped",s.intents.account_scope=="synthetic-paper" && s.intents.rows[0].simulated_outcome==1);
 expect("count reconciliation",s.evaluated==s.accepted+s.refused);
 long stop=s.positions[0].stop,id=s.positions[0].id,accepted=s.accepted;
 UstsPaperCommand(s,1,0);UstsPaperCommand(s,2,1);UstsPaperCommand(s,5,0);UstsPaperCommand(s,6,0);
 step(s,0,7,3,curve);expect("management independent of mode faults selection",s.positions[0].open && s.positions[0].id==id && s.positions[0].stop>=stop && s.accepted==accepted);
 long peak=s.peak_cents;UstsPaperCommand(s,3,0);
 expect("restart withdraws mode selection",s.requested_mode==0 && s.instruments.active_index==-1 && s.context==2);
 expect("restart retains exposure peak faults IDs",s.positions[0].open && s.peak_cents==peak && s.audit_fault && s.storage_fault && s.intents.last_request_id==accepted);
 expect("restart warmup proof revoked",s.bar_count[0]==0 && s.features[0].direction==0);
 UstsPaperCommand(s,4,0);long cash=s.cash_cents;int trades=s.trade_count;
 step(s,2,7,45,curve);expect("no invented fills without feed",s.cash_cents==cash && s.trade_count==trades && s.positions[0].open);
 UstsPaperCommand(s,4,1);UstsPaperCommand(s,10,0);expect("reconnect alone is not a fresh exit quote",s.cash_cents==cash && s.trade_count==trades);step(s,2,7,1,curve);
 expect("gap stop uses supplied worse quote",!s.positions[0].open && s.trades[s.trade_count-1].exit_price<stop && s.drawdown_latched);
 expect("gap daily latch survives restart",UstsPaperCommand(s,3,0) && s.drawdown_latched);
 init(s);s.cash_cents=1599999;UstsPaperMark(s);expect("target below threshold",!s.target_latched);s.cash_cents=1600000;UstsPaperMark(s);expect("target inclusive 16x",s.target_latched);s.cash_cents=100000;UstsPaperMark(s);expect("target stays latched on dip",s.target_latched);
 init(s);s.peak_cents=150000;s.cash_cents=90001;UstsPaperMark(s);expect("drawdown above threshold",!s.drawdown_latched);s.cash_cents=90000;UstsPaperMark(s);expect("drawdown at threshold",s.drawdown_latched);
 for(long eq : {100L,101L,1000L,10000L}){
  expect("per risk inclusive",UstsPaperRiskLimits(eq,eq/10,eq/10,0)==0);
  expect("per risk over refuses",UstsPaperRiskLimits(eq,eq/10+1,eq/10+1,0)==14);
  expect("aggregate inclusive",UstsPaperRiskLimits(eq,0,eq*40/100,0)==0);
  expect("aggregate over refuses",UstsPaperRiskLimits(eq,0,eq*40/100+1,0)==15);
  expect("margin inclusive",UstsPaperRiskLimits(eq,0,0,eq*70/100)==0);
  expect("margin over refuses",UstsPaperRiskLimits(eq,0,0,eq*70/100+1)==16);
 }
 expect("negative bounds refuse",UstsPaperRiskLimits(0,0,0,0)==19 && UstsPaperRiskLimits(100,-1,0,0)==19);
 init(s,100);step(s,0,7,12,curve);expect("no minimum unit roundup",s.accepted==0 && s.last_gate==13);
 init(s);UstsPaperCommand(s,7,0);step(s,0,7,12,curve);
 expect("unknown reserves risk not fill",s.pending_id>0 && s.reserved_risk>0 && s.accepted==0 && UstsPaperPositionCount(s)==0 && s.intents.rows[0].state==USTS_S2_INTENT_RECEIPT);
 long pending=s.pending_id,reserve=s.reserved_risk;UstsPaperCommand(s,3,0);UstsPaperCommand(s,2,0);UstsPaperCommand(s,1,1);step(s,0,7,10,curve);
 expect("unknown survives restart no resend",s.pending_id==pending && s.reserved_risk==reserve && s.intents.count==1 && s.intents.rows[0].state==USTS_S2_INTENT_UNRESOLVED);
 expect("synthetic reconciliation explicit",UstsPaperCommand(s,8,0) && s.pending_id==0 && s.reserved_risk==0 && s.intents.rows[0].simulated_outcome==2);
 step(s,0,7,2,curve);expect("IDs not reused",s.intents.rows[1].proposal.request_id>pending);
 init(s);UstsPaperCommand(s,9,0);step(s,0,7,10,curve);expect("unknown day blocks new risk",s.accepted==0 && s.last_gate==4);
 init(s);step(s,0,7,8,curve);long last=s.feeds[0].last_msc;expect("bad quote cannot time travel",!UstsPaperPush(s,0,1,10000,10002) && s.feeds[0].last_msc==last);
 for(int i=0;i<10;i++)expect("all ten monitored",s.feeds[i].last_msc==s.now_msc && s.features[i].samples>=6);
 init(s);step(s,0,7,6,curve);s.event_count=512;UstsPaperCommand(s,5,0);step(s,0,7,10,curve);expect("audit pressure explicit",s.audit_fault && s.lost_events>0 && s.accepted==1);
 Print("INTEGRATED_PAPER ",checks," checked; ",failed," failed");return failed?1:0;
}
