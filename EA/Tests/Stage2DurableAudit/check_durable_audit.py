"""Exact-source audit codec/writer and log-before-drain tests; not native MT5."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import zlib

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"Stage2DurableLifecycle"))
import check_durable_lifecycle as owner
native=owner.native;store=owner.store
HEADER=owner.snapshot.EA/"Include/USTS/Recovery/UstsDurableAudit.mqh"
INCLUDE=r"#include <USTS\Recovery\UstsDurableLifecycle.mqh>"
CALLS=owner.CALLS|{"UstsS2AuditRecordValid","UstsS2EncodeAuditRecord","UstsS2DecodeAuditRecord",
    "UstsS2AuditFileName","UstsS2ReadAuditText","UstsS2SaveAuditRecord","UstsS2DrainOwnedAudit"}
MUTATIONS=[
    ("ignore checksum","checksum != UstsS2CheckpointChecksum(StringSubstr(text, 0, cursor))","false"),
    ("ignore log failure","owner.last_store_result != USTS_S2_STORE_READBACK_OK || !verified","false"),
    ("ack despite failed snapshot","if(UstsS2CommitOwnedState(owner, next) != USTS_S2_DURABLE_COMMITTED)","if((UstsS2CommitOwnedState(owner, next) != USTS_S2_DURABLE_COMMITTED) && false)"),
    ("treat final existence as enough","if(readback != text) return(USTS_S2_STORE_CONTENT_FAILED);\n      verified", "if(false) return(USTS_S2_STORE_CONTENT_FAILED);\n      verified"),
    ("ignore partial ambiguity","if(FileIsExist(partial, 0))","if(false)"),
    ("ignore write failures","if(!wrote || !flushed || !closed)","if((!wrote || !flushed || !closed) && false)"),
    ("ignore read close error","if(!read_ok || !closed)","if(!read_ok || (!closed && false))"),
    ("ack wrong sequence","acknowledged_sequence = record.event.sequence;","acknowledged_sequence = record.event.sequence + 1;"),
    ("keep stale ack","acknowledged_sequence = 0;","acknowledged_sequence = 99;"),
]


def load():
    pure,adapters,fixture,previous=owner.load();source=HEADER.read_text()
    native.check_source(source,["#ifndef USTS_S2_DURABLE_AUDIT_MQH","#define USTS_S2_DURABLE_AUDIT_MQH",INCLUDE,
        "#define USTS_S2_AUDIT_TEXT_MAX 512","#endif"],CALLS)
    native.check_source((HERE/"UstsDurableAuditCompile.mq5").read_text(),[
        '#property description "Tickframe audit writer header type-check only; never execute in MT5."',
        r"#include <USTS\Recovery\UstsDurableAudit.mqh>"],{"OnStart"})
    if source.count(INCLUDE)!=1:raise AssertionError("Unexpected include")
    return pure,adapters+previous,fixture,source.replace(INCLUDE,"",1)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--cxx",default="g++");args=parser.parse_args()
    pure,adapters,fixture,source=load()
    memory=(store.HERE/"memory_file_shim.hpp").read_text().replace('s.rfind("tickframe_cp_",0)!=0',
        '(s.rfind("tickframe_ls_",0)!=0 && s.rfind("tickframe_audit_",0)!=0)')
    tests=(HERE/"audit_checks.cpp").read_text()
    with TemporaryDirectory(prefix="tickframe-audit-") as folder:
        temp=Path(folder);base=pure+memory+adapters+fixture
        exe=store.compile_source(base+source+tests,args.cxx,temp,"audit")
        output=store.run(exe);print(output)
        if output!="DURABLE_AUDIT 234 checked; 0 failed":raise AssertionError(output)
        for label,old,new in MUTATIONS:
            if source.count(old)!=1:raise AssertionError(label+": nonunique anchor")
            exe=store.compile_source(base+source.replace(old,new,1)+tests,args.cxx,temp,"mutant")
            if "FAILED " not in store.run(exe,ok=False):raise AssertionError(label+": no assertion failure")
        host=(store.HERE/"host_file_shim.hpp").read_text().replace('name.rfind("tickframe_cp_",0)!=0',
            '(name.rfind("tickframe_ls_",0)!=0 && name.rfind("tickframe_audit_",0)!=0)')
        host='#include <cstdlib>\nint crashpoint=0,host_closes=0;\n'+host
        hooks=[
            ('f.flush();if(!f) last_error=1;', 'f.flush();if(!f) last_error=1; if(crashpoint==1 && handles.at(h).name.filename().string().rfind("tickframe_audit_",0)==0)std::_Exit(71);'),
            ('std::filesystem::rename(src,dst,error);', 'if(crashpoint==3 && from.rfind("tickframe_ls_",0)==0){std::_Exit(73);} std::filesystem::rename(src,dst,error); if(crashpoint==4 && from.rfind("tickframe_ls_",0)==0 && !error)std::_Exit(74);'),
            ('handles.erase(h);', 'handles.erase(h); if(++host_closes==3 && crashpoint==2)std::_Exit(72);'),
        ]
        for old,new in hooks:
            if host.count(old)!=1:raise AssertionError("Death hook not unique")
            host=host.replace(old,new,1)
        root=temp/"files";root.mkdir()
        exe=store.compile_source(pure+host.replace("HOST_ROOT",json.dumps(str(root)))+adapters+fixture+source+(HERE/"audit_host.cpp").read_text(),args.cxx,temp,"audit_host")
        # Independent literal event and checksum: no checksum call into MQL source.
        prefix=b"TFAL1|fixture-account|demo|4|2|2|1001|5|5|1|"
        golden=prefix+str(zlib.adler32(prefix)).encode()+b"\n"
        log=root/"tickframe_audit_fixture-account_demo_4_2_2.evt"
        for point in range(6):
            for path in root.iterdir():path.unlink()
            store.run(exe,"prepare")
            old=(root/"tickframe_ls_fixture-account_demo_3.ls").read_bytes()
            result=subprocess.run([str(exe),"drain",str(point)],capture_output=True,text=True,timeout=10)
            expected=0 if point==0 else 70+point
            if result.returncode!=expected or result.stderr:raise AssertionError(f"Crash {point}: {result}")
            if point==1:
                if log.exists() or not log.with_suffix(".part").exists():raise AssertionError("Missing partial audit evidence")
                store.run(exe,"recover","4","4",ok=False)
            elif point==2:
                if log.read_bytes()!=golden:raise AssertionError("Log golden bytes differ")
                print(store.run(exe,"recover","4","4"))
            elif point==3:
                if log.read_bytes()!=golden or not (root/"tickframe_ls_fixture-account_demo_5.part").exists():raise AssertionError("Missing ambiguous ack evidence")
                store.run(exe,"recover","5","5",ok=False)
                store.run(exe,"recover","4","5",ok=False)
            else:
                if log.read_bytes()!=golden:raise AssertionError("Log golden bytes differ")
                print(store.run(exe,"recover","5","5"))
                store.run(exe,"recover","4","5",ok=False)
            if point!=1 and log.read_bytes()!=golden:raise AssertionError("Immutable log changed")
            if (root/"tickframe_ls_fixture-account_demo_3.ls").read_bytes()!=old:raise AssertionError("Old snapshot changed")
        print("HOST_AUDIT normal plus 5 death/reply-loss windows passed; independent zlib bytes match; old bytes unchanged")
    print(f"DURABLE_AUDIT mutations caught {len(MUTATIONS)}/{len(MUTATIONS)}; not native MT5")


if __name__=="__main__":main()
