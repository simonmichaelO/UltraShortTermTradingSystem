"""Bounded audit-history coverage, independent file verification and crash tests."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import zlib

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"Stage2DurableAudit"))
import check_durable_audit as audit
native=audit.native;store=audit.store
HEADER=audit.owner.snapshot.EA/"Include/USTS/Recovery/UstsAuditHistory.mqh"
INCLUDE=r"#include <USTS\Recovery\UstsDurableAudit.mqh>"
CALLS=audit.CALLS|{"UstsS2InitAuditHistory","UstsS2AuditHistoryValid","UstsS2SameAuditRecord","UstsS2EncodeAuditHistory",
 "UstsS2DecodeAuditHistory","UstsS2AuditHistoryFileName","UstsS2SaveAuditHistory","UstsS2LoadAuditHistory",
 "UstsS2VerifyOwnedAuditHistory","UstsS2DrainWithAuditHistory"}
MUTATIONS=[
 ("rewrite earlier covered event","if(!UstsS2SameAuditRecord(h.records[i], previous.records[i]))","if(false)"),
 ("skip history checksum","checksum != UstsS2CheckpointChecksum(StringSubstr(text, 0, cursor))","false"),
 ("empty queue bypasses history","long acknowledged = q.next_sequence - q.count - 1;","if(q.count == 0) { return(true); } long acknowledged = q.next_sequence - q.count - 1;"),
 ("ignore historical payload mismatch","actual != expected","false"),
 ("skip historical partial quarantine","if(FileIsExist(UstsS2AuditFileName(r, true), 0))","if(false)"),
 ("skip coverage floor","h.count < acknowledged","false"),
 ("ignore index save result","owner.last_store_result != USTS_S2_STORE_READBACK_OK || saved != next.generation","false"),
 ("publish history before save","attempted_generation = next.generation;","history = next; attempted_generation = next.generation;"),
 ("ack despite failed queue snapshot","if(UstsS2DrainOwnedAudit(owner, acknowledged_sequence) != USTS_S2_AUDIT_DRAIN_COMMITTED)","if((UstsS2DrainOwnedAudit(owner, acknowledged_sequence) != USTS_S2_AUDIT_DRAIN_COMMITTED) && false)"),
 ("ignore provenance","if(!provenance_verified || !owner.ready","if((!provenance_verified && false) || !owner.ready"),
]

def load():
    pure,adapters,fixture,previous=audit.load();source=HEADER.read_text()
    native.check_source(source,["#ifndef USTS_S2_AUDIT_HISTORY_MQH","#define USTS_S2_AUDIT_HISTORY_MQH",INCLUDE,
      "#define USTS_S2_AUDIT_HISTORY_CAPACITY 64","#define USTS_S2_AUDIT_HISTORY_TEXT_MAX 16384","#endif"],CALLS)
    native.check_source((HERE/"UstsAuditHistoryCompile.mq5").read_text(),[
      '#property description "Tickframe audit history header type-check only; never execute in MT5."',
      r"#include <USTS\Recovery\UstsAuditHistory.mqh>"],{"OnStart"})
    if source.count(INCLUDE)!=1:raise AssertionError("Unexpected include")
    return pure,adapters+previous,fixture,source.replace(INCLUDE,"",1)

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--cxx",default="g++");args=parser.parse_args()
    pure,adapters,fixture,source=load()
    memory=(store.HERE/"memory_file_shim.hpp").read_text().replace('s.rfind("tickframe_cp_",0)!=0',
      '(s.rfind("tickframe_ls_",0)!=0 && s.rfind("tickframe_audit_",0)!=0 && s.rfind("tickframe_ah_",0)!=0)')
    tests=(HERE/"history_checks.cpp").read_text()
    with TemporaryDirectory(prefix="tickframe-history-") as folder:
        temp=Path(folder);base=pure+memory+adapters+fixture
        exe=store.compile_source(base+source+tests,args.cxx,temp,"history")
        output=store.run(exe);print(output)
        if output!="AUDIT_HISTORY 257 checked; 0 failed":raise AssertionError(output)
        for label,old,new in MUTATIONS:
            if source.count(old)!=1:raise AssertionError(label+": nonunique anchor")
            exe=store.compile_source(base+source.replace(old,new,1)+tests,args.cxx,temp,"mutant")
            if "FAILED " not in store.run(exe,ok=False):raise AssertionError(label+": no assertion failure")
        host=(store.HERE/"host_file_shim.hpp").read_text().replace('name.rfind("tickframe_cp_",0)!=0',
          '(name.rfind("tickframe_ls_",0)!=0 && name.rfind("tickframe_audit_",0)!=0 && name.rfind("tickframe_ah_",0)!=0)')
        host='#include <cstdlib>\nint crashpoint=0;\n'+host
        old='std::filesystem::rename(src,dst,error);'
        new='if(crashpoint==2 && from.rfind("tickframe_ah_",0)==0){std::_Exit(72);} std::filesystem::rename(src,dst,error); if(!error){ if(crashpoint==1 && from.rfind("tickframe_audit_",0)==0)std::_Exit(71); if(crashpoint==3 && from.rfind("tickframe_ah_",0)==0)std::_Exit(73); if(crashpoint==4 && from.rfind("tickframe_ls_",0)==0)std::_Exit(74); }'
        if host.count(old)!=1:raise AssertionError("Death hook not unique")
        host=host.replace(old,new,1)
        root=temp/"files";root.mkdir()
        helpers=tests.split("int main()",1)[0]
        exe=store.compile_source(pure+host.replace("HOST_ROOT",json.dumps(str(root)))+adapters+fixture+source+
          helpers.split('void seed(',1)[0]+(HERE/"history_host.cpp").read_text(),args.cxx,temp,"history_host")
        prefix=b"TFAH1|2|fixture-account|demo|4|1|2|1|1000|1|0|0|"
        golden=prefix+str(zlib.adler32(prefix)).encode()+b"\n"
        for point in range(6):
            for path in root.iterdir():path.unlink()
            store.run(exe,"prepare");original=(root/"tickframe_ls_fixture-account_demo_3.ls").read_bytes()
            result=subprocess.run([str(exe),"drain",str(point)],capture_output=True,text=True,timeout=10)
            expected=0 if point==0 else 70+point
            if result.returncode!=expected or result.stderr:raise AssertionError(f"Death {point}: {result}")
            index=root/"tickframe_ah_fixture-account_demo_4_2.idx"
            if point==2:
                if index.exists() or not index.with_suffix(".part").exists():raise AssertionError("Missing index ambiguity")
                store.run(exe,"recover","4","2","2","4",ok=False)
                store.run(exe,"recover","4","1","2","4",ok=False)
            else:
                if point!=1 and index.read_bytes()!=golden:raise AssertionError("Index golden bytes differ")
                sg='4' if point in (1,3) else '5';hg='1' if point==1 else '2'
                print(store.run(exe,"recover",sg,hg,hg,"4"))
                if index.read_bytes()!=golden:raise AssertionError("Recovered index differs")
                store.run(exe,"finish");store.run(exe,"verify-empty","8","6")
                # Delete an acknowledged historical record, then recover an empty
                # queue in another process: it MUST fail and freeze, not pass empty.
                (root/"tickframe_audit_fixture-account_demo_4_2_1.evt").unlink()
                store.run(exe,"verify-empty","9","7",ok=False)
            if (root/"tickframe_ls_fixture-account_demo_3.ls").read_bytes()!=original:raise AssertionError("Original snapshot changed")
        print("HOST_HISTORY normal + 5 crash/reply-loss windows; empty-queue historical deletion refused in new processes; zlib index bytes match")
    print(f"AUDIT_HISTORY mutations caught {len(MUTATIONS)}/{len(MUTATIONS)}; not native MT5")

if __name__=="__main__":main()
