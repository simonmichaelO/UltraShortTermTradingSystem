"""Native M1/M3/M5/H1 completed-bar context; no calibrated signals or entry authority."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import check_management_cycle as managed
owner=managed.owner
MUTATIONS=[
 ('unlock entry blocked','r.status=1; r.entry_blocked=true;','r.status=1; r.entry_blocked=false;'),
 ('skip cold 10s priming','if(!candidate.primed_10s)','if(false)'),
 ('allow unaligned mid-bar start','if(slot!=0) return(true);','if(false) return(true);'),
 ('complete bar one slot early','if(w.filled_slots==span)','if(w.filled_slots==span-1)'),
 ('warmup on single bar','if(w.count<2) return(true);','if(w.count<1) return(true);'),
 ('require H1 for lower_known','work.lower_known=work.frames[0].known && work.frames[1].known && work.frames[2].known;','work.lower_known=work.frames[0].known && work.frames[1].known && work.frames[2].known && work.frames[3].known;'),
 ('reverse H1 bias','r.frames[3].net>0 ? 1 : r.frames[3].net<0 ? -1','r.frames[3].net>0 ? -1 : r.frames[3].net<0 ? 1'),
 ('reverse work H1 bias','work.frames[3].net>0 ? 1 : work.frames[3].net<0 ? -1','work.frames[3].net>0 ? -1 : work.frames[3].net<0 ? 1'),
 ('include latest in prior structure','if(k<w.count-1)','if(k<w.count)'),
 ('reverse structural break','latest>f.prior_high ? 1 : latest<f.prior_low ? -1','latest>f.prior_high ? -1 : latest<f.prior_low ? 1'),
 ('ignore prior close in true range','long prior=w.bars[k-1].close_bid;','long prior=w.bars[k].close_bid;'),
 ('omit path accumulation','UstsS2FeatureDistance(b.close_bid,prior)','0'),
 ('ignore 10s gap clearing','if(gap)\n','if(gap && false)\n'),
 ('ignore duplicate cursor replay','if(cursor==m_instruments[index].cursor) { report.status=2; return(2); }','if(false) { report.status=2; return(2); }'),
 ('forget cursor advance','candidate.cursor=cursor;','candidate.cursor=m_instruments[index].cursor;'),
 ('mark unchanged frames fresh','work.frames[f].fresh=changed[f] && work.frames[f].known;','work.frames[f].fresh=(changed[f] || batch.count>0) && work.frames[f].known;'),
 ('mark historical inspect fresh','r.status=3; return(true);','r.status=3; r.fresh=true; return(true);'),
 ('forget sticky fault','m_instruments[index].fault=true;','m_instruments[index].fault=false;'),
 ('wrong M1 span','frame==0 ? 6 : frame==1 ? 18','frame==0 ? 5 : frame==1 ? 18'),
 ('omit intermediate batch rows','for(int i=0;i<batch.count;i++)','for(int i=batch.count-1;i<batch.count;i++)'),
]
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--cxx',default='g++');args=parser.parse_args()
 pure,adapters,fixture,source,cycle=managed.load()
 owner.native.combine(owner.native.CASES['ticks'])
 pipeline=(owner.ROOT.parent/'Data/UstsTickPipeline.mqh').read_text(encoding='ascii')
 ingress=(owner.ROOT.parent/'Data/UstsQuoteIngress.mqh').read_text(encoding='ascii')
 ingress_inc=r'#include <USTS\Data\UstsTickPipeline.mqh>'
 if ingress.count(ingress_inc)!=1:raise AssertionError('Ingress include nonunique')
 ingress_calls=owner.native.CASES['ticks']['calls']|{'UstsS2InitIngressBatch','UstsS2InitIngressReport','UstsS2InitQuoteIngress','UstsS2SameIngressBatch','UstsS2IngressFault','UstsS2IngestQuotes','Observe','StringLen'}
 owner.native.check_source(ingress,['#ifndef USTS_S2_QUOTE_INGRESS_MQH','#define USTS_S2_QUOTE_INGRESS_MQH',ingress_inc,'#define USTS_S2_INGRESS_CAPACITY 64','#define USTS_S2_INGRESS_LONG_MAX 9223372036854775807','#endif'],ingress_calls)
 ingress=ingress.replace(ingress_inc,'',1)
 features=(owner.ROOT.parent/'Intelligence/UstsCompletedFeatures.mqh').read_text(encoding='ascii')
 feature_inc=r'#include <USTS\Data\UstsQuoteIngress.mqh>'
 feature_calls=ingress_calls|{'UstsS2InitFeatureFrame','UstsS2InitFeatureReport','UstsS2ClearFeatureWindows','UstsS2FeatureWidth','UstsS2FeatureAdd','UstsS2FeatureDistance','UstsS2FeatureBucketValid','UstsS2BuildFeatureFrame','UstsS2CompletedFeatures','Fault','Invalidate','Inspect','State','Consume'}
 owner.native.check_source(features,['#ifndef USTS_S2_COMPLETED_FEATURES_MQH','#define USTS_S2_COMPLETED_FEATURES_MQH',feature_inc,'#define USTS_S2_FEATURE_BUCKETS 8','#endif'],feature_calls)
 if features.count(feature_inc)!=1:raise AssertionError('Features include nonunique')
 features=features.replace(feature_inc,'',1)
 mf=(owner.ROOT.parent/'Intelligence/UstsMultiFrameContext.mqh').read_text(encoding='ascii')
 mf_inc=r'#include <USTS\Intelligence\UstsCompletedFeatures.mqh>'
 mf_calls=feature_calls|{'UstsS2MfSpan','UstsS2MfWidth','UstsS2InitMfBar','UstsS2InitMfFrame','UstsS2InitMfReport','UstsS2ClearMfWindows','UstsS2MfBarValid','UstsS2BuildMfFrame','UstsS2MultiFrameContext','Push10s'}
 owner.native.check_source(mf,['#ifndef USTS_S2_MULTI_FRAME_CONTEXT_MQH','#define USTS_S2_MULTI_FRAME_CONTEXT_MQH',mf_inc,'#define USTS_S2_MF_BARS 8','#define USTS_S2_MF_FRAMES 4','#endif'],mf_calls)
 if mf.count(mf_inc)!=1:raise AssertionError('MF include nonunique')
 mf=mf.replace(mf_inc,'',1)
 helpers='static int checked=0,failed=0;\nstatic void expect(const char *label,bool ok){checked++;if(!ok){failed++;Print("FAILED ",label);}}\n'
 prefix=owner.native.CPP_SHIM+pipeline+ingress+features
 suffix=helpers+(owner.HERE/'multiframe_checks.cpp').read_text()
 with TemporaryDirectory(prefix='tickframe-multiframe-') as d:
  temp=Path(d);exe=owner.store.compile_source(prefix+mf+suffix,args.cxx,temp,'mf_ok')
  output=owner.store.run(exe);print(output)
  if output!='MULTI_FRAME 53 checked; 0 failed':raise AssertionError(output)
  for label,old,new in MUTATIONS:
   if mf.count(old)!=1:raise AssertionError(f'Mutation anchor nonunique: {label}')
   exe=owner.store.compile_source(prefix+mf.replace(old,new,1)+suffix,args.cxx,temp,'mf_mutant')
   if 'FAILED ' not in owner.store.run(exe,ok=False):raise AssertionError(f'Mutation {label} not caught')
   print('MULTI_FRAME mutation caught:',label)
  exe=owner.store.compile_source(prefix+mf+suffix,args.cxx,temp,'mf_fresh')
  for _ in range(5):
   if owner.store.run(exe)!=output:raise AssertionError('Fresh-process mismatch')
 print(f'MULTI_FRAME {len(MUTATIONS)}/{len(MUTATIONS)} compiled/executed mutations; five stateless process repeats, no strategy/profitability or durability claim')
if __name__=='__main__':main()
