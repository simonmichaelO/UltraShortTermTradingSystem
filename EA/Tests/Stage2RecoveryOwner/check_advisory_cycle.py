"""End-to-end native advisory cycle; no order sender, calibrated strategy or broker evidence."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import check_management_cycle as managed
owner=managed.owner
FEED_INCLUDES=[r'#include <USTS\Integration\UstsManagementCycle.mqh>',r'#include <USTS\Data\UstsQuoteIngress.mqh>']
ADVISORY_INCLUDES=[
 r'#include <USTS\Integration\UstsEntryGateCycle.mqh>',
 r'#include <USTS\Intelligence\UstsMultiFrameContext.mqh>',
 r'#include <USTS\Execution\UstsExecutionQuality.mqh>',
 r'#include <USTS\Intelligence\UstsStrategyHealth.mqh>',
]
MUTATIONS=[
 ('unlock entry blocked','r.entered=false; r.entry_blocked=true; r.live_send_blocked=true;','r.entered=false; r.entry_blocked=false; r.live_send_blocked=true;'),
 ('unlock live send','r.entered=false; r.entry_blocked=true; r.live_send_blocked=true;','r.entered=false; r.entry_blocked=true; r.live_send_blocked=false;'),
 ('skip mf consume on accepted feed','m_mf.Consume(active,feed_status.cursor,report.market.feed.quotes,report.multiframe);','m_mf.Invalidate(active);'),
 ('skip exec config precheck','for(int i=0;i<10;i++) if(!UstsS2ExecLimitsValid(exec_cfg.limits[i])) return(false);','if(false) return(false);'),
 ('skip strat config precheck','for(int s=0;s<USTS_S2_STRAT_MAX;s++) if(!UstsS2StrategyPolicyValid(strat_cfg.policies[s])) return(false);','if(false) return(false);'),
 ('allow nested Run','if(m_running) return;','if(false) return;'),
 ('allow nested RecordStrategyOutcome','if(m_running || !m_configured) { UstsS2InitStrategyReport(report); return(1); }','if(!m_configured) { UstsS2InitStrategyReport(report); return(1); }'),
 ('allow nested ResumeStrategyBucket','if(m_running || !m_configured) { UstsS2InitStrategyReport(report); return(false); }','if(!m_configured) { UstsS2InitStrategyReport(report); return(false); }'),
 ('skip exec second read','if(exec_source.Observe(active,s2) && UstsS2SameExecSample(s1,s2))','if(true)'),
 ('skip pending second read','if(pending_source.Observe(p2) && UstsS2SamePendingInput(p1,p2))','if(true)'),
 ('do not inject broker_suspended into pending','if(m_exec.Inspect(i,er)) p1.broker_suspended[i]=er.suspended || er.fault;','if(m_exec.Inspect(i,er)) p1.broker_suspended[i]=false;'),
 ('skip entry gate in advisory_ready','if(report.gate_attempted && report.gate.advisory_fits_caps && report.gate.veto_mask==0','if(report.gate_attempted'),
 ('skip exec reliability in advisory_ready','&& report.exec_attempted && report.exec.reliability_ok && !report.exec.suspended && !report.exec.fault','&& true'),
 ('skip multiframe lower_known in advisory_ready','&& report.multiframe.lower_known','&& true'),
 ('require H1 in advisory_ready','&& report.multiframe.lower_known','&& report.multiframe.lower_known && report.multiframe.h1_known'),
 ('skip strategy eligible in advisory_ready','&& report.strategy_checked && report.strategy.eligible && !report.strategy.paused && !report.strategy.fault','&& true'),
 ('skip pending check in advisory_ready','&& report.pending_reassessed && !report.pending.emergency_assess && report.pending.invalid_count==0)','&& true)'),
 ('evaluate gate on non-selected slot','if(selected_instrument>=0 && selected_instrument<10 && active==selected_instrument)','if(selected_instrument>=0 && selected_instrument<10)'),
]
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--cxx',default='g++');args=parser.parse_args()
 pure,adapters,fixture,source,cycle=managed.load()
 owner.native.combine(owner.native.CASES['ticks'])
 pipeline=(owner.ROOT.parent/'Data/UstsTickPipeline.mqh').read_text(encoding='ascii')
 ingress=(owner.ROOT.parent/'Data/UstsQuoteIngress.mqh').read_text(encoding='ascii').replace(r'#include <USTS\Data\UstsTickPipeline.mqh>','',1)
 feed=(owner.ROOT.parent/'Integration/UstsFeedManagementCycle.mqh').read_text(encoding='ascii')
 for d in FEED_INCLUDES:feed=feed.replace(d,'',1)
 features=(owner.ROOT.parent/'Intelligence/UstsCompletedFeatures.mqh').read_text(encoding='ascii').replace(r'#include <USTS\Data\UstsQuoteIngress.mqh>','',1)
 market=(owner.ROOT.parent/'Integration/UstsMarketFeatureCycle.mqh').read_text(encoding='ascii')
 for d in [r'#include <USTS\Integration\UstsFeedManagementCycle.mqh>',r'#include <USTS\Intelligence\UstsCompletedFeatures.mqh>']:market=market.replace(d,'',1)
 gate=(owner.ROOT.parent/'Risk/UstsEntryRiskGate.mqh').read_text(encoding='ascii').replace(r'#include <USTS\Integration\UstsMarketFeatureCycle.mqh>','',1)
 gate_cycle=(owner.ROOT.parent/'Integration/UstsEntryGateCycle.mqh').read_text(encoding='ascii').replace(r'#include <USTS\Risk\UstsEntryRiskGate.mqh>','',1)
 mf=(owner.ROOT.parent/'Intelligence/UstsMultiFrameContext.mqh').read_text(encoding='ascii').replace(r'#include <USTS\Intelligence\UstsCompletedFeatures.mqh>','',1)
 eq=(owner.ROOT.parent/'Execution/UstsExecutionQuality.mqh').read_text(encoding='ascii')
 sh=(owner.ROOT.parent/'Intelligence/UstsStrategyHealth.mqh').read_text(encoding='ascii')
 adv=(owner.ROOT.parent/'Integration/UstsAdvisoryCycle.mqh').read_text(encoding='ascii')
 adv_calls={'for','if','return','while','Observe','Read','Configure','FeedStatus','FeatureState','Inspect','Consume','Invalidate','ObserveExecution','ConfigureStrategy','RecordOutcome','ResumeBucket','Run','UstsS2InitExecSample','UstsS2InitPendingInput','UstsS2InitAdvisoryCycleReport','UstsS2InitMarketFeatureReport','UstsS2InitMfReport','UstsS2InitExecReport','UstsS2InitPendingReport','UstsS2InitStrategyReport','UstsS2InitEntryGateReport','UstsS2SameExecSample','UstsS2SamePendingInput','UstsS2ExecLimitsValid','UstsS2StrategyPolicyValid','UstsS2ReassessPendingOrders','UstsS2EvaluateEntryRiskGate','UstsS2AdvisoryCycle','MultiFrameInspect','ExecutionInspect','StrategyInspect','RecordStrategyOutcome','ResumeStrategyBucket'}
 owner.native.check_source(adv,['#ifndef USTS_S2_ADVISORY_CYCLE_MQH','#define USTS_S2_ADVISORY_CYCLE_MQH',*ADVISORY_INCLUDES,'#endif'],adv_calls)
 for d in ADVISORY_INCLUDES:
  if adv.count(d)!=1:raise AssertionError('Advisory include nonunique: '+d)
  adv=adv.replace(d,'',1)
 memory=(owner.store.HERE/'memory_file_shim.hpp').read_text().replace('s.rfind("tickframe_cp_",0)!=0',
  '(s.rfind("tickframe_ls_",0)!=0 && s.rfind("tickframe_audit_",0)!=0 && s.rfind("tickframe_ah_",0)!=0 && s.rfind("tickframe_as_",0)!=0 && s.rfind("tickframe_ac_",0)!=0 && s.rfind("tickframe_bk_",0)!=0)')
 helpers=(owner.history.HERE/'history_checks.cpp').read_text().split('void seed(',1)[0]+(owner.HERE/'archive_fixture.hpp').read_text()
 setup=helpers+(owner.HERE/'fixture_authority.hpp').read_text()+(owner.HERE/'proof_fixture.hpp').read_text()+(owner.HERE/'proof_checks.cpp').read_text().split('int main()',1)[0]
 setup+=(owner.HERE/'daily_fixture.hpp').read_text()+(owner.HERE/'protection_fixture.hpp').read_text()+(owner.HERE/'safety_fixture.hpp').read_text()
 setup+=(owner.HERE/'feed_cycle_fixture.hpp').read_text()
 prefix=pure+memory+adapters+fixture+source+cycle+pipeline+ingress+feed+features+market+gate+gate_cycle+mf+eq+sh
 suffix=setup+(owner.HERE/'advisory_cycle_checks.cpp').read_text()
 with TemporaryDirectory(prefix='tickframe-advisory-cycle-') as d:
  temp=Path(d);exe=owner.store.compile_source(prefix+adv+suffix,args.cxx,temp,'adv_ok')
  output=owner.store.run(exe);print(output)
  if output!='ADVISORY_CYCLE 23 checked; 0 failed':raise AssertionError(output)
  for label,old,new in MUTATIONS:
   if adv.count(old)!=1:raise AssertionError(f'Mutation anchor nonunique: {label}')
   exe=owner.store.compile_source(prefix+adv.replace(old,new,1)+suffix,args.cxx,temp,'adv_mutant')
   if 'FAILED ' not in owner.store.run(exe,ok=False):raise AssertionError(f'Mutation {label} not caught')
   print('ADVISORY_CYCLE mutation caught:',label)
  exe=owner.store.compile_source(prefix+adv+suffix,args.cxx,temp,'adv_fresh')
  for _ in range(5):
   if owner.store.run(exe)!=output:raise AssertionError('Fresh-process mismatch')
 print(f'ADVISORY_CYCLE {len(MUTATIONS)}/{len(MUTATIONS)} compiled/executed mutations; five stateless process repeats, no live order/strategy or durability claim')
if __name__=='__main__':main()
