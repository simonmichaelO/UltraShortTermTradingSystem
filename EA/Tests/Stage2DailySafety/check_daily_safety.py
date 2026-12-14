"""Guarded native daily-policy source, supplied fiction only; no I/O/provider evidence."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'Stage2CheckpointStore'))
import check_checkpoint_store as store
sys.path.insert(0,str(HERE.parent/'Stage2Foundation'))
import check_native_sources as native
HEADER=HERE.parents[1]/'Include/USTS/Risk/UstsDailySafety.mqh'
MUTATIONS=[
 ('grant entries','r.entry_blocked=true;','r.entry_blocked=false;'),
 ('ignore unknown seed','s.known &&','true &&'),
 ('ignore sticky hold','|| s.hold ||','|| false ||'),
 ('ignore incomplete observations','!o.complete ||','false ||'),
 ('ignore continuity','!o.continuity','false'),
 ('ignore cash coverage','!o.cash_complete','false'),
 ('ignore cash change','o.cash_changed','false'),
 ('ignore scope','o.scope!=s.scope','false'),
 ('ignore config','o.config!=s.config','false'),
 ('allow daily reset','o.day!=s.day','false'),
 ('accept duplicate observation','o.observed_msc<=s.last_msc','o.observed_msc<s.last_msc'),
 ('lose hold after rejection','s.hold=true;\n      r.emergency_required=true;','s.hold=false;\n      r.emergency_required=true;'),
 ('ignore new peak','if(o.equity_cents>s.peak_cents)','if(false)'),
 ('exclude drawdown equality','o.equity_cents<=threshold','o.equity_cents<threshold'),
 ('round drawdown up','((s.peak_cents%5)*3)/5','((s.peak_cents%5)*3+4)/5'),
 ('clear sticky drawdown','if(o.equity_cents<=threshold) s.drawdown=true;','s.drawdown=(o.equity_cents<=threshold);'),
 ('exclude target equality','o.equity_cents>=s.start_cents*16','o.equity_cents>s.start_cents*16'),
 ('clear sticky target','if(s.start_cents<=USTS_S2_DAILY_LONG_MAX/16 && o.equity_cents>=s.start_cents*16) s.target=true;','s.target=(s.start_cents<=USTS_S2_DAILY_LONG_MAX/16 && o.equity_cents>=s.start_cents*16);'),
 ('monitor while positions remain','s.target && o.flat && !s.drawdown','s.target && !s.drawdown'),
 ('monitor despite emergency','s.target && o.flat && !s.drawdown','s.target && o.flat'),
 ('disable management','r.manage_existing=true;','r.manage_existing=false;'),
]
def main():
 source=HEADER.read_text(encoding='ascii')
 native.check_source(source,['#ifndef USTS_S2_DAILY_SAFETY_MQH','#define USTS_S2_DAILY_SAFETY_MQH','#define USTS_S2_DAILY_LONG_MAX 9223372036854775807','#endif'],{'UstsS2InitDailyState','UstsS2DailyStateValid','UstsS2EvaluateDaily','if','return'})
 prefix='#include <iostream>\n#include <string>\nusing string=std::string;\nstatic_assert(sizeof(long)==8);\n'
 tests=(HERE/'daily_checks.cpp').read_text()
 with TemporaryDirectory(prefix='tickframe-daily-safety-') as folder:
  temp=Path(folder)
  exe=store.compile_source(prefix+source+tests,'g++',temp,'daily')
  output=store.run(exe);print(output)
  if output!='DAILY_SAFETY 452 checked; 0 failed':raise AssertionError(output)
  for label,old,new in MUTATIONS:
   if source.count(old)!=1:raise AssertionError(label+': nonunique anchor')
   exe=store.compile_source(prefix+source.replace(old,new,1)+tests,'g++',temp,'mutant')
   if 'FAILED ' not in store.run(exe,ok=False):raise AssertionError(label+': no intended assertion failure')
   print('DAILY mutation caught:',label)
  for _ in range(3):
   exe=store.compile_source(prefix+source+tests,'g++',temp,'fresh')
   if store.run(exe)!=output:raise AssertionError('nondeterministic fresh process')
 print(f'DAILY_SAFETY {len(MUTATIONS)}/{len(MUTATIONS)} compiled/executed mutations; three repeated fresh-process runs (not persistence evidence)')
if __name__=='__main__':main()
