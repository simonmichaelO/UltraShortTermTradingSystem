#ifndef USTS_PAPER_DAY_MQH
#define USTS_PAPER_DAY_MQH
#include <USTS\Execution\UstsPaperExecution.mqh>
#define USTS_DAY_EVENTS 64
#define USTS_DAY_HISTORY 16
// Supplied-clock fiction ONLY. No terminal/server/wall-clock APIs or broker authority.
// First install mid-day has NO proved starting equity/peak. Only contiguous supplied
// observations bracketing exact midnight with fresh complete marks may establish one.
// Cash-flow treatment is owner-deferred: retain facts, block entries, never invent rebasing.
struct UstsDaySnapshot
  { long day_key; long start; long peak; long closing; long realised; bool known; bool target; bool drawdown; };
struct UstsDayCashFact
  { long nonce; int direction; long cents; long observed_msc; };
struct UstsDayEvent
  { long sequence; long msc; int kind; int reason; long reference; };
struct UstsDayBook
  {
   long day_key; long last_server_msc; long last_observed_msc; long realised_start;
   long observed_server_msc; long deposits_reported; long withdrawals_reported;
   bool clock_online; bool clock_fault; bool policy_hold; bool coverage_known; bool audit_fault;
   int reason; int next_fault; int history_count; int cash_count; int event_count; int lost_events;
   UstsDaySnapshot history[USTS_DAY_HISTORY]; UstsDayCashFact cash[16]; UstsDayEvent events[USTS_DAY_EVENTS];
  };
void UstsDayInit(UstsPaperSystem &s,UstsDayBook &b)
  {
   b.day_key=-1; b.last_server_msc=-1; b.last_observed_msc=-1; b.realised_start=s.realised_cents;
   b.observed_server_msc=-1; b.deposits_reported=0; b.withdrawals_reported=0;
   b.clock_online=true; b.clock_fault=false; b.policy_hold=false; b.coverage_known=false; b.audit_fault=false;
   b.reason=1; b.next_fault=0; b.history_count=0; b.cash_count=0; b.event_count=0; b.lost_events=0;
   for(int i=0;i<USTS_DAY_HISTORY;i++)
     { b.history[i].day_key=-1; b.history[i].start=0; b.history[i].peak=0; b.history[i].closing=0; b.history[i].realised=0; b.history[i].known=false; b.history[i].target=false; b.history[i].drawdown=false; }
   for(int i=0;i<16;i++) { b.cash[i].nonce=0; b.cash[i].direction=0; b.cash[i].cents=0; b.cash[i].observed_msc=0; }
   for(int i=0;i<USTS_DAY_EVENTS;i++) { b.events[i].sequence=0; b.events[i].msc=0; b.events[i].kind=0; b.events[i].reason=0; b.events[i].reference=0; }
   s.day_known=false; s.requested_mode=0;
  }
void UstsDayLog(UstsPaperSystem &s,UstsDayBook &b,const int kind,const int reason,const long reference)
  {
   if(b.event_count>=USTS_DAY_EVENTS) { b.audit_fault=true; b.lost_events++; s.day_known=false; s.requested_mode=0; return; }
   int n=b.event_count++; b.events[n].sequence=n+1; b.events[n].msc=s.now_msc; b.events[n].kind=kind; b.events[n].reason=reason; b.events[n].reference=reference;
  }
void UstsDayInvalidate(UstsPaperSystem &s,UstsDayBook &b,const int reason)
  {
   bool changed=b.reason!=reason || s.day_known;
   b.coverage_known=false; b.reason=reason; s.day_known=false; s.requested_mode=0;
   if(changed) UstsDayLog(s,b,2,reason,b.day_key);
  }
bool UstsDayReady(const UstsPaperSystem &s,const UstsDayBook &b,const UstsExecBook &x)
  {
   if(b.clock_fault || b.policy_hold || b.audit_fault || s.audit_fault || s.storage_fault || x.fault || x.unapplied_reports>0 || s.pending_id!=0) return(false);
   for(int i=0;i<x.order_count;i++) if(x.orders[i].remaining>0 || x.orders[i].uncertain) return(false);
   for(int i=0;i<x.operation_count;i++) if(x.operations[i].state!=1) return(false);
   for(int i=0;i<10;i++) if(!s.feed_online || s.feeds[i].last_msc!=s.now_msc || s.bid[i]<100 || s.ask[i]<s.bid[i]) return(false);
   return(s.equity_cents>0 && s.equity_cents<=1000000000000);
  }
bool UstsDayObserve(UstsPaperSystem &s,UstsDayBook &b,const UstsExecBook &x,const long server_msc,const long observed_msc,const int mapping_version)
  {
   if(!b.clock_online) { UstsDayInvalidate(s,b,2); return(false); }
   if(b.clock_fault || mapping_version!=1 || observed_msc!=s.now_msc || server_msc<0 || server_msc>1000000000000
      || (b.last_observed_msc>=0 && (observed_msc<=b.last_observed_msc || server_msc-b.last_server_msc!=observed_msc-b.last_observed_msc)))
     { b.clock_fault=true; UstsDayInvalidate(s,b,5); return(false); }
   bool contiguous=b.last_observed_msc>=0 && observed_msc-b.last_observed_msc==250;
   bool midnight=server_msc%86400000==0 && contiguous && b.last_server_msc/86400000+1==server_msc/86400000;
   if(b.last_observed_msc>=0 && !contiguous) UstsDayInvalidate(s,b,6);
   b.last_server_msc=server_msc; b.last_observed_msc=observed_msc; b.observed_server_msc=server_msc;
   bool quotes=true; for(int i=0;i<10;i++) if(!s.feed_online || s.feeds[i].last_msc!=s.now_msc || s.bid[i]<100) quotes=false;
   if(!quotes) UstsDayInvalidate(s,b,3);
   if(b.policy_hold) UstsDayInvalidate(s,b,9);
   if(b.audit_fault) UstsDayInvalidate(s,b,10);
   if(!midnight || server_msc/86400000<=b.day_key) return(false);
   if(!UstsDayReady(s,b,x))
     { UstsDayInvalidate(s,b,b.policy_hold?9:b.audit_fault?10:!quotes?3:7); return(false); }
   if(b.history_count>=USTS_DAY_HISTORY || b.event_count>=USTS_DAY_EVENTS) { b.audit_fault=true; UstsDayInvalidate(s,b,10); return(false); }
   int n=b.history_count++;
   b.history[n].day_key=b.day_key; b.history[n].start=s.day_start_cents; b.history[n].peak=s.peak_cents;
   b.history[n].closing=s.equity_cents; b.history[n].realised=s.realised_cents-b.realised_start;
   b.history[n].known=b.coverage_known && s.day_known; b.history[n].target=s.target_latched; b.history[n].drawdown=s.drawdown_latched;
   b.day_key=server_msc/86400000; b.realised_start=s.realised_cents;
   s.day_start_cents=s.equity_cents; s.peak_cents=s.equity_cents;
   s.target_latched=false; s.drawdown_latched=false;
   b.coverage_known=true; b.reason=0; s.day_known=true;
   s.requested_mode=0; UstsS2ClearActive(s.instruments); // midnight never arms entries
   UstsDayLog(s,b,1,0,b.day_key);
   if(b.audit_fault) { b.coverage_known=false; b.reason=10; return(false); }
   return(true);
  }
bool UstsDayCash(UstsPaperSystem &s,UstsDayBook &b,const long nonce,const int direction,const long cents,const long observed_msc)
  {
   for(int i=0;i<b.cash_count;i++) if(b.cash[i].nonce==nonce)
     {
      bool same=b.cash[i].direction==direction && b.cash[i].cents==cents && b.cash[i].observed_msc==observed_msc;
      if(!same) { b.audit_fault=true; UstsDayInvalidate(s,b,9); }
      return(same);
     }
   if(nonce<1 || nonce>2147483647 || (direction!=1 && direction!=-1) || cents<1 || cents>10000000 || observed_msc!=s.now_msc) return(false);
   b.policy_hold=true; UstsDayInvalidate(s,b,9);
   if(b.cash_count>=16) { b.audit_fault=true; UstsDayInvalidate(s,b,10); return(false); }
   int n=b.cash_count++; b.cash[n].nonce=nonce; b.cash[n].direction=direction; b.cash[n].cents=cents; b.cash[n].observed_msc=observed_msc;
   if(direction==1) b.deposits_reported+=cents; else b.withdrawals_reported+=cents;
   UstsDayLog(s,b,3,9,nonce); return(true); // deliberately NO cash/equity/peak/target rebasing
  }
void UstsDayRestart(UstsPaperSystem &s,UstsDayBook &b)
  {
   b.last_observed_msc=-1; b.last_server_msc=-1;
   UstsDayInvalidate(s,b,b.policy_hold?9:4);
  }
void UstsDayCycle(UstsPaperSystem &s,UstsDayBook &b,const UstsExecBook &x,const long supplied_server_msc)
  {
   if(!b.clock_online) { UstsDayInvalidate(s,b,2); return; }
   long server=supplied_server_msc,observed=s.now_msc; int mapping=1;
   if(b.next_fault==1) server+=3600000; else if(b.next_fault==2) server-=3600000;
   else if(b.next_fault==3) mapping=2; else if(b.next_fault==4) observed-=250; else if(b.next_fault==5) observed+=250;
   b.next_fault=0; UstsDayObserve(s,b,x,server,observed,mapping);
  }
bool UstsDayCommand(UstsPaperSystem &s,UstsDecisionBook &d,const bool research,UstsExecBook &x,UstsDayBook &b,const int command,const int value)
  {
   if(command==18)
     { if(value!=0 && value!=1) return(false); b.clock_online=value==1; if(!b.clock_online) UstsDayInvalidate(s,b,2); return(true); }
   if(command==19) { if(value<1 || value>5) return(false); b.next_fault=value; return(true); }
   if(command==20 || command==21) return(UstsDayCash(s,b,b.cash_count+1,command==20?1:-1,value,s.now_msc));
   if(!UstsExecCommand(s,d,research,x,command,value)) return(false);
   if(command==3) UstsDayRestart(s,b);
   if(command==4 && value==0) UstsDayInvalidate(s,b,3);
   if(command==9) UstsDayInvalidate(s,b,6);
   return(true);
  }
#endif // USTS_PAPER_DAY_MQH
