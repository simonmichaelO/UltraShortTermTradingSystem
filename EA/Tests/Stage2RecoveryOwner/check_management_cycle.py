"""Exact guarded no-send management-first coordinator; not installed EA scheduling."""
import argparse
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import check_recovery_owner as owner
HEADER=owner.ROOT.parent/'Integration/UstsManagementCycle.mqh'
INCLUDE=r'#include <USTS\Recovery\UstsRecoveryOwner.mqh>'
MUTATIONS=[
 ('grant entries','r.entry_blocked=true;','r.entry_blocked=false;'),
 ('skip all management','if(m_running) return;','if(true) return;'),
 ('keep running guard latched','      m_running=false;\n     }','      m_running=true;\n     }'),
 ('skip management delivery','report.management_delivered=sink.Deliver(report.safety);','report.management_delivered=false;'),
 ('report undelivered management accepted','report.management_delivered=sink.Deliver(report.safety);','report.management_delivered=sink.Deliver(report.safety) || true;'),
 ('deliver management after storage','report.management_delivered=sink.Deliver(report.safety);','report.daily_result=owner.ObserveDaily(authority,daily,report.daily); report.management_delivered=sink.Deliver(report.safety);'),
 ('skip daily on sink refusal','report.daily_attempted=true;','if(!report.management_delivered) { m_running=false; return; } report.daily_attempted=true;'),
 ('skip daily on safety emergency','report.daily_attempted=true;','if(report.safety.emergency_required) { m_running=false; return; } report.daily_attempted=true;'),
 ('drain failed daily outcome','if(report.daily_result==USTS_S2_OWNER_COMMITTED)','if(true)'),
 ('skip hold audit','if(report.daily_result==USTS_S2_OWNER_COMMITTED)','if(report.daily_result==USTS_S2_OWNER_COMMITTED && report.daily.accepted)'),
 ('skip context binding','retained.state.recovery.account_scope!=scope','false'),
 ('omit management assessment','!report.management_delivered || report.safety.emergency_required','false || report.safety.emergency_required'),
 ('omit safety emergency assessment','report.safety.emergency_required\n','false\n'),
 ('erase published safety view','report.daily_attempted=true;','UstsS2InitAccountSafetyReport(report.safety); report.daily_attempted=true;'),
 ('drain twice per cycle','report.audit_result=owner.Drain(authority,report.audit_ack);','report.audit_result=owner.Drain(authority,report.audit_ack); if(report.audit_result==USTS_S2_OWNER_COMMITTED) report.audit_result=owner.Drain(authority,report.audit_ack);'),
]
def load():
 pure,adapters,fixture,source=owner.load()
 cycle=HEADER.read_text(encoding='ascii')
 owner.native.check_source(cycle,['#ifndef USTS_S2_MANAGEMENT_CYCLE_MQH','#define USTS_S2_MANAGEMENT_CYCLE_MQH',INCLUDE,'#endif'],owner.CALLS|{'Deliver','Run','UstsS2InitManagementCycleReport','UstsS2ManagementCycle'})
 if cycle.count(INCLUDE)!=1:raise AssertionError('Cycle include nonunique')
 return pure,adapters,fixture,source,cycle.replace(INCLUDE,'',1)
def host_checks(pure,adapters,fixture,source,cycle,helpers,cxx,temp):
 root=temp/'cycle-data';root.mkdir();trusted=temp/'cycle-test-authority';trusted.mkdir()
 host=(owner.store.HERE/'host_file_shim.hpp').read_text().replace('name.rfind("tickframe_cp_",0)!=0',
  '(name.rfind("tickframe_ls_",0)!=0 && name.rfind("tickframe_audit_",0)!=0 && name.rfind("tickframe_ah_",0)!=0 && name.rfind("tickframe_as_",0)!=0 && name.rfind("tickframe_ac_",0)!=0 && name.rfind("tickframe_bk_",0)!=0)')
 old='std::filesystem::rename(src,dst,error);'
 hook='if(from.rfind("tickframe_ls_",0)==0){host_die(5);} '+old+' if(!error && from.rfind("tickframe_ls_",0)==0){host_die(6);}'
 if host.count(old)!=1:raise AssertionError('Cycle death hook nonunique')
 host='#include <cstdlib>\nvoid host_die(int point);\n'+host.replace(old,hook,1)
 provider=(owner.HERE/'host_authority.hpp').read_text().replace('AUTHORITY_ROOT',json.dumps(str(trusted/'root')))
 setup=helpers+provider+(owner.HERE/'proof_fixture.hpp').read_text()+(owner.HERE/'daily_fixture.hpp').read_text().split('void daily_seed(',1)[0]
 setup+=(owner.HERE/'protection_fixture.hpp').read_text()+(owner.HERE/'safety_fixture.hpp').read_text()
 exe=owner.store.compile_source(pure+host.replace('HOST_ROOT',json.dumps(str(root)))+adapters+fixture+source+cycle+setup+(owner.HERE/'cycle_host.cpp').read_text(),cxx,temp,'cycle_host')
 windows=[(0,0),*[(phase,point) for phase in (1,2) for point in (1,5,6,8)],(0,9)]
 for operation in ('target','drawdown','hold'):
  for phase,point in windows:
   for folder in (root,trusted):
    for path in folder.iterdir():path.unlink()
   owner.store.run(exe,'prepare');original=(root/'tickframe_ls_fixture-account_demo_3.ls').read_bytes()
   result=subprocess.run([str(exe),operation,str(point),str(phase)],capture_output=True,text=True,timeout=10)
   if result.stderr or result.returncode!=(70+point if point else 0) or result.stdout.strip()!='CYCLE_MANAGEMENT_FIRST':raise AssertionError(str(result))
   pending=point in (1,5,6)
   generation=6+phase if phase else 8
   revision=7+phase*2-(1 if pending else 0) if phase else 11
   expected=f'{generation} 3 0 '+('7 ' if operation=='hold' else '8 ')+f'{int(pending)} {revision}'
   actual=owner.store.run(exe,'inspect')
   if actual!=expected:raise AssertionError((operation,phase,point,actual,expected))
   if pending:
    before={p.name:p.read_bytes() for p in root.iterdir()}
    owner.store.run(exe,'open',ok=False);owner.store.run(exe,'recover',ok=point==6)
    if before!={p.name:p.read_bytes() for p in root.iterdir()}:raise AssertionError('Pending cycle reconstructed files')
   if point in (0,6,8,9):
    queued=1 if phase==1 else 0
    owner.store.run(exe,'verify',operation,str(queued))
    (root/f'tickframe_ls_fixture-account_demo_{generation+1}.ls').write_bytes(original)
    before={p.name:p.read_bytes() for p in root.iterdir()};anchor=(trusted/'root').read_bytes()
    owner.store.run(exe,'open',ok=False)
    if before!={p.name:p.read_bytes() for p in root.iterdir()} or anchor!=(trusted/'root').read_bytes():raise AssertionError('Cycle rollback refusal modified data')
   if (root/'tickframe_ls_fixture-account_demo_3.ls').read_bytes()!=original:raise AssertionError('Cycle overwrote original')
   print('HOST_CYCLE',operation,'phase',phase,'window',point,'management-first passed')
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--cxx',default='g++');args=parser.parse_args()
 pure,adapters,fixture,source,cycle=load()
 memory=(owner.store.HERE/'memory_file_shim.hpp').read_text().replace('s.rfind("tickframe_cp_",0)!=0',
  '(s.rfind("tickframe_ls_",0)!=0 && s.rfind("tickframe_audit_",0)!=0 && s.rfind("tickframe_ah_",0)!=0 && s.rfind("tickframe_as_",0)!=0 && s.rfind("tickframe_ac_",0)!=0 && s.rfind("tickframe_bk_",0)!=0)')
 helpers=(owner.history.HERE/'history_checks.cpp').read_text().split('void seed(',1)[0]+(owner.HERE/'archive_fixture.hpp').read_text()
 setup=helpers+(owner.HERE/'fixture_authority.hpp').read_text()+(owner.HERE/'proof_fixture.hpp').read_text()+(owner.HERE/'proof_checks.cpp').read_text().split('int main()',1)[0]
 setup+=(owner.HERE/'daily_fixture.hpp').read_text()+(owner.HERE/'protection_fixture.hpp').read_text()+(owner.HERE/'safety_fixture.hpp').read_text()+(owner.HERE/'cycle_fixture.hpp').read_text()
 prefix=pure+memory+adapters+fixture+source;suffix=setup+(owner.HERE/'cycle_checks.cpp').read_text()
 with TemporaryDirectory(prefix='tickframe-management-cycle-') as folder:
  temp=Path(folder);exe=owner.store.compile_source(prefix+cycle+suffix,args.cxx,temp,'cycle')
  output=owner.store.run(exe);print(output)
  if output!='MANAGEMENT_CYCLE 92 checked; 0 failed':raise AssertionError(output)
  for label,old,new in MUTATIONS:
   if cycle.count(old)!=1:raise AssertionError(label+': nonunique mutation anchor')
   exe=owner.store.compile_source(prefix+cycle.replace(old,new,1)+suffix,args.cxx,temp,'cycle_mutant')
   if 'FAILED ' not in owner.store.run(exe,ok=False):raise AssertionError(label+': no intended assertion failure')
   print('CYCLE mutation caught:',label)
  host_checks(pure,adapters,fixture,source,cycle,helpers,args.cxx,temp)
 print(f'MANAGEMENT_CYCLE {len(MUTATIONS)}/{len(MUTATIONS)} compiled/executed mutations; 30 management-first host scenarios; source-only, not broker/MT5 evidence')
if __name__=='__main__':main()
