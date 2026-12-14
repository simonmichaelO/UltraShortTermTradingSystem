"""Durable joined daily policy, exact native source; Linux fixtures are not broker evidence."""
import argparse
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import check_recovery_owner as owner
MUTATIONS=[
 ('skip second daily observation','source.Observe(m_head,second)','true'),
 ('ignore changed daily fields','UstsS2SameDailyObservation(first,second)','true'),
 ('ignore changed equity','a.equity_cents==b.equity_cents','true'),
 ('ignore changed flat state','a.flat==b.flat','true'),
 ('clear persisted lifecycle hold','daily.hold=next.lifecycle_fault;','daily.hold=false;'),
 ('omit durable hold','else next.lifecycle_fault=true;','else next.lifecycle_fault=false;'),
 ('omit peak update','checkpoint.peak_cents=daily.peak_cents;','checkpoint.peak_cents=checkpoint.peak_cents;'),
 ('omit target latch','checkpoint.target_latched=daily.target;','checkpoint.target_latched=false;'),
 ('omit drawdown latch','checkpoint.drawdown_latched=daily.drawdown;','checkpoint.drawdown_latched=false;'),
 ('omit checkpoint advance','checkpoint.generation=next.recovery.minimum_generation+1;','checkpoint.generation=next.recovery.minimum_generation;'),
 ('publish report before commit','ENUM_USTS_S2_RECOVERY_OWNER_RESULT result=CommitCandidate(authority,next,USTS_S2_ROOT_CHANGE);','report=candidate; ENUM_USTS_S2_RECOVERY_OWNER_RESULT result=CommitCandidate(authority,next,USTS_S2_ROOT_CHANGE);'),
 ('ignore failed commit publication','if(result==USTS_S2_OWNER_COMMITTED) report=candidate;','report=candidate;'),
 ('ignore continuity in reducer','!o.continuity','false'),
 ('ignore cash changes in reducer','o.cash_changed ||','false ||'),
 ('omit emergency on refused report','r.accepted=false; r.entry_blocked=true; r.emergency_required=true;','r.accepted=false; r.entry_blocked=true; r.emergency_required=false;'),
 ('mislabel accepted daily audit event','candidate.accepted ? USTS_S2_EVENT_CHECKPOINT : USTS_S2_EVENT_REFUSAL','candidate.accepted ? USTS_S2_EVENT_REFUSAL : USTS_S2_EVENT_REFUSAL'),
]
def host_checks(pure,adapters,fixture,source,helpers,cxx,temp):
 root=temp/'daily-data';root.mkdir();trusted=temp/'daily-test-authority';trusted.mkdir()
 host=(owner.store.HERE/'host_file_shim.hpp').read_text().replace('name.rfind("tickframe_cp_",0)!=0',
  '(name.rfind("tickframe_ls_",0)!=0 && name.rfind("tickframe_audit_",0)!=0 && name.rfind("tickframe_ah_",0)!=0 && name.rfind("tickframe_as_",0)!=0 && name.rfind("tickframe_ac_",0)!=0 && name.rfind("tickframe_bk_",0)!=0)')
 old='std::filesystem::rename(src,dst,error);'
 hook='if(from.rfind("tickframe_ls_",0)==0){host_die(5);} '+old+' if(!error && from.rfind("tickframe_ls_",0)==0){host_die(6);}'
 if host.count(old)!=1:raise AssertionError('Daily death hook nonunique')
 host='#include <cstdlib>\nvoid host_die(int point);\n'+host.replace(old,hook,1)
 provider=(owner.HERE/'host_authority.hpp').read_text().replace('AUTHORITY_ROOT',json.dumps(str(trusted/'root')))
 setup=helpers+provider+(owner.HERE/'proof_fixture.hpp').read_text()+(owner.HERE/'daily_fixture.hpp').read_text().split('void daily_seed(',1)[0]
 exe=owner.store.compile_source(pure+host.replace('HOST_ROOT',json.dumps(str(root)))+adapters+fixture+source+setup+(owner.HERE/'daily_host.cpp').read_text(),cxx,temp,'daily_host')
 for operation in ('target','drawdown','hold'):
  for point in (0,1,5,6,8,9):
   for folder in (root,trusted):
    for path in folder.iterdir():path.unlink()
   owner.store.run(exe,'prepare')
   original=(root/'tickframe_ls_fixture-account_demo_3.ls').read_bytes()
   result=subprocess.run([str(exe),operation,str(point)],capture_output=True,text=True,timeout=10)
   if result.stderr or result.returncode!=(70+point if point else 0):raise AssertionError(str(result))
   pending=point in (1,5,6)
   expected='7 3 0 '+('7 ' if operation=='hold' else '8 ')+('1 8' if pending else '0 9')
   actual=owner.store.run(exe,'inspect')
   if actual!=expected:raise AssertionError((operation,point,actual,expected))
   if pending:
    before={p.name:p.read_bytes() for p in root.iterdir()}
    owner.store.run(exe,'open',ok=False)
    owner.store.run(exe,'recover',ok=point==6)
    if before!={p.name:p.read_bytes() for p in root.iterdir()}:raise AssertionError('Recovery reconstructed missing daily bytes')
   if point in (0,6,8,9):
    owner.store.run(exe,'verify',operation)
    (root/'tickframe_ls_fixture-account_demo_8.ls').write_bytes(original)
    before={p.name:p.read_bytes() for p in root.iterdir()};anchor=(trusted/'root').read_bytes()
    owner.store.run(exe,'open',ok=False)
    if before!={p.name:p.read_bytes() for p in root.iterdir()} or anchor!=(trusted/'root').read_bytes():raise AssertionError('Rollback refusal changed daily state')
   if (root/'tickframe_ls_fixture-account_demo_3.ls').read_bytes()!=original:raise AssertionError('Original overwritten')
   print('HOST_DAILY',operation,'window',point,'passed')
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--cxx',default='g++');args=parser.parse_args()
 pure,adapters,fixture,source=owner.load()
 memory=(owner.store.HERE/'memory_file_shim.hpp').read_text().replace('s.rfind("tickframe_cp_",0)!=0',
  '(s.rfind("tickframe_ls_",0)!=0 && s.rfind("tickframe_audit_",0)!=0 && s.rfind("tickframe_ah_",0)!=0 && s.rfind("tickframe_as_",0)!=0 && s.rfind("tickframe_ac_",0)!=0 && s.rfind("tickframe_bk_",0)!=0)')
 helpers=(owner.history.HERE/'history_checks.cpp').read_text().split('void seed(',1)[0]+(owner.HERE/'archive_fixture.hpp').read_text()
 setup=helpers+(owner.HERE/'fixture_authority.hpp').read_text()+(owner.HERE/'proof_fixture.hpp').read_text()+(owner.HERE/'proof_checks.cpp').read_text().split('int main()',1)[0]+(owner.HERE/'daily_fixture.hpp').read_text()
 prefix=pure+memory+adapters+fixture;suffix=setup+(owner.HERE/'daily_checks.cpp').read_text()
 with TemporaryDirectory(prefix='tickframe-daily-owner-') as folder:
  temp=Path(folder);exe=owner.store.compile_source(prefix+source+suffix,args.cxx,temp,'daily')
  output=owner.store.run(exe);print(output)
  # Pin exact execution count; compilation or UBSan failure never counts as a mutation kill.
  if output!='DAILY_OWNER 71 checked; 0 failed':raise AssertionError(output)
  for label,old,new in MUTATIONS:
   if source.count(old)!=1:raise AssertionError(label+': nonunique mutation anchor')
   exe=owner.store.compile_source(prefix+source.replace(old,new,1)+suffix,args.cxx,temp,'daily_mutant')
   if 'FAILED ' not in owner.store.run(exe,ok=False):raise AssertionError(label+': no intended assertion failure')
   print('DAILY_OWNER mutation caught:',label)
  host_checks(pure,adapters,fixture,source,helpers,args.cxx,temp)
 print(f'DAILY_OWNER {len(MUTATIONS)}/{len(MUTATIONS)} compiled/executed mutations; 18 host scenarios; not Windows/broker qualification')
if __name__=='__main__':main()
