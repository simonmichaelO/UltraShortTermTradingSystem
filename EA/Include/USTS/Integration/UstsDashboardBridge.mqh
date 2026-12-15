#ifndef USTS_S2_DASHBOARD_BRIDGE_MQH
#define USTS_S2_DASHBOARD_BRIDGE_MQH
#include <USTS\Risk\UstsDynamicSizer.mqh>
#define USTS_S2_OP_OFF 0
#define USTS_S2_OP_MONITOR_ONLY 1
#define USTS_S2_OP_ADVISORY 2
#define USTS_S2_OP_EMERGENCY_STOP 3
#define USTS_S2_PRESET_CONSERVATIVE 0
#define USTS_S2_PRESET_BALANCED 1
#define USTS_S2_PRESET_ACTIVE 2
#define USTS_S2_CMD_SET_OFF 1
#define USTS_S2_CMD_SET_MONITOR 2
#define USTS_S2_CMD_SET_ADVISORY 3
#define USTS_S2_CMD_SET_LIVE_AUTO 4
#define USTS_S2_CMD_SET_PRESET 5
#define USTS_S2_CMD_SET_INSTRUMENT 6
#define USTS_S2_CMD_EMERGENCY_STOP 7
#define USTS_S2_CMD_CLEAR_EMERGENCY 8
#define USTS_S2_CMD_OK 0
#define USTS_S2_CMD_ERR_REPLAY 1
#define USTS_S2_CMD_ERR_INVALID 2
#define USTS_S2_CMD_REFUSED_LIVE_LOCKED 3
#define USTS_S2_CMD_ERR_ESTOP_LATCHED 4
#define USTS_S2_CMD_ERR_APPROVAL 5
#define USTS_S2_ALERT_MAX 32
#define USTS_S2_SEV_INFO 0
#define USTS_S2_SEV_WARNING 1
#define USTS_S2_SEV_URGENT 2
#define USTS_S2_SEV_CRITICAL 3
#define USTS_S2_ALERT_NONE 0
#define USTS_S2_ALERT_MANUAL_NO_SL 1
#define USTS_S2_ALERT_EMERGENCY_EXIT 2
#define USTS_S2_ALERT_DD_WARNING 3
#define USTS_S2_ALERT_DD_THROTTLE 4
#define USTS_S2_ALERT_OPERATOR_ESTOP 5
#define USTS_S2_ALERT_LIVE_REFUSED 6
#define USTS_S2_ALERT_PROPOSAL_READY 7
// Pure offline dashboard bridge: intensity presets, safe operator command state machine,
// priority-preserving alert queue, and Adler-32 checksummed ASCII telemetry codec (Section 17).
struct UstsS2OperatorState
  {
   int mode;
   int preset;
   bool live_execution_enabled;
   long last_command_id;
   long last_approval_id;
   long live_refusal_count;
   bool instrument_enabled[USTS_S2_DS_INSTRUMENTS];
  };
struct UstsS2OperatorCommand
  {
   long command_id;
   long approval_id;
   int kind;
   int arg_int;
   bool arg_bool;
  };
struct UstsS2AlertItem
  {
   long seq;
   int severity;
   int code;
   int instrument;
   long ticket;
   long value;
  };
struct UstsS2AlertQueue
  {
   int count;
   long next_seq;
   long dropped_count;
   UstsS2AlertItem items[USTS_S2_ALERT_MAX];
  };
struct UstsS2TelemetrySnapshot
  {
   int mode;
   int preset;
   bool live_send_blocked;
   bool overall_shutdown;
   long equity_cents;
   int drawdown_bps;
   int max_drawdown_bps;
   int active_instrument;
   int regime;
   bool proposal_ready;
   int pm_actions;
   int pm_emergencies;
   long alert_seq;
  };
void UstsS2InitOperatorState(UstsS2OperatorState &s)
  {
   s.mode=USTS_S2_OP_OFF; s.preset=USTS_S2_PRESET_BALANCED;
   s.live_execution_enabled=false; s.last_command_id=0; s.last_approval_id=0;
   s.live_refusal_count=0;
   for(int i=0;i<USTS_S2_DS_INSTRUMENTS;i++) s.instrument_enabled[i]=true;
  }
void UstsS2InitOperatorCommand(UstsS2OperatorCommand &c)
  { c.command_id=0; c.approval_id=0; c.kind=0; c.arg_int=0; c.arg_bool=false; }
void UstsS2InitAlertItem(UstsS2AlertItem &a)
  { a.seq=0; a.severity=USTS_S2_SEV_INFO; a.code=USTS_S2_ALERT_NONE; a.instrument=-1; a.ticket=0; a.value=0; }
void UstsS2InitAlertQueue(UstsS2AlertQueue &q)
  {
   q.count=0; q.next_seq=1; q.dropped_count=0;
   for(int i=0;i<USTS_S2_ALERT_MAX;i++) UstsS2InitAlertItem(q.items[i]);
  }
void UstsS2InitTelemetrySnapshot(UstsS2TelemetrySnapshot &t)
  {
   t.mode=USTS_S2_OP_OFF; t.preset=USTS_S2_PRESET_BALANCED;
   t.live_send_blocked=true; t.overall_shutdown=false;
   t.equity_cents=0; t.drawdown_bps=0; t.max_drawdown_bps=0;
   t.active_instrument=-1; t.regime=-1; t.proposal_ready=false;
   t.pm_actions=0; t.pm_emergencies=0; t.alert_seq=0;
  }
bool UstsS2ApplyIntensityPreset(const int preset,UstsS2DynamicSizerConfig &cfg)
  {
   if(preset==USTS_S2_PRESET_CONSERVATIVE)
     {
      cfg.min_risk_bps=25; cfg.base_risk_bps=100; cfg.max_risk_bps=200;
      cfg.max_total_risk_bps=600; cfg.max_group_risk_bps=300; cfg.max_directional_risk_bps=200;
      cfg.loss_step_bps=25; cfg.dd_warning_bps=400; cfg.dd_throttle_bps=800; cfg.dd_reduction_bps=5000;
      return(true);
     }
   if(preset==USTS_S2_PRESET_BALANCED)
     {
      cfg.min_risk_bps=50; cfg.base_risk_bps=200; cfg.max_risk_bps=400;
      cfg.max_total_risk_bps=1200; cfg.max_group_risk_bps=600; cfg.max_directional_risk_bps=400;
      cfg.loss_step_bps=50; cfg.dd_warning_bps=500; cfg.dd_throttle_bps=1000; cfg.dd_reduction_bps=5000;
      return(true);
     }
   if(preset==USTS_S2_PRESET_ACTIVE)
     {
      cfg.min_risk_bps=100; cfg.base_risk_bps=300; cfg.max_risk_bps=800;
      cfg.max_total_risk_bps=2000; cfg.max_group_risk_bps=1000; cfg.max_directional_risk_bps=800;
      cfg.loss_step_bps=75; cfg.dd_warning_bps=600; cfg.dd_throttle_bps=1200; cfg.dd_reduction_bps=5000;
      return(true);
     }
   return(false);
  }
bool UstsS2PushAlert(UstsS2AlertQueue &q,const int severity,const int code,
                     const int instrument,const long ticket,const long value)
  {
   if(severity<USTS_S2_SEV_INFO || severity>USTS_S2_SEV_CRITICAL || code<=0) return(false);
   UstsS2AlertItem item;
   item.seq=q.next_seq; q.next_seq++;
   item.severity=severity; item.code=code; item.instrument=instrument; item.ticket=ticket; item.value=value;
   if(q.count<USTS_S2_ALERT_MAX)
     { q.items[q.count]=item; q.count++; return(true); }
   // Queue full: evict oldest slot with severity <= incoming (never evict CRITICAL for lower severity).
   int victim=-1;
   for(int i=0;i<USTS_S2_ALERT_MAX;i++)
      if(q.items[i].severity<=severity) { victim=i; break; }
   if(victim<0) { q.dropped_count++; return(false); }
   for(int i=victim;i<USTS_S2_ALERT_MAX-1;i++) q.items[i]=q.items[i+1];
   q.items[USTS_S2_ALERT_MAX-1]=item;
   q.dropped_count++;
   return(true);
  }
int UstsS2ApplyOperatorCommand(const UstsS2OperatorCommand &cmd,UstsS2OperatorState &state,
                               UstsS2DynamicSizerConfig &sizer_cfg,UstsS2AlertQueue &alerts)
  {
   state.live_execution_enabled=false;
   if(cmd.command_id<=state.last_command_id) return(USTS_S2_CMD_ERR_REPLAY);
   if(cmd.kind==USTS_S2_CMD_SET_LIVE_AUTO)
     {
      state.last_command_id=cmd.command_id;
      state.live_refusal_count++;
      state.live_execution_enabled=false;
      UstsS2PushAlert(alerts,USTS_S2_SEV_WARNING,USTS_S2_ALERT_LIVE_REFUSED,-1,0,cmd.command_id);
      return(USTS_S2_CMD_REFUSED_LIVE_LOCKED);
     }
   if(cmd.kind==USTS_S2_CMD_EMERGENCY_STOP)
     {
      state.last_command_id=cmd.command_id;
      state.mode=USTS_S2_OP_EMERGENCY_STOP;
      UstsS2PushAlert(alerts,USTS_S2_SEV_CRITICAL,USTS_S2_ALERT_OPERATOR_ESTOP,-1,0,cmd.command_id);
      return(USTS_S2_CMD_OK);
     }
   if(cmd.kind==USTS_S2_CMD_CLEAR_EMERGENCY)
     {
      if(state.mode!=USTS_S2_OP_EMERGENCY_STOP) return(USTS_S2_CMD_ERR_INVALID);
      if(cmd.approval_id<=state.last_approval_id) return(USTS_S2_CMD_ERR_APPROVAL);
      state.last_command_id=cmd.command_id;
      state.last_approval_id=cmd.approval_id;
      state.mode=USTS_S2_OP_OFF;
      return(USTS_S2_CMD_OK);
     }
   if(state.mode==USTS_S2_OP_EMERGENCY_STOP) return(USTS_S2_CMD_ERR_ESTOP_LATCHED);
   if(cmd.kind==USTS_S2_CMD_SET_OFF)
     { state.last_command_id=cmd.command_id; state.mode=USTS_S2_OP_OFF; return(USTS_S2_CMD_OK); }
   if(cmd.kind==USTS_S2_CMD_SET_MONITOR)
     { state.last_command_id=cmd.command_id; state.mode=USTS_S2_OP_MONITOR_ONLY; return(USTS_S2_CMD_OK); }
   if(cmd.kind==USTS_S2_CMD_SET_ADVISORY)
     { state.last_command_id=cmd.command_id; state.mode=USTS_S2_OP_ADVISORY; return(USTS_S2_CMD_OK); }
   if(cmd.kind==USTS_S2_CMD_SET_PRESET)
     {
      UstsS2DynamicSizerConfig trial=sizer_cfg;
      if(!UstsS2ApplyIntensityPreset(cmd.arg_int,trial) || !UstsS2DynamicSizerConfigValid(trial))
         return(USTS_S2_CMD_ERR_INVALID);
      sizer_cfg=trial;
      state.preset=cmd.arg_int;
      state.last_command_id=cmd.command_id;
      return(USTS_S2_CMD_OK);
     }
   if(cmd.kind==USTS_S2_CMD_SET_INSTRUMENT)
     {
      if(cmd.arg_int<0 || cmd.arg_int>=USTS_S2_DS_INSTRUMENTS) return(USTS_S2_CMD_ERR_INVALID);
      state.instrument_enabled[cmd.arg_int]=cmd.arg_bool;
      state.last_command_id=cmd.command_id;
      return(USTS_S2_CMD_OK);
     }
   return(USTS_S2_CMD_ERR_INVALID);
  }
long UstsS2TelemetryChecksum(const string text)
  {
   long a=1, b=0;
   for(int i=0;i<StringLen(text);i++)
     {
      a=(a+StringGetCharacter(text,i))%65521;
      b=(b+a)%65521;
     }
   return(b*65536+a);
  }
bool UstsS2EncodeDashboardTelemetry(const UstsS2TelemetrySnapshot &snap,string &out)
  {
   out="";
   if(snap.mode<USTS_S2_OP_OFF || snap.mode>USTS_S2_OP_EMERGENCY_STOP) return(false);
   if(snap.preset<USTS_S2_PRESET_CONSERVATIVE || snap.preset>USTS_S2_PRESET_ACTIVE) return(false);
   if(!snap.live_send_blocked || snap.overall_shutdown) return(false);
   if(snap.equity_cents<0 || snap.drawdown_bps<0 || snap.max_drawdown_bps<0) return(false);
   string prefix="USTS_TELEM1|"+IntegerToString(snap.mode)+"|"+IntegerToString(snap.preset)
      +"|1|0|"+IntegerToString(snap.equity_cents)+"|"+IntegerToString(snap.drawdown_bps)
      +"|"+IntegerToString(snap.max_drawdown_bps)+"|"+IntegerToString(snap.active_instrument)
      +"|"+IntegerToString(snap.regime)+"|"+(snap.proposal_ready ? "1" : "0")
      +"|"+IntegerToString(snap.pm_actions)+"|"+IntegerToString(snap.pm_emergencies)
      +"|"+IntegerToString(snap.alert_seq)+"|";
   out=prefix+IntegerToString(UstsS2TelemetryChecksum(prefix))+"\n";
   return(true);
  }
bool UstsS2VerifyDashboardTelemetry(const string text)
  {
   int n=StringLen(text);
   if(n<16 || StringGetCharacter(text,n-1)!=10) return(false);
   if(StringSubstr(text,0,12)!="USTS_TELEM1|") return(false);
   int last_pipe=-1;
   for(int i=n-2;i>=0;i--)
      if(StringGetCharacter(text,i)==124) { last_pipe=i; break; }
   if(last_pipe<12 || last_pipe>=n-2) return(false);
   string prefix=StringSubstr(text,0,last_pipe+1);
   string chk_str=StringSubstr(text,last_pipe+1,n-last_pipe-2);
   return(chk_str==IntegerToString(UstsS2TelemetryChecksum(prefix)));
  }
#endif
