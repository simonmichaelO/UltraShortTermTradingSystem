"""Joined proof-bound lifecycle source, supplied-fiction only; no MT5 or provider authentication."""
import argparse
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import check_recovery_owner as owner


MUTATIONS=[
 ('ignore exact evidence root','!UstsS2SameRecoveryRoot(e.root, m_head)','false'),
 ('ignore connection loss','!e.connected || !e.whole_account','false || !e.whole_account'),
 ('ignore whole account coverage','!e.whole_account || !e.coverage','false || !e.coverage'),
 ('ignore coverage completeness','!e.coverage\n','false\n'),
 ('ignore revision bound','e.source_revision > USTS_S2_RECOVERY_MAX_COUNTER','false'),
 ('ignore evidence time floor','e.observed_msc < m_owner.committed.state.events.last_msc','false'),
 ('skip second observation equality','!UstsS2SameLifecycleEvidence(current, expected)','false'),
 ('accept unpersisted checkpoint proof','retained != e.checkpoint_text','false'),
 ('suppress known unprotected exposure','e.unresolved, e.unprotected) != USTS_S2_RECOVERY_OK','e.unresolved, 0) != USTS_S2_RECOVERY_OK'),
 ('invent symbol bindings','UstsS2RecordMapping(view.instruments, i, e.symbols[i])','UstsS2RecordMapping(view.instruments, i, UstsS2CanonicalName(i))'),
 ('allow On Auto requests','mode != USTS_S2_LOCAL_PAPER || !Gate(authority)','(mode < USTS_S2_LOCAL_PAPER || mode > USTS_S2_LOCAL_AUTO) || !Gate(authority)'),
 ('keep Paper intent after mutation','      RevokePaper();\n      if(m_head.revision','      if(m_head.revision'),
 ('ack Paper entry early','int result = (int)UstsS2ProposePaperEntry(view, proposal);','int result = (int)UstsS2ProposePaperEntry(view, proposal); decision = result;'),
 ('accept identical checkpoint','checkpoint.generation <= m_head.checkpoint_floor','checkpoint.generation < m_head.checkpoint_floor'),
 ('skip final root and prefix check','|| !Gate(authority)) { RevokePaper(); return(false); }','|| false) { RevokePaper(); return(false); }'),
 ('ignore proposal observation binding','proposal.observed_msc != e.observed_msc','false'),
 ('remove evidence receipt','if(UstsS2AppendEvent(next.events, e.observed_msc, USTS_S2_EVENT_RECONCILIATION,\n                          (int)e.source_revision, proposal.instrument_index) != USTS_S2_EVENT_OK)','if(false)'),
]

def host_checks(pure,adapters,fixture,source,helpers,cxx,temp):
    root=temp/'proof-data';root.mkdir();trusted=temp/'proof-independent-fixture';trusted.mkdir()
    host=(owner.store.HERE/'host_file_shim.hpp').read_text().replace('name.rfind("tickframe_cp_",0)!=0',
      '(name.rfind("tickframe_ls_",0)!=0 && name.rfind("tickframe_audit_",0)!=0 && name.rfind("tickframe_ah_",0)!=0 && name.rfind("tickframe_as_",0)!=0 && name.rfind("tickframe_ac_",0)!=0 && name.rfind("tickframe_bk_",0)!=0)')
    old='std::filesystem::rename(src,dst,error);'
    hook='if(from.rfind("tickframe_ls_",0)==0){host_die(5);} '+old+' if(!error && from.rfind("tickframe_ls_",0)==0){host_die(6);}'
    if host.count(old)!=1:raise AssertionError('Proof death hook nonunique')
    host='#include <cstdlib>\nvoid host_die(int point);\n'+host.replace(old,hook,1)
    provider=(owner.HERE/'host_authority.hpp').read_text().replace('AUTHORITY_ROOT',json.dumps(str(trusted/'root')))
    exe=owner.store.compile_source(pure+host.replace('HOST_ROOT',json.dumps(str(root)))+adapters+fixture+source+helpers+
      provider+(owner.HERE/'proof_fixture.hpp').read_text()+(owner.HERE/'proof_host.cpp').read_text(),cxx,temp,'proof_host')
    for operation in ('paper','checkpoint'):
        for point in (0,1,5,6,8,9):
            for folder in (root,trusted):
                for path in folder.iterdir():path.unlink()
            owner.store.run(exe,'prepare')
            original=(root/'tickframe_ls_fixture-account_demo_3.ls').read_bytes()
            result=subprocess.run([str(exe),operation,str(point)],capture_output=True,text=True,timeout=10)
            if result.stderr or result.returncode!=(70+point if point else 0):raise AssertionError(str(result))
            pending=point in (1,5,6)
            expected='7 3 '+('1 7 ' if operation=='paper' else '0 8 ')+('1 8' if pending else '0 9')
            if owner.store.run(exe,'inspect')!=expected:raise AssertionError('Proof spent root differs')
            before={p.name:p.read_bytes() for p in root.iterdir()}
            if pending:
                owner.store.run(exe,'open',ok=False)
                owner.store.run(exe,'recover',ok=point==6)
                if before!={p.name:p.read_bytes() for p in root.iterdir()}:raise AssertionError('Pending proof reconstructed local files')
            if point in (0,6,8,9):
                owner.store.run(exe,'verify',operation)
                if operation=='checkpoint':
                    # File rollback cannot lower independently retained checkpoint floor.
                    (root/'tickframe_ls_fixture-account_demo_8.ls').write_bytes(original)
                else:
                    # Cold proof path must still verify the acknowledged genesis event.
                    (root/'tickframe_audit_fixture-account_demo_4_3_1.evt').unlink()
                before={p.name:p.read_bytes() for p in root.iterdir()};anchor=(trusted/'root').read_bytes()
                owner.store.run(exe,'open',ok=False)
                if before!={p.name:p.read_bytes() for p in root.iterdir()} or anchor!=(trusted/'root').read_bytes():
                    raise AssertionError('History/rollback refusal wrote recovery state')
            if (root/'tickframe_ls_fixture-account_demo_3.ls').read_bytes()!=original:raise AssertionError('Original snapshot changed')
            print('HOST_PROOF',operation,'window',point,'passed')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--cxx',default='g++');args=p.parse_args()
    pure,adapters,fixture,source=owner.load()
    memory=(owner.store.HERE/'memory_file_shim.hpp').read_text().replace('s.rfind("tickframe_cp_",0)!=0',
      '(s.rfind("tickframe_ls_",0)!=0 && s.rfind("tickframe_audit_",0)!=0 && s.rfind("tickframe_ah_",0)!=0 && s.rfind("tickframe_as_",0)!=0 && s.rfind("tickframe_ac_",0)!=0 && s.rfind("tickframe_bk_",0)!=0)')
    helpers=(owner.history.HERE/'history_checks.cpp').read_text().split('void seed(',1)[0]+(owner.HERE/'archive_fixture.hpp').read_text()
    prefix=pure+memory+adapters+fixture
    suffix=helpers+(owner.HERE/'fixture_authority.hpp').read_text()+(owner.HERE/'proof_fixture.hpp').read_text()+(owner.HERE/'proof_checks.cpp').read_text()
    with TemporaryDirectory(prefix='tickframe-proof-lifecycle-') as folder:
        temp=Path(folder)
        exe=owner.store.compile_source(prefix+source+suffix,args.cxx,temp,'proof')
        output=owner.store.run(exe);print(output)
        if output!='PROOF_LIFECYCLE 173 checked; 0 failed':raise AssertionError(output)
        for label,old,new in MUTATIONS:
            if source.count(old)!=1:raise AssertionError(label+': nonunique anchor')
            exe=owner.store.compile_source(prefix+source.replace(old,new,1)+suffix,args.cxx,temp,'proof_mutant')
            if 'FAILED ' not in owner.store.run(exe,ok=False):raise AssertionError(label+': no assertion failure')
            print('PROOF mutation caught:',label)
        host_checks(pure,adapters,fixture,source,helpers,args.cxx,temp)
    print(f'PROOF_LIFECYCLE mutations {len(MUTATIONS)}/{len(MUTATIONS)}; Paper and checkpoint each normal + 5 death/reply-loss windows; portable only, default evidence provider refuses')

if __name__=='__main__':main()
