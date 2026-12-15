"""Native execution quality, pending-order reassessment & strategy health; no broker/order authority."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import check_management_cycle as managed
owner=managed.owner
MUTATIONS=[
 ('exec unlock entry_blocked','r.status=status; r.entry_blocked=true; r.manage_existing=true;','r.status=status; r.entry_blocked=false; r.manage_existing=true;'),
 ('exec stop managing existing','r.status=status; r.entry_blocked=true; r.manage_existing=true;','r.status=status; r.entry_blocked=true; r.manage_existing=false;'),
 ('exec wrong median index','return(sorted[slot.spread_count/2]);','return(sorted[0]);'),
 ('exec allow spread above ceiling','if(sample.spread_ticks>lim.max_spread_ticks)','if(sample.spread_ticks>lim.max_spread_ticks+1)'),
 ('exec ignore disconnect','if(!sample.connected)','if(false)'),
 ('exec ignore latency','if(sample.latency_msc>lim.max_latency_msc)','if(sample.latency_msc>lim.max_latency_msc+1)'),
 ('exec ignore entry slippage','sample.slippage_ticks>lim.max_entry_slippage_ticks','sample.slippage_ticks>lim.max_entry_slippage_ticks+1'),
 ('exec ignore exit slippage','sample.slippage_ticks>lim.max_exit_slippage_ticks','sample.slippage_ticks>lim.max_exit_slippage_ticks+1'),
 ('exec ignore partial slippage','sample.slippage_ticks>lim.max_partial_slippage_ticks','sample.slippage_ticks>lim.max_partial_slippage_ticks+1'),
 ('exec resume one tick early','if(cand.clean_streak>=lim.recovery_clean_required)','if(cand.clean_streak>=lim.recovery_clean_required-1)'),
 ('exec let replay advance streak','if(sample.sequence==m_slots[index].last_sequence)','if(false)'),
 ('exec forget sticky fault','m_slots[index].fault=true;','m_slots[index].fault=false;'),
 ('pending unlock live send','r.evaluated=false; r.entry_blocked=true; r.live_send_blocked=true;','r.evaluated=false; r.entry_blocked=true; r.live_send_blocked=false;'),
 ('pending ignore expiry boundary','if(batch.now_msc>=v.expiry_msc)','if(batch.now_msc>v.expiry_msc)'),
 ('pending ignore spread deterioration','if(v.spread_ticks>v.max_spread_ticks)','if(v.spread_ticks>v.max_spread_ticks+1)'),
 ('pending ignore broker suspension','if(batch.broker_suspended[v.instrument])','if(false)'),
 ('pending ignore opposing structure','if(v.structure_direction!=0 && v.structure_direction!=v.direction)','if(false)'),
 ('pending ignore duplicate id','if(!valid || dup)','if(!valid)'),
 ('strat unlock entry_blocked','r.status=status; r.entry_blocked=true;\n      r.fault=b.fault;','r.status=status; r.entry_blocked=false;\n      r.fault=b.fault;'),
 ('strat allow streak plus one','if(cand.consecutive_losses>=pol.max_consecutive_losses)','if(cand.consecutive_losses>pol.max_consecutive_losses)'),
 ('strat ignore window losses','if(wloss>=pol.max_window_losses)','if(wloss>pol.max_window_losses)'),
 ('strat ignore window drawdown','if(wdd>=pol.max_window_drawdown_cents)','if(wdd>pol.max_window_drawdown_cents)'),
 ('strat ignore unverified outcome','if(!outcome.verified','if(false'),
 ('strat resume clears sticky fault','if(idx<0 || !m_configured[strategy] || m_buckets[idx].fault) return(false);','if(idx<0 || !m_configured[strategy]) return(false);'),
 ('strat ignore duplicate outcome','if(outcome.outcome_id==m_buckets[idx].last_outcome_id)','if(false)'),
 ('strat allow reused approval id','|| approval_id<=m_buckets[idx].last_approval_id)','|| approval_id<m_buckets[idx].last_approval_id)'),
]
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--cxx',default='g++');args=parser.parse_args()
 eq=(owner.ROOT.parent/'Execution/UstsExecutionQuality.mqh').read_text(encoding='ascii')
 sh=(owner.ROOT.parent/'Intelligence/UstsStrategyHealth.mqh').read_text(encoding='ascii')
 eq_directives=[
  '#ifndef USTS_S2_EXECUTION_QUALITY_MQH','#define USTS_S2_EXECUTION_QUALITY_MQH',
  '#define USTS_S2_EQ_WINDOW 16','#define USTS_S2_EQ_PENDING_CAP 32',
  '#define USTS_S2_EQ_LONG_MAX 9223372036854775807',
  '#define USTS_S2_EQ_REASON_DISCONNECTED 1','#define USTS_S2_EQ_REASON_SPREAD 2',
  '#define USTS_S2_EQ_REASON_LATENCY 4','#define USTS_S2_EQ_REASON_ENTRY_SLIP 8',
  '#define USTS_S2_EQ_REASON_EXIT_SLIP 16','#define USTS_S2_EQ_REASON_PARTIAL_SLIP 32',
  '#define USTS_S2_EQ_REASON_REJECTS 64','#define USTS_S2_EQ_REASON_REQUOTES 128',
  '#define USTS_S2_EQ_REASON_MOD_FAILS 256','#define USTS_S2_EQ_REASON_FAULT 512',
  '#define USTS_S2_SLIP_NONE 0','#define USTS_S2_SLIP_ENTRY 1',
  '#define USTS_S2_SLIP_EXIT 2','#define USTS_S2_SLIP_PARTIAL 3',
  '#define USTS_S2_PEND_RETAIN 0','#define USTS_S2_PEND_CANCEL_ADVISORY 1',
  '#define USTS_S2_PEND_INVALID 2','#define USTS_S2_PEND_REASON_SAFETY 1',
  '#define USTS_S2_PEND_REASON_EXPIRY 2','#define USTS_S2_PEND_REASON_SPREAD 4',
  '#define USTS_S2_PEND_REASON_RELIABILITY 8','#define USTS_S2_PEND_REASON_SETUP 16',
  '#define USTS_S2_PEND_REASON_STRUCTURE 32','#define USTS_S2_PEND_REASON_DUPLICATE 64',
  '#define USTS_S2_PEND_REASON_INVALID 128','#endif',
 ]
 eq_calls={'for','if','return','while','UstsS2InitExecLimits','UstsS2InitExecSample','UstsS2InitExecReport','UstsS2InitPendingView','UstsS2InitPendingInput','UstsS2InitPendingReport','UstsS2ExecLimitsValid','UstsS2MedianSpread','UstsS2ExecutionMonitor','FillReport','LatchFault','Configure','Inspect','ObserveExecution','UstsS2ReassessPendingOrders'}
 owner.native.check_source(eq,eq_directives,eq_calls)
 sh_directives=[
  '#ifndef USTS_S2_STRATEGY_HEALTH_MQH','#define USTS_S2_STRATEGY_HEALTH_MQH',
  '#define USTS_S2_STRAT_MAX 4','#define USTS_S2_STRAT_REGIMES 4',
  '#define USTS_S2_STRAT_BUCKETS 160','#define USTS_S2_STRAT_WINDOW_MAX 16',
  '#define USTS_S2_STRAT_CASH_MAX 1000000000000',
  '#define USTS_S2_STRAT_REASON_STREAK 1','#define USTS_S2_STRAT_REASON_WINDOW_LOSSES 2',
  '#define USTS_S2_STRAT_REASON_WINDOW_DRAWDOWN 4','#define USTS_S2_STRAT_REASON_FAULT 8','#endif',
 ]
 sh_calls={'for','if','return','while','UstsS2InitStrategyPolicy','UstsS2InitStrategyOutcome','UstsS2InitStrategyReport','UstsS2StrategyPolicyValid','UstsS2StrategyBucketIndex','UstsS2StrategyHealth','ClearWindow','FillReport','LatchFault','ConfigureStrategy','Inspect','RecordOutcome','ResumeBucket'}
 owner.native.check_source(sh,sh_directives,sh_calls)
 helpers='static int checked=0,failed=0;\nstatic void expect(const char *label,bool ok){checked++;if(!ok){failed++;Print("FAILED ",label);}}\n'
 combined=eq+sh
 prefix=owner.native.CPP_SHIM
 suffix=helpers+(owner.HERE/'execution_health_checks.cpp').read_text()
 with TemporaryDirectory(prefix='tickframe-exec-health-') as d:
  temp=Path(d);exe=owner.store.compile_source(prefix+combined+suffix,args.cxx,temp,'eh_ok')
  output=owner.store.run(exe);print(output)
  if output!='EXEC_HEALTH 59 checked; 0 failed':raise AssertionError(output)
  for label,old,new in MUTATIONS:
   if combined.count(old)!=1:raise AssertionError(f'Mutation anchor nonunique: {label}')
   exe=owner.store.compile_source(prefix+combined.replace(old,new,1)+suffix,args.cxx,temp,'eh_mutant')
   if 'FAILED ' not in owner.store.run(exe,ok=False):raise AssertionError(f'Mutation {label} not caught')
   print('EXEC_HEALTH mutation caught:',label)
  exe=owner.store.compile_source(prefix+combined+suffix,args.cxx,temp,'eh_fresh')
  for _ in range(5):
   if owner.store.run(exe)!=output:raise AssertionError('Fresh-process mismatch')
 print(f'EXEC_HEALTH {len(MUTATIONS)}/{len(MUTATIONS)} compiled/executed mutations; five stateless process repeats, no broker/order or calibration claim')
if __name__=='__main__':main()
