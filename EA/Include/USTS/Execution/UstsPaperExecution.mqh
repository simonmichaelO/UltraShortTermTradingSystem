#ifndef USTS_PAPER_EXECUTION_MQH
#define USTS_PAPER_EXECUTION_MQH
#include <USTS\Intelligence\UstsDecisionPipeline.mqh>
#define USTS_EXEC_ORDERS 16
#define USTS_EXEC_FILLS 32
#define USTS_EXEC_OPERATIONS 64
#define USTS_EXEC_EVENTS 128
// SUPPLIED-FICTION lifecycle, not broker transport or broker confirmation.
// Two fill children per order are a bounded fixture contract, NOT a broker guarantee.
// Pending reserves two of the existing five position slots; quantities never round up.
// Requests, venue fiction, observed acknowledgements and fills are separate facts.
struct UstsExecOrder
  {
   long id; long context; int instrument; int side; int kind; int strategy;
   int state; // 0 submitted, 1 working, 2 partial, 3 cancel pending, 4 filled,
              // 5 cancelled, 6 rejected, 7 expired, 8 unknown
   long units; long filled; long remaining; long retired;
   long requested_price; long trigger; long stop; long worst_entry; long expires_msc;
   long submitted_msc; long next_fill_msc; long setup_key; long retry_parent;
   int fill_events; int retry_count; bool retry_used; bool uncertain; bool partial;
   long submit_op; long cancel_op; long amend_op; int cancel_reason;
   int venue_state; long venue_trigger; // explicit private SIMULATION fixture, not client proof
  };
struct UstsExecOperation
  {
   long id; long order_id; long context; int kind; // 1 submit, 2 cancel, 3 amend
   int state; // 0 requested, 1 observed, 2 unknown
   long requested_msc; long due_msc; long price; int outcome; // 1 accepted, 2 rejected/too late
  };
struct UstsExecFill
  {
   long nonce; long order_id; long original_context; int instrument;
   long position_id; long units; long price; long observed_msc;
  };
struct UstsExecEvent
  { long sequence; long msc; long order_id; int kind; long units; long price; int reason; };
struct UstsExecBook
  {
   UstsExecOrder orders[USTS_EXEC_ORDERS]; UstsExecOperation operations[USTS_EXEC_OPERATIONS];
   UstsExecFill fills[USTS_EXEC_FILLS]; UstsExecEvent events[USTS_EXEC_EVENTS];
   UstsExecFill held_reports[16]; int report_count; int report_overflow;
   int order_count; int operation_count; int fill_count; int event_count; int lost_events;
   bool fault; bool hold; bool next_partial; bool next_reject; bool next_unknown;
   bool next_cancel_race; bool next_lost_cancel; bool next_overslip;
   long rejected_setup[10]; long last_created_id; int unapplied_reports;
  };
void UstsExecInit(UstsExecBook &w)
  {
   w.report_count=0; w.report_overflow=0;
   w.order_count=0; w.operation_count=0; w.fill_count=0; w.event_count=0; w.lost_events=0;
   w.fault=false; w.hold=false; w.next_partial=false; w.next_reject=false; w.next_unknown=false;
   w.next_cancel_race=false; w.next_lost_cancel=false; w.next_overslip=false; w.last_created_id=0; w.unapplied_reports=0;
   for(int i=0;i<10;i++) w.rejected_setup[i]=0;
   // Only initialised counted rows are ever read or copied by callers.
   for(int i=0;i<USTS_EXEC_ORDERS;i++)
     {
      w.orders[i].id=0; w.orders[i].context=0; w.orders[i].instrument=0; w.orders[i].side=0; w.orders[i].kind=0; w.orders[i].strategy=0; w.orders[i].state=6;
      w.orders[i].units=0; w.orders[i].filled=0; w.orders[i].remaining=0; w.orders[i].retired=0;
      w.orders[i].requested_price=0; w.orders[i].trigger=0; w.orders[i].stop=0; w.orders[i].worst_entry=0; w.orders[i].expires_msc=0;
      w.orders[i].submitted_msc=0; w.orders[i].next_fill_msc=0; w.orders[i].setup_key=0; w.orders[i].retry_parent=0;
      w.orders[i].fill_events=0; w.orders[i].retry_count=0; w.orders[i].retry_used=false; w.orders[i].uncertain=false; w.orders[i].partial=false;
      w.orders[i].submit_op=0; w.orders[i].cancel_op=0; w.orders[i].amend_op=0; w.orders[i].cancel_reason=0; w.orders[i].venue_state=6; w.orders[i].venue_trigger=0;
     }
   for(int i=0;i<USTS_EXEC_OPERATIONS;i++)
     { w.operations[i].id=0; w.operations[i].order_id=0; w.operations[i].context=0; w.operations[i].kind=0; w.operations[i].state=0; w.operations[i].requested_msc=0; w.operations[i].due_msc=0; w.operations[i].price=0; w.operations[i].outcome=0; }
   for(int i=0;i<USTS_EXEC_FILLS;i++)
     { w.fills[i].nonce=0; w.fills[i].order_id=0; w.fills[i].original_context=0; w.fills[i].instrument=0; w.fills[i].position_id=0; w.fills[i].units=0; w.fills[i].price=0; w.fills[i].observed_msc=0; }
   for(int i=0;i<16;i++)
     { w.held_reports[i].nonce=0; w.held_reports[i].order_id=0; w.held_reports[i].original_context=0; w.held_reports[i].instrument=0; w.held_reports[i].position_id=0; w.held_reports[i].units=0; w.held_reports[i].price=0; w.held_reports[i].observed_msc=0; }
   for(int i=0;i<USTS_EXEC_EVENTS;i++)
     { w.events[i].sequence=0; w.events[i].msc=0; w.events[i].order_id=0; w.events[i].kind=0; w.events[i].units=0; w.events[i].price=0; w.events[i].reason=0; }
  }
void UstsExecLog(UstsExecBook &w,const long msc,const long id,const int kind,const long units,const long price,const int reason)
  {
   if(w.event_count>=USTS_EXEC_EVENTS) { w.fault=true; w.lost_events++; return; }
   int i=w.event_count++; w.events[i].sequence=i+1; w.events[i].msc=msc; w.events[i].order_id=id;
   w.events[i].kind=kind; w.events[i].units=units; w.events[i].price=price; w.events[i].reason=reason;
  }
int UstsExecFind(const UstsExecBook &w,const long id)
  { for(int i=0;i<w.order_count;i++) if(w.orders[i].id==id) return(i); return(-1); }
int UstsExecFindOp(const UstsExecBook &w,const long id)
  { for(int i=0;i<w.operation_count;i++) if(w.operations[i].id==id) return(i); return(-1); }
bool UstsExecTerminal(const UstsExecOrder &o) { return(o.state>=4 && o.state<=7); }
long UstsExecSpreadCap(const int instrument)
  { if(instrument<7) return(8+instrument); if(instrument==7) return(16); return(20); }
long UstsExecSlipCap(const int instrument) { return(instrument<7 ? 16+instrument : 24); }
int UstsExecReservedSlots(const UstsExecBook &w)
  { int n=0; for(int i=0;i<w.order_count;i++) if(w.orders[i].remaining>0) n+=2-w.orders[i].fill_events; return(n); }
void UstsExecReserve(UstsPaperSystem &s,const UstsExecBook &w)
  {
   s.reserved_risk=0; s.reserved_margin=0; s.pending_id=0;
   for(int i=0;i<w.order_count;i++)
     {
      UstsExecOrder o=w.orders[i]; long distance=o.side*(o.worst_entry-o.stop); if(distance<0) distance=0;
      s.reserved_risk+=(distance+5)*o.remaining; s.reserved_margin+=20*o.remaining;
      if(o.uncertain && s.pending_id==0) s.pending_id=o.id;
     }
   for(int i=0;i<w.operation_count;i++) if(w.operations[i].state==2 && s.pending_id==0) s.pending_id=w.operations[i].order_id;
   if(w.unapplied_reports>0 && s.pending_id==0) s.pending_id=2147483647; // non-clearable unquantified exposure hold
  }
long UstsExecOperationStart(UstsPaperSystem &s,UstsExecBook &w,const long id,const int kind,const long price)
  {
   if(w.operation_count>=USTS_EXEC_OPERATIONS) { w.fault=true; return(0); }
   int n=w.operation_count++; w.operations[n].id=10001+n; w.operations[n].order_id=id;
   w.operations[n].context=s.context; w.operations[n].kind=kind; w.operations[n].state=0;
   w.operations[n].requested_msc=s.now_msc; w.operations[n].due_msc=s.now_msc+500;
   w.operations[n].price=price; w.operations[n].outcome=0; return(w.operations[n].id);
  }
long UstsExecSetup(const UstsPaperSystem &s,const UstsDecisionBook &d,const bool research,const int instrument)
  {
   if(research)
     { int k=instrument*4,n=d.counts[k]; if(n>0) return(d.bars[k*32+n-1].end_msc*10+d.insight[instrument].strategy); }
   return((s.now_msc/10000+1)*10+1);
  }
int UstsExecGate(const UstsPaperSystem &s,const UstsDecisionBook &d,const bool research,const UstsExecBook &w,const int instrument,const bool retry)
  {
   int gate=research ? UstsDecisionEntryGate(s,d,instrument) : UstsPaperGate(s,instrument);
   if(gate!=0) return(gate);
   if(w.fault) return(30);
   if(!s.feed_online || s.ask[instrument]-s.bid[instrument]>UstsExecSpreadCap(instrument)) return(11);
   for(int i=0;i<w.order_count;i++) if(w.orders[i].instrument==instrument && w.orders[i].remaining>0) return(28);
   if(UstsPaperPositionCount(s)+UstsExecReservedSlots(w)+2>5) return(31);
   if(w.order_count>=USTS_EXEC_ORDERS || w.operation_count>=USTS_EXEC_OPERATIONS || w.fill_count>=USTS_EXEC_FILLS) return(32);
   if(!retry && w.rejected_setup[instrument]==UstsExecSetup(s,d,research,instrument)) return(34);
   for(int i=0;i<5;i++) if(s.positions[i].open && s.feeds[s.positions[i].instrument].last_msc!=s.now_msc) return(33);
   return(0);
  }
bool UstsExecCancel(UstsPaperSystem &s,UstsExecBook &w,const long id,const int reason)
  {
   int n=UstsExecFind(w,id); if(n<0) return(false);
   if(UstsExecTerminal(w.orders[n])) return(true);
   if(w.orders[n].cancel_op!=0) return(true);
   long op=UstsExecOperationStart(s,w,id,2,0); if(op==0) return(false);
   w.orders[n].cancel_op=op; w.orders[n].cancel_reason=reason; w.orders[n].state=3;
   UstsExecLog(w,s.now_msc,id,4,w.orders[n].remaining,0,reason); UstsExecReserve(s,w); return(true);
  }
bool UstsExecAmend(UstsPaperSystem &s,UstsExecBook &w,const long id)
  {
   int n=UstsExecFind(w,id); if(n<0) return(false); UstsExecOrder o=w.orders[n];
   if((o.state!=1 && o.state!=2) || o.uncertain || o.kind==0 || o.remaining<=0 || !s.feed_online || s.feeds[o.instrument].last_msc!=s.now_msc) return(false);
   int prior=UstsExecFindOp(w,o.amend_op); if(prior>=0 && w.operations[prior].state!=1) return(false);
   long price=o.trigger-o.side;
   if(price<100 || (o.kind==2 && o.side*(price-(o.side==1?s.ask[o.instrument]:s.bid[o.instrument]))<=0)) return(false);
   long op=UstsExecOperationStart(s,w,id,3,price); if(op==0) return(false);
   w.orders[n].amend_op=op; w.orders[n].venue_trigger=price;
   UstsExecLog(w,s.now_msc,id,7,o.remaining,price,0); return(true); // effective trigger/risk do NOT change before observation
  }
bool UstsExecAckSubmit(UstsPaperSystem &s,UstsExecBook &w,const long id,const long opid,const long context,const bool accepted)
  {
   int n=UstsExecFind(w,id),p=UstsExecFindOp(w,opid);
   if(n<0 || p<0 || w.operations[p].kind!=1 || w.operations[p].order_id!=id || w.operations[p].context!=context) { w.fault=true; return(false); }
   if(w.operations[p].state==1) { if(w.operations[p].outcome!=(accepted?1:2)) w.fault=true; return(!w.fault); }
   w.operations[p].state=1; w.operations[p].outcome=accepted?1:2;
   if(accepted)
     {
      UstsS2IntentReceipt(s.intents,"synthetic-paper","paper",1,s.context,id);
      if(!UstsExecTerminal(w.orders[n])) { w.orders[n].state=w.orders[n].cancel_op?3:(w.orders[n].filled?2:1); w.orders[n].uncertain=false; }
     }
   else
     {
      if(w.orders[n].filled>0) { w.fault=true; w.orders[n].uncertain=true; UstsExecReserve(s,w); return(false); }
      if(!UstsExecTerminal(w.orders[n]))
        { w.orders[n].retired+=w.orders[n].remaining; w.orders[n].remaining=0; w.orders[n].state=6; w.orders[n].uncertain=false; w.rejected_setup[w.orders[n].instrument]=w.orders[n].setup_key; }
     }
   UstsExecLog(w,s.now_msc,id,2,0,0,accepted?1:2); UstsExecReserve(s,w); return(true);
  }
bool UstsExecAckAmend(UstsPaperSystem &s,UstsExecBook &w,const long id,const long opid,const long context,const long price)
  {
   int n=UstsExecFind(w,id),p=UstsExecFindOp(w,opid);
   if(n<0 || p<0 || w.operations[p].kind!=3 || w.operations[p].order_id!=id || w.operations[p].context!=context || w.operations[p].price!=price) { w.fault=true; return(false); }
   if(w.operations[p].state==1) return(true);
   w.operations[p].state=1; w.operations[p].outcome=1;
   if(!UstsExecTerminal(w.orders[n])) { w.orders[n].trigger=price; w.orders[n].worst_entry=price+w.orders[n].side*UstsExecSlipCap(w.orders[n].instrument); }
   UstsExecLog(w,s.now_msc,id,8,w.orders[n].remaining,price,0); UstsExecReserve(s,w); return(true);
  }
bool UstsExecAckCancel(UstsPaperSystem &s,UstsExecBook &w,const long id,const long opid,const long context,const long cumulative_filled)
  {
   int n=UstsExecFind(w,id),p=UstsExecFindOp(w,opid);
   if(n<0 || p<0 || w.operations[p].kind!=2 || w.operations[p].order_id!=id || w.operations[p].context!=context || cumulative_filled!=w.orders[n].filled)
     { w.fault=true; if(n>=0) w.orders[n].uncertain=true; UstsExecReserve(s,w); return(false); }
   if(w.operations[p].state==1) return(true);
   w.operations[p].state=1; w.operations[p].outcome=w.orders[n].remaining>0?1:2;
   if(w.orders[n].remaining>0)
     { w.orders[n].retired+=w.orders[n].remaining; w.orders[n].remaining=0; w.orders[n].state=w.orders[n].cancel_reason==4?7:5; }
   w.orders[n].uncertain=false;
   UstsExecLog(w,s.now_msc,id,5,0,0,w.operations[p].outcome); UstsExecReserve(s,w); return(true);
  }
void UstsExecHoldReport(UstsPaperSystem &s,UstsExecBook &w,const long nonce,const long id,const int instrument,const long context,const long units,const long price,const long observed_msc)
  {
   w.fault=true; w.unapplied_reports++;
   int n=UstsExecFind(w,id); if(n>=0) w.orders[n].uncertain=true;
   if(w.report_count<16)
     {
      int r=w.report_count++; w.held_reports[r].nonce=nonce; w.held_reports[r].order_id=id;
      w.held_reports[r].original_context=context; w.held_reports[r].instrument=instrument; w.held_reports[r].position_id=0;
      w.held_reports[r].units=units; w.held_reports[r].price=price; w.held_reports[r].observed_msc=observed_msc;
     }
   else w.report_overflow++;
   UstsExecReserve(s,w);
  }
bool UstsExecFillFact(UstsPaperSystem &s,UstsExecBook &w,const long nonce,const long id,const int instrument,const long context,const long units,const long price,const long observed_msc)
  {
   for(int j=0;j<w.fill_count;j++) if(w.fills[j].nonce==nonce)
     {
      bool same=w.fills[j].order_id==id && w.fills[j].instrument==instrument && w.fills[j].original_context==context
                && w.fills[j].units==units && w.fills[j].price==price && w.fills[j].observed_msc==observed_msc;
      if(!same) UstsExecHoldReport(s,w,nonce,id,instrument,context,units,price,observed_msc);
      return(same);
     }
   int n=UstsExecFind(w,id),slot=-1; for(int j=0;j<5;j++) if(!s.positions[j].open && slot<0) slot=j;
   if(n<0 || nonce<1 || nonce>2147483647 || units<1 || price<100 || price>1000000000 || w.fill_count>=USTS_EXEC_FILLS || slot<0)
     { UstsExecHoldReport(s,w,nonce,id,instrument,context,units,price,observed_msc); return(false); }
   UstsExecOrder o=w.orders[n];
   if(o.instrument!=instrument || o.context!=context || units>o.remaining || o.fill_events>=2 || (o.fill_events==1 && units!=o.remaining) || observed_msc<o.submitted_msc || observed_msc>s.now_msc)
     { UstsExecHoldReport(s,w,nonce,id,instrument,context,units,price,observed_msc); return(false); }
   int j=w.fill_count++; long child=1001+j;
   w.fills[j].nonce=nonce; w.fills[j].order_id=id; w.fills[j].original_context=context; w.fills[j].instrument=instrument;
   w.fills[j].position_id=child; w.fills[j].units=units; w.fills[j].price=price; w.fills[j].observed_msc=observed_msc;
   s.positions[slot].open=true; s.positions[slot].id=child; s.positions[slot].instrument=instrument; s.positions[slot].side=o.side;
   s.positions[slot].entry=price; s.positions[slot].stop=o.stop; long distance=o.side*(price-o.stop);
   if(distance<=0) { distance=1; w.fault=true; } // preserve supplied fill and original stop; never widen to hide slippage
   s.positions[slot].initial_distance=distance; s.positions[slot].target=price+o.side*2*distance;
   s.positions[slot].units=units; s.positions[slot].opened_msc=observed_msc; s.positions[slot].margin=units*20;
   s.cash_cents-=2*units;
   w.orders[n].filled+=units; w.orders[n].remaining-=units; w.orders[n].fill_events++; w.orders[n].next_fill_msc=s.now_msc+1000;
   if(w.orders[n].remaining==0)
     {
      w.orders[n].state=4; w.orders[n].venue_state=4; w.orders[n].uncertain=false;
      UstsS2ReconcileSimulatedIntent(s.intents,"synthetic-paper","paper",1,s.context,id,1,true);
     }
   else if(!o.uncertain) w.orders[n].state=o.cancel_op?3:2;
   UstsExecReserve(s,w); UstsPaperMark(s);
   long individual=(UstsDecisionAbs(o.worst_entry-o.stop)+5)*w.orders[n].remaining;
   for(int f=0;f<w.fill_count;f++) if(w.fills[f].order_id==id)
      for(int k=0;k<5;k++) if(s.positions[k].open && s.positions[k].id==w.fills[f].position_id)
         { long exposed=o.side*(s.positions[k].entry-s.positions[k].stop); if(exposed<0) exposed=0; individual+=(exposed+5)*s.positions[k].units; }
   if(o.side*(price-o.trigger)>UstsExecSlipCap(instrument) || UstsPaperRiskLimits(s.equity_cents,individual,UstsPaperOpenRisk(s),UstsPaperMargin(s))!=0) w.fault=true;
   UstsPaperLog(s,4,instrument,0,child); UstsExecLog(w,s.now_msc,id,3,units,price,w.fault?1:0);
   if(s.feed_online && s.feeds[instrument].last_msc==s.now_msc) UstsPaperManage(s,instrument);
   UstsPaperMark(s); return(true);
  }
bool UstsExecObserve(UstsPaperSystem &s,UstsExecBook &w,const long id)
  {
   int n=UstsExecFind(w,id); if(n<0) return(false); UstsExecOrder o=w.orders[n];
   int p=UstsExecFindOp(w,o.submit_op); if(p<0) return(false);
   if(!UstsExecAckSubmit(s,w,id,o.submit_op,w.operations[p].context,o.venue_state!=6)) return(false);
   p=UstsExecFindOp(w,o.amend_op);
   if(p>=0 && w.operations[p].state!=1 && w.operations[p].price==o.venue_trigger)
      UstsExecAckAmend(s,w,id,o.amend_op,w.operations[p].context,o.venue_trigger);
   p=UstsExecFindOp(w,o.cancel_op);
   if(p>=0 && (o.venue_state==5 || o.venue_state==7 || o.venue_state==4))
      if(!UstsExecAckCancel(s,w,id,o.cancel_op,w.operations[p].context,o.filled)) return(false);
   UstsExecLog(w,s.now_msc,id,10,o.remaining,o.venue_trigger,0); UstsExecReserve(s,w); return(true);
  }
void UstsExecRestart(UstsPaperSystem &s,UstsExecBook &w)
  {
   for(int i=0;i<w.order_count;i++) if(!UstsExecTerminal(w.orders[i])) { w.orders[i].state=8; w.orders[i].uncertain=true; }
   for(int i=0;i<w.operation_count;i++) if(w.operations[i].state!=1) w.operations[i].state=2;
   UstsExecReserve(s,w); UstsExecLog(w,s.now_msc,0,9,0,0,0);
  }
bool UstsExecSubmit(UstsPaperSystem &s,UstsExecBook &w,const UstsPaperPosition &candidate,const int strategy,const long setup,const long retry_parent)
  {
   int instrument=candidate.instrument;
   if(instrument<0 || instrument>9 || (candidate.side!=1 && candidate.side!=-1) || candidate.units<1 || candidate.units>10000000
      || candidate.entry<100 || candidate.entry>999999900 || candidate.stop<100 || candidate.stop>1000000000) return(false);
   int kind=strategy==1?2:strategy==2?1:0;
   long trigger=candidate.entry+(kind==2?2*candidate.side:kind==1?-2*candidate.side:0);
   long worst=trigger+candidate.side*UstsExecSlipCap(instrument),distance=candidate.side*(worst-candidate.stop);
   if(candidate.units<1 || distance<=0 || w.order_count>=USTS_EXEC_ORDERS || w.operation_count>=USTS_EXEC_OPERATIONS) return(false);
   long projected=s.equity_cents-(2+s.ask[instrument]-s.bid[instrument]+UstsExecSlipCap(instrument))*candidate.units;
   int risk=UstsPaperRiskLimits(projected,(distance+5)*candidate.units,UstsPaperOpenRisk(s)+(distance+5)*candidate.units,UstsPaperMargin(s)+candidate.units*20);
   if(risk!=0) { s.last_gate=risk; return(false); }
   UstsS2IntentProposal p; p.account_scope="synthetic-paper"; p.environment="paper"; p.context=s.context; p.config_version=1;
   p.request_id=s.intents.last_request_id+1; p.observed_msc=s.now_msc; p.kind=USTS_S2_INTENT_ENTRY; p.instrument_index=instrument; p.reference_id=0;
   if(UstsS2RecordIntent(s.intents,p)!=USTS_S2_INTENT_OK) { s.last_gate=18; return(false); }
   int n=w.order_count++; w.orders[n].id=p.request_id; w.orders[n].context=s.context; w.orders[n].instrument=instrument;
   w.orders[n].side=candidate.side; w.orders[n].kind=kind; w.orders[n].strategy=strategy; w.orders[n].state=0;
   w.orders[n].units=candidate.units; w.orders[n].remaining=candidate.units; w.orders[n].filled=0; w.orders[n].retired=0;
   w.orders[n].requested_price=trigger; w.orders[n].trigger=trigger; w.orders[n].stop=candidate.stop; w.orders[n].worst_entry=worst;
   w.orders[n].submitted_msc=s.now_msc; w.orders[n].expires_msc=s.now_msc+5000; w.orders[n].next_fill_msc=s.now_msc+500;
   w.orders[n].setup_key=setup; w.orders[n].retry_parent=retry_parent; w.orders[n].retry_count=retry_parent?1:0;
   w.orders[n].partial=w.next_partial; w.next_partial=false; w.orders[n].venue_state=w.next_reject?6:1; w.next_reject=false; w.orders[n].venue_trigger=trigger;
   w.orders[n].submit_op=UstsExecOperationStart(s,w,p.request_id,1,trigger);
   if(s.unknown_next || w.next_unknown)
     { s.unknown_next=false; w.next_unknown=false; w.orders[n].state=8; w.orders[n].uncertain=true; int op=UstsExecFindOp(w,w.orders[n].submit_op); w.operations[op].state=2; }
   w.last_created_id=p.request_id; UstsExecReserve(s,w); UstsExecLog(w,s.now_msc,p.request_id,1,candidate.units,trigger,kind); return(true);
  }
bool UstsExecEvaluate(UstsPaperSystem &s,UstsDecisionBook &d,const bool research,UstsExecBook &w,const int instrument,const long retry_parent)
  {
   int gate=UstsExecGate(s,d,research,w,instrument,retry_parent>0);
   if(gate!=0) { s.evaluated++; s.refused++; s.last_gate=gate; UstsPaperLog(s,3,instrument,gate,0); return(false); }
   UstsPaperSystem proposal=s; proposal.unknown_next=false;
   if(research) { UstsDecisionBook preview=d; UstsDecisionEvaluate(proposal,preview,instrument); }
   else UstsPaperEvaluate(proposal,instrument);
   s.evaluated++; s.last_gate=proposal.last_gate;
   if(proposal.accepted==s.accepted)
     { s.refused++; UstsPaperLog(s,3,instrument,s.last_gate,0); return(false); }
   UstsPaperPosition candidate=s.positions[0]; bool found=false;
   for(int i=0;i<5;i++) if(proposal.positions[i].open && proposal.positions[i].id==s.intents.last_request_id+1) { candidate=proposal.positions[i]; found=true; }
   if(!found || !UstsExecSubmit(s,w,candidate,research?d.insight[instrument].strategy:0,UstsExecSetup(s,d,research,instrument),retry_parent))
     { s.refused++; UstsPaperLog(s,3,instrument,s.last_gate,0); return(false); }
   s.accepted++; s.last_gate=0; UstsPaperLog(s,3,instrument,0,w.last_created_id); return(true);
  }
void UstsExecAdapter(UstsPaperSystem &s,UstsExecBook &w)
  {
   if(w.hold) return;
   for(int i=0;i<w.order_count;i++)
     {
      UstsExecOrder o=w.orders[i]; if(o.uncertain || o.state==8) continue;
      int p=UstsExecFindOp(w,o.submit_op);
      if(p>=0 && w.operations[p].state!=1 && s.now_msc>=w.operations[p].due_msc)
         UstsExecAckSubmit(s,w,o.id,o.submit_op,w.operations[p].context,o.venue_state!=6);
      o=w.orders[i];
      p=UstsExecFindOp(w,o.amend_op);
      if(p>=0 && w.operations[p].state!=1 && s.now_msc>=w.operations[p].due_msc)
         UstsExecAckAmend(s,w,o.id,o.amend_op,w.operations[p].context,o.venue_trigger);
      o=w.orders[i];
      if(UstsExecTerminal(o))
        { int c=UstsExecFindOp(w,o.cancel_op); if(c>=0 && w.operations[c].state!=1 && s.now_msc>=w.operations[c].due_msc) UstsExecAckCancel(s,w,o.id,o.cancel_op,w.operations[c].context,o.filled); continue; }
      bool race=o.cancel_op!=0 && w.next_cancel_race;
      long price=o.side==1?s.ask[o.instrument]:s.bid[o.instrument];
      bool touched=o.kind==0 || (o.kind==1 && o.side*(price-o.venue_trigger)<=0) || (o.kind==2 && o.side*(price-o.venue_trigger)>=0);
      if(o.state!=0 && o.remaining>0 && (!o.cancel_op || race) && s.feed_online && s.feeds[o.instrument].last_msc==s.now_msc && s.now_msc>=o.next_fill_msc && touched)
        {
         long units=o.partial && o.fill_events==0 && o.remaining>1 ? o.remaining/2:o.remaining;
         if(w.next_overslip) { price=o.trigger+o.side*(UstsExecSlipCap(o.instrument)+1); w.next_overslip=false; }
         if(race) w.next_cancel_race=false;
         UstsExecFillFact(s,w,w.fill_count+1,o.id,o.instrument,o.context,units,price,s.now_msc);
        }
      o=w.orders[i]; p=UstsExecFindOp(w,o.cancel_op);
      if(p>=0 && w.operations[p].state!=1 && s.now_msc>=w.operations[p].due_msc)
        {
         w.orders[i].venue_state=o.remaining>0?(o.cancel_reason==4?7:5):4;
         if(w.next_lost_cancel && o.remaining>0)
           { w.next_lost_cancel=false; w.orders[i].state=8; w.orders[i].uncertain=true; w.operations[p].state=2; UstsExecReserve(s,w); }
         else UstsExecAckCancel(s,w,o.id,o.cancel_op,w.operations[p].context,o.filled);
        }
     }
  }
void UstsExecCycle(UstsPaperSystem &s,UstsDecisionBook &d,const bool research,UstsExecBook &w)
  {
   for(int i=0;i<w.order_count;i++)
     {
      UstsExecOrder o=w.orders[i]; if(UstsExecTerminal(o) || o.uncertain) continue;
      int reason=0;
      if(s.requested_mode!=1) reason=2;
      else if(s.instruments.active_index!=o.instrument) reason=3;
      else if(s.now_msc>=o.expires_msc) reason=4;
      else if(!s.feed_online || s.ask[o.instrument]-s.bid[o.instrument]>UstsExecSpreadCap(o.instrument)) reason=5;
      else if(w.fault || s.drawdown_latched || s.target_latched || s.audit_fault || s.storage_fault || !s.day_known) reason=6;
      else if(research && o.filled==0 && (d.insight[o.instrument].gate==20 || d.insight[o.instrument].gate==21 || d.insight[o.instrument].gate==22 || d.insight[o.instrument].gate==25 || (d.insight[o.instrument].direction!=0 && d.insight[o.instrument].direction!=o.side))) reason=6;
      if(o.filled>0 && o.remaining>0)
        {
         bool open=false; for(int j=0;j<5;j++) if(s.positions[j].open)
            for(int f=0;f<w.fill_count;f++) if(w.fills[f].order_id==o.id && w.fills[f].position_id==s.positions[j].id) open=true;
         if(!open) reason=7;
        }
      if(reason) UstsExecCancel(s,w,o.id,reason);
     }
   UstsExecAdapter(s,w); UstsExecReserve(s,w);
   int selected=s.instruments.active_index;
   if(selected>=0 && s.feeds[selected].last_msc==s.now_msc && s.feeds[selected].windows[0].completed_now)
      UstsExecEvaluate(s,d,research,w,selected,0);
  }
bool UstsExecCommand(UstsPaperSystem &s,UstsDecisionBook &d,const bool research,UstsExecBook &w,const int command,const int value)
  {
   if(command==11)
     {
      if(value==1) w.next_partial=true; else if(value==2) w.next_reject=true; else if(value==3) w.next_unknown=true;
      else if(value==4) w.next_cancel_race=true; else if(value==5) w.next_lost_cancel=true; else if(value==6) w.next_overslip=true; else return(false);
      return(true);
     }
   if(command==12) return(UstsExecCancel(s,w,value,1));
   if(command==13) return(UstsExecAmend(s,w,value));
   if(command==14) return(UstsExecObserve(s,w,value));
   if(command==15) { if(value!=0 && value!=1) return(false); w.hold=value==1; return(true); }
   if(command==16) { for(int i=0;i<w.order_count;i++) if(!UstsExecTerminal(w.orders[i])) UstsExecCancel(s,w,w.orders[i].id,1); return(true); }
   if(command==17)
     {
      int n=UstsExecFind(w,value); if(n<0) return(false); UstsExecOrder o=w.orders[n];
      if(o.state!=6 || o.retry_used || o.retry_count!=0 || s.instruments.active_index!=o.instrument || o.setup_key!=UstsExecSetup(s,d,research,o.instrument)) return(false);
      if(!UstsExecEvaluate(s,d,research,w,o.instrument,o.id)) return(false);
      w.orders[n].retry_used=true; return(true);
     }
   if(command==8) return(false); // a lost acknowledgement does NOT prove never sent
   if(!UstsPaperCommand(s,command,value)) return(false);
   if(command==3) { if(research) UstsDecisionRestart(d); UstsExecRestart(s,w); }
   if((command==1 && value==0) || command==10)
      for(int i=0;i<w.order_count;i++) if(!UstsExecTerminal(w.orders[i]) && !w.orders[i].uncertain) UstsExecCancel(s,w,w.orders[i].id,2);
   return(true);
  }
#endif // USTS_PAPER_EXECUTION_MQH
