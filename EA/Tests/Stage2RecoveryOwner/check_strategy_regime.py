"""Market-regime classifier & multi-strategy structural baseline checks; no calibration or send."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import check_management_cycle as managed
owner=managed.owner
REGIME_INCLUDES=[r'#include <USTS\Intelligence\UstsMultiFrameContext.mqh>']
STRAT_INCLUDES=[
 r'#include <USTS\Intelligence\UstsRegimeEngine.mqh>',
 r'#include <USTS\Intelligence\UstsStrategyHealth.mqh>',
]
REGIME_MUTATIONS=[
 ('unlock regime entry_blocked','r.valid=false; r.entry_blocked=true; r.uncalibrated_baseline=true;','r.valid=false; r.entry_blocked=false; r.uncalibrated_baseline=true;'),
 ('unlock regime uncalibrated','r.valid=false; r.entry_blocked=true; r.uncalibrated_baseline=true;','r.valid=false; r.entry_blocked=true; r.uncalibrated_baseline=false;'),
 ('skip config check','if(!UstsS2RegimeConfigValid(cfg) || !mf.entry_blocked || !micro.entry_blocked','if(false'),
 ('skip fault status check','|| mf.status==1 || micro.status==1 || !mf.lower_known) return;','|| !mf.lower_known) return;'),
 ('swap quiet above expansion','if(report.avg_true_range_ticks>=cfg.expansion_tr_per_bar)\n      report.regime=USTS_S2_REGIME_EXPANSION;\n   else if(report.avg_range_ticks<=cfg.quiet_range_per_bar)\n      report.regime=USTS_S2_REGIME_QUIET;',
  'if(report.avg_range_ticks<=cfg.quiet_range_per_bar)\n      report.regime=USTS_S2_REGIME_QUIET;\n   else if(report.avg_true_range_ticks>=cfg.expansion_tr_per_bar)\n      report.regime=USTS_S2_REGIME_EXPANSION;'),
 ('wrong avg_tr divisor','report.avg_true_range_ticks=m5.true_range_sum/(long)(m5.samples-1);','report.avg_true_range_ticks=m5.true_range_sum/(long)m5.samples;'),
 ('flip range comparison','else if(report.efficiency_bps<=cfg.range_efficiency_bps)','else if(report.efficiency_bps<cfg.range_efficiency_bps/2)'),
 ('skip 1s micro fallback','else if(micro.frames[0].known)','else if(false)'),
]
STRAT_MUTATIONS=[
 ('unlock strat entry_blocked','r.evaluated=false; r.entry_blocked=true; r.live_send_blocked=true; r.uncalibrated_baseline=true;','r.evaluated=false; r.entry_blocked=false; r.live_send_blocked=true; r.uncalibrated_baseline=true;'),
 ('unlock strat live_send','r.evaluated=false; r.entry_blocked=true; r.live_send_blocked=true; r.uncalibrated_baseline=true;','r.evaluated=false; r.entry_blocked=true; r.live_send_blocked=false; r.uncalibrated_baseline=true;'),
 ('unlock strat uncalibrated','r.evaluated=false; r.entry_blocked=true; r.live_send_blocked=true; r.uncalibrated_baseline=true;','r.evaluated=false; r.entry_blocked=true; r.live_send_blocked=true; r.uncalibrated_baseline=false;'),
 ('skip spread check','if(spread>max_spread_ticks)','if(false)'),
 ('skip regime valid check','if(!regime.valid || regime.regime<0 || regime.regime>=USTS_S2_STRAT_REGIMES','if(false'),
 ('skip H1 conflict veto','if(s!=USTS_S2_STRAT_REVERSION && regime.h1_known && regime.h1_bias!=0 && d!=regime.h1_bias)','if(false)'),
 ('apply H1 conflict to reversion','if(s!=USTS_S2_STRAT_REVERSION && regime.h1_known && regime.h1_bias!=0 && d!=regime.h1_bias)','if(regime.h1_known && regime.h1_bias!=0 && d!=regime.h1_bias)'),
 ('skip health pause check','if(!health.Inspect(s,instrument,regime.regime,hr) || !hr.eligible || hr.paused || hr.fault)','if(!health.Inspect(s,instrument,regime.regime,hr))'),
 ('skip opposing conflict veto','if(conflict)','if(conflict && false)'),
 ('pick worse R:R','|| UstsS2BetterRatio(report.candidates[s].expected_gross_ticks,report.candidates[s].stop_distance_ticks,','|| !UstsS2BetterRatio(report.candidates[s].expected_gross_ticks,report.candidates[s].stop_distance_ticks,'),
 ('break BetterRatio remainder','return(ra*stop_b>rb*stop_a);','return(ra*stop_b<rb*stop_a);'),
 ('skip min_stop_ticks geometry','if(stop_dist<min_stop_ticks || gross<1) return(false);','if(gross<1) return(false);'),
]
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--cxx',default='g++');args=parser.parse_args()
 pure,_,_,_,_=managed.load()
 owner.native.combine(owner.native.CASES['ticks'])
 pipeline=(owner.ROOT.parent/'Data/UstsTickPipeline.mqh').read_text(encoding='ascii')
 ingress=(owner.ROOT.parent/'Data/UstsQuoteIngress.mqh').read_text(encoding='ascii').replace(r'#include <USTS\Data\UstsTickPipeline.mqh>','',1)
 features=(owner.ROOT.parent/'Intelligence/UstsCompletedFeatures.mqh').read_text(encoding='ascii').replace(r'#include <USTS\Data\UstsQuoteIngress.mqh>','',1)
 mf=(owner.ROOT.parent/'Intelligence/UstsMultiFrameContext.mqh').read_text(encoding='ascii').replace(r'#include <USTS\Intelligence\UstsCompletedFeatures.mqh>','',1)
 sh=(owner.ROOT.parent/'Intelligence/UstsStrategyHealth.mqh').read_text(encoding='ascii')
 reg=(owner.ROOT.parent/'Intelligence/UstsRegimeEngine.mqh').read_text(encoding='ascii')
 st=(owner.ROOT.parent/'Strategies/UstsStrategyEngine.mqh').read_text(encoding='ascii')
 reg_calls={'for','if','return','while','UstsS2InitRegimeConfig','UstsS2InitRegimeReport','UstsS2RegimeConfigValid','UstsS2RegimeSign','UstsS2RegimeAbs','UstsS2ComputeEfficiencyBps','UstsS2ClassifyRegime'}
 st_calls={'for','if','return','while','Inspect','UstsS2InitStrategyCandidate','UstsS2InitStrategyEvalReport','UstsS2BetterRatio','UstsS2SafeOffsetTarget','UstsS2BuildGeometry','UstsS2EvaluateStrategies','UstsS2RegimeSign'}
 reg_directives=[
  '#ifndef USTS_S2_REGIME_ENGINE_MQH','#define USTS_S2_REGIME_ENGINE_MQH',*REGIME_INCLUDES,
  '#define USTS_S2_REGIME_WARMING -1','#define USTS_S2_REGIME_TREND 0',
  '#define USTS_S2_REGIME_RANGE 1','#define USTS_S2_REGIME_QUIET 2',
  '#define USTS_S2_REGIME_EXPANSION 3','#endif',
 ]
 st_directives=[
  '#ifndef USTS_S2_STRATEGY_ENGINE_MQH','#define USTS_S2_STRATEGY_ENGINE_MQH',*STRAT_INCLUDES,
  '#define USTS_S2_STRAT_BREAKOUT 0','#define USTS_S2_STRAT_PULLBACK 1',
  '#define USTS_S2_STRAT_REVERSION 2','#define USTS_S2_STRAT_EXPANSION 3',
  '#define USTS_S2_ORDER_NONE 0','#define USTS_S2_ORDER_MARKET 1',
  '#define USTS_S2_ORDER_LIMIT 2','#define USTS_S2_ORDER_STOP 3',
  '#define USTS_S2_STRAT_VETO_NONE 0','#define USTS_S2_STRAT_VETO_REGIME 1',
  '#define USTS_S2_STRAT_VETO_QUOTE 2','#define USTS_S2_STRAT_VETO_SPREAD 4',
  '#define USTS_S2_STRAT_VETO_H1_CONFLICT 8','#define USTS_S2_STRAT_VETO_PAUSED 16',
  '#define USTS_S2_STRAT_VETO_CONFLICT 32','#define USTS_S2_STRAT_VETO_NO_SETUP 64',
  '#define USTS_S2_STRAT_VETO_GEOMETRY 128','#endif',
 ]
 owner.native.check_source(reg,reg_directives,reg_calls)
 owner.native.check_source(st,st_directives,st_calls)
 for d in REGIME_INCLUDES:
  if reg.count(d)!=1:raise AssertionError('Regime include nonunique: '+d)
  reg=reg.replace(d,'',1)
 for d in STRAT_INCLUDES:
  if st.count(d)!=1:raise AssertionError('Strategy include nonunique: '+d)
  st=st.replace(d,'',1)
 prefix=pure+pipeline+ingress+features+mf+sh
 suffix=(owner.HERE/'strategy_regime_checks.cpp').read_text()
 with TemporaryDirectory(prefix='tickframe-strategy-regime-') as d:
  temp=Path(d);exe=owner.store.compile_source(prefix+reg+st+suffix,args.cxx,temp,'sr_ok')
  output=owner.store.run(exe);print(output)
  if output!='STRATEGY_REGIME 47 checked; 0 failed':raise AssertionError(output)
  total=0
  for label,old,new in REGIME_MUTATIONS:
   if reg.count(old)!=1:raise AssertionError(f'Regime mutation anchor nonunique: {label}')
   exe=owner.store.compile_source(prefix+reg.replace(old,new,1)+st+suffix,args.cxx,temp,'sr_mut')
   if 'FAILED ' not in owner.store.run(exe,ok=False):raise AssertionError(f'Mutation {label} not caught')
   print('STRATEGY_REGIME mutation caught:',label);total+=1
  for label,old,new in STRAT_MUTATIONS:
   if st.count(old)!=1:raise AssertionError(f'Strategy mutation anchor nonunique: {label}')
   exe=owner.store.compile_source(prefix+reg+st.replace(old,new,1)+suffix,args.cxx,temp,'sr_mut')
   if 'FAILED ' not in owner.store.run(exe,ok=False):raise AssertionError(f'Mutation {label} not caught')
   print('STRATEGY_REGIME mutation caught:',label);total+=1
  exe=owner.store.compile_source(prefix+reg+st+suffix,args.cxx,temp,'sr_fresh')
  for _ in range(5):
   if owner.store.run(exe)!=output:raise AssertionError('Fresh-process mismatch')
 print(f'STRATEGY_REGIME {total}/{total} compiled/executed mutations; five stateless process repeats, uncalibrated baseline only')
if __name__=='__main__':main()
