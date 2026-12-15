"""Adaptive position manager (EA + manual + hedging) checks; advisory-only, zero broker mutation."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import check_management_cycle as managed
owner=managed.owner
MUTATIONS=[
 ('unlock advisory_only','r.evaluated=false; r.advisory_only=true; r.live_send_blocked=true; r.config_valid=false;','r.evaluated=false; r.advisory_only=false; r.live_send_blocked=true; r.config_valid=false;'),
 ('unlock live_send','r.evaluated=false; r.advisory_only=true; r.live_send_blocked=true; r.config_valid=false;','r.evaluated=false; r.advisory_only=true; r.live_send_blocked=false; r.config_valid=false;'),
 ('skip config check','if(!UstsS2PmConfigValid(cfg)) return;','if(false) return;'),
 ('skip off-grid vol check','if(p.volume_units<p.min_volume_units || (p.volume_units%p.step_volume_units)!=0) return(false);','if(p.volume_units<p.min_volume_units) return(false);'),
 ('skip wrong-side SL check','bool sl_missing=!p.has_sl || (p.direction==1 ? (p.sl_price<=0 || p.sl_price>=p.close_price)\n                                                : (p.sl_price<=p.close_price));','bool sl_missing=!p.has_sl;'),
 ('drop manual urgent alert','d.alert_urgent=p.is_manual;','d.alert_urgent=false;'),
 ('skip account emergency','if(account_emergency || p.unrealized_pnl_cents<=-cfg.emergency_loss_cents)','if(p.unrealized_pnl_cents<=-cfg.emergency_loss_cents)'),
 ('skip per-position emergency','if(account_emergency || p.unrealized_pnl_cents<=-cfg.emergency_loss_cents)','if(account_emergency)'),
 ('time-stop closes winners','if(cfg.max_hold_sec>0 && p.hold_sec>=cfg.max_hold_sec && p.unrealized_pnl_cents<=0)','if(cfg.max_hold_sec>0 && p.hold_sec>=cfg.max_hold_sec)'),
 ('skip momentum exit','if(p.momentum_against && profit_ticks<=0 && (-profit_ticks)>=cfg.early_exit_loss_ticks)','if(false)'),
 ('allow uncloseable partial stub','if(rem<min_vol || (rem%step)!=0) return(0);','if((rem%step)!=0) return(0);'),
 ('ceil partial instead of floor','long close_u=(raw/step)*step;','long close_u=((raw+step-1)/step)*step;'),
 ('skip partial_taken check','if(!p.partial_taken && profit_ticks>=cfg.partial_trigger_ticks)','if(profit_ticks>=cfg.partial_trigger_ticks)'),
 ('skip freeze level check','if(p.freeze_level_ticks>0 && cur_dist<=p.freeze_level_ticks)','if(p.freeze_level_ticks>0 && cur_dist<0)'),
 ('allow stop widening','if(improvement>=cfg.trail_step_ticks)','if(improvement!=0)'),
 ('skip trail_step_ticks','if(improvement>=cfg.trail_step_ticks)','if(improvement>0)'),
 ('drop combined partial+trail','if(want_partial && want_trail) d.action=USTS_S2_PM_ACTION_PARTIAL_AND_TRAIL;','if(false) d.action=USTS_S2_PM_ACTION_PARTIAL_AND_TRAIL;'),
 ('skip batch count invalid_count','{ report.invalid_count=1; return; }','{ return; }'),
]
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--cxx',default='g++');args=parser.parse_args()
 pure,_,_,_,_=managed.load()
 src=(owner.ROOT.parent/'PositionManagement/UstsPositionManager.mqh').read_text(encoding='ascii')
 directives=[
  '#ifndef USTS_S2_POSITION_MANAGER_MQH','#define USTS_S2_POSITION_MANAGER_MQH',
  '#define USTS_S2_PM_MAX_POSITIONS 32','#define USTS_S2_PM_LONG_MAX 9223372036854775807',
  '#define USTS_S2_PM_ACTION_NONE 0','#define USTS_S2_PM_ACTION_HOLD 1',
  '#define USTS_S2_PM_ACTION_ATTACH_SL 2','#define USTS_S2_PM_ACTION_TRAIL_SL 3',
  '#define USTS_S2_PM_ACTION_PARTIAL_CLOSE 4','#define USTS_S2_PM_ACTION_PARTIAL_AND_TRAIL 5',
  '#define USTS_S2_PM_ACTION_EXIT 6','#define USTS_S2_PM_ACTION_EMERGENCY_EXIT 7',
  '#define USTS_S2_PM_ACTION_INVALID 8','#define USTS_S2_PM_NOTE_NONE 0',
  '#define USTS_S2_PM_NOTE_MANUAL_MISSING_SL 1','#define USTS_S2_PM_NOTE_EA_MISSING_SL 2',
  '#define USTS_S2_PM_NOTE_FROZEN 4','#define USTS_S2_PM_NOTE_PARTIAL_SKIPPED_GRID 8',
  '#define USTS_S2_PM_NOTE_BREAKEVEN 16','#define USTS_S2_PM_NOTE_VOL_TRAIL 32',
  '#define USTS_S2_PM_NOTE_TIME_STOP 64','#define USTS_S2_PM_NOTE_MOMENTUM_EXIT 128',
  '#define USTS_S2_PM_NOTE_EMERGENCY_LOSS 256','#define USTS_S2_PM_NOTE_ACCOUNT_EMERGENCY 512',
  '#endif',
 ]
 calls={'for','if','return','while','UstsS2InitPmConfig','UstsS2InitPmPosition','UstsS2InitPmDecision','UstsS2InitPmBatchInput','UstsS2InitPmBatchReport','UstsS2PmConfigValid','UstsS2PmPositionValid','UstsS2PmMax3','UstsS2PmComputePartialUnits','UstsS2EvaluatePosition','UstsS2EvaluatePositionBatch'}
 owner.native.check_source(src,directives,calls)
 suffix=(owner.HERE/'position_manager_checks.cpp').read_text()
 with TemporaryDirectory(prefix='tickframe-pos-mgr-') as d:
  temp=Path(d);exe=owner.store.compile_source(pure+src+suffix,args.cxx,temp,'pm_ok')
  output=owner.store.run(exe);print(output)
  if output!='POSITION_MANAGER 26 checked; 0 failed':raise AssertionError(output)
  for label,old,new in MUTATIONS:
   if src.count(old)!=1:raise AssertionError(f'Mutation anchor nonunique: {label}')
   exe=owner.store.compile_source(pure+src.replace(old,new,1)+suffix,args.cxx,temp,'pm_mut')
   if 'FAILED ' not in owner.store.run(exe,ok=False):raise AssertionError(f'Mutation {label} not caught')
   print('POSITION_MANAGER mutation caught:',label)
  exe=owner.store.compile_source(pure+src+suffix,args.cxx,temp,'pm_fresh')
  for _ in range(5):
   if owner.store.run(exe)!=output:raise AssertionError('Fresh-process mismatch')
 print(f'POSITION_MANAGER {len(MUTATIONS)}/{len(MUTATIONS)} compiled/executed mutations; five stateless process repeats, advisory-only')
if __name__=='__main__':main()
