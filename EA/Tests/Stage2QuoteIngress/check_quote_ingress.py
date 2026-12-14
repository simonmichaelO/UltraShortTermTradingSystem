"""Guarded native ingress + existing tick pipeline. Supplied fiction, no terminal reads."""
import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'Stage2CheckpointStore'))
import check_checkpoint_store as store
sys.path.insert(0,str(HERE.parent/'Stage2Foundation'))
import check_native_sources as native
HEADER=HERE.parents[1]/'Include/USTS/Data/UstsQuoteIngress.mqh'
INCLUDE=r'#include <USTS\Data\UstsTickPipeline.mqh>'
MUTATIONS=[
 ('grant entries','r.entry_blocked=true;','r.entry_blocked=false;'),
 ('clear sticky ingress fault','if(!s.ready || s.fault ||','if(!s.ready || false ||'),
 ('ignore second-read consistency','!UstsS2SameIngressBatch(first,second)','false'),
 ('ignore changed bid','a.rows[i].bid!=b.rows[i].bid','false'),
 ('ignore source symbol','first.symbol!=s.symbol','false'),
 ('ignore source context','first.context!=s.context','false'),
 ('ignore supplied row cursor','q.sequence!=first.before+i+1','false'),
 ('allow future quotes','q.msc>now','false'),
 ('allow stale completed batch','if(now-candidate.last_msc>age)','if(false)'),
 ('refuse freshness equality','now-candidate.last_msc>age','now-candidate.last_msc>=age'),
 ('disable replay detection','s.cached && first.after==s.cursor','false && first.after==s.cursor'),
 ('idle treated as new data','report.status=3; return(3);','report.status=0; return(0);'),
 ('publish partial batch before freshness','if(now-candidate.last_msc>age)','s.pipeline=candidate; if(now-candidate.last_msc>age)'),
 ('lose intermediate completions','work.outputs[i].windows[j]=candidate.windows[j];','work.outputs[0].windows[j]=candidate.windows[j];'),
 ('forget cursor advancement','s.cursor=first.after;','s.cursor=first.before;'),
 ('forget replay cache','s.last=first;','UstsS2InitIngressBatch(s.last);'),
 ('reject exact max cursor','first.before>USTS_S2_INGRESS_LONG_MAX-first.count','first.before>=USTS_S2_INGRESS_LONG_MAX-first.count'),
]
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--cxx',default='g++');args=parser.parse_args()
 native.combine(native.CASES['ticks'])
 pipeline=(HEADER.parent/'UstsTickPipeline.mqh').read_text(encoding='ascii')
 ingress=HEADER.read_text(encoding='ascii')
 calls=native.CASES['ticks']['calls']|{'UstsS2InitIngressBatch','UstsS2InitIngressReport','UstsS2InitQuoteIngress','UstsS2SameIngressBatch','UstsS2IngressFault','UstsS2IngestQuotes','Observe','StringLen'}
 native.check_source(ingress,['#ifndef USTS_S2_QUOTE_INGRESS_MQH','#define USTS_S2_QUOTE_INGRESS_MQH',INCLUDE,'#define USTS_S2_INGRESS_CAPACITY 64','#define USTS_S2_INGRESS_LONG_MAX 9223372036854775807','#endif'],calls)
 if ingress.count(INCLUDE)!=1:raise AssertionError('Ingress include nonunique')
 ingress=ingress.replace(INCLUDE,'',1)
 prefix=native.CPP_SHIM+pipeline
 tests=(HERE/'ingress_checks.cpp').read_text()
 with TemporaryDirectory(prefix='tickframe-quote-ingress-') as folder:
  temp=Path(folder);exe=store.compile_source(prefix+ingress+tests,args.cxx,temp,'ingress')
  output=store.run(exe);print(output)
  if output!='QUOTE_INGRESS 136 checked; 0 failed':raise AssertionError(output)
  for label,old,new in MUTATIONS:
   if ingress.count(old)!=1:raise AssertionError(label+': nonunique anchor')
   exe=store.compile_source(prefix+ingress.replace(old,new,1)+tests,args.cxx,temp,'mutant')
   if 'FAILED ' not in store.run(exe,ok=False):raise AssertionError(label+': no intended assertion failure')
   print('INGRESS mutation caught:',label)
  exe=store.compile_source(prefix+ingress+tests,args.cxx,temp,'fresh')
  for repeat in range(5):
   if store.run(exe)!=output:raise AssertionError('Fresh-process mismatch')
 print(f'QUOTE_INGRESS {len(MUTATIONS)}/{len(MUTATIONS)} compiled/executed mutations; five fresh-process repeats, not persistence evidence')
if __name__=='__main__':main()
