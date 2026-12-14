"""Exact-source non-sending recovery coordinator; fixture roots are NOT authentication."""
import argparse
import json
import subprocess
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'Stage2AuditHistory'))
import check_audit_history as history
native=history.native
store=history.store
ROOT=history.HEADER.parent
CALLS=history.CALLS|{
 'UstsS2InitRecoveryRoot','UstsS2SameRecoveryRoot','UstsS2RootPairValid','UstsS2RecoveryRootValid',
 'Acquire','Read','Reserve','Commit','Release','UstsS2LoadRootPair','Freeze','AcquireRoot','Gate',
 'ReserveCandidate','Seal','CommitCandidate','UstsS2RecoveryOwner','Open','RecoverPublished',
 'Management','Receipt','SimulatedOutcome','AppendEvent','RebindAudit','Drain','VerifyBackup',
 'MayDeleteHistory','MayManage','Faulted','AttemptedGeneration','Close',
 'UstsS2InitLifecycleEvidence','UstsS2SameLifecycleEvidence','Observe','RevokePaper','ObserveEvidence',
 'ConfirmEvidence','ProofView','RequestMode','SelectInstrument','RequestedMode','SelectedInstrument',
 'PaperReadiness','AdvanceCheckpoint','PaperEntry','ArchiveNextSegment',
 'UstsS2InitArchiveSegment','UstsS2InitArchiveCatalogue','UstsS2ArchiveSegmentValid','UstsS2EncodeArchiveSegment',
 'UstsS2DecodeArchiveSegment','UstsS2ArchiveCatalogueValid','UstsS2EncodeArchiveCatalogue','UstsS2DecodeArchiveCatalogue',
 'UstsS2ArchiveExtends','UstsS2ArchiveMatchesHistory','UstsS2ArchiveFileName','UstsS2VerifyArchiveFiles',
 'UstsS2WriteArchiveObject','UstsS2SaveArchiveCatalogue','ExportBackup','VerifyRetainedBackupOnly',
 'UstsS2EncodeBackupRoot','UstsS2BackupFramedText','UstsS2DecodeBackupRoot','UstsS2InitBackupSet','UstsS2BackupAdd',
 'UstsS2BuildBackupSet','UstsS2BackupFileName','UstsS2BackupRead','UstsS2BackupPathFree','UstsS2BackupObjectMatches',
 'UstsS2VerifyBackupPayloads','UstsS2VerifyBackupExport','UstsS2WriteBackupPayload','UstsS2WriteBackupExport',
 'UstsS2InitProtectionPosition','UstsS2InitProtectionObservation','UstsS2InitProtectionReport',
 'UstsS2ProtectionFresh','UstsS2SameProtectionPosition','UstsS2SameProtectionObservation',
 'UstsS2ProtectionRowValid','UstsS2ReviewProtectionRow','UstsS2BuildProtectionReview','UstsS2ReviewProtection','ReviewProtectionOnly',
 'UstsS2InitAccountSafetyObservation','UstsS2InitAccountSafetyReport','UstsS2SafetyAdd','UstsS2SafetyMultiply',
 'UstsS2SafetyCeiling','UstsS2SameAccountSafety','UstsS2SafetyPositionRisk','UstsS2BuildAccountSafety',
 'UstsS2ReviewAccountSafety','ReviewAccountSafetyOnly',
 'UstsS2InitDailyState','UstsS2DailyStateValid','UstsS2EvaluateDaily','UstsS2InitDailyObservation',
 'UstsS2RefuseDailyReport','UstsS2SameDailyObservation','ObserveDaily'}

MUTATIONS=[
 ('accept inconsistent generation floor','r.generation_floor == s.generation','r.generation_floor >= s.generation'),
 ('ignore context floor','r.context_floor == s.state.recovery.context','true'),
 ('ignore spent ID floor','r.id_floor == s.state.intents.last_request_id','true'),
 ('ignore checkpoint floor','r.checkpoint_floor == s.state.recovery.minimum_generation','true'),
 ('accept previous root revision','a.revision == b.revision','true'),
 ('skip mandatory prefix reads','if(!UstsS2VerifyOwnedAuditHistory(loaded, history, true))','if(false)'),
 ('skip authority reservation','if(!authority.Reserve(m_lease, m_head, reserved))','if(false)'),
 ('ignore uncertain reserve result','if(!authority.Reserve(m_lease, m_head, reserved))','if((!authority.Reserve(m_lease, m_head, reserved)) && false)'),
 ('skip authority commit','!authority.Commit(m_lease, reserved, closed)','false'),
 ('ignore uncertain commit result','!authority.Commit(m_lease, reserved, closed)','(!authority.Commit(m_lease, reserved, closed) && false)'),
 ('emit management decision before commit','int result = (int)UstsS2RecordManagementProposal(next, proposal);','int result = (int)UstsS2RecordManagementProposal(next, proposal); decision = result;'),
 ('emit ack before commit','if(!Seal(authority, reserved, work, indexed))','acknowledged_sequence = ack; if(!Seal(authority, reserved, work, indexed))'),
 ('skip backup exact snapshot','bundle.snapshot_text != m_head.snapshot_text','false'),
 ('skip backup exact record','bundle.records[i] != expected','false'),
 ('allow history eviction','bool MayDeleteHistory(void) { return(false); }','bool MayDeleteHistory(void) { return(true); }'),
 ('couple management eligibility to root','return(UstsS2LifecycleMayManage(m_owner.committed.state, index));','return(m_ready && UstsS2LifecycleMayManage(m_owner.committed.state, index));'),
 ('expose sealed-only owner as ready','m_owner = published; m_history = history;','m_owner = published; m_history = history; m_ready = true;'),
]

def load():
    pure,adapters,fixture,previous=history.load()
    protection=(ROOT.parent/'PositionManagement/UstsProtectionReview.mqh').read_text(encoding='ascii')
    protection_inc=r'#include <USTS\Recovery\UstsCheckpointCodec.mqh>'
    native.check_source(protection,['#ifndef USTS_S2_PROTECTION_REVIEW_MQH',
      '#define USTS_S2_PROTECTION_REVIEW_MQH',protection_inc,
      '#define USTS_S2_PROTECTION_CAPACITY 32','#define USTS_S2_PROTECTION_VALUE_MAX 1000000000000','#endif'],CALLS)
    safety=(ROOT.parent/'Risk/UstsAccountSafetyReview.mqh').read_text(encoding='ascii')
    safety_inc=r'#include <USTS\PositionManagement\UstsProtectionReview.mqh>'
    native.check_source(safety,['#ifndef USTS_S2_ACCOUNT_SAFETY_REVIEW_MQH',
      '#define USTS_S2_ACCOUNT_SAFETY_REVIEW_MQH',safety_inc,
      '#define USTS_S2_SAFETY_PENDING_CAPACITY 32','#define USTS_S2_SAFETY_CASH_MAX 1000000000000','#endif'],CALLS)
    daily=(ROOT.parent/'Risk/UstsDailySafety.mqh').read_text(encoding='ascii')
    native.check_source(daily,['#ifndef USTS_S2_DAILY_SAFETY_MQH','#define USTS_S2_DAILY_SAFETY_MQH',
      '#define USTS_S2_DAILY_LONG_MAX 9223372036854775807','#endif'],CALLS)
    evidence=(ROOT/'UstsDailyEvidence.mqh').read_text(encoding='ascii')
    evidence_incs=[r'#include <USTS\Recovery\UstsRecoveryAuthority.mqh>',r'#include <USTS\Risk\UstsDailySafety.mqh>']
    native.check_source(evidence,['#ifndef USTS_S2_DAILY_EVIDENCE_MQH','#define USTS_S2_DAILY_EVIDENCE_MQH',*evidence_incs,'#endif'],CALLS)
    for directive in evidence_incs:evidence=evidence.replace(directive,'',1)
    sources=[protection.replace(protection_inc,'',1),safety.replace(safety_inc,'',1),daily]
    for name,guard,include,extra in (
      ('UstsArchiveSegments','USTS_S2_ARCHIVE_SEGMENTS_MQH','UstsAuditHistory',[
       '#define USTS_S2_ARCHIVE_SEGMENT_ROWS 16','#define USTS_S2_ARCHIVE_SEGMENTS 4','#define USTS_S2_ARCHIVE_TEXT_MAX 16384']),
      ('UstsRecoveryAuthority','USTS_S2_RECOVERY_AUTHORITY_MQH','UstsArchiveSegments',[]),
      ('UstsBackupExport','USTS_S2_BACKUP_EXPORT_MQH','UstsRecoveryAuthority',[
       '#define USTS_S2_BACKUP_OBJECTS 75','#define USTS_S2_BACKUP_MANIFEST_MAX 65536']),
      ('UstsRecoveryOwner','USTS_S2_RECOVERY_OWNER_MQH','UstsBackupExport',['#define USTS_S2_RECOVERY_BUNDLE_CAPACITY 64'])):
        source=(ROOT/(name+'.mqh')).read_text(encoding='ascii')
        inc='#include <USTS\\Recovery\\'+include+'.mqh>'
        native.check_source(source,['#ifndef '+guard,'#define '+guard,inc]+([r'#include <USTS\Risk\UstsAccountSafetyReview.mqh>',r'#include <USTS\Recovery\UstsDailyEvidence.mqh>'] if name=='UstsRecoveryOwner' else [])+[*extra,'#endif'],CALLS)
        if name=='UstsRecoveryOwner':
            sources.append(evidence)
            source=source.replace(r'#include <USTS\Recovery\UstsDailyEvidence.mqh>','',1)
            extra_inc=r'#include <USTS\Risk\UstsAccountSafetyReview.mqh>'
            if source.count(extra_inc)!=1:raise AssertionError('Account safety include nonunique')
            source=source.replace(extra_inc,'',1)
        sources.append(source.replace(inc,'',1))
    native.check_source((HERE/'UstsRecoveryOwnerCompile.mq5').read_text(),[
      '#property description "Tickframe recovery owner header type-check only; never execute in MT5."',
      r'#include <USTS\Recovery\UstsRecoveryOwner.mqh>'],{'OnStart'})
    return pure,adapters+previous,fixture,''.join(sources)

def host_checks(pure,adapters,fixture,source,helpers,cxx,temp):
    root=temp/'data';root.mkdir();trusted=temp/'independent-fixture';trusted.mkdir()
    host=(store.HERE/'host_file_shim.hpp').read_text().replace('name.rfind("tickframe_cp_",0)!=0',
      '(name.rfind("tickframe_ls_",0)!=0 && name.rfind("tickframe_audit_",0)!=0 && name.rfind("tickframe_ah_",0)!=0 && name.rfind("tickframe_as_",0)!=0 && name.rfind("tickframe_ac_",0)!=0 && name.rfind("tickframe_bk_",0)!=0)')
    old='std::filesystem::rename(src,dst,error);'
    hook='if(from.rfind("tickframe_ah_",0)==0){host_die(3);} if(from.rfind("tickframe_ls_",0)==0){host_die(5);} '
    hook+=old+' if(!error) { if(from.rfind("tickframe_audit_",0)==0)host_die(2); if(from.rfind("tickframe_ah_",0)==0)host_die(4); if(from.rfind("tickframe_ls_",0)==0)host_die(6); }'
    if host.count(old)!=1:raise AssertionError('Host rename hook nonunique')
    host='#include <cstdlib>\nvoid host_die(int point);\n'+host.replace(old,hook,1)
    provider=(HERE/'host_authority.hpp').read_text().replace('AUTHORITY_ROOT',json.dumps(str(trusted/'root')))
    exe=store.compile_source(pure+host.replace('HOST_ROOT',json.dumps(str(root)))+adapters+fixture+source+helpers+provider+
      (HERE/'owner_host.cpp').read_text(),cxx,temp,'process_owner')
    for point in (0,1,2,3,4,5,6,8,9):
        for folder in (root,trusted):
            for path in folder.iterdir():path.unlink()
        store.run(exe,'prepare')
        original=(root/'tickframe_ls_fixture-account_demo_3.ls').read_bytes()
        result=subprocess.run([str(exe),'drain',str(point)],capture_output=True,text=True,timeout=10)
        if result.stderr or result.returncode!=(70+point if point else 0):raise AssertionError(str(result))
        expected_root='5 3 3 '+('1 4' if point in (1,2,3,4,5,6) else '0 5')
        if store.run(exe,'inspect')!=expected_root:raise AssertionError('Wrong spent root: '+store.run(exe,'inspect'))
        before={p.name:p.read_bytes() for p in root.iterdir()}
        if point in (1,2,3,4,5,6):
            store.run(exe,'open',ok=False)
            if {p.name:p.read_bytes() for p in root.iterdir()}!=before:raise AssertionError('Pending root wrote on open')
            store.run(exe,'recover',ok=point==6)
            if {p.name:p.read_bytes() for p in root.iterdir()}!=before:raise AssertionError('Seal reconstructed data')
        if point in (0,6,8,9):
            store.run(exe,'finish')
            # Even with an empty queue, a different process must reject lost
            # acknowledged genesis history before reserving/writing a cold state.
            (root/'tickframe_audit_fixture-account_demo_4_2_1.evt').unlink()
            before={p.name:p.read_bytes() for p in root.iterdir()};anchor=(trusted/'root').read_bytes()
            store.run(exe,'open',ok=False)
            if before!={p.name:p.read_bytes() for p in root.iterdir()} or (trusted/'root').read_bytes()!=anchor:
                raise AssertionError('Cold prefix failure changed data or root')
        else:
            store.run(exe,'open',ok=False)
        if (root/'tickframe_ls_fixture-account_demo_3.ls').read_bytes()!=original:raise AssertionError('Original replaced')
        print('HOST_RECOVERY_OWNER window',point,'passed')
    for point in (0,1,5,6,8,9):
        for folder in (root,trusted):
            for path in folder.iterdir():path.unlink()
        store.run(exe,'prepare')
        result=subprocess.run([str(exe),'restart',str(point)],capture_output=True,text=True,timeout=10)
        if result.stderr or result.returncode!=(70+point if point else 0):raise AssertionError(str(result))
        expected_root='4 3 3 '+('1 2' if point in (1,5,6) else '0 3')
        if store.run(exe,'inspect')!=expected_root:raise AssertionError('Restart spent wrong context')
        before={p.name:p.read_bytes() for p in root.iterdir()}
        if point in (1,5,6):
            store.run(exe,'open',ok=False);store.run(exe,'recover',ok=point==6)
            if {p.name:p.read_bytes() for p in root.iterdir()}!=before:raise AssertionError('Restart repair wrote data')
        if point in (0,6,8,9):
            store.run(exe,'open')
            if store.run(exe,'inspect')!='5 4 3 0 5':raise AssertionError('Restart context reused')
        print('HOST_RECOVERY_OWNER restart window',point,'passed')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--cxx',default='g++');args=p.parse_args()
    pure,adapters,fixture,source=load()
    memory=(store.HERE/'memory_file_shim.hpp').read_text().replace('s.rfind("tickframe_cp_",0)!=0',
      '(s.rfind("tickframe_ls_",0)!=0 && s.rfind("tickframe_audit_",0)!=0 && s.rfind("tickframe_ah_",0)!=0 && s.rfind("tickframe_as_",0)!=0 && s.rfind("tickframe_ac_",0)!=0 && s.rfind("tickframe_bk_",0)!=0)')
    helpers=(history.HERE/'history_checks.cpp').read_text().split('void seed(',1)[0]+(HERE/'archive_fixture.hpp').read_text()
    base=pure+memory+adapters+fixture+source+helpers+(HERE/'fixture_authority.hpp').read_text()
    tests=(HERE/'owner_checks.cpp').read_text()
    with TemporaryDirectory(prefix='tickframe-root-owner-') as folder:
        temp=Path(folder)
        exe=store.compile_source(base+tests,args.cxx,temp,'root_owner')
        output=store.run(exe);print(output)
        if output!='RECOVERY_OWNER 207 checked; 0 failed':raise AssertionError(output)
        prefix=pure+memory+adapters+fixture
        suffix=helpers+(HERE/'fixture_authority.hpp').read_text()+tests
        for label,old,new in MUTATIONS:
            if source.count(old)!=1:raise AssertionError(label+': nonunique anchor')
            exe=store.compile_source(prefix+source.replace(old,new,1)+suffix,args.cxx,temp,'mutant')
            if 'FAILED ' not in store.run(exe,ok=False):raise AssertionError(label+': no assertion failure')
            print('MUTATION caught:',label)
        host_checks(pure,adapters,fixture,source,helpers,args.cxx,temp)
    print(f'RECOVERY_OWNER mutations caught {len(MUTATIONS)}/{len(MUTATIONS)}; drain normal + 8 death/reply-loss windows; restart normal + 5 windows; portable only, not authenticated custody or native MT5')

if __name__=='__main__':main()
