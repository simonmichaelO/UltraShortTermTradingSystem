#include <iostream>
static int bp_checked=0, bp_failed=0;
void bp_ok(const bool cond,const char *name)
  { bp_checked++; if(!cond){ bp_failed++; std::cout<<"FAILED "<<name<<"\n"; } }
int main()
  {
   UstsS2BridgeClientState s; UstsS2InitBridgeClient(s);
   bp_ok(!UstsS2ConfigureBridgeClient(s,"dev1","alias","LIVE_REAL",15000),"reject live source tag");
   bp_ok(!UstsS2ConfigureBridgeClient(s,"","alias","MT5_DEMO",15000),"reject empty device");
   bp_ok(UstsS2ConfigureBridgeClient(s,"ea-01","demo-exness","MT5_DEMO",15000),"valid configure");
   bp_ok(!UstsS2BridgeIsHealthy(s,1000),"unhealthy before first heartbeat");
   // Heartbeat JSON + success marks healthy
   string hb="";
   bp_ok(UstsS2BuildBridgeHeartbeatJson(s,true,0,0,100000,100500,1000,100500,false,0,1,1000,hb)
         && hb.find("\"protocol_version\":1")!=std::string::npos
         && hb.find("\"overall_shutdown\":false")!=std::string::npos
         && hb.find("\"account_mode\":\"DEMO\"")!=std::string::npos,"heartbeat json valid");
   UstsS2BridgeRecordSuccess(s,1000);
   bp_ok(UstsS2BridgeIsHealthy(s,1000) && UstsS2BridgeIsHealthy(s,16000),"healthy within 15s timeout");
   bp_ok(!UstsS2BridgeIsHealthy(s,16001),"unhealthy after 15s timeout");
   // Failure triggers exponential backoff (1000 -> 2000 -> 4000) and disconnects past timeout
   UstsS2BridgeRecordFailure(s,17000);
   bp_ok(!s.connected && s.consecutive_failures==1 && s.next_retry_msc==18000 && s.retry_backoff_msc==2000,"backoff 1s->2s");
   bp_ok(!UstsS2BridgeShouldAttempt(s,17500) && UstsS2BridgeShouldAttempt(s,18000),"respects next_retry_msc");
   UstsS2BridgeRecordFailure(s,18000);
   bp_ok(s.next_retry_msc==20000 && s.retry_backoff_msc==4000,"backoff 2s->4s");
   UstsS2BridgeRecordSuccess(s,20000);
   bp_ok(s.connected && s.consecutive_failures==0 && s.retry_backoff_msc==1000,"success resets backoff");
   // Command validation: protocol version, monotonic replay suppression, live auto refusal
   UstsS2BridgeCommandWire cw; UstsS2InitBridgeCommandWire(cw);
   cw.valid=true; cw.protocol_version=2; cw.command_id=1; cw.kind=USTS_S2_CMD_SET_MONITOR;
   bp_ok(UstsS2BridgeValidateCommand(s,cw)==USTS_S2_CMD_ERR_INVALID,"reject wrong proto version");
   cw.protocol_version=1; cw.kind=USTS_S2_CMD_SET_LIVE_AUTO;
   bp_ok(UstsS2BridgeValidateCommand(s,cw)==USTS_S2_CMD_REFUSED_LIVE_LOCKED,"refuse live auto command");
   cw.kind=USTS_S2_CMD_SET_MONITOR;
   bp_ok(UstsS2BridgeValidateCommand(s,cw)==USTS_S2_CMD_ERR_REPLAY,"reject duplicate command_id");
   cw.command_id=2;
   bp_ok(UstsS2BridgeValidateCommand(s,cw)==USTS_S2_CMD_OK && s.commands_applied==1,"accept fresh command");
   // ACK JSON encoding
   string ack="";
   bp_ok(UstsS2BuildBridgeAckJson(s,2,USTS_S2_BRIDGE_ACK_CONFIRMED,1,0,20500,ack)
         && ack.find("\"status\":\"CONFIRMED\"")!=std::string::npos
         && ack.find("\"command_id\":2")!=std::string::npos,"ack json valid");
   bp_ok(!UstsS2BuildBridgeAckJson(s,0,USTS_S2_BRIDGE_ACK_CONFIRMED,1,0,20500,ack),"reject bad cmd id in ack");
   std::cout<<"BRIDGE_PROTOCOL "<<bp_checked<<" checked; "<<bp_failed<<" failed\n";
   return bp_failed==0 ? 0 : 1;
  }
