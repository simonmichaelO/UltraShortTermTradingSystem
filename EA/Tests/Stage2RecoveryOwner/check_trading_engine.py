"""Dashboard bridge & unified top-level native trading engine checks; advisory-only, no send."""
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
DASH_INCLUDES=[r'#include <USTS\Risk\UstsDynamicSizer.mqh>']
ENGINE_INCLUDES=[
 r'#include <USTS\Integration\UstsAdvisoryCycle.mqh>',
 r'#include <USTS\Strategies\UstsStrategyEngine.mqh>',
 r'#include <USTS\PositionManagement\UstsPositionManager.mqh>',
 r'#include <USTS\Integration\UstsDashboardBridge.mqh>',
]
DASH_MUTATIONS=[
 ('allow live auto command','return(USTS_S2_CMD_REFUSED_LIVE_LOCKED);','state.live_execution_enabled=true; return(USTS_S2_CMD_OK);'),
 ('skip command replay check','if(cmd.command_id<=state.last_command_id) return(USTS_S2_CMD_ERR_REPLAY);','if(false) return(USTS_S2_CMD_ERR_REPLAY);'),
 ('skip estop latch check','if(state.mode==USTS_S2_OP_EMERGENCY_STOP) return(USTS_S2_CMD_ERR_ESTOP_LATCHED);','if(false) return(USTS_S2_CMD_ERR_ESTOP_LATCHED);'),
 ('skip approval check on clear estop','if(cmd.approval_id<=state.last_approval_id) return(USTS_S2_CMD_ERR_APPROVAL);','if(false) return(USTS_S2_CMD_ERR_APPROVAL);'),
 ('clear estop resumes ADVISORY directly','state.last_approval_id=cmd.approval_id;\n      state.mode=USTS_S2_OP_OFF;','state.last_approval_id=cmd.approval_id;\n      state.mode=USTS_S2_OP_ADVISORY;'),
 ('evict CRITICAL alert for INFO','if(q.items[i].severity<=severity) { victim=i; break; }','if(true) { victim=i; break; }'),
 ('allow encoding overall_shutdown=true','if(!snap.live_send_blocked || snap.overall_shutdown) return(false);','if(!snap.live_send_blocked) return(false);'),
 ('allow encoding live_send_blocked=false','if(!snap.live_send_blocked || snap.overall_shutdown) return(false);','if(snap.overall_shutdown) return(false);'),
 ('skip telemetry checksum check','return(chk_str==IntegerToString(UstsS2TelemetryChecksum(prefix)));','return(StringLen(chk_str)>0);'),
]
ENGINE_MUTATIONS=[
 ('unlock engine entry_blocked','r.entered=false; r.configured=false; r.entry_blocked=true;','r.entered=false; r.configured=false; r.entry_blocked=false;'),
 ('unlock engine live_send_blocked','r.live_send_blocked=true; r.overall_shutdown=false; r.uncalibrated_baseline=true;','r.live_send_blocked=false; r.overall_shutdown=false; r.uncalibrated_baseline=true;'),
 ('enable unauthorized engine overall_shutdown','report.overall_shutdown=false;','report.overall_shutdown=m_overall_dd.throttle_active;'),
 ('skip regime/pm/sizer precheck in Configure','if(!UstsS2RegimeConfigValid(regime_cfg) || !UstsS2PmConfigValid(pm_cfg)\n         || !UstsS2DynamicSizerConfigValid(sizer_cfg)) return(false);','if(false) return(false);'),
 ('allow nested engine Run','if(m_running) return;','if(false) return;'),
 ('allow nested ApplyCommand','if(m_running || !m_configured) return(USTS_S2_CMD_ERR_INVALID);','if(!m_configured) return(USTS_S2_CMD_ERR_INVALID);'),
 ('skip always-on position manager','pm_in.account_emergency=acct_emerg;\n      report.position_mgmt_ran=true;','pm_in.count=0;\n      pm_in.account_emergency=acct_emerg;\n      report.position_mgmt_ran=false;'),
 ('skip overall drawdown update','UstsS2UpdateOverallDrawdown(m_sizer_cfg,mkt.equity_cents,m_overall_dd);','m_overall_dd.updates++;'),
 ('do not inject operator estop into pm','|| (m_operator.mode==USTS_S2_OP_EMERGENCY_STOP);','|| false;'),
 ('skip operator ADVISORY mode gate','if(m_operator.mode==USTS_S2_OP_ADVISORY && !acct_emerg && report.advisory.advisory_ready','if(!acct_emerg && report.advisory.advisory_ready'),
 ('skip instrument_enabled gate','&& m_operator.instrument_enabled[active])','&& true)'),
 ('skip manual missing-SL alert push','else if(dec.action==USTS_S2_PM_ACTION_ATTACH_SL && dec.is_manual)','else if(false)'),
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
 for d in ADVISORY_INCLUDES:adv=adv.replace(d,'',1)
 reg=(owner.ROOT.parent/'Intelligence/UstsRegimeEngine.mqh').read_text(encoding='ascii').replace(r'#include <USTS\Intelligence\UstsMultiFrameContext.mqh>','',1)
 strat=(owner.ROOT.parent/'Strategies/UstsStrategyEngine.mqh').read_text(encoding='ascii')
 for d in [r'#include <USTS\Intelligence\UstsRegimeEngine.mqh>',r'#include <USTS\Intelligence\UstsStrategyHealth.mqh>']:strat=strat.replace(d,'',1)
 pm=(owner.ROOT.parent/'PositionManagement/UstsPositionManager.mqh').read_text(encoding='ascii')
 ds=(owner.ROOT.parent/'Risk/UstsDynamicSizer.mqh').read_text(encoding='ascii')
 dash=(owner.ROOT.parent/'Integration/UstsDashboardBridge.mqh').read_text(encoding='ascii')
 eng=(owner.ROOT.parent/'Integration/UstsTradingEngine.mqh').read_text(encoding='ascii')
 dash_dirs=[
  '#ifndef USTS_S2_DASHBOARD_BRIDGE_MQH','#define USTS_S2_DASHBOARD_BRIDGE_MQH',*DASH_INCLUDES,
  '#define USTS_S2_OP_OFF 0','#define USTS_S2_OP_MONITOR_ONLY 1',
  '#define USTS_S2_OP_ADVISORY 2','#define USTS_S2_OP_EMERGENCY_STOP 3',
  '#define USTS_S2_PRESET_CONSERVATIVE 0','#define USTS_S2_PRESET_BALANCED 1',
  '#define USTS_S2_PRESET_ACTIVE 2','#define USTS_S2_CMD_SET_OFF 1',
  '#define USTS_S2_CMD_SET_MONITOR 2','#define USTS_S2_CMD_SET_ADVISORY 3',
  '#define USTS_S2_CMD_SET_LIVE_AUTO 4','#define USTS_S2_CMD_SET_PRESET 5',
  '#define USTS_S2_CMD_SET_INSTRUMENT 6','#define USTS_S2_CMD_EMERGENCY_STOP 7',
  '#define USTS_S2_CMD_CLEAR_EMERGENCY 8','#define USTS_S2_CMD_OK 0',
  '#define USTS_S2_CMD_ERR_REPLAY 1','#define USTS_S2_CMD_ERR_INVALID 2',
  '#define USTS_S2_CMD_REFUSED_LIVE_LOCKED 3','#define USTS_S2_CMD_ERR_ESTOP_LATCHED 4',
  '#define USTS_S2_CMD_ERR_APPROVAL 5','#define USTS_S2_ALERT_MAX 32',
  '#define USTS_S2_SEV_INFO 0','#define USTS_S2_SEV_WARNING 1',
  '#define USTS_S2_SEV_URGENT 2','#define USTS_S2_SEV_CRITICAL 3',
  '#define USTS_S2_ALERT_NONE 0','#define USTS_S2_ALERT_MANUAL_NO_SL 1',
  '#define USTS_S2_ALERT_EMERGENCY_EXIT 2','#define USTS_S2_ALERT_DD_WARNING 3',
  '#define USTS_S2_ALERT_DD_THROTTLE 4','#define USTS_S2_ALERT_OPERATOR_ESTOP 5',
  '#define USTS_S2_ALERT_LIVE_REFUSED 6','#define USTS_S2_ALERT_PROPOSAL_READY 7','#endif',
 ]
 dash_calls={'for','if','return','while','StringLen','StringGetCharacter','StringSubstr','IntegerToString','UstsS2InitOperatorState','UstsS2InitOperatorCommand','UstsS2InitAlertItem','UstsS2InitAlertQueue','UstsS2InitTelemetrySnapshot','UstsS2ApplyIntensityPreset','UstsS2PushAlert','UstsS2ApplyOperatorCommand','UstsS2TelemetryChecksum','UstsS2EncodeDashboardTelemetry','UstsS2VerifyDashboardTelemetry','UstsS2DynamicSizerConfigValid'}
 eng_dirs=['#ifndef USTS_S2_TRADING_ENGINE_MQH','#define USTS_S2_TRADING_ENGINE_MQH',*ENGINE_INCLUDES,'#endif']
 eng_calls={'for','if','return','while','Configure','ConfigureStrategy','ApplyCommand','RecordStrategyOutcome','RecordOutcome','ResumeStrategyBucket','ResumeBucket','InspectOperator','InspectAlerts','InspectOverallDrawdown','Run','UstsS2TradingEngine','UstsS2InitEngineMarketSnapshot','UstsS2InitTradingEngineReport','UstsS2InitAdvisoryCycleReport','UstsS2InitPmBatchReport','UstsS2InitOverallDdState','UstsS2InitRegimeReport','UstsS2InitStrategyEvalReport','UstsS2InitSizingReport','UstsS2InitRegimeConfig','UstsS2InitPmConfig','UstsS2InitDynamicSizerConfig','UstsS2InitOperatorState','UstsS2InitAlertQueue','UstsS2InitStrategyReport','UstsS2InitSizingRequest','UstsS2InitTelemetrySnapshot','UstsS2RegimeConfigValid','UstsS2PmConfigValid','UstsS2DynamicSizerConfigValid','UstsS2StrategyPolicyValid','UstsS2ApplyOperatorCommand','UstsS2EvaluatePositionBatch','UstsS2PushAlert','UstsS2UpdateOverallDrawdown','UstsS2ClassifyRegime','UstsS2EvaluateStrategies','UstsS2ComputeDynamicSize','UstsS2EncodeDashboardTelemetry'}
 owner.native.check_source(dash,dash_dirs,dash_calls)
 owner.native.check_source(eng,eng_dirs,eng_calls)
 for d in DASH_INCLUDES:
  if dash.count(d)!=1:raise AssertionError('Dash include nonunique: '+d)
  dash=dash.replace(d,'',1)
 for d in ENGINE_INCLUDES:
  if eng.count(d)!=1:raise AssertionError('Engine include nonunique: '+d)
  eng=eng.replace(d,'',1)
 memory=(owner.store.HERE/'memory_file_shim.hpp').read_text().replace('s.rfind("tickframe_cp_",0)!=0',
  '(s.rfind("tickframe_ls_",0)!=0 && s.rfind("tickframe_audit_",0)!=0 && s.rfind("tickframe_ah_",0)!=0 && s.rfind("tickframe_as_",0)!=0 && s.rfind("tickframe_ac_",0)!=0 && s.rfind("tickframe_bk_",0)!=0)')
 helpers=(owner.history.HERE/'history_checks.cpp').read_text().split('void seed(',1)[0]+(owner.HERE/'archive_fixture.hpp').read_text()
 setup=helpers+(owner.HERE/'fixture_authority.hpp').read_text()+(owner.HERE/'proof_fixture.hpp').read_text()+(owner.HERE/'proof_checks.cpp').read_text().split('int main()',1)[0]
 setup+=(owner.HERE/'daily_fixture.hpp').read_text()+(owner.HERE/'protection_fixture.hpp').read_text()+(owner.HERE/'safety_fixture.hpp').read_text()
 setup+=(owner.HERE/'feed_cycle_fixture.hpp').read_text()
 adv_helpers=(owner.HERE/'advisory_cycle_checks.cpp').read_text().split('int main()',1)[0]
 prefix=pure+memory+adapters+fixture+source+cycle+pipeline+ingress+feed+features+market+gate+gate_cycle+mf+eq+sh+adv+reg+strat+pm+ds
 suffix=setup+adv_helpers+(owner.HERE/'trading_engine_checks.cpp').read_text()
 with TemporaryDirectory(prefix='tickframe-trading-engine-') as d:
  temp=Path(d);exe=owner.store.compile_source(prefix+dash+eng+suffix,args.cxx,temp,'te_ok')
  output=owner.store.run(exe);print(output)
  if output!='TRADING_ENGINE 31 checked; 0 failed':raise AssertionError(output)
  total=0
  for label,old,new in DASH_MUTATIONS:
   if dash.count(old)!=1:raise AssertionError(f'Dash mutation anchor nonunique: {label}')
   exe=owner.store.compile_source(prefix+dash.replace(old,new,1)+eng+suffix,args.cxx,temp,'te_mut')
   if 'FAILED ' not in owner.store.run(exe,ok=False):raise AssertionError(f'Mutation {label} not caught')
   print('TRADING_ENGINE mutation caught:',label);total+=1
  for label,old,new in ENGINE_MUTATIONS:
   if eng.count(old)!=1:raise AssertionError(f'Engine mutation anchor nonunique: {label}')
   exe=owner.store.compile_source(prefix+dash+eng.replace(old,new,1)+suffix,args.cxx,temp,'te_mut')
   if 'FAILED ' not in owner.store.run(exe,ok=False):raise AssertionError(f'Mutation {label} not caught')
   print('TRADING_ENGINE mutation caught:',label);total+=1
  exe=owner.store.compile_source(prefix+dash+eng+suffix,args.cxx,temp,'te_fresh')
  for _ in range(5):
   if owner.store.run(exe)!=output:raise AssertionError('Fresh-process mismatch')
 print(f'TRADING_ENGINE {total}/{total} compiled/executed mutations; five stateless process repeats, advisory-only, overall_shutdown=false')
if __name__=='__main__':main()
