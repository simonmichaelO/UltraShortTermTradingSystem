"""Exact retained-root derived backup export/diagnostics; no restore or authenticated custody."""
import argparse
import json
import shlex
import subprocess
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory
import check_recovery_owner as owner


MUTATIONS=[
 ('ignore root manifest checksum','|| sum != UstsS2CheckpointChecksum(StringSubstr(text, 0, cursor)) || !UstsS2RecoveryRootValid(r)','|| false || !UstsS2RecoveryRootValid(r)'),
 ('encode a valid pending root','!UstsS2RecoveryRootValid(r) || r.pending','!UstsS2RecoveryRootValid(r)'),
 ('ignore exact backup bytes','&& data == payload','&& true'),
 ('accept without completion manifest','|| !UstsS2BackupObjectMatches(expected, "manifest", manifest)','|| false'),
 ('omit acknowledged original events','for(int i = 0; i < h.count; i++)\n     {\n      string event;','for(int i = 0; i < 0; i++)\n     {\n      string event;'),
 ('omit explicit archive genesis','for(int j = 0; j <= archive.count; j++)','for(int j = 1; j <= archive.count; j++)'),
 ('omit archived segments','for(int k = 0; k < archive.count; k++)','for(int k = 0; k < 0; k++)'),
 ('skip whole-namespace preflight','if(!UstsS2BackupPathFree(r, set.keys[i]))','if(false)'),
 ('overwrite backup partial','if(!UstsS2BackupPathFree(r, key))','if(false)'),
 ('ignore backup flush failure','if(!write_ok || !flush_ok || !close_ok)','if(!write_ok || (flush_ok && false) || !close_ok)'),
 ('ignore backup close uncertainty','if(!write_ok || !flush_ok || !close_ok)','if(!write_ok || !flush_ok || (close_ok && false))'),
 ('ignore publication uncertainty','if(!published || GetLastError() != 0)','if((!published || GetLastError() != 0) && false)'),
 ('skip final live-root recheck','if(!Gate(authority) || !UstsS2VerifyBackupExport(m_head))','if(!UstsS2VerifyBackupExport(m_head))'),
 ('ignore export uncertain outcome','if(UstsS2WriteBackupExport(m_head) != USTS_S2_STORE_READBACK_OK)','if((UstsS2WriteBackupExport(m_head) != USTS_S2_STORE_READBACK_OK) && false)'),
 ('make verified diagnostic ready','return(USTS_S2_OWNER_BACKUP_VERIFIED);','m_ready = true; return(USTS_S2_OWNER_BACKUP_VERIFIED);'),
 ('skip diagnostic authority readback','if(!authority.Read(m_lease, confirmed) || !UstsS2SameRecoveryRoot(confirmed, m_head))','if(false)'),
 ('ignore changed diagnostic root','|| !UstsS2SameRecoveryRoot(confirmed, m_head)','|| false'),
 ('ignore backup payload inventory','if(!UstsS2BackupObjectMatches(r, set.keys[i], set.payloads[i]))','if(false)'),
]

def host_checks(pure,adapters,fixture,source,helpers,cxx,temp):
    root=temp/'backup-data';root.mkdir();trusted=temp/'backup-independent-fixture';trusted.mkdir()
    host=(owner.store.HERE/'host_file_shim.hpp').read_text().replace('name.rfind("tickframe_cp_",0)!=0',
      '(name.rfind("tickframe_ls_",0)!=0 && name.rfind("tickframe_audit_",0)!=0 && name.rfind("tickframe_ah_",0)!=0 && name.rfind("tickframe_as_",0)!=0 && name.rfind("tickframe_ac_",0)!=0 && name.rfind("tickframe_bk_",0)!=0)')
    old='std::filesystem::rename(src,dst,error);'
    hook='if(from.rfind("tickframe_bk_",0)==0){if(from.find("_snapshot.part")!=string::npos)host_die(1); if(from.find("_manifest.part")!=string::npos)host_die(4);} '+old
    hook+=' if(!error && from.rfind("tickframe_bk_",0)==0){if(from.find("_snapshot.part")!=string::npos)host_die(2); if(from.find("_segment_1.part")!=string::npos)host_die(3); if(from.find("_manifest.part")!=string::npos)host_die(5);}'
    if host.count(old)!=1:raise AssertionError('Backup rename hook nonunique')
    host=host.replace(old,hook,1)
    old='auto &f=*handles.at(h).stream;f.write(data.data(),n);'
    hook=old+' string name=handles.at(h).name.filename().string(); if(name.rfind("tickframe_bk_",0)==0){if(name.find("_snapshot.part")!=string::npos)host_die(7); if(name.find("_manifest.part")!=string::npos)host_die(9);}'
    if host.count(old)!=1:raise AssertionError('Backup write hook nonunique')
    host=host.replace(old,hook,1)
    old='auto mode=std::ios::binary | (write ? (std::ios::out|std::ios::trunc) : std::ios::in);'
    hook='if(write && name.rfind("tickframe_bk_",0)==0 && name.find("_snapshot.part")!=string::npos){host_die(8);} '+old
    if host.count(old)!=1:raise AssertionError('Backup open hook nonunique')
    host='#include <cstdlib>\nvoid host_die(int point);\n'+host.replace(old,hook,1)
    provider=(owner.HERE/'host_authority.hpp').read_text().replace('AUTHORITY_ROOT',json.dumps(str(trusted/'root')))
    archived_host='#define main archive_fixture_process\n'+(owner.HERE/'archive_host.cpp').read_text()+'\n#undef main\n'
    exe=owner.store.compile_source(pure+host.replace('HOST_ROOT',json.dumps(str(root)))+adapters+fixture+source+helpers+
      provider+(owner.HERE/'proof_fixture.hpp').read_text()+archived_host+(owner.HERE/'backup_host.cpp').read_text(),cxx,temp,'backup_host')
    for point in range(10):
        for folder in (root,trusted):
            for path in folder.iterdir():path.unlink()
        owner.store.run(exe,'prepare')
        original=(root/'tickframe_ls_fixture-account_demo_3.ls').read_bytes()
        result=subprocess.run([str(exe),'export',str(point)],capture_output=True,text=True,timeout=10)
        if result.stderr or result.returncode!=(70+point if point else 0):raise AssertionError(str(result))
        if owner.store.run(exe,'inspect')!='5 3 2 0 5':raise AssertionError('Derived copy changed authority floors')
        anchor=(trusted/'root').read_bytes();fields=shlex.split(anchor.decode())
        if len(fields)!=18:raise AssertionError('Unexpected independent fixture-root fields')
        manifest=('TFBR1|'+fields[2]+'|'+fields[3]+'|'+fields[4]+'|'+fields[1]+'|'+
          '|'.join(fields[i] for i in (11,12,13,14,17))+'|').encode()
        for index in (5,6,15):
            payload=fields[index].encode();manifest+=str(len(payload)).encode()+b'|'+payload
        manifest+=str(zlib.adler32(manifest)).encode()+b'\n'
        final=root/'tickframe_bk_fixture-account_demo_4_5_manifest.bkp'
        if point in (0,5,6):
            if final.read_bytes()!=manifest:raise AssertionError('Independent zlib manifest differs')
        elif final.exists():raise AssertionError('Manifest published before payload completion')
        if point==4 and final.with_suffix('.part').read_bytes()!=manifest:raise AssertionError('Closed manifest partial differs')
        if point==1 and (root/'tickframe_bk_fixture-account_demo_4_5_snapshot.part').read_text()!=fields[5]:raise AssertionError('Closed first payload differs')
        if (root/'tickframe_ls_fixture-account_demo_3.ls').read_bytes()!=original:raise AssertionError('Original snapshot changed')
        complete=point in (0,5,6)
        before={p.name:p.read_bytes() for p in root.iterdir()}
        owner.store.run(exe,'verify',ok=complete)
        if before!={p.name:p.read_bytes() for p in root.iterdir()} or anchor!=(trusted/'root').read_bytes():raise AssertionError('Diagnostic changed files/root')
        # Simulated primary-media loss is confined to disposable fixture files.
        for path in list(root.iterdir()):
            if not path.name.startswith('tickframe_bk_'):path.unlink()
        before={p.name:p.read_bytes() for p in root.iterdir()}
        owner.store.run(exe,'verify',ok=complete)
        owner.store.run(exe,'open',ok=False)
        if before!={p.name:p.read_bytes() for p in root.iterdir()} or anchor!=(trusted/'root').read_bytes():raise AssertionError('Primary loss silently repaired')
        if complete:
            payload=root/'tickframe_bk_fixture-account_demo_4_5_snapshot.obj';payload.write_bytes(payload.read_bytes()+b'X')
            owner.store.run(exe,'verify',ok=False)
        (trusted/'root').unlink()
        owner.store.run(exe,'verify',ok=False)
        print('HOST_BACKUP window',point,'passed')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--cxx',default='g++');args=p.parse_args()
    pure,adapters,fixture,source=owner.load()
    memory=(owner.store.HERE/'memory_file_shim.hpp').read_text().replace('s.rfind("tickframe_cp_",0)!=0',
      '(s.rfind("tickframe_ls_",0)!=0 && s.rfind("tickframe_audit_",0)!=0 && s.rfind("tickframe_ah_",0)!=0 && s.rfind("tickframe_as_",0)!=0 && s.rfind("tickframe_ac_",0)!=0 && s.rfind("tickframe_bk_",0)!=0)')
    move='files[to]=files.at(from); files.erase(from);'
    if memory.count(move)!=1:raise AssertionError('Backup publication hook nonunique')
    memory='#include <vector>\nstd::vector<string> backup_published;\n'+memory.replace(move,move+' if(to.rfind("tickframe_bk_",0)==0)backup_published.push_back(to);',1)
    helpers=(owner.history.HERE/'history_checks.cpp').read_text().split('void seed(',1)[0]+(owner.HERE/'archive_fixture.hpp').read_text()
    setup=helpers+(owner.HERE/'fixture_authority.hpp').read_text()+(owner.HERE/'proof_fixture.hpp').read_text()+(owner.HERE/'archive_checks.cpp').read_text().split('int main()',1)[0]
    prefix=pure+memory+adapters+fixture
    suffix=setup+(owner.HERE/'backup_checks.cpp').read_text()
    with TemporaryDirectory(prefix='tickframe-backup-export-') as folder:
        temp=Path(folder)
        exe=owner.store.compile_source(prefix+source+suffix,args.cxx,temp,'backup')
        output=owner.store.run(exe);print(output)
        if output!='BACKUP_EXPORT 868 checked; 0 failed':raise AssertionError(output)
        for label,old,new in MUTATIONS:
            if source.count(old)!=1:raise AssertionError(label+': nonunique anchor')
            exe=owner.store.compile_source(prefix+source.replace(old,new,1)+suffix,args.cxx,temp,'backup_mutant')
            if 'FAILED ' not in owner.store.run(exe,ok=False):raise AssertionError(label+': no assertion failure')
            print('BACKUP mutation caught:',label)
        host_checks(pure,adapters,fixture,source,helpers,args.cxx,temp)
    print(f'BACKUP_EXPORT {len(MUTATIONS)}/{len(MUTATIONS)} mutations; normal + 9 death/reply-loss windows; zlib manifest; portable only, no independent medium/restore/provider')

if __name__=='__main__':main()
