"""Joined advisory account safety through guarded source; not broker/risk authority."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import check_recovery_owner as owner

MUTATIONS = [
 ('grant entries from advisory report','out.entry_blocked = true;','out.entry_blocked = false;'),
 ('source failure loses emergency hold','out.emergency_required = true;','out.emergency_required = false;'),
 ('ignore combined second read','if(!source.Observe(confirmed) || !UstsS2SameAccountSafety(e, confirmed))','if((!source.Observe(confirmed) || !UstsS2SameAccountSafety(e, confirmed)) && false)'),
 ('ignore changed equity','a.equity_cents != b.equity_cents','false'),
 ('ignore changed conversion','x.tick_unit_cents != y.tick_unit_cents','false'),
 ('ignore changed pending cancellation','x.cancel_requested != y.cancel_requested','false'),
 ('ignore changed protection observation','!UstsS2SameProtectionObservation(a.protection, b.protection)','false'),
 ('ignore valuation ticket binding','v.ticket != p.ticket','false'),
 ('ignore valuation stop binding','v.stop != p.stop','false'),
 ('use suggested rather than observed stop','p.bid - p.stop : p.stop - p.ask','p.bid - p.candidate : p.candidate - p.ask'),
 ('omit whole-position costs','UstsS2SafetyAdd(cash, v.cost_cents, risk)','UstsS2SafetyAdd(cash, 0, risk)'),
 ('omit quantity from remaining risk','UstsS2SafetyMultiply(distance, p.quantity, units)','UstsS2SafetyMultiply(distance, 1, units)'),
 ('ignore missing valuation count','e.pending_coverage && e.valuation_count == e.protection.count','e.pending_coverage'),
 ('treat unknown position risk as complete','if(!known) { work.risk_complete = false; continue; }','if(!known) { continue; }'),
 ('omit gross active risk','UstsS2SafetyAdd(work.risk_cents, risk, sum)','UstsS2SafetyAdd(work.risk_cents, 0, sum)'),
 ('cancel request releases reservations','if(!p.known) { work.risk_complete = false; work.margin_complete = false; work.slots_complete = false; }','if(p.cancel_requested) { continue; }\n      if(!p.known) { work.risk_complete = false; work.margin_complete = false; work.slots_complete = false; }'),
 ('unknown outcome releases reservations','if(!p.known) { work.risk_complete = false; work.margin_complete = false; work.slots_complete = false; }','if(!p.known) { work.risk_complete = false; work.margin_complete = false; work.slots_complete = false; continue; }'),
 ('ignore duplicate pending aliases','if(duplicate || p.id < 1','if((duplicate && false) || p.id < 1'),
 ('omit pending margin reservation','UstsS2SafetyAdd(work.margin_cents, p.margin_cents, sum)','UstsS2SafetyAdd(work.margin_cents, 0, sum)'),
 ('omit pending slot reservation','UstsS2SafetyAdd(work.slots, p.slots, sum)','UstsS2SafetyAdd(work.slots, 0, sum)'),
 ('raise active individual ceiling','if(risk > UstsS2SafetyCeiling(e.equity_cents, 10))','if(risk > UstsS2SafetyCeiling(e.equity_cents, 11))'),
 ('raise pending individual ceiling','if(p.risk_cents > UstsS2SafetyCeiling(e.equity_cents, 10))','if(p.risk_cents > UstsS2SafetyCeiling(e.equity_cents, 11))'),
 ('accept overflow as zero addition','if(a < 0 || b < 0 || a > USTS_S2_CHECKPOINT_LONG_MAX - b) return(false);','if(a < 0 || b < 0 || a > USTS_S2_CHECKPOINT_LONG_MAX - b) return(true);'),
 ('accept overflow as zero multiplication','if(a < 0 || b < 0 || (b > 0 && a > USTS_S2_CHECKPOINT_LONG_MAX / b)) return(false);','if(a < 0 || b < 0 || (b > 0 && a > USTS_S2_CHECKPOINT_LONG_MAX / b)) return(true);'),
 ('raise aggregate ceiling','UstsS2SafetyCeiling(e.equity_cents, 40)','UstsS2SafetyCeiling(e.equity_cents, 41)'),
 ('raise margin ceiling','UstsS2SafetyCeiling(e.equity_cents, 70)','UstsS2SafetyCeiling(e.equity_cents, 71)'),
 ('raise five-slot budget','work.slots > 5','work.slots > 6'),
 ('round fractional-cent limit upwards','((equity % 100) * percent) / 100','(((equity % 100) * percent) + 99) / 100'),
 ('reject valid exact-max addition','a > USTS_S2_CHECKPOINT_LONG_MAX - b','a >= USTS_S2_CHECKPOINT_LONG_MAX - b'),
 ('reject valid exact-max multiplication','a > USTS_S2_CHECKPOINT_LONG_MAX / b','a >= USTS_S2_CHECKPOINT_LONG_MAX / b'),
 ('couple account review to ready recovery','RevokePaper();\n      UstsS2ReviewAccountSafety','RevokePaper();\n      if(!m_ready || m_fault) return;\n      UstsS2ReviewAccountSafety'),
 ('retain Paper request during account review','RevokePaper();\n      UstsS2ReviewAccountSafety','UstsS2ReviewAccountSafety'),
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
    setup+=(owner.HERE/'safety_fixture.hpp').read_text()
    prefix=pure+memory+adapters+fixture
    suffix=setup+(owner.HERE/'safety_checks.cpp').read_text()
    with TemporaryDirectory(prefix='tickframe-account-safety-') as folder:
        temp=Path(folder)
        exe=owner.store.compile_source(prefix+source+suffix,args.cxx,temp,'safety')
        output=owner.store.run(exe);print(output)
        if output!="ACCOUNT_SAFETY 405 checked; 0 failed":raise AssertionError(output)

        for label,old,new in MUTATIONS:
            if source.count(old)!=1:raise AssertionError(label+': nonunique mutation anchor')
            exe=owner.store.compile_source(prefix+source.replace(old,new,1)+suffix,args.cxx,temp,'safety_mutant')
            if 'FAILED ' not in owner.store.run(exe,ok=False):raise AssertionError(label+': no intended assertion failure')
            print('SAFETY mutation caught:',label)
        exe=owner.store.compile_source(prefix+source+setup+(owner.HERE/'safety_host.cpp').read_text(),args.cxx,temp,'safety_host')
        for command in ('review','missing','review','changed','unknown','review','fault','closed'):
            output=owner.store.run(exe,command);print(output)
            expected=0 if command in ('missing','changed') else 503
            if output!=f'HOST_SAFETY {command} risk {expected}':raise AssertionError(output)

    print(f'ACCOUNT_SAFETY {len(MUTATIONS)}/{len(MUTATIONS)} mutations; eight fresh-process checks; stateless advisory only, no broker/risk qualification')

if __name__=='__main__':main()
