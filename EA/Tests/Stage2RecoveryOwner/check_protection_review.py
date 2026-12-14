"""Independent advisory position review through exact guarded source. Not broker protection."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import check_recovery_owner as owner

MUTATIONS = [
 ('source failure falsely clears emergency assessment','r.emergency_count = 0; r.emergency_required = true;','r.emergency_count = 0; r.emergency_required = false;'),
 ('review loses account emergency summary','work.emergency_required = (work.emergency_count > 0);','work.emergency_required = false;'),
 ('grant entry authority','r.entry_blocked = true;','r.entry_blocked = false;'),
 ('accept stale observations','now - stamp <= age','now - stamp >= 0'),
 ('ignore account binding','e.account_scope != scope','false'),
 ('ignore complete whole account','!e.whole_account || !e.connected','!e.connected'),
 ('review while disconnected','!e.whole_account || !e.connected','!e.whole_account'),
 ('skip second observation and equality','if(!source.Observe(confirmed) || !UstsS2SameProtectionObservation(e, confirmed))','if((!source.Observe(confirmed) || !UstsS2SameProtectionObservation(e, confirmed)) && false)'),
 ('ignore second-read stop change','a.stop == b.stop','true'),
 ('ignore second-read origin change','a.origin == b.origin','true'),
 ('ignore second-read quote change','a.quote_msc == b.quote_msc','true'),
 ('ignore duplicate position tickets','if(duplicate || !UstsS2ProtectionRowValid','if((duplicate && false) || !UstsS2ProtectionRowValid'),
 ('truncate exposure at five','work.count = e.count;','work.count = (e.count > 5 ? 5 : e.count);'),
 ('exclude manual positions','if(p.instrument == -1) {','if(p.instrument == -1 || p.origin == 0) {'),
 ('skip all position shape validation','if(duplicate || !UstsS2ProtectionRowValid(e.positions[i], e.observed_msc, now, age))','if(duplicate)'),
 ('widen improved stops','if(p.stop > 0 && (p.side == 1 ? p.candidate <= p.stop : p.candidate >= p.stop))','if(false)'),
 ('use BUY-side quote for SELL protection','p.candidate - p.ask','p.candidate - p.bid'),
 ('ignore broker stop distance','distance < p.stop_distance','false'),
 ('ignore broker freeze distance','distance <= p.freeze_distance','false'),
 ('allow exact freeze boundary','distance <= p.freeze_distance','distance < p.freeze_distance'),
 ('ignore stale structural candidate','!UstsS2ProtectionFresh(p.candidate_msc, now, age)','false'),
 ('ignore stale individual position','UstsS2ProtectionFresh(p.position_msc, now, age)','true'),
 ('missing stop falsely marked protected','r.emergency_required = !protected_stop;','r.emergency_required = false;'),
 ('couple independent management to recovery','RevokePaper();\n      UstsS2ReviewProtection','RevokePaper();\n      if(!m_ready || m_fault) return;\n      UstsS2ReviewProtection'),
 ('retain local Paper during protection review','RevokePaper();\n      UstsS2ReviewProtection','UstsS2ReviewProtection'),
]


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--cxx',default='g++');args=parser.parse_args()
    pure,adapters,fixture,source=owner.load()
    memory=(owner.store.HERE/'memory_file_shim.hpp').read_text().replace('s.rfind("tickframe_cp_",0)!=0',
      '(s.rfind("tickframe_ls_",0)!=0 && s.rfind("tickframe_audit_",0)!=0 && s.rfind("tickframe_ah_",0)!=0 && s.rfind("tickframe_as_",0)!=0 && s.rfind("tickframe_ac_",0)!=0 && s.rfind("tickframe_bk_",0)!=0)')
    # Existing helpers have no main; all prior fixtures remain exact.
    helpers=(owner.history.HERE/'history_checks.cpp').read_text().split('void seed(',1)[0]+(owner.HERE/'archive_fixture.hpp').read_text()
    setup=helpers+(owner.HERE/'fixture_authority.hpp').read_text()+(owner.HERE/'proof_fixture.hpp').read_text()
    setup+=(owner.HERE/'proof_checks.cpp').read_text().split('int main()',1)[0]
    setup+=(owner.HERE/'protection_fixture.hpp').read_text()
    prefix=pure+memory+adapters+fixture
    suffix=setup+(owner.HERE/'protection_checks.cpp').read_text()
    with TemporaryDirectory(prefix='tickframe-protection-review-') as folder:
        temp=Path(folder)
        exe=owner.store.compile_source(prefix+source+suffix,args.cxx,temp,'protection')
        output=owner.store.run(exe);print(output)
        if output!="PROTECTION_REVIEW 340 checked; 0 failed":raise AssertionError(output)
        for label,old,new in MUTATIONS:
            if source.count(old)!=1:raise AssertionError(label+': nonunique mutation anchor')
            exe=owner.store.compile_source(prefix+source.replace(old,new,1)+suffix,args.cxx,temp,'protection_mutant')
            if 'FAILED ' not in owner.store.run(exe,ok=False):raise AssertionError(label+': no intended assertion failure')
            print('PROTECTION mutation caught:',label)
        exe=owner.store.compile_source(prefix+source+setup+(owner.HERE/'protection_host.cpp').read_text(),args.cxx,temp,'protection_host')
        for command in ('review','missing','review','changed','review','fault','closed'):
            output=owner.store.run(exe,command);print(output)
            expected=0 if command in ('missing','changed') else 950
            if output!=f'HOST_PROTECTION {command} suggestion {expected}':raise AssertionError(output)
    print(f'PROTECTION_REVIEW {len(MUTATIONS)}/{len(MUTATIONS)} mutations; seven fresh-process checks; stateless advisory only, no broker/Windows evidence')

if __name__=='__main__':main()
