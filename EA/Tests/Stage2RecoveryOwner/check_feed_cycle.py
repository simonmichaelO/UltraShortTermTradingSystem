"""Ten-feed management-first coordinator; supplied fiction only, no terminal/runtime evidence."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import check_management_cycle as managed
owner=managed.owner
HEADER=owner.ROOT.parent/'Integration/UstsFeedManagementCycle.mqh'
INCLUDES=[r'#include <USTS\Integration\UstsManagementCycle.mqh>',r'#include <USTS\Data\UstsQuoteIngress.mqh>']
MUTATIONS=[
 ('grant entries','r.entry_blocked=true;','r.entry_blocked=false;'),
 ('allow nested feed work','if(m_running) return;','if(false) return;'),
 ('allow reconfiguration','if(m_used || m_running)','if(m_running)'),
 ('accept duplicate symbol bindings','if(config.symbols[i]==config.symbols[j])','if(false)'),
 ('ignore configured cursor floors','config.floors[i]))','0))'),
 ('starve tenth instrument','m_next=(m_next+1)%10','m_next=(m_next+1)%9'),
 ('never advance failed slot','else UstsS2IngressFault(m_feeds[index]);','else { UstsS2IngressFault(m_feeds[index]); m_next=index; }'),
 ('retry faulted feeds','if(!m_feeds[index].fault)','if(true)'),
 ('skip configured scope check','m_config.scope!=scope','false'),
 ('skip configured environment check','m_config.environment!=environment','false'),
 ('skip configured version check','m_config.config!=config','false'),
 ('select quotes before management','      m_management.Run(','      quotes.Select(0); m_management.Run('),
 ('process batch twice','if(report.selected) UstsS2IngestQuotes(m_feeds[index],quotes,now,age,report.quotes);','if(report.selected) { UstsS2IngestQuotes(m_feeds[index],quotes,now,age,report.quotes); UstsS2IngestQuotes(m_feeds[index],quotes,now,age,report.quotes); }'),
 ('latch running after first run','      m_running=false;\n     }','      m_running=true;\n     }'),
 ('hide local feed fault','status.fault=m_feeds[index].fault;','status.fault=false;'),
]
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--cxx',default='g++');args=parser.parse_args()
 pure,adapters,fixture,source,cycle=managed.load()
 owner.native.combine(owner.native.CASES['ticks'])
 pipeline=(owner.ROOT.parent/'Data/UstsTickPipeline.mqh').read_text(encoding='ascii')
 ingress=(owner.ROOT.parent/'Data/UstsQuoteIngress.mqh').read_text(encoding='ascii')
 ingress_inc=r'#include <USTS\Data\UstsTickPipeline.mqh>'
 ingress_calls=owner.native.CASES['ticks']['calls']|{'UstsS2InitIngressBatch','UstsS2InitIngressReport','UstsS2InitQuoteIngress','UstsS2SameIngressBatch','UstsS2IngressFault','UstsS2IngestQuotes','Observe','StringLen'}
 owner.native.check_source(ingress,['#ifndef USTS_S2_QUOTE_INGRESS_MQH','#define USTS_S2_QUOTE_INGRESS_MQH',ingress_inc,'#define USTS_S2_INGRESS_CAPACITY 64','#define USTS_S2_INGRESS_LONG_MAX 9223372036854775807','#endif'],ingress_calls)
 ingress=ingress.replace(ingress_inc,'',1)
 feed=HEADER.read_text(encoding='ascii')
 calls=owner.CALLS|ingress_calls|{'UstsS2InitFeedCycleReport','UstsS2InitManagementCycleReport','UstsS2FeedManagementCycle','Configure','FeedStatus','Run','Select'}
 owner.native.check_source(feed,['#ifndef USTS_S2_FEED_MANAGEMENT_CYCLE_MQH','#define USTS_S2_FEED_MANAGEMENT_CYCLE_MQH',*INCLUDES,'#endif'],calls)
 for directive in INCLUDES:
  if feed.count(directive)!=1:raise AssertionError('Feed include nonunique')
  feed=feed.replace(directive,'',1)
 memory=(owner.store.HERE/'memory_file_shim.hpp').read_text().replace('s.rfind("tickframe_cp_",0)!=0',
  '(s.rfind("tickframe_ls_",0)!=0 && s.rfind("tickframe_audit_",0)!=0 && s.rfind("tickframe_ah_",0)!=0 && s.rfind("tickframe_as_",0)!=0 && s.rfind("tickframe_ac_",0)!=0 && s.rfind("tickframe_bk_",0)!=0)')
 helpers=(owner.history.HERE/'history_checks.cpp').read_text().split('void seed(',1)[0]+(owner.HERE/'archive_fixture.hpp').read_text()
 setup=helpers+(owner.HERE/'fixture_authority.hpp').read_text()+(owner.HERE/'proof_fixture.hpp').read_text()+(owner.HERE/'proof_checks.cpp').read_text().split('int main()',1)[0]
 setup+=(owner.HERE/'daily_fixture.hpp').read_text()+(owner.HERE/'protection_fixture.hpp').read_text()+(owner.HERE/'safety_fixture.hpp').read_text()
 setup+=(owner.HERE/'feed_cycle_fixture.hpp').read_text()
 prefix=pure+memory+adapters+fixture+source+cycle+pipeline+ingress;suffix=setup+(owner.HERE/'feed_cycle_checks.cpp').read_text()
 with TemporaryDirectory(prefix='tickframe-feed-cycle-') as folder:
  temp=Path(folder);exe=owner.store.compile_source(prefix+feed+suffix,args.cxx,temp,'feed')
  output=owner.store.run(exe);print(output)
  if output!='FEED_CYCLE 275 checked; 0 failed':raise AssertionError(output)
  for label,old,new in MUTATIONS:
   if feed.count(old)!=1:raise AssertionError(label+': nonunique mutation anchor')
   exe=owner.store.compile_source(prefix+feed.replace(old,new,1)+suffix,args.cxx,temp,'feed_mutant')
   if 'FAILED ' not in owner.store.run(exe,ok=False):raise AssertionError(label+': no intended assertion failure')
   print('FEED mutation caught:',label)
  exe=owner.store.compile_source(prefix+feed+suffix,args.cxx,temp,'fresh')
  for _ in range(5):
   if owner.store.run(exe)!=output:raise AssertionError('Fresh-process mismatch')
 print(f'FEED_CYCLE {len(MUTATIONS)}/{len(MUTATIONS)} compiled/executed mutations; five stateless fresh-process repeats, no durable cursor claim')
if __name__=='__main__':main()
