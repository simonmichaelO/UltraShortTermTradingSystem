#ifndef USTS_S2_EXECUTION_QUALITY_MQH
#define USTS_S2_EXECUTION_QUALITY_MQH
#define USTS_S2_EQ_WINDOW 16
#define USTS_S2_EQ_PENDING_CAP 32
#define USTS_S2_EQ_LONG_MAX 9223372036854775807
#define USTS_S2_EQ_REASON_DISCONNECTED 1
#define USTS_S2_EQ_REASON_SPREAD 2
#define USTS_S2_EQ_REASON_LATENCY 4
#define USTS_S2_EQ_REASON_ENTRY_SLIP 8
#define USTS_S2_EQ_REASON_EXIT_SLIP 16
#define USTS_S2_EQ_REASON_PARTIAL_SLIP 32
#define USTS_S2_EQ_REASON_REJECTS 64
#define USTS_S2_EQ_REASON_REQUOTES 128
#define USTS_S2_EQ_REASON_MOD_FAILS 256
#define USTS_S2_EQ_REASON_FAULT 512
#define USTS_S2_SLIP_NONE 0
#define USTS_S2_SLIP_ENTRY 1
#define USTS_S2_SLIP_EXIT 2
#define USTS_S2_SLIP_PARTIAL 3
#define USTS_S2_PEND_RETAIN 0
#define USTS_S2_PEND_CANCEL_ADVISORY 1
#define USTS_S2_PEND_INVALID 2
#define USTS_S2_PEND_REASON_SAFETY 1
#define USTS_S2_PEND_REASON_EXPIRY 2
#define USTS_S2_PEND_REASON_SPREAD 4
#define USTS_S2_PEND_REASON_RELIABILITY 8
#define USTS_S2_PEND_REASON_SETUP 16
#define USTS_S2_PEND_REASON_STRUCTURE 32
#define USTS_S2_PEND_REASON_DUPLICATE 64
#define USTS_S2_PEND_REASON_INVALID 128
// Pure supplied-data execution reliability monitor & no-send pending-order advisor.
// No terminal, broker, clock, file, or order-sending APIs. entry_blocked stays true.
struct UstsS2InstrumentExecLimits
  {
   long max_spread_ticks;
   long max_entry_slippage_ticks;
   long max_exit_slippage_ticks;
   long max_partial_slippage_ticks;
   long max_latency_msc;
   int max_consecutive_rejects;
   int max_consecutive_requotes;
   int max_consecutive_mod_fails;
   int recovery_clean_required;
  };
struct UstsS2ExecutionConfig
  {
   UstsS2InstrumentExecLimits limits[10];
  };
struct UstsS2ExecutionSample
  {
   long sequence;
   long observed_msc;
   bool connected;
   long spread_ticks;
   long latency_msc;
   int slippage_kind;
   long slippage_ticks;
   bool rejected;
   bool requoted;
   bool modify_failed;
  };
struct UstsS2ExecutionReport
  {
   int status;
   bool entry_blocked;
   bool manage_existing;
   bool reliability_ok;
   bool suspended;
   bool fault;
   bool alert_required;
   int suspend_reason_mask;
   int clean_streak;
   long last_sequence;
   long last_spread_ticks;
   long median_spread_ticks;
   int spread_samples;
   int consecutive_rejects;
   int consecutive_requotes;
   int consecutive_mod_fails;
  };
struct UstsS2ExecutionSlot
  {
   bool fault;
   bool suspended;
   int suspend_reason_mask;
   int clean_streak;
   long last_sequence;
   long last_msc;
   long last_spread_ticks;
   int consecutive_rejects;
   int consecutive_requotes;
   int consecutive_mod_fails;
   int spread_count;
   long spreads[USTS_S2_EQ_WINDOW];
  };
struct UstsS2PendingOrderView
  {
   long order_id;
   int instrument;
   int direction;
   long created_msc;
   long expiry_msc;
   bool setup_valid;
   int structure_direction;
   long spread_ticks;
   long max_spread_ticks;
  };
struct UstsS2PendingDecisionRow
  {
   long order_id;
   int instrument;
   int decision;
   int reason_mask;
  };
struct UstsS2PendingReassessmentInput
  {
   long now_msc;
   bool safety_emergency;
   bool broker_suspended[10];
   int count;
   UstsS2PendingOrderView orders[USTS_S2_EQ_PENDING_CAP];
  };
struct UstsS2PendingReassessmentReport
  {
   bool evaluated;
   bool entry_blocked;
   bool live_send_blocked;
   bool emergency_assess;
   int count;
   int retain_count;
   int cancel_count;
   int invalid_count;
   UstsS2PendingDecisionRow rows[USTS_S2_EQ_PENDING_CAP];
  };
void UstsS2InitExecLimits(UstsS2InstrumentExecLimits &l)
  {
   l.max_spread_ticks=0; l.max_entry_slippage_ticks=0; l.max_exit_slippage_ticks=0;
   l.max_partial_slippage_ticks=0; l.max_latency_msc=0;
   l.max_consecutive_rejects=0; l.max_consecutive_requotes=0;
   l.max_consecutive_mod_fails=0; l.recovery_clean_required=0;
  }
void UstsS2InitExecSample(UstsS2ExecutionSample &s)
  {
   s.sequence=0; s.observed_msc=0; s.connected=false; s.spread_ticks=0; s.latency_msc=0;
   s.slippage_kind=USTS_S2_SLIP_NONE; s.slippage_ticks=0;
   s.rejected=false; s.requoted=false; s.modify_failed=false;
  }
void UstsS2InitExecReport(UstsS2ExecutionReport &r)
  {
   r.status=1; r.entry_blocked=true; r.manage_existing=true; r.reliability_ok=false;
   r.suspended=true; r.fault=true; r.alert_required=true; r.suspend_reason_mask=USTS_S2_EQ_REASON_FAULT;
   r.clean_streak=0; r.last_sequence=0; r.last_spread_ticks=0; r.median_spread_ticks=0;
   r.spread_samples=0; r.consecutive_rejects=0; r.consecutive_requotes=0; r.consecutive_mod_fails=0;
  }
void UstsS2InitPendingView(UstsS2PendingOrderView &v)
  {
   v.order_id=0; v.instrument=-1; v.direction=0; v.created_msc=0; v.expiry_msc=0;
   v.setup_valid=false; v.structure_direction=0; v.spread_ticks=0; v.max_spread_ticks=0;
  }
void UstsS2InitPendingInput(UstsS2PendingReassessmentInput &b)
  {
   b.now_msc=0; b.safety_emergency=true; b.count=0;
   for(int i=0;i<10;i++) b.broker_suspended[i]=true;
   for(int i=0;i<USTS_S2_EQ_PENDING_CAP;i++) UstsS2InitPendingView(b.orders[i]);
  }
void UstsS2InitPendingReport(UstsS2PendingReassessmentReport &r)
  {
   r.evaluated=false; r.entry_blocked=true; r.live_send_blocked=true; r.emergency_assess=true;
   r.count=0; r.retain_count=0; r.cancel_count=0; r.invalid_count=0;
   for(int i=0;i<USTS_S2_EQ_PENDING_CAP;i++)
     { r.rows[i].order_id=0; r.rows[i].instrument=-1; r.rows[i].decision=USTS_S2_PEND_INVALID; r.rows[i].reason_mask=0; }
  }
bool UstsS2ExecLimitsValid(const UstsS2InstrumentExecLimits &l)
  {
   return(l.max_spread_ticks>=0 && l.max_spread_ticks<=USTS_S2_EQ_LONG_MAX
      && l.max_entry_slippage_ticks>=0 && l.max_exit_slippage_ticks>=0
      && l.max_partial_slippage_ticks>=0 && l.max_latency_msc>=1
      && l.max_consecutive_rejects>=0 && l.max_consecutive_requotes>=0
      && l.max_consecutive_mod_fails>=0
      && l.recovery_clean_required>=1 && l.recovery_clean_required<=32);
  }
long UstsS2MedianSpread(const UstsS2ExecutionSlot &slot)
  {
   if(slot.spread_count<1 || slot.spread_count>USTS_S2_EQ_WINDOW) return(0);
   long sorted[USTS_S2_EQ_WINDOW];
   for(int i=0;i<slot.spread_count;i++) sorted[i]=slot.spreads[i];
   for(int i=1;i<slot.spread_count;i++)
     {
      long key=sorted[i]; int j=i-1;
      while(j>=0 && sorted[j]>key) { sorted[j+1]=sorted[j]; j--; }
      sorted[j+1]=key;
     }
   return(sorted[slot.spread_count/2]);
  }
class UstsS2ExecutionMonitor
  {
private:
   bool m_configured;
   UstsS2ExecutionConfig m_config;
   UstsS2ExecutionSlot m_slots[10];
   void FillReport(const int index,const int status,UstsS2ExecutionReport &r)
     {
      UstsS2ExecutionSlot s=m_slots[index];
      r.status=status; r.entry_blocked=true; r.manage_existing=true;
      r.fault=s.fault; r.suspended=s.suspended || s.fault;
      r.reliability_ok=!r.suspended && !r.fault && s.last_sequence>0;
      r.alert_required=r.suspended || r.fault;
      r.suspend_reason_mask=s.suspend_reason_mask;
      r.clean_streak=s.clean_streak; r.last_sequence=s.last_sequence;
      r.last_spread_ticks=s.last_spread_ticks;
      r.median_spread_ticks=UstsS2MedianSpread(s);
      r.spread_samples=s.spread_count;
      r.consecutive_rejects=s.consecutive_rejects;
      r.consecutive_requotes=s.consecutive_requotes;
      r.consecutive_mod_fails=s.consecutive_mod_fails;
     }
   int LatchFault(const int index,UstsS2ExecutionReport &r)
     {
      m_slots[index].fault=true; m_slots[index].suspended=true;
      m_slots[index].clean_streak=0;
      m_slots[index].suspend_reason_mask=m_slots[index].suspend_reason_mask | USTS_S2_EQ_REASON_FAULT;
      FillReport(index,1,r);
      return(1);
     }
public:
   UstsS2ExecutionMonitor(void)
     {
      m_configured=false;
      for(int i=0;i<10;i++)
        {
         UstsS2InitExecLimits(m_config.limits[i]);
         m_slots[i].fault=false; m_slots[i].suspended=false; m_slots[i].suspend_reason_mask=0;
         m_slots[i].clean_streak=0; m_slots[i].last_sequence=0; m_slots[i].last_msc=0;
         m_slots[i].last_spread_ticks=0; m_slots[i].consecutive_rejects=0;
         m_slots[i].consecutive_requotes=0; m_slots[i].consecutive_mod_fails=0;
         m_slots[i].spread_count=0;
         for(int k=0;k<USTS_S2_EQ_WINDOW;k++) m_slots[i].spreads[k]=0;
        }
     }
   bool Configure(const UstsS2ExecutionConfig &cfg)
     {
      if(m_configured) return(false);
      for(int i=0;i<10;i++) if(!UstsS2ExecLimitsValid(cfg.limits[i])) return(false);
      m_config=cfg; m_configured=true; return(true);
     }
   bool Inspect(const int index,UstsS2ExecutionReport &r)
     {
      UstsS2InitExecReport(r);
      if(!m_configured || index<0 || index>=10) return(false);
      FillReport(index,3,r); return(true);
     }
   int ObserveExecution(const int index,const UstsS2ExecutionSample &sample,UstsS2ExecutionReport &report)
     {
      UstsS2InitExecReport(report);
      if(!m_configured || index<0 || index>=10) return(1);
      if(m_slots[index].fault) { FillReport(index,1,report); return(1); }
      if(sample.sequence<1 || sample.observed_msc<1 || sample.spread_ticks<0
         || sample.latency_msc<0 || sample.slippage_ticks<0
         || sample.slippage_kind<USTS_S2_SLIP_NONE || sample.slippage_kind>USTS_S2_SLIP_PARTIAL
         || (sample.slippage_kind==USTS_S2_SLIP_NONE && sample.slippage_ticks!=0)
         || sample.sequence<m_slots[index].last_sequence
         || sample.observed_msc<m_slots[index].last_msc)
         return(LatchFault(index,report));
      if(sample.sequence==m_slots[index].last_sequence)
        { FillReport(index,2,report); return(2); }
      UstsS2ExecutionSlot cand=m_slots[index];
      UstsS2InstrumentExecLimits lim=m_config.limits[index];
      cand.last_sequence=sample.sequence; cand.last_msc=sample.observed_msc;
      cand.last_spread_ticks=sample.spread_ticks;
      if(cand.spread_count==USTS_S2_EQ_WINDOW)
        { for(int k=1;k<USTS_S2_EQ_WINDOW;k++) cand.spreads[k-1]=cand.spreads[k]; cand.spread_count--; }
      cand.spreads[cand.spread_count]=sample.spread_ticks; cand.spread_count++;
      if(sample.rejected) { if(cand.consecutive_rejects<2147483647) cand.consecutive_rejects++; }
      else cand.consecutive_rejects=0;
      if(sample.requoted) { if(cand.consecutive_requotes<2147483647) cand.consecutive_requotes++; }
      else cand.consecutive_requotes=0;
      if(sample.modify_failed) { if(cand.consecutive_mod_fails<2147483647) cand.consecutive_mod_fails++; }
      else cand.consecutive_mod_fails=0;
      int breach=0;
      if(!sample.connected) breach=breach | USTS_S2_EQ_REASON_DISCONNECTED;
      if(sample.spread_ticks>lim.max_spread_ticks) breach=breach | USTS_S2_EQ_REASON_SPREAD;
      if(sample.latency_msc>lim.max_latency_msc) breach=breach | USTS_S2_EQ_REASON_LATENCY;
      if(sample.slippage_kind==USTS_S2_SLIP_ENTRY && sample.slippage_ticks>lim.max_entry_slippage_ticks)
         breach=breach | USTS_S2_EQ_REASON_ENTRY_SLIP;
      if(sample.slippage_kind==USTS_S2_SLIP_EXIT && sample.slippage_ticks>lim.max_exit_slippage_ticks)
         breach=breach | USTS_S2_EQ_REASON_EXIT_SLIP;
      if(sample.slippage_kind==USTS_S2_SLIP_PARTIAL && sample.slippage_ticks>lim.max_partial_slippage_ticks)
         breach=breach | USTS_S2_EQ_REASON_PARTIAL_SLIP;
      if(cand.consecutive_rejects>lim.max_consecutive_rejects) breach=breach | USTS_S2_EQ_REASON_REJECTS;
      if(cand.consecutive_requotes>lim.max_consecutive_requotes) breach=breach | USTS_S2_EQ_REASON_REQUOTES;
      if(cand.consecutive_mod_fails>lim.max_consecutive_mod_fails) breach=breach | USTS_S2_EQ_REASON_MOD_FAILS;
      if(breach!=0)
        {
         cand.suspended=true; cand.clean_streak=0;
         cand.suspend_reason_mask=cand.suspend_reason_mask | breach;
        }
      else if(cand.suspended)
        {
         cand.clean_streak++;
         if(cand.clean_streak>=lim.recovery_clean_required)
           { cand.suspended=false; cand.suspend_reason_mask=0; }
        }
      m_slots[index]=cand;
      FillReport(index,0,report);
      return(0);
     }
  };
void UstsS2ReassessPendingOrders(const UstsS2PendingReassessmentInput &batch,
                                 UstsS2PendingReassessmentReport &report)
  {
   UstsS2InitPendingReport(report);
   report.evaluated=true;
   if(batch.now_msc<1 || batch.count<0 || batch.count>USTS_S2_EQ_PENDING_CAP) return;
   report.emergency_assess=batch.safety_emergency;
   report.count=batch.count;
   for(int i=0;i<batch.count;i++)
     {
      UstsS2PendingOrderView v=batch.orders[i];
      report.rows[i].order_id=v.order_id; report.rows[i].instrument=v.instrument;
      bool dup=false;
      for(int j=0;j<batch.count;j++) if(j!=i && batch.orders[j].order_id==v.order_id) dup=true;
      bool valid=v.order_id>=1 && v.instrument>=0 && v.instrument<10
         && (v.direction==1 || v.direction==-1) && v.created_msc>=1
         && v.expiry_msc>v.created_msc && v.created_msc<=batch.now_msc
         && v.structure_direction>=-1 && v.structure_direction<=1
         && v.spread_ticks>=0 && v.max_spread_ticks>=0;
      if(!valid || dup)
        {
         int mask=0;
         if(!valid) mask=mask | USTS_S2_PEND_REASON_INVALID;
         if(dup) mask=mask | USTS_S2_PEND_REASON_DUPLICATE;
         report.rows[i].decision=USTS_S2_PEND_INVALID;
         report.rows[i].reason_mask=mask;
         report.invalid_count++; report.emergency_assess=true;
         continue;
        }
      int mask=0;
      if(batch.safety_emergency) mask=mask | USTS_S2_PEND_REASON_SAFETY;
      if(batch.now_msc>=v.expiry_msc) mask=mask | USTS_S2_PEND_REASON_EXPIRY;
      if(v.spread_ticks>v.max_spread_ticks) mask=mask | USTS_S2_PEND_REASON_SPREAD;
      if(batch.broker_suspended[v.instrument]) mask=mask | USTS_S2_PEND_REASON_RELIABILITY;
      if(!v.setup_valid) mask=mask | USTS_S2_PEND_REASON_SETUP;
      if(v.structure_direction!=0 && v.structure_direction!=v.direction)
         mask=mask | USTS_S2_PEND_REASON_STRUCTURE;
      report.rows[i].reason_mask=mask;
      if(mask!=0)
        { report.rows[i].decision=USTS_S2_PEND_CANCEL_ADVISORY; report.cancel_count++; }
      else
        { report.rows[i].decision=USTS_S2_PEND_RETAIN; report.retain_count++; }
     }
  }
#endif
