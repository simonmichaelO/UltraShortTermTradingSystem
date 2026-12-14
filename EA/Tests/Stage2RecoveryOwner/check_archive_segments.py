"""Exact-source bounded archive segmentation, not authenticated custody or active rollover."""
import argparse
import json
import subprocess
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory
import check_recovery_owner as owner


MUTATIONS=[
 ('skip segment checksum','checksum != UstsS2CheckpointChecksum(StringSubstr(text, 0, cursor)) || !UstsS2ArchiveSegmentValid(s)','false || !UstsS2ArchiveSegmentValid(s)'),
 ('skip catalogue checksum','checksum != UstsS2CheckpointChecksum(StringSubstr(text, 0, cursor)) || !UstsS2ArchiveCatalogueValid(c)','false || !UstsS2ArchiveCatalogueValid(c)'),
 ('skip exact sequence','r.event.sequence != (s.ordinal - 1) * USTS_S2_ARCHIVE_SEGMENT_ROWS + i + 1','false'),
 ('ignore predecessor link','s.previous_checksum != (i == 0 ? 0 : UstsS2CheckpointChecksum(previous))','false'),
 ('ignore segment context boundary','s.records[0].context < context','(s.records[0].context < context && false)'),
 ('rewrite immutable prefix','a != b) return(false);','false) return(false);'),
 ('ignore full-prefix history binding','if(!UstsS2SameAuditRecord(c.segments[i].records[j], h.records[i * USTS_S2_ARCHIVE_SEGMENT_ROWS + j]))','if(false)'),
 ('skip owner archive verification','|| !UstsS2VerifyArchiveFiles(catalogue))','|| false)'),
 ('ignore exact file payload','|| actual != expected) return(false);','|| false) return(false);'),
 ('ignore archive partial quarantine','FileIsExist(UstsS2ArchiveFileName(c, i, true), 0)','false'),
 ('overwrite candidate partial','if(FileIsExist(partial, 0) || FileIsExist(final_name, 0))','if(false)'),
 ('ignore failed archive flush','if(!wrote || !flushed || !closed)','if(!wrote || !closed || (flushed && false))'),
 ('ignore spent archive floor','r.archive_floor == archive.count + 1','true'),
 ('hide state change in archive transaction','expected != r.reserved_snapshot','false'),
 ('change archive in ordinary operation','else if(r.reserved_archive != r.archive_text)','else if(false)'),
 ('ignore uncertain archive seal','if(!Seal(authority, reserved, work, history)) return(USTS_S2_OWNER_FAULT);\n      m_owner = work; m_history = history;\n      return(USTS_S2_OWNER_COMMITTED);','if((!Seal(authority, reserved, work, history)) && false) return(USTS_S2_OWNER_FAULT);\n      m_owner = work; m_history = history;\n      return(USTS_S2_OWNER_COMMITTED);'),
 ('skip backup catalogue identity','bundle.archive_text != m_head.archive_text','false'),
 ('skip backup segment payload','bundle.segments[i] != expected','false'),
]

def host_checks(pure,adapters,fixture,source,helpers,cxx,temp):
    root=temp/'archive-data';root.mkdir();trusted=temp/'archive-independent-fixture';trusted.mkdir()
    host=(owner.store.HERE/'host_file_shim.hpp').read_text().replace('name.rfind("tickframe_cp_",0)!=0',
      '(name.rfind("tickframe_ls_",0)!=0 && name.rfind("tickframe_audit_",0)!=0 && name.rfind("tickframe_ah_",0)!=0 && name.rfind("tickframe_as_",0)!=0 && name.rfind("tickframe_ac_",0)!=0 && name.rfind("tickframe_bk_",0)!=0)')
    old='std::filesystem::rename(src,dst,error);'
    hook='if(from.rfind("tickframe_as_",0)==0){host_die(2);} if(from.rfind("tickframe_ac_",0)==0){host_die(4);} if(from.rfind("tickframe_ls_",0)==0){host_die(6);} '+old
    hook+=' if(!error){if(from.rfind("tickframe_as_",0)==0){host_die(3);} if(from.rfind("tickframe_ac_",0)==0){host_die(5);} if(from.rfind("tickframe_ls_",0)==0){host_die(7);}}'
    if host.count(old)!=1:raise AssertionError('Archive death hook nonunique')
    host='#include <cstdlib>\nvoid host_die(int point);\n'+host.replace(old,hook,1)
    provider=(owner.HERE/'host_authority.hpp').read_text().replace('AUTHORITY_ROOT',json.dumps(str(trusted/'root')))
    exe=owner.store.compile_source(pure+host.replace('HOST_ROOT',json.dumps(str(root)))+adapters+fixture+source+helpers+
      provider+(owner.HERE/'proof_fixture.hpp').read_text()+(owner.HERE/'archive_host.cpp').read_text(),cxx,temp,'archive_host')
    segment=b'TFAS1|fixture-account|demo|4|1|0|'
    for i in range(1,17):segment+=f'2|{i}|{1000+i}|4|{i}|{i%10+1}|'.encode()
    segment+=str(zlib.adler32(segment)).encode()+b'\n'
    catalogue=b'TFAC1|fixture-account|demo|4|1|'+str(len(segment)).encode()+b'|'+segment
    catalogue+=str(zlib.adler32(catalogue)).encode()+b'\n'
    for point in range(10):
        for folder in (root,trusted):
            for path in folder.iterdir():path.unlink()
        owner.store.run(exe,'prepare')
        original=(root/'tickframe_ls_fixture-account_demo_3.ls').read_bytes()
        result=subprocess.run([str(exe),'archive',str(point)],capture_output=True,text=True,timeout=10)
        if result.stderr or result.returncode!=(70+point if point else 0):raise AssertionError(str(result))
        expected='5 3 2 '+('1 4' if point in range(1,8) else '0 5')
        if owner.store.run(exe,'inspect')!=expected:raise AssertionError('Archive spent root differs')
        for prefix,suffix,expected_bytes in (('as','1.seg',segment),('ac','2.cat',catalogue)):
            final=root/f'tickframe_{prefix}_fixture-account_demo_4_{suffix}'
            partial=final.with_suffix('.part')
            for candidate in (final,partial):
                if candidate.exists() and candidate.read_bytes()!=expected_bytes:raise AssertionError('Independent zlib archive bytes differ')
        before={p.name:p.read_bytes() for p in root.iterdir()}
        if point in range(1,8):
            owner.store.run(exe,'open',ok=False);owner.store.run(exe,'recover',ok=point==7)
            if before!={p.name:p.read_bytes() for p in root.iterdir()}:raise AssertionError('Archive resolution wrote local data')
        if point in (0,7,8,9):
            owner.store.run(exe,'verify');owner.store.run(exe,'second')
            first=root/'tickframe_as_fixture-account_demo_4_1.seg'
            if first.read_bytes()!=segment:raise AssertionError('First segment rewritten')
            first.unlink();before={p.name:p.read_bytes() for p in root.iterdir()};anchor=(trusted/'root').read_bytes()
            owner.store.run(exe,'open',ok=False)
            if before!={p.name:p.read_bytes() for p in root.iterdir()} or anchor!=(trusted/'root').read_bytes():raise AssertionError('Archive loss caused recovery write')
        if (root/'tickframe_ls_fixture-account_demo_3.ls').read_bytes()!=original:raise AssertionError('Original snapshot changed')
        print('HOST_ARCHIVE window',point,'passed')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--cxx',default='g++');args=p.parse_args()
    pure,adapters,fixture,source=owner.load()
    memory=(owner.store.HERE/'memory_file_shim.hpp').read_text().replace('s.rfind("tickframe_cp_",0)!=0',
      '(s.rfind("tickframe_ls_",0)!=0 && s.rfind("tickframe_audit_",0)!=0 && s.rfind("tickframe_ah_",0)!=0 && s.rfind("tickframe_as_",0)!=0 && s.rfind("tickframe_ac_",0)!=0 && s.rfind("tickframe_bk_",0)!=0)')
    helpers=(owner.history.HERE/'history_checks.cpp').read_text().split('void seed(',1)[0]+(owner.HERE/'archive_fixture.hpp').read_text()
    prefix=pure+memory+adapters+fixture
    suffix=helpers+(owner.HERE/'fixture_authority.hpp').read_text()+(owner.HERE/'proof_fixture.hpp').read_text()+(owner.HERE/'archive_checks.cpp').read_text()
    with TemporaryDirectory(prefix='tickframe-archive-segments-') as folder:
        temp=Path(folder)
        exe=owner.store.compile_source(prefix+source+suffix,args.cxx,temp,'archive')
        output=owner.store.run(exe);print(output)
        if output!='ARCHIVE_SEGMENTS 2138 checked; 0 failed':raise AssertionError(output)
        for label,old,new in MUTATIONS:
            if source.count(old)!=1:raise AssertionError(label+': nonunique anchor')
            exe=owner.store.compile_source(prefix+source.replace(old,new,1)+suffix,args.cxx,temp,'archive_mutant')
            if 'FAILED ' not in owner.store.run(exe,ok=False):raise AssertionError(label+': no assertion failure')
            print('ARCHIVE mutation caught:',label)
        host_checks(pure,adapters,fixture,source,helpers,args.cxx,temp)
    print(f'ARCHIVE_SEGMENTS {len(MUTATIONS)}/{len(MUTATIONS)} mutations; normal + 9 death/reply-loss windows; zlib golden bytes; portable only, no authenticated provider or rollover')

if __name__=='__main__':main()
