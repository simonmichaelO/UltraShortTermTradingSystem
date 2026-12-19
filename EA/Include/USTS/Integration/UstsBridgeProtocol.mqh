#ifndef USTS_S2_BRIDGE_PROTOCOL_MQH
#define USTS_S2_BRIDGE_PROTOCOL_MQH
#include <USTS\Integration\UstsOperationalRuntime.mqh>
#define USTS_S2_BRIDGE_PROTO_VERSION 1
#define USTS_S2_BRIDGE_BACKOFF_MIN_MS 1000
#define USTS_S2_BRIDGE_BACKOFF_MAX_MS 30000
#define USTS_S2_BRIDGE_ACK_EXECUTED 1
#define USTS_S2_BRIDGE_ACK_CONFIRMED 2
#define USTS_S2_BRIDGE_ACK_REJECTED 3
// MT5-to-Backend Communication Bridge Protocol v1 client state machine (Priority Three).
// Handles message sequencing, duplicate/replay suppression, exponential retry backoff,
// disconnect watchdog, and canonical JSON payload encoding/parsing without external DLLs.
struct UstsS2BridgeClientState
  {
   bool configured;
   bool connected;
   string device_id;
   string account_alias;
   string source_tag;
   long next_message_id;
   long last_applied_command_id;
   long last_success_msc;
   long next_retry_msc;
   long retry_backoff_msc;
   long heartbeat_timeout_msc;
   int consecutive_failures;
   long messages_sent;
   long commands_applied;
   long commands_rejected;
  };
struct UstsS2BridgeCommandWire
  {
   bool valid;
   int protocol_version;
   long command_id;
   long approval_id;
   int kind;
   int arg_int;
   bool arg_bool;
  };
void UstsS2InitBridgeClient(UstsS2BridgeClientState &s)
  {
   s.configured=false; s.connected=false;
   s.device_id=""; s.account_alias=""; s.source_tag="SIMULATED";
   s.next_message_id=1; s.last_applied_command_id=0;
   s.last_success_msc=0; s.next_retry_msc=0;
   s.retry_backoff_msc=USTS_S2_BRIDGE_BACKOFF_MIN_MS;
   s.heartbeat_timeout_msc=15000; s.consecutive_failures=0;
   s.messages_sent=0; s.commands_applied=0; s.commands_rejected=0;
  }
void UstsS2InitBridgeCommandWire(UstsS2BridgeCommandWire &w)
  {
   w.valid=false; w.protocol_version=0; w.command_id=0; w.approval_id=0;
   w.kind=0; w.arg_int=0; w.arg_bool=false;
  }
bool UstsS2ConfigureBridgeClient(UstsS2BridgeClientState &s,const string dev_id,
                                 const string alias,const string src_tag,const long timeout_ms)
  {
   UstsS2InitBridgeClient(s);
   if(StringLen(dev_id)<1 || StringLen(alias)<1 || timeout_ms<1000) return(false);
   if(src_tag!="MT5_DEMO" && src_tag!="SIMULATED") return(false);
   s.configured=true; s.device_id=dev_id; s.account_alias=alias;
   s.source_tag=src_tag; s.heartbeat_timeout_msc=timeout_ms;
   return(true);
  }
bool UstsS2BridgeShouldAttempt(const UstsS2BridgeClientState &s,const long now_msc)
  {
   if(!s.configured) return(false);
   return(now_msc>=s.next_retry_msc);
  }
bool UstsS2BridgeIsHealthy(const UstsS2BridgeClientState &s,const long now_msc)
  {
   if(!s.configured || !s.connected || s.last_success_msc<=0) return(false);
   return(now_msc>=s.last_success_msc && (now_msc-s.last_success_msc)<=s.heartbeat_timeout_msc);
  }
void UstsS2BridgeRecordSuccess(UstsS2BridgeClientState &s,const long now_msc)
  {
   s.connected=true; s.last_success_msc=now_msc; s.next_retry_msc=now_msc;
   s.retry_backoff_msc=USTS_S2_BRIDGE_BACKOFF_MIN_MS;
   s.consecutive_failures=0; s.messages_sent++;
  }
void UstsS2BridgeRecordFailure(UstsS2BridgeClientState &s,const long now_msc)
  {
   s.consecutive_failures++;
   if(s.last_success_msc<=0 || (now_msc-s.last_success_msc)>s.heartbeat_timeout_msc)
      s.connected=false;
   s.next_retry_msc=now_msc+s.retry_backoff_msc;
   long doubled=s.retry_backoff_msc*2;
   s.retry_backoff_msc=(doubled>USTS_S2_BRIDGE_BACKOFF_MAX_MS ? USTS_S2_BRIDGE_BACKOFF_MAX_MS : doubled);
  }
long UstsS2BridgeNextMessageId(UstsS2BridgeClientState &s)
  {
   long id=s.next_message_id;
   s.next_message_id++;
   return(id);
  }
// Validate & deduplicate incoming bridge command (protocol v1, monotonic command_id, live refusal).
int UstsS2BridgeValidateCommand(UstsS2BridgeClientState &s,const UstsS2BridgeCommandWire &cmd)
  {
   if(!s.configured || !cmd.valid || cmd.protocol_version!=USTS_S2_BRIDGE_PROTO_VERSION)
     { s.commands_rejected++; return(USTS_S2_CMD_ERR_INVALID); }
   if(cmd.command_id<=s.last_applied_command_id)
     { s.commands_rejected++; return(USTS_S2_CMD_ERR_REPLAY); }
   if(cmd.kind==USTS_S2_CMD_SET_LIVE_AUTO)
     {
      s.last_applied_command_id=cmd.command_id;
      s.commands_rejected++;
      return(USTS_S2_CMD_REFUSED_LIVE_LOCKED);
     }
   s.last_applied_command_id=cmd.command_id;
   s.commands_applied++;
   return(USTS_S2_CMD_OK);
  }
bool UstsS2BuildBridgeHeartbeatJson(UstsS2BridgeClientState &s,const bool hedging,
                                    const int runtime_mode,const int selected_inst,
                                    const long balance_cents,const long equity_cents,
                                    const long margin_cents,const long daily_peak_cents,
                                    const bool daily_dd_latched,const int overall_dd_bps,
                                    const int open_positions,const long now_msc,string &json_out)
  {
   json_out="";
   if(!s.configured || equity_cents<0 || balance_cents<0 || margin_cents<0) return(false);
   long mid=UstsS2BridgeNextMessageId(s);
   json_out="{\"protocol_version\":1,\"message_id\":"+IntegerToString(mid)
      +",\"device_id\":\""+s.device_id+"\",\"account_alias\":\""+s.account_alias
      +"\",\"source\":\""+s.source_tag+"\",\"account_mode\":\"DEMO\",\"hedging\":"
      +(hedging ? "true" : "false")+",\"runtime_mode\":"+IntegerToString(runtime_mode)
      +",\"selected_instrument\":"+IntegerToString(selected_inst)
      +",\"balance_cents\":"+IntegerToString(balance_cents)
      +",\"equity_cents\":"+IntegerToString(equity_cents)
      +",\"margin_cents\":"+IntegerToString(margin_cents)
      +",\"daily_peak_cents\":"+IntegerToString(daily_peak_cents)
      +",\"daily_dd_latched\":"+(daily_dd_latched ? "true" : "false")
      +",\"overall_dd_bps\":"+IntegerToString(overall_dd_bps)
      +",\"overall_shutdown\":false,\"open_positions\":"+IntegerToString(open_positions)
      +",\"sent_msc\":"+IntegerToString(now_msc)+"}";
   return(true);
  }
bool UstsS2BuildBridgeAckJson(UstsS2BridgeClientState &s,const long command_id,
                              const int ack_status,const int runtime_mode,
                              const int error_code,const long now_msc,string &json_out)
  {
   json_out="";
   if(!s.configured || command_id<1) return(false);
   if(ack_status<USTS_S2_BRIDGE_ACK_EXECUTED || ack_status>USTS_S2_BRIDGE_ACK_REJECTED) return(false);
   long mid=UstsS2BridgeNextMessageId(s);
   string st_str=(ack_status==USTS_S2_BRIDGE_ACK_CONFIRMED ? "CONFIRMED"
                 : (ack_status==USTS_S2_BRIDGE_ACK_EXECUTED ? "EXECUTED" : "REJECTED"));
   json_out="{\"protocol_version\":1,\"message_id\":"+IntegerToString(mid)
      +",\"device_id\":\""+s.device_id+"\",\"command_id\":"+IntegerToString(command_id)
      +",\"status\":\""+st_str+"\",\"runtime_mode\":"+IntegerToString(runtime_mode)
      +",\"error_code\":"+IntegerToString(error_code)
      +",\"ack_msc\":"+IntegerToString(now_msc)+"}";
   return(true);
  }
#endif
