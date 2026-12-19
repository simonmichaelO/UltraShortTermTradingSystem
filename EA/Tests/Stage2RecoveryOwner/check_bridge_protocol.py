"""MT5-to-Backend Communication Bridge Protocol v1 C++17 & mutation checks."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import check_management_cycle as managed
owner=managed.owner
MUTATIONS=[
 ('allow live source tag','if(src_tag!="MT5_DEMO" && src_tag!="SIMULATED") return(false);','if(false) return(false);'),
 ('skip heartbeat timeout check','return(now_msc>=s.last_success_msc && (now_msc-s.last_success_msc)<=s.heartbeat_timeout_msc);','return(now_msc>=s.last_success_msc);'),
 ('skip retry backoff doubling','long doubled=s.retry_backoff_msc*2;','long doubled=s.retry_backoff_msc;'),
 ('skip protocol version check','if(!s.configured || !cmd.valid || cmd.protocol_version!=USTS_S2_BRIDGE_PROTO_VERSION)','if(!s.configured || !cmd.valid)'),
 ('skip replay command_id check','if(cmd.command_id<=s.last_applied_command_id)','if(false)'),
 ('allow live auto command on bridge','if(cmd.kind==USTS_S2_CMD_SET_LIVE_AUTO)','if(false)'),
]
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--cxx',default='g++');args=parser.parse_args()
 pure,_,_,_,_=managed.load()
 src=(owner.ROOT.parent/'Integration/UstsBridgeProtocol.mqh').read_text(encoding='ascii')
 inc=r'#include <USTS\Integration\UstsOperationalRuntime.mqh>'
 if src.count(inc)!=1:raise AssertionError('Bridge include nonunique')
 body=src.replace(inc,'',1)
 # Minimal constants needed from UstsDashboardBridge without pulling full recovery stack
 stub='#define USTS_S2_CMD_SET_MONITOR 2\n#define USTS_S2_CMD_SET_LIVE_AUTO 4\n#define USTS_S2_CMD_OK 0\n#define USTS_S2_CMD_ERR_REPLAY 1\n#define USTS_S2_CMD_ERR_INVALID 2\n#define USTS_S2_CMD_REFUSED_LIVE_LOCKED 3\n'
 suffix=(owner.HERE/'bridge_protocol_checks.cpp').read_text()
 with TemporaryDirectory(prefix='tickframe-bridge-proto-') as d:
  temp=Path(d);exe=owner.store.compile_source(pure+stub+body+suffix,args.cxx,temp,'bp_ok')
  output=owner.store.run(exe);print(output)
  if output!='BRIDGE_PROTOCOL 17 checked; 0 failed':raise AssertionError(output)
  for label,old,new in MUTATIONS:
   if body.count(old)!=1:raise AssertionError(f'Mutation anchor nonunique: {label}')
   exe=owner.store.compile_source(pure+stub+body.replace(old,new,1)+suffix,args.cxx,temp,'bp_mut')
   if 'FAILED ' not in owner.store.run(exe,ok=False):raise AssertionError(f'Mutation {label} not caught')
   print('BRIDGE_PROTOCOL mutation caught:',label)
  exe=owner.store.compile_source(pure+stub+body+suffix,args.cxx,temp,'bp_fresh')
  for _ in range(5):
   if owner.store.run(exe)!=output:raise AssertionError('Fresh-process mismatch')
 print(f'BRIDGE_PROTOCOL {len(MUTATIONS)}/{len(MUTATIONS)} compiled/executed mutations; five stateless repeats')
if __name__=='__main__':main()
