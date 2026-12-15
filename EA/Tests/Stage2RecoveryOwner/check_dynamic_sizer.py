"""Dynamic risk sizer, correlation/directional caps & cumulative overall-drawdown tracker checks."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import check_management_cycle as managed
owner=managed.owner
MUTATIONS=[
 ('unlock advisory_only','r.evaluated=false; r.advisory_only=true; r.live_send_blocked=true;','r.evaluated=false; r.advisory_only=false; r.live_send_blocked=true;'),
 ('unlock live_send','r.evaluated=false; r.advisory_only=true; r.live_send_blocked=true;','r.evaluated=false; r.advisory_only=true; r.live_send_blocked=false;'),
 ('enable unauthorized overall_shutdown in tracker','state.overall_shutdown=false;\n   return(true);','state.overall_shutdown=state.throttle_active;\n   return(true);'),
 ('enable unauthorized overall_shutdown in report','report.overall_shutdown=false;','report.overall_shutdown=dd.throttle_active;'),
 ('relax 10pct hard risk cap','if(c.max_risk_bps>USTS_S2_DS_HARD_MAX_RISK_BPS) return(false);','if(c.max_risk_bps>2000) return(false);'),
 ('skip config validation in sizing','if(!UstsS2DynamicSizerConfigValid(cfg))','if(false)'),
 ('skip request validation in sizing','if(!UstsS2SizingRequestValid(req))','if(false)'),
 ('net buy and sell instead of gross','long both=b+s;','long both=(b>s ? b-s : s-b);'),
 ('skip negative exposure check','if(b<0 || s<0 || b>USTS_S2_DS_LONG_MAX-s)','if(b>USTS_S2_DS_LONG_MAX/2 || s>USTS_S2_DS_LONG_MAX/2)'),
 ('skip volatility scaling','if(req.volatility_scale_bps>10000)','if(false)'),
 ('skip loss streak penalty','if(req.consecutive_losses>0 && cfg.loss_step_bps>0)','if(false)'),
 ('skip drawdown throttle reduction','if(dd.initialized && dd.throttle_active && cfg.dd_reduction_bps>0)','if(false)'),
 ('skip total portfolio cap veto','if(rem_tot<=0) report.veto_mask=report.veto_mask | USTS_S2_DS_VETO_TOTAL_CAP;','if(false) report.veto_mask=report.veto_mask | USTS_S2_DS_VETO_TOTAL_CAP;'),
 ('skip group cap veto','if(rem_grp<=0) report.veto_mask=report.veto_mask | USTS_S2_DS_VETO_GROUP_CAP;','if(false) report.veto_mask=report.veto_mask | USTS_S2_DS_VETO_GROUP_CAP;'),
 ('skip directional cap veto','if(rem_dir<=0) report.veto_mask=report.veto_mask | USTS_S2_DS_VETO_DIR_CAP;','if(false) report.veto_mask=report.veto_mask | USTS_S2_DS_VETO_DIR_CAP;'),
 ('ceil steps instead of floor','long steps=allowed/risk_per_step;','long steps=(allowed+risk_per_step-1)/risk_per_step;'),
 ('skip margin cap','if(req.margin_per_step_cents>0)','if(false)'),
 ('drop max_drawdown_bps retention','if(state.drawdown_bps>state.max_drawdown_bps) state.max_drawdown_bps=state.drawdown_bps;','state.max_drawdown_bps=state.drawdown_bps;'),
]
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--cxx',default='g++');args=parser.parse_args()
 pure,_,_,_,_=managed.load()
 src=(owner.ROOT.parent/'Risk/UstsDynamicSizer.mqh').read_text(encoding='ascii')
 directives=[
  '#ifndef USTS_S2_DYNAMIC_SIZER_MQH','#define USTS_S2_DYNAMIC_SIZER_MQH',
  '#define USTS_S2_DS_INSTRUMENTS 10','#define USTS_S2_DS_GROUPS 6',
  '#define USTS_S2_DS_HARD_MAX_RISK_BPS 1000','#define USTS_S2_DS_LONG_MAX 9223372036854775807',
  '#define USTS_S2_DS_VETO_NONE 0','#define USTS_S2_DS_VETO_CONFIG 1',
  '#define USTS_S2_DS_VETO_REQUEST 2','#define USTS_S2_DS_VETO_EXPOSURE 4',
  '#define USTS_S2_DS_VETO_TOTAL_CAP 8','#define USTS_S2_DS_VETO_GROUP_CAP 16',
  '#define USTS_S2_DS_VETO_DIR_CAP 32','#define USTS_S2_DS_VETO_OVERFLOW 64',
  '#define USTS_S2_DS_VETO_MARGIN 128','#define USTS_S2_DS_VETO_BELOW_MIN_LOT 256',
  '#endif',
 ]
 calls={'for','if','return','while','UstsS2InitOverallDdState','UstsS2InitDynamicSizerConfig','UstsS2InitExposureSnapshot','UstsS2InitSizingRequest','UstsS2InitSizingReport','UstsS2DsFloorBps','UstsS2DsRatioBps','UstsS2DynamicSizerConfigValid','UstsS2UpdateOverallDrawdown','UstsS2SizingRequestValid','UstsS2ComputeDynamicSize'}
 owner.native.check_source(src,directives,calls)
 suffix=(owner.HERE/'dynamic_sizer_checks.cpp').read_text()
 with TemporaryDirectory(prefix='tickframe-dyn-sizer-') as d:
  temp=Path(d);exe=owner.store.compile_source(pure+src+suffix,args.cxx,temp,'ds_ok')
  output=owner.store.run(exe);print(output)
  if output!='DYNAMIC_SIZER 23 checked; 0 failed':raise AssertionError(output)
  for label,old,new in MUTATIONS:
   if src.count(old)!=1:raise AssertionError(f'Mutation anchor nonunique: {label}')
   exe=owner.store.compile_source(pure+src.replace(old,new,1)+suffix,args.cxx,temp,'ds_mut')
   if 'FAILED ' not in owner.store.run(exe,ok=False):raise AssertionError(f'Mutation {label} not caught')
   print('DYNAMIC_SIZER mutation caught:',label)
  exe=owner.store.compile_source(pure+src+suffix,args.cxx,temp,'ds_fresh')
  for _ in range(5):
   if owner.store.run(exe)!=output:raise AssertionError('Fresh-process mismatch')
 print(f'DYNAMIC_SIZER {len(MUTATIONS)}/{len(MUTATIONS)} compiled/executed mutations; five stateless process repeats, overall_shutdown=false')
if __name__=='__main__':main()
