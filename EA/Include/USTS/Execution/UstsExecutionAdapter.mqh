#ifndef USTS_S2_EXECUTION_ADAPTER_MQH
#define USTS_S2_EXECUTION_ADAPTER_MQH
#include <USTS\Strategies\UstsStrategyEngine.mqh>
#include <USTS\PositionManagement\UstsPositionManager.mqh>
#include <USTS\Risk\UstsDynamicSizer.mqh>
#define USTS_S2_EXEC_MAX_ACTIONS 64
#define USTS_S2_EXEC_MAX_ORDERS 32
#define USTS_S2_EXEC_STATE_PROPOSED 0
#define USTS_S2_EXEC_STATE_SUBMITTED 1
#define USTS_S2_EXEC_STATE_CONFIRMED 2
#define USTS_S2_EXEC_STATE_REJECTED 3
#define USTS_S2_EXEC_STATE_EXPIRED 4
#define USTS_S2_EXEC_KIND_NONE 0
#define USTS_S2_EXEC_KIND_ENTRY_MARKET 1
#define USTS_S2_EXEC_KIND_ENTRY_LIMIT 2
#define USTS_S2_EXEC_KIND_ENTRY_STOP 3
#define USTS_S2_EXEC_KIND_ATTACH_SL 4
#define USTS_S2_EXEC_KIND_MODIFY_SL 5
#define USTS_S2_EXEC_KIND_PARTIAL_CLOSE 6
#define USTS_S2_EXEC_KIND_CLOSE_FULL 7
#define USTS_S2_EXEC_KIND_CANCEL_PENDING 8
#define USTS_S2_FILL_FOK 1
#define USTS_S2_FILL_IOC 2
#define USTS_S2_FILL_RETURN 4
#define USTS_S2_EXEC_ERR_NONE 0
#define USTS_S2_EXEC_ERR_LIVE_FORBIDDEN 1
#define USTS_S2_EXEC_ERR_NO_RISK_TOKEN 2
#define USTS_S2_EXEC_ERR_INVALID_VOLUME 3
#define USTS_S2_EXEC_ERR_STOP_LEVEL 4
#define USTS_S2_EXEC_ERR_FREEZE_LEVEL 5
#define USTS_S2_EXEC_ERR_SPREAD 6
#define USTS_S2_EXEC_ERR_SLIPPAGE 7
#define USTS_S2_EXEC_ERR_FILL_MODE 8
#define USTS_S2_EXEC_ERR_BROKER_REJECT 9
#define USTS_S2_EXEC_ERR_CAPACITY 10
#define USTS_S2_EXEC_ERR_NOT_FOUND 11
// Broker-independent execution adapter & risk-token-gated demo execution engine
// (Priority One E & F). Enforces DEMO-ONLY execution, central risk approval token
// on every entry, volume/stop/freeze/fill-mode validation, and distinct lifecycle
// states (PROPOSED -> SUBMITTED -> CONFIRMED/REJECTED/EXPIRED). Never sends live orders.
struct UstsS2RiskApprovalToken
  {
   bool approved;
   bool demo_only;
   long token_id;
   int instrument;
   int strategy;
   int direction;
   int order_type;
   long entry_price;
   long stop_price;
   long target_price;
   long volume_units;
   long min_volume_units;
   long max_volume_units;
   long step_volume_units;
   long max_spread_ticks;
   long max_slippage_ticks;
   long stop_level_ticks;
   int allowed_fill_mask;
   long expiry_msc;
  };
struct UstsS2ExecutionAction
  {
   long action_id;
   long broker_order_id;
   long ticket;
   int instrument;
   int strategy;
   int direction;
   int kind;
   int state;
   int error_code;
   int fill_mode_used;
   long requested_price;
   long executed_price;
   long stop_price;
   long target_price;
   long volume_units;
   long submitted_msc;
   long confirmed_msc;
  };
struct UstsS2SimOrderBook
  {
   int pos_count;
   UstsS2PmPosition positions[USTS_S2_PM_MAX_POSITIONS];
   int pending_count;
   UstsS2ExecutionAction pendings[USTS_S2_EXEC_MAX_ORDERS];
   int action_count;
   UstsS2ExecutionAction actions[USTS_S2_EXEC_MAX_ACTIONS];
   long next_action_id;
   long next_ticket_id;
   bool demo_only;
   bool hedging_enabled;
   bool force_next_reject;
   long simulated_slippage_ticks;
  };
void UstsS2InitRiskToken(UstsS2RiskApprovalToken &t)
  {
   t.approved=false; t.demo_only=true; t.token_id=0;
   t.instrument=-1; t.strategy=-1; t.direction=0; t.order_type=USTS_S2_ORDER_NONE;
   t.entry_price=0; t.stop_price=0; t.target_price=0;
   t.volume_units=0; t.min_volume_units=0; t.max_volume_units=0; t.step_volume_units=0;
   t.max_spread_ticks=0; t.max_slippage_ticks=0; t.stop_level_ticks=0;
   t.allowed_fill_mask=0; t.expiry_msc=0;
  }
void UstsS2InitExecutionAction(UstsS2ExecutionAction &a)
  {
   a.action_id=0; a.broker_order_id=0; a.ticket=0;
   a.instrument=-1; a.strategy=-1; a.direction=0;
   a.kind=USTS_S2_EXEC_KIND_NONE; a.state=USTS_S2_EXEC_STATE_PROPOSED;
   a.error_code=USTS_S2_EXEC_ERR_NONE; a.fill_mode_used=0;
   a.requested_price=0; a.executed_price=0; a.stop_price=0; a.target_price=0;
   a.volume_units=0; a.submitted_msc=0; a.confirmed_msc=0;
  }
void UstsS2InitSimOrderBook(UstsS2SimOrderBook &b)
  {
   b.pos_count=0; b.pending_count=0; b.action_count=0;
   b.next_action_id=1; b.next_ticket_id=1000;
   b.demo_only=true; b.hedging_enabled=true; b.force_next_reject=false;
   b.simulated_slippage_ticks=0;
   for(int i=0;i<USTS_S2_PM_MAX_POSITIONS;i++) UstsS2InitPmPosition(b.positions[i]);
   for(int i=0;i<USTS_S2_EXEC_MAX_ORDERS;i++) UstsS2InitExecutionAction(b.pendings[i]);
   for(int i=0;i<USTS_S2_EXEC_MAX_ACTIONS;i++) UstsS2InitExecutionAction(b.actions[i]);
  }
long UstsS2NormalizeVolumeGrid(const long vol,const long min_v,const long max_v,const long step_v)
  {
   if(vol<min_v || min_v<1 || step_v<1 || max_v<min_v) return(0);
   long capped=(vol>max_v ? max_v : vol);
   long norm=(capped/step_v)*step_v;
   if(norm<min_v) return(0);
   return(norm);
  }
int UstsS2SelectFillingMode(const int allowed_mask,const int order_type)
  {
   if(order_type==USTS_S2_ORDER_LIMIT || order_type==USTS_S2_ORDER_STOP)
     {
      if((allowed_mask & USTS_S2_FILL_RETURN)!=0) return(USTS_S2_FILL_RETURN);
     }
   if((allowed_mask & USTS_S2_FILL_IOC)!=0) return(USTS_S2_FILL_IOC);
   if((allowed_mask & USTS_S2_FILL_FOK)!=0) return(USTS_S2_FILL_FOK);
   if((allowed_mask & USTS_S2_FILL_RETURN)!=0) return(USTS_S2_FILL_RETURN);
   return(0);
  }
// Central risk-token minting: the ONLY path allowed to produce a valid entry token.
bool UstsS2MintRiskApprovalToken(const bool is_demo_account,const bool gate_ok,
                                 const int instrument,
                                 const UstsS2StrategyCandidate &cand,
                                 const UstsS2SizingReport &sizing,
                                 const long min_vol,const long max_vol,const long step_vol,
                                 const long max_spread,const long max_slip,const long stop_lvl,
                                 const int fill_mask,const long expiry_msc,const long token_id,
                                 UstsS2RiskApprovalToken &out)
  {
   UstsS2InitRiskToken(out);
   if(!is_demo_account || !gate_ok || !cand.valid || !sizing.approved || sizing.overall_shutdown)
      return(false);
   if(token_id<1 || instrument<0 || instrument>=10 || (cand.direction!=1 && cand.direction!=-1)) return(false);
   long norm_vol=UstsS2NormalizeVolumeGrid(sizing.volume_units,min_vol,max_vol,step_vol);
   if(norm_vol<min_vol) return(false);
   int fm=UstsS2SelectFillingMode(fill_mask,cand.order_type);
   if(fm==0) return(false);
   out.approved=true; out.demo_only=true; out.token_id=token_id;
   out.instrument=instrument;
   out.strategy=cand.strategy; out.direction=cand.direction; out.order_type=cand.order_type;
   out.entry_price=cand.entry_price; out.stop_price=cand.stop_price; out.target_price=cand.target_price;
   out.volume_units=norm_vol; out.min_volume_units=min_vol; out.max_volume_units=max_vol;
   out.step_volume_units=step_vol; out.max_spread_ticks=max_spread;
   out.max_slippage_ticks=max_slip; out.stop_level_ticks=stop_lvl;
   out.allowed_fill_mask=fill_mask; out.expiry_msc=expiry_msc;
   return(true);
  }
int UstsS2RecordExecAction(UstsS2SimOrderBook &book,const UstsS2ExecutionAction &act)
  {
   if(book.action_count>=USTS_S2_EXEC_MAX_ACTIONS)
     {
      for(int i=0;i<USTS_S2_EXEC_MAX_ACTIONS-1;i++) book.actions[i]=book.actions[i+1];
      book.actions[USTS_S2_EXEC_MAX_ACTIONS-1]=act;
      return(USTS_S2_EXEC_MAX_ACTIONS-1);
     }
   int idx=book.action_count;
   book.actions[idx]=act;
   book.action_count++;
   return(idx);
  }
int UstsS2FindActionById(const UstsS2SimOrderBook &book,const long action_id)
  {
   for(int i=0;i<book.action_count;i++)
      if(book.actions[i].action_id==action_id) return(i);
   return(-1);
  }
int UstsS2FindSimPosition(const UstsS2SimOrderBook &book,const long ticket)
  {
   for(int i=0;i<book.pos_count;i++)
      if(book.positions[i].ticket==ticket) return(i);
   return(-1);
  }
// Step 1 of two-phase execution: Submit entry (transitions PROPOSED -> SUBMITTED or REJECTED).
// Does NOT assume fill/open position until UstsS2ConfirmExecutionAction is called!
bool UstsS2SubmitDemoEntry(UstsS2SimOrderBook &book,const int instrument,
                           const UstsS2RiskApprovalToken &token,
                           const long bid,const long ask,const long now_msc,
                           UstsS2ExecutionAction &out)
  {
   UstsS2InitExecutionAction(out);
   out.action_id=book.next_action_id; book.next_action_id++;
   out.instrument=instrument; out.strategy=token.strategy; out.direction=token.direction;
   out.submitted_msc=now_msc;
   if(token.order_type==USTS_S2_ORDER_MARKET) out.kind=USTS_S2_EXEC_KIND_ENTRY_MARKET;
   else if(token.order_type==USTS_S2_ORDER_LIMIT) out.kind=USTS_S2_EXEC_KIND_ENTRY_LIMIT;
   else if(token.order_type==USTS_S2_ORDER_STOP) out.kind=USTS_S2_EXEC_KIND_ENTRY_STOP;
   else { out.state=USTS_S2_EXEC_STATE_REJECTED; out.error_code=USTS_S2_EXEC_ERR_NO_RISK_TOKEN; UstsS2RecordExecAction(book,out); return(false); }
   if(!book.demo_only || !token.demo_only)
     { out.state=USTS_S2_EXEC_STATE_REJECTED; out.error_code=USTS_S2_EXEC_ERR_LIVE_FORBIDDEN; UstsS2RecordExecAction(book,out); return(false); }
   if(!token.approved || token.token_id<1 || instrument<0 || instrument>=10)
     { out.state=USTS_S2_EXEC_STATE_REJECTED; out.error_code=USTS_S2_EXEC_ERR_NO_RISK_TOKEN; UstsS2RecordExecAction(book,out); return(false); }
   if(bid<1 || ask<bid || (ask-bid)>token.max_spread_ticks)
     { out.state=USTS_S2_EXEC_STATE_REJECTED; out.error_code=USTS_S2_EXEC_ERR_SPREAD; UstsS2RecordExecAction(book,out); return(false); }
   long norm_vol=UstsS2NormalizeVolumeGrid(token.volume_units,token.min_volume_units,token.max_volume_units,token.step_volume_units);
   if(norm_vol<token.min_volume_units)
     { out.state=USTS_S2_EXEC_STATE_REJECTED; out.error_code=USTS_S2_EXEC_ERR_INVALID_VOLUME; UstsS2RecordExecAction(book,out); return(false); }
   long ref_p=(token.order_type==USTS_S2_ORDER_MARKET ? (token.direction==1 ? ask : bid) : token.entry_price);
   long sl_dist=(token.direction==1 ? (ref_p-token.stop_price) : (token.stop_price-ref_p));
   long tp_dist=(token.direction==1 ? (token.target_price-ref_p) : (ref_p-token.target_price));
   if(sl_dist<token.stop_level_ticks || tp_dist<token.stop_level_ticks)
     { out.state=USTS_S2_EXEC_STATE_REJECTED; out.error_code=USTS_S2_EXEC_ERR_STOP_LEVEL; UstsS2RecordExecAction(book,out); return(false); }
   int fm=UstsS2SelectFillingMode(token.allowed_fill_mask,token.order_type);
   if(fm==0)
     { out.state=USTS_S2_EXEC_STATE_REJECTED; out.error_code=USTS_S2_EXEC_ERR_FILL_MODE; UstsS2RecordExecAction(book,out); return(false); }
   if(book.force_next_reject)
     {
      book.force_next_reject=false;
      out.state=USTS_S2_EXEC_STATE_REJECTED; out.error_code=USTS_S2_EXEC_ERR_BROKER_REJECT;
      UstsS2RecordExecAction(book,out); return(false);
     }
   if(token.order_type==USTS_S2_ORDER_MARKET && book.pos_count>=USTS_S2_PM_MAX_POSITIONS)
     { out.state=USTS_S2_EXEC_STATE_REJECTED; out.error_code=USTS_S2_EXEC_ERR_CAPACITY; UstsS2RecordExecAction(book,out); return(false); }
   if(token.order_type!=USTS_S2_ORDER_MARKET && book.pending_count>=USTS_S2_EXEC_MAX_ORDERS)
     { out.state=USTS_S2_EXEC_STATE_REJECTED; out.error_code=USTS_S2_EXEC_ERR_CAPACITY; UstsS2RecordExecAction(book,out); return(false); }
   out.requested_price=ref_p; out.stop_price=token.stop_price; out.target_price=token.target_price;
   out.volume_units=norm_vol; out.fill_mode_used=fm;
   out.broker_order_id=book.next_ticket_id; book.next_ticket_id++;
   out.state=USTS_S2_EXEC_STATE_SUBMITTED;
   UstsS2RecordExecAction(book,out);
   return(true);
  }
// Submit position management action (ATTACH_SL / TRAIL_SL / PARTIAL_CLOSE / EXIT / EMERGENCY_EXIT).
// Never assumes modification/close succeeded until confirmed!
bool UstsS2SubmitPositionAction(UstsS2SimOrderBook &book,const UstsS2PmDecision &dec,
                                const long now_msc,UstsS2ExecutionAction &out)
  {
   UstsS2InitExecutionAction(out);
   out.action_id=book.next_action_id; book.next_action_id++;
   out.ticket=dec.ticket; out.instrument=dec.instrument; out.direction=dec.direction;
   out.submitted_msc=now_msc;
   if(!book.demo_only)
     { out.state=USTS_S2_EXEC_STATE_REJECTED; out.error_code=USTS_S2_EXEC_ERR_LIVE_FORBIDDEN; UstsS2RecordExecAction(book,out); return(false); }
   int pidx=UstsS2FindSimPosition(book,dec.ticket);
   if(pidx<0)
     { out.state=USTS_S2_EXEC_STATE_REJECTED; out.error_code=USTS_S2_EXEC_ERR_NOT_FOUND; UstsS2RecordExecAction(book,out); return(false); }
   if(dec.action==USTS_S2_PM_ACTION_ATTACH_SL) out.kind=USTS_S2_EXEC_KIND_ATTACH_SL;
   else if(dec.action==USTS_S2_PM_ACTION_TRAIL_SL) out.kind=USTS_S2_EXEC_KIND_MODIFY_SL;
   else if(dec.action==USTS_S2_PM_ACTION_PARTIAL_CLOSE || dec.action==USTS_S2_PM_ACTION_PARTIAL_AND_TRAIL)
      out.kind=USTS_S2_EXEC_KIND_PARTIAL_CLOSE;
   else if(dec.action==USTS_S2_PM_ACTION_EXIT || dec.action==USTS_S2_PM_ACTION_EMERGENCY_EXIT)
      out.kind=USTS_S2_EXEC_KIND_CLOSE_FULL;
   else return(false);
   UstsS2PmPosition pos=book.positions[pidx];
   if(out.kind==USTS_S2_EXEC_KIND_ATTACH_SL || out.kind==USTS_S2_EXEC_KIND_MODIFY_SL)
     {
      long dist=(pos.direction==1 ? (pos.close_price-dec.proposed_sl) : (dec.proposed_sl-pos.close_price));
      if(dist<pos.stop_level_ticks)
        { out.state=USTS_S2_EXEC_STATE_REJECTED; out.error_code=USTS_S2_EXEC_ERR_STOP_LEVEL; UstsS2RecordExecAction(book,out); return(false); }
      if(pos.has_sl && pos.freeze_level_ticks>0)
        {
         long cur_d=(pos.direction==1 ? (pos.close_price-pos.sl_price) : (pos.sl_price-pos.close_price));
         if(cur_d<=pos.freeze_level_ticks)
           { out.state=USTS_S2_EXEC_STATE_REJECTED; out.error_code=USTS_S2_EXEC_ERR_FREEZE_LEVEL; UstsS2RecordExecAction(book,out); return(false); }
        }
      out.stop_price=dec.proposed_sl;
     }
   if(out.kind==USTS_S2_EXEC_KIND_PARTIAL_CLOSE)
     {
      out.volume_units=dec.close_volume_units;
      out.stop_price=dec.proposed_sl;
     }
   if(out.kind==USTS_S2_EXEC_KIND_CLOSE_FULL) out.volume_units=pos.volume_units;
   if(book.force_next_reject)
     {
      book.force_next_reject=false;
      out.state=USTS_S2_EXEC_STATE_REJECTED; out.error_code=USTS_S2_EXEC_ERR_BROKER_REJECT;
      UstsS2RecordExecAction(book,out); return(false);
     }
   out.requested_price=pos.close_price;
   out.broker_order_id=book.next_ticket_id; book.next_ticket_id++;
   out.state=USTS_S2_EXEC_STATE_SUBMITTED;
   UstsS2RecordExecAction(book,out);
   return(true);
  }
// Step 2 of two-phase execution: Broker/OnTradeTransaction confirmation or rejection.
// ONLY here do open positions, stops, or partial/full closures actually mutate!
bool UstsS2ConfirmExecutionAction(UstsS2SimOrderBook &book,const long action_id,
                                  const bool broker_ok,const long fill_price,
                                  const long max_slippage_ticks,const long now_msc,
                                  const long min_vol,const long step_vol,
                                  const long stop_lvl,const long freeze_lvl,
                                  UstsS2ExecutionAction &out)
  {
   UstsS2InitExecutionAction(out);
   int idx=UstsS2FindActionById(book,action_id);
   if(idx<0 || book.actions[idx].state!=USTS_S2_EXEC_STATE_SUBMITTED) return(false);
   UstsS2ExecutionAction act=book.actions[idx];
   act.confirmed_msc=now_msc;
   if(!broker_ok)
     {
      act.state=USTS_S2_EXEC_STATE_REJECTED;
      act.error_code=USTS_S2_EXEC_ERR_BROKER_REJECT;
      book.actions[idx]=act; out=act;
      return(true);
     }
   long slip=(fill_price>act.requested_price ? (fill_price-act.requested_price) : (act.requested_price-fill_price));
   if(act.kind==USTS_S2_EXEC_KIND_ENTRY_MARKET && max_slippage_ticks>=0 && slip>max_slippage_ticks)
     {
      act.state=USTS_S2_EXEC_STATE_REJECTED;
      act.error_code=USTS_S2_EXEC_ERR_SLIPPAGE;
      book.actions[idx]=act; out=act;
      return(true);
     }
   act.executed_price=fill_price;
   if(act.kind==USTS_S2_EXEC_KIND_ENTRY_MARKET)
     {
      if(book.pos_count>=USTS_S2_PM_MAX_POSITIONS)
        { act.state=USTS_S2_EXEC_STATE_REJECTED; act.error_code=USTS_S2_EXEC_ERR_CAPACITY; book.actions[idx]=act; out=act; return(true); }
      UstsS2PmPosition np; UstsS2InitPmPosition(np);
      np.ticket=act.broker_order_id; np.instrument=act.instrument; np.direction=act.direction;
      np.is_manual=false; np.has_sl=true; np.partial_taken=false;
      np.entry_price=fill_price; np.close_price=fill_price; np.sl_price=act.stop_price;
      np.stop_level_ticks=stop_lvl; np.freeze_level_ticks=freeze_lvl;
      np.volume_units=act.volume_units; np.min_volume_units=min_vol; np.step_volume_units=step_vol;
      book.positions[book.pos_count]=np; book.pos_count++;
      act.ticket=np.ticket;
     }
   else if(act.kind==USTS_S2_EXEC_KIND_ENTRY_LIMIT || act.kind==USTS_S2_EXEC_KIND_ENTRY_STOP)
     {
      if(book.pending_count>=USTS_S2_EXEC_MAX_ORDERS)
        { act.state=USTS_S2_EXEC_STATE_REJECTED; act.error_code=USTS_S2_EXEC_ERR_CAPACITY; book.actions[idx]=act; out=act; return(true); }
      act.state=USTS_S2_EXEC_STATE_CONFIRMED;
      book.pendings[book.pending_count]=act; book.pending_count++;
     }
   else if(act.kind==USTS_S2_EXEC_KIND_ATTACH_SL || act.kind==USTS_S2_EXEC_KIND_MODIFY_SL)
     {
      int pidx=UstsS2FindSimPosition(book,act.ticket);
      if(pidx<0) { act.state=USTS_S2_EXEC_STATE_REJECTED; act.error_code=USTS_S2_EXEC_ERR_NOT_FOUND; book.actions[idx]=act; out=act; return(true); }
      book.positions[pidx].has_sl=true;
      book.positions[pidx].sl_price=act.stop_price;
     }
   else if(act.kind==USTS_S2_EXEC_KIND_PARTIAL_CLOSE)
     {
      int pidx=UstsS2FindSimPosition(book,act.ticket);
      if(pidx<0 || act.volume_units>=book.positions[pidx].volume_units)
        { act.state=USTS_S2_EXEC_STATE_REJECTED; act.error_code=USTS_S2_EXEC_ERR_INVALID_VOLUME; book.actions[idx]=act; out=act; return(true); }
      book.positions[pidx].volume_units-=act.volume_units;
      book.positions[pidx].partial_taken=true;
      if(act.stop_price>0) { book.positions[pidx].has_sl=true; book.positions[pidx].sl_price=act.stop_price; }
     }
   else if(act.kind==USTS_S2_EXEC_KIND_CLOSE_FULL)
     {
      int pidx=UstsS2FindSimPosition(book,act.ticket);
      if(pidx<0) { act.state=USTS_S2_EXEC_STATE_REJECTED; act.error_code=USTS_S2_EXEC_ERR_NOT_FOUND; book.actions[idx]=act; out=act; return(true); }
      for(int j=pidx;j<book.pos_count-1;j++) book.positions[j]=book.positions[j+1];
      book.pos_count--;
      UstsS2InitPmPosition(book.positions[book.pos_count]);
     }
   else if(act.kind==USTS_S2_EXEC_KIND_CANCEL_PENDING)
     {
      int oidx=-1;
      for(int j=0;j<book.pending_count;j++)
         if(book.pendings[j].broker_order_id==act.broker_order_id) { oidx=j; break; }
      if(oidx<0) { act.state=USTS_S2_EXEC_STATE_REJECTED; act.error_code=USTS_S2_EXEC_ERR_NOT_FOUND; book.actions[idx]=act; out=act; return(true); }
      for(int j=oidx;j<book.pending_count-1;j++) book.pendings[j]=book.pendings[j+1];
      book.pending_count--;
      UstsS2InitExecutionAction(book.pendings[book.pending_count]);
     }
   act.state=USTS_S2_EXEC_STATE_CONFIRMED;
   book.actions[idx]=act; out=act;
   return(true);
  }
bool UstsS2SubmitCancelPending(UstsS2SimOrderBook &book,const long broker_order_id,
                               const long now_msc,UstsS2ExecutionAction &out)
  {
   UstsS2InitExecutionAction(out);
   out.action_id=book.next_action_id; book.next_action_id++;
   out.broker_order_id=broker_order_id; out.kind=USTS_S2_EXEC_KIND_CANCEL_PENDING;
   out.submitted_msc=now_msc;
   if(!book.demo_only)
     { out.state=USTS_S2_EXEC_STATE_REJECTED; out.error_code=USTS_S2_EXEC_ERR_LIVE_FORBIDDEN; UstsS2RecordExecAction(book,out); return(false); }
   int oidx=-1;
   for(int j=0;j<book.pending_count;j++)
      if(book.pendings[j].broker_order_id==broker_order_id) { oidx=j; break; }
   if(oidx<0)
     { out.state=USTS_S2_EXEC_STATE_REJECTED; out.error_code=USTS_S2_EXEC_ERR_NOT_FOUND; UstsS2RecordExecAction(book,out); return(false); }
   out.instrument=book.pendings[oidx].instrument;
   out.state=USTS_S2_EXEC_STATE_SUBMITTED;
   UstsS2RecordExecAction(book,out);
   return(true);
  }
#endif
