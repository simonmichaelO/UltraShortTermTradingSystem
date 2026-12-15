"""Integrated native completed-bucket metrics; no strategy calibration or broker evidence."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import check_management_cycle as managed
owner=managed.owner
HEADER=owner.ROOT.parent/'Integration/UstsFeedManagementCycle.mqh'
INCLUDES=[r'#include <USTS\Integration\UstsManagementCycle.mqh>',r'#include <USTS\Data\UstsQuoteIngress.mqh>']
MUTATIONS=[
 ('grant feature entries','r.status=1; r.entry_blocked=true;','r.status=1; r.entry_blocked=false;'),
 ('count cold partial bucket','if(!w.primed) {','if(false) {'),
 ('warmup too early','if(w.count<2) return(true);','if(w.count<1) return(true);'),
 ('omit path movement','UstsS2FeatureDistance(b.close_bid,prior)','0'),
 ('ignore preceding retained close','long prior=w.buckets[k-1].close_bid;','long prior=w.buckets[k].close_bid;'),
 ('include latest bucket in prior structure','if(k<w.count-1)','if(k<w.count)'),
 ('reverse structural break','latest>f.prior_high ? 1','latest>f.prior_high ? -1'),
 ('forget feature cursor','candidate.cursor=cursor;','candidate.cursor=m_instruments[index].cursor;'),
 ('process duplicate cursor','if(cursor==m_instruments[index].cursor)','if(false)'),
 ('pretend no-completion data fresh','work.frames[j].fresh=changed[j] && work.frames[j].known;','work.frames[j].fresh=(changed[j] || batch.count>0) && work.frames[j].known;'),
 ('ignore gap warmup','if(gap)\n','if(gap && false)\n'),
 ('omit intermediate rows','for(int i=0;i<batch.count;i++)','for(int i=batch.count-1;i<batch.count;i++)'),
 ('erase overflow refusal','if(a<0 || b<0 || a>USTS_S2_INGRESS_LONG_MAX-b) return(false);','if(a<0 || b<0 || a>USTS_S2_INGRESS_LONG_MAX-b) return(true);'),
 ('reject exact max addition','a>USTS_S2_INGRESS_LONG_MAX-b','a>=USTS_S2_INGRESS_LONG_MAX-b'),
 ('forget sticky feature fault','m_instruments[index].fault=true;','m_instruments[index].fault=false;'),
 ('inspect historical state as fresh','r.status=3; return(true);','r.status=3; r.fresh=true; return(true);'),
 ('skip feature consumer','m_features.Consume(index,status.cursor,report.feed.quotes,report.features);','m_features.Invalidate(index);'),
 ('consume replay as new data','if(report.feed.quotes.status==0 && report.feed.selected && report.feed.feed_attempted)','if(report.feed.selected && report.feed.feed_attempted)'),
 ('hide attempted features','report.features_attempted=true;','report.features_attempted=false;'),
 ('allow wrapper reentrancy','if(m_running) return;','if(false) return;'),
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
 features=(owner.ROOT.parent/'Intelligence/UstsCompletedFeatures.mqh').read_text(encoding='ascii')
 wrapper=(owner.ROOT.parent/'Integration/UstsMarketFeatureCycle.mqh').read_text(encoding='ascii')
 feature_inc=r'#include <USTS\Data\UstsQuoteIngress.mqh>'
 wrapper_incs=[r'#include <USTS\Integration\UstsFeedManagementCycle.mqh>',r'#include <USTS\Intelligence\UstsCompletedFeatures.mqh>']
 feature_calls=calls|{'UstsS2InitFeatureFrame','UstsS2InitFeatureReport','UstsS2ClearFeatureWindows','UstsS2FeatureWidth','UstsS2FeatureAdd','UstsS2FeatureDistance','UstsS2FeatureBucketValid','UstsS2BuildFeatureFrame','UstsS2CompletedFeatures','Fault','Invalidate','Inspect','State','Consume','UstsS2InitMarketFeatureReport','UstsS2MarketFeatureCycle','FeatureState'}
 owner.native.check_source(features,['#ifndef USTS_S2_COMPLETED_FEATURES_MQH','#define USTS_S2_COMPLETED_FEATURES_MQH',feature_inc,'#define USTS_S2_FEATURE_BUCKETS 8','#endif'],feature_calls)
 owner.native.check_source(wrapper,['#ifndef USTS_S2_MARKET_FEATURE_CYCLE_MQH','#define USTS_S2_MARKET_FEATURE_CYCLE_MQH',*wrapper_incs,'#endif'],feature_calls)
 if features.count(feature_inc)!=1:raise AssertionError('Features include nonunique')
 features=features.replace(feature_inc,'',1)
 for directive in wrapper_incs:
  if wrapper.count(directive)!=1:raise AssertionError('Wrapper include nonunique')
  wrapper=wrapper.replace(directive,'',1)
 combined=features+wrapper
 prefix=pure+memory+adapters+fixture+source+cycle+pipeline+ingress+feed;suffix=setup+(owner.HERE/'feature_checks.cpp').read_text()
 with TemporaryDirectory(prefix='tickframe-market-features-') as folder:
  temp=Path(folder);exe=owner.store.compile_source(prefix+combined+suffix,args.cxx,temp,'feed')
  output=owner.store.run(exe);print(output)
  if output!='MARKET_FEATURES 123 checked; 0 failed':raise AssertionError(output)
  for label,old,new in MUTATIONS:
   if combined.count(old)!=1:raise AssertionError(label+': nonunique mutation anchor')
   exe=owner.store.compile_source(prefix+combined.replace(old,new,1)+suffix,args.cxx,temp,'feed_mutant')
   if 'FAILED ' not in owner.store.run(exe,ok=False):raise AssertionError(label+': no intended assertion failure')
   print('FEATURE mutation caught:',label)
  exe=owner.store.compile_source(prefix+combined+suffix,args.cxx,temp,'fresh')
  for _ in range(5):
   if owner.store.run(exe)!=output:raise AssertionError('Fresh-process mismatch')
 print(f'MARKET_FEATURES {len(MUTATIONS)}/{len(MUTATIONS)} compiled/executed mutations; five stateless process repeats, no strategy/profitability or durability claim')
if __name__=='__main__':main()
