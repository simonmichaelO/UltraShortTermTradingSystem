"""Operational demo-only EA runtime & two-phase risk-token execution adapter checks."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import check_management_cycle as managed
owner=managed.owner
EXEC_INCLUDES=[
 r'#include <USTS\Strategies\UstsStrategyEngine.mqh>',
 r'#include <USTS\PositionManagement\UstsPositionManager.mqh>',
 r'#include <USTS\Risk\UstsDynamicSizer.mqh>',
]
RT_INCLUDES=[
 r'#include <USTS\Integration\UstsTradingEngine.mqh>',
 r'#include <USTS\Execution\UstsExecutionAdapter.mqh>',
]
EXEC_MUTATIONS=[
 ('allow live order book entry','if(!book.demo_only || !token.demo_only)','if(false)'),
 ('bypass risk approval token','if(!token.approved || token.token_id<1 || instrument<0 || instrument>=10)','if(instrument<0 || instrument>=10)'),
 ('skip spread check in entry','if(bid<1 || ask<bid || (ask-bid)>token.max_spread_ticks)','if(bid<1 || ask<bid)'),
 ('skip slippage check on confirm','if(act.kind==USTS_S2_EXEC_KIND_ENTRY_MARKET && max_slippage_ticks>=0 && slip>max_slippage_ticks)','if(slip<0)'),
 ('skip broker_ok check on confirm','if(!broker_ok)','if(false)'),
 ('ceil volume normalization','long norm=(capped/step_v)*step_v;','long norm=((capped+step_v-1)/step_v)*step_v;'),
]
RT_MUTATIONS=[
 ('allow live account in Init','if(!rt_cfg.is_demo_account) { m_init_error=USTS_S2_RT_ERR_LIVE_FORBIDDEN; return(false); }','if(false) { m_init_error=USTS_S2_RT_ERR_LIVE_FORBIDDEN; return(false); }'),
 ('skip hedging gate in Init','if(rt_cfg.require_hedging && !rt_cfg.hedging_account)','if(false)'),
 ('start Init in DEMO_CONTROLLED instead of OFF','// Restart NEVER auto-restores active entry authorisation; always starts OFF.\n      m_mode=USTS_S2_RT_MODE_OFF;','// Restart NEVER auto-restores active entry authorisation; always starts OFF.\n      m_mode=USTS_S2_RT_MODE_DEMO_CONTROLLED;'),
 ('allow entry when bridge disconnected','bool mode_allows=(m_mode==USTS_S2_RT_MODE_DEMO_CONTROLLED && report.bridge_healthy);','bool mode_allows=(m_mode==USTS_S2_RT_MODE_DEMO_CONTROLLED);'),
 ('allow entry in PAPER_SIM mode','bool mode_allows=(m_mode==USTS_S2_RT_MODE_DEMO_CONTROLLED && report.bridge_healthy);','bool mode_allows=(m_mode==USTS_S2_RT_MODE_PAPER_SIM || (m_mode==USTS_S2_RT_MODE_DEMO_CONTROLLED && report.bridge_healthy));'),
 ('ignore closed symbol session','&& m_cfg.symbols[sel].enabled && m_cfg.symbols[sel].session_open);','&& m_cfg.symbols[sel].enabled);'),
 ('skip local position protection execution','UstsS2ExecutionAction act;\n         if(UstsS2SubmitPositionAction(m_book,dec,now,act)) report.pm_actions_submitted++;','if(false) report.pm_actions_submitted++;'),
 ('do not reset mode to OFF on shutdown','if(reason>=0 || reason<0)\n        {\n         m_mode=USTS_S2_RT_MODE_OFF;','if(reason>=0 || reason<0)\n        {\n         m_mode=USTS_S2_RT_MODE_DEMO_CONTROLLED;'),
]
def check_demo_ea():
 ea=(owner.ROOT.parents[2]/'Experts/TickframeDemo.mq5').read_text(encoding='ascii')
 for req in ('#property strict','ACCOUNT_TRADE_MODE_DEMO','ACCOUNT_MARGIN_MODE_RETAIL_HEDGING',
             'InpMaxSingleTradeRiskBps > 1000','int OnInit()','void OnDeinit(',
             'void OnTick()','void OnTimer()','void OnTradeTransaction(',
             '\\"overall_shutdown\\":false','/api/v1/bridge/heartbeat','USTS_S2_RT_MODE_OFF'):
  if req not in ea:raise AssertionError('TickframeDemo.mq5 missing required safety/lifecycle element: '+req)
 print('DEMO_EA static safety & lifecycle checks passed')
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--cxx',default='g++');args=parser.parse_args()
 check_demo_ea()
 pure,adapters,fixture,source,cycle=managed.load()
 owner.native.combine(owner.native.CASES['ticks'])
 pipeline=(owner.ROOT.parent/'Data/UstsTickPipeline.mqh').read_text(encoding='ascii')
 ingress=(owner.ROOT.parent/'Data/UstsQuoteIngress.mqh').read_text(encoding='ascii').replace(r'#include <USTS\Data\UstsTickPipeline.mqh>','',1)
 feed=(owner.ROOT.parent/'Integration/UstsFeedManagementCycle.mqh').read_text(encoding='ascii')
 for d in [r'#include <USTS\Integration\UstsManagementCycle.mqh>',r'#include <USTS\Data\UstsQuoteIngress.mqh>']:feed=feed.replace(d,'',1)
 features=(owner.ROOT.parent/'Intelligence/UstsCompletedFeatures.mqh').read_text(encoding='ascii').replace(r'#include <USTS\Data\UstsQuoteIngress.mqh>','',1)
 market=(owner.ROOT.parent/'Integration/UstsMarketFeatureCycle.mqh').read_text(encoding='ascii')
 for d in [r'#include <USTS\Integration\UstsFeedManagementCycle.mqh>',r'#include <USTS\Intelligence\UstsCompletedFeatures.mqh>']:market=market.replace(d,'',1)
 gate=(owner.ROOT.parent/'Risk/UstsEntryRiskGate.mqh').read_text(encoding='ascii').replace(r'#include <USTS\Integration\UstsMarketFeatureCycle.mqh>','',1)
 gate_cycle=(owner.ROOT.parent/'Integration/UstsEntryGateCycle.mqh').read_text(encoding='ascii').replace(r'#include <USTS\Risk\UstsEntryRiskGate.mqh>','',1)
 mf=(owner.ROOT.parent/'Intelligence/UstsMultiFrameContext.mqh').read_text(encoding='ascii').replace(r'#include <USTS\Intelligence\UstsCompletedFeatures.mqh>','',1)
 eq=(owner.ROOT.parent/'Execution/UstsExecutionQuality.mqh').read_text(encoding='ascii')
 sh=(owner.ROOT.parent/'Intelligence/UstsStrategyHealth.mqh').read_text(encoding='ascii')
 adv=(owner.ROOT.parent/'Integration/UstsAdvisoryCycle.mqh').read_text(encoding='ascii')
 for d in [r'#include <USTS\Integration\UstsEntryGateCycle.mqh>',r'#include <USTS\Intelligence\UstsMultiFrameContext.mqh>',r'#include <USTS\Execution\UstsExecutionQuality.mqh>',r'#include <USTS\Intelligence\UstsStrategyHealth.mqh>']:adv=adv.replace(d,'',1)
 reg=(owner.ROOT.parent/'Intelligence/UstsRegimeEngine.mqh').read_text(encoding='ascii').replace(r'#include <USTS\Intelligence\UstsMultiFrameContext.mqh>','',1)
 strat=(owner.ROOT.parent/'Strategies/UstsStrategyEngine.mqh').read_text(encoding='ascii')
 for d in [r'#include <USTS\Intelligence\UstsRegimeEngine.mqh>',r'#include <USTS\Intelligence\UstsStrategyHealth.mqh>']:strat=strat.replace(d,'',1)
 pm=(owner.ROOT.parent/'PositionManagement/UstsPositionManager.mqh').read_text(encoding='ascii')
 ds=(owner.ROOT.parent/'Risk/UstsDynamicSizer.mqh').read_text(encoding='ascii')
 dash=(owner.ROOT.parent/'Integration/UstsDashboardBridge.mqh').read_text(encoding='ascii').replace(r'#include <USTS\Risk\UstsDynamicSizer.mqh>','',1)
 eng=(owner.ROOT.parent/'Integration/UstsTradingEngine.mqh').read_text(encoding='ascii')
 for d in [r'#include <USTS\Integration\UstsAdvisoryCycle.mqh>',r'#include <USTS\Strategies\UstsStrategyEngine.mqh>',r'#include <USTS\PositionManagement\UstsPositionManager.mqh>',r'#include <USTS\Integration\UstsDashboardBridge.mqh>']:eng=eng.replace(d,'',1)
 exad=(owner.ROOT.parent/'Execution/UstsExecutionAdapter.mqh').read_text(encoding='ascii')
 oprt=(owner.ROOT.parent/'Integration/UstsOperationalRuntime.mqh').read_text(encoding='ascii')
 for d in EXEC_INCLUDES:
  if exad.count(d)!=1:raise AssertionError('Exec include nonunique: '+d)
  exad=exad.replace(d,'',1)
 for d in RT_INCLUDES:
  if oprt.count(d)!=1:raise AssertionError('Runtime include nonunique: '+d)
  oprt=oprt.replace(d,'',1)
 memory=(owner.store.HERE/'memory_file_shim.hpp').read_text().replace('s.rfind("tickframe_cp_",0)!=0',
  '(s.rfind("tickframe_ls_",0)!=0 && s.rfind("tickframe_audit_",0)!=0 && s.rfind("tickframe_ah_",0)!=0 && s.rfind("tickframe_as_",0)!=0 && s.rfind("tickframe_ac_",0)!=0 && s.rfind("tickframe_bk_",0)!=0)')
 helpers=(owner.history.HERE/'history_checks.cpp').read_text().split('void seed(',1)[0]+(owner.HERE/'archive_fixture.hpp').read_text()
 setup=helpers+(owner.HERE/'fixture_authority.hpp').read_text()+(owner.HERE/'proof_fixture.hpp').read_text()+(owner.HERE/'proof_checks.cpp').read_text().split('int main()',1)[0]
 setup+=(owner.HERE/'daily_fixture.hpp').read_text()+(owner.HERE/'protection_fixture.hpp').read_text()+(owner.HERE/'safety_fixture.hpp').read_text()
 setup+=(owner.HERE/'feed_cycle_fixture.hpp').read_text()
 adv_helpers=(owner.HERE/'advisory_cycle_checks.cpp').read_text().split('int main()',1)[0]
 te_helpers=(owner.HERE/'trading_engine_checks.cpp').read_text().split('int main()',1)[0]
 prefix=pure+memory+adapters+fixture+source+cycle+pipeline+ingress+feed+features+market+gate+gate_cycle+mf+eq+sh+adv+reg+strat+pm+ds+dash+eng
 suffix=setup+adv_helpers+te_helpers+(owner.HERE/'operational_runtime_checks.cpp').read_text()
 with TemporaryDirectory(prefix='tickframe-op-rt-') as d:
  temp=Path(d);exe=owner.store.compile_source(prefix+exad+oprt+suffix,args.cxx,temp,'op_ok')
  output=owner.store.run(exe);print(output)
  if not output.startswith('OPERATIONAL_RUNTIME ') or not output.endswith('; 0 failed'):raise AssertionError(output)
  total=0
  for label,old,new in EXEC_MUTATIONS:
   if exad.count(old)!=1:raise AssertionError(f'Exec mutation anchor nonunique: {label}')
   exe=owner.store.compile_source(prefix+exad.replace(old,new,1)+oprt+suffix,args.cxx,temp,'op_mut')
   if 'FAILED ' not in owner.store.run(exe,ok=False):raise AssertionError(f'Mutation {label} not caught')
   print('OPERATIONAL_RUNTIME mutation caught:',label);total+=1
  for label,old,new in RT_MUTATIONS:
   if oprt.count(old)!=1:raise AssertionError(f'RT mutation anchor nonunique: {label}')
   exe=owner.store.compile_source(prefix+exad+oprt.replace(old,new,1)+suffix,args.cxx,temp,'op_mut')
   if 'FAILED ' not in owner.store.run(exe,ok=False):raise AssertionError(f'Mutation {label} not caught')
   print('OPERATIONAL_RUNTIME mutation caught:',label);total+=1
  exe=owner.store.compile_source(prefix+exad+oprt+suffix,args.cxx,temp,'op_fresh')
  for _ in range(5):
   if owner.store.run(exe)!=output:raise AssertionError('Fresh-process mismatch')
 print(f'OPERATIONAL_RUNTIME {total}/{total} compiled/executed mutations; five stateless repeats, DEMO-ONLY')
if __name__=='__main__':main()
