"""Exact-source TFLS1 codec/storage and cold-process tests, not MT5 evidence."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import zlib

HERE=Path(__file__).resolve().parent
for folder in ("Stage2IntentLifecycle","Stage2CheckpointCodec","Stage2CheckpointStore"):
    sys.path.insert(0,str(HERE.parent/folder))
import check_intent_lifecycle as intent
import check_checkpoint_codec as codec
import check_checkpoint_store as store
native=intent.native;EA=intent.EA
HEADER=EA/"Include/USTS/Recovery/UstsLifecycleSnapshot.mqh"
STORE=EA/"Include/USTS/Recovery/UstsLifecycleSnapshotStore.mqh"
SNAP_INCLUDES=[r"#include <USTS\Recovery\UstsFoundationLifecycle.mqh>",codec.CODEC_INCLUDE]
STORE_INCLUDES=[r"#include <USTS\Recovery\UstsLifecycleSnapshot.mqh>",r"#include <USTS\Recovery\UstsCheckpointStore.mqh>"]
CALLS=intent.LEDGER_CALLS|intent.LOCAL_CALLS|codec.CALLS|native.CASES["instruments"]["calls"]|{
    "UstsS2SnapshotStateValid","UstsS2SnapshotNumber","UstsS2EncodeLifecycleSnapshot",
    "UstsS2SnapshotReadNumber","UstsS2DecodeLifecycleSnapshot","UstsS2SnapshotSupersedes",
    "UstsS2InitColdTarget","UstsS2ColdRestoreSnapshot"}
MUTATIONS=[
    ("ignore checksum","|| checksum != UstsS2CheckpointChecksum(StringSubstr(text, 0, cursor))","|| false"),
    ("ignore snapshot floor","snapshot.generation < snapshot_floor","false"),
    ("ignore context floor","snapshot.state.recovery.context < context_floor","false"),
    ("ignore ID floor","snapshot.state.intents.last_request_id < id_floor","false"),
    ("ignore provenance","!provenance_verified","false"),
    ("overwrite active target","if(!fresh || !provenance_verified","if((!fresh && false) || !provenance_verified"),
    ("restore live-requested mode","candidate.mode = USTS_S2_LOCAL_OFF;","candidate.mode = USTS_S2_LOCAL_AUTO;"),
    ("restore connection proof","candidate.recovery.connected = false;","candidate.recovery.connected = true;"),
    ("clear sticky storage fault","if(candidate.storage_pending) candidate.storage_fault = true;","candidate.storage_fault = false;"),
    ("skip unresolved intent recovery","if(!UstsS2RestartIntents(candidate.intents, new_context))","if(false)"),
]


def load():
    base=intent.load();codec.load();_,old_store=store.load()
    codec_source=codec.HEADER.read_text().replace(codec.RECOVERY_INCLUDE,"",1)
    header=HEADER.read_text();storage=STORE.read_text()
    native.check_source(header,["#ifndef USTS_S2_LIFECYCLE_SNAPSHOT_MQH","#define USTS_S2_LIFECYCLE_SNAPSHOT_MQH",
        "#define USTS_S2_SNAPSHOT_TEXT_MAX 16384",*SNAP_INCLUDES,"#endif"],CALLS)
    native.check_source(storage,["#ifndef USTS_S2_LIFECYCLE_SNAPSHOT_STORE_MQH","#define USTS_S2_LIFECYCLE_SNAPSHOT_STORE_MQH",
        *STORE_INCLUDES,"#endif"],CALLS|store.CALLS|{"UstsS2SnapshotFileName","UstsS2ReadSnapshotText","UstsS2SaveLifecycleSnapshot","UstsS2LoadLifecycleSnapshot"})
    probe=(HERE/"UstsLifecycleSnapshotCompile.mq5").read_text()
    native.check_source(probe,['#property description "Tickframe lifecycle snapshot header type-check only; never execute in MT5."',
        STORE_INCLUDES[0].replace("Snapshot.mqh","SnapshotStore.mqh")],{"OnStart"})
    for include in SNAP_INCLUDES:
        if header.count(include)!=1:raise AssertionError("Unexpected snapshot include")
        header=header.replace(include,"",1)
    for include in STORE_INCLUDES:
        if storage.count(include)!=1:raise AssertionError("Unexpected store include")
        storage=storage.replace(include,"",1)
    integer='\nstring IntegerToString(const long v) { return std::to_string(v); }\n'
    return base+integer+codec_source+header,old_store,storage


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--cxx",default="g++");args=parser.parse_args()
    pure,old_store,storage=load();tests=(HERE/"snapshot_checks.cpp").read_text()
    with TemporaryDirectory(prefix="tickframe-snap-") as folder:
        temp=Path(folder)
        output=native.run_cpp(pure+tests,args.cxx,temp,"lifecycle snapshot")
        print(output)
        expected="LIFECYCLE_SNAPSHOT 914 checked; 0 failed"
        if output!=expected:raise AssertionError(f"Expected {expected!r}, got {output!r}")
        for label,old,new in MUTATIONS:
            if pure.count(old)!=1:raise AssertionError(f"{label}: mutation anchor not unique")
            try:native.run_cpp(pure.replace(old,new,1)+tests,args.cxx,temp,label)
            except subprocess.CalledProcessError as error:
                if error.returncode!=1 or error.stderr or "FAILED " not in error.stdout:raise
            else:raise AssertionError(f"{label}: mutation survived")
        fixture=tests.split("int main()",1)[0]
        # Only the test shims' confined scratch filename prefix is specialised.
        memory=(store.HERE/"memory_file_shim.hpp").read_text().replace('"tickframe_cp_"','"tickframe_ls_"')
        old_store=old_store.replace(store.INCLUDE, "",1)
        # store.load expanded dependencies; keep only the guarded adapter body.
        old_store=old_store[old_store.index("enum ENUM_USTS_S2_STORE_RESULT"):]
        old_store=old_store[:old_store.rindex("#endif")]
        joined=pure+memory+old_store+storage+fixture
        fault_tests=(HERE/"snapshot_store_checks.cpp").read_text()
        exe=store.compile_source(joined+fault_tests,args.cxx,temp,"snapshot_faults")
        output=store.run(exe);print(output)
        if output!="LIFECYCLE_SNAPSHOT_STORE 154 checked; 0 failed":raise AssertionError(output)
        storage_mutations=[
            ("ignore write failure","if(!wrote || !flushed || !closed)","if((!wrote || !flushed || !closed) && false)"),
            ("ignore final mismatch","if(readback != text) return(USTS_S2_STORE_CONTENT_FAILED);\n   verified_generation","if(false) return(USTS_S2_STORE_CONTENT_FAILED);\n   verified_generation"),
            ("ignore partial ambiguity",'if(FileIsExist(prefix + ".part", 0))','if(false)'),
            ("ignore save floor","snapshot.generation <= trusted_floor","false"),
            ("ignore prior state","!UstsS2SnapshotSupersedes(previous, snapshot)","false"),
            ("keep stale output","snapshot.valid = false;","snapshot.valid = true;"),
        ]
        for label,old,new in storage_mutations:
            if storage.count(old)!=1:raise AssertionError(label+": nonunique anchor")
            exe=store.compile_source(pure+memory+old_store+storage.replace(old,new,1)+fixture+fault_tests,args.cxx,temp,"mutant_store")
            if "FAILED " not in store.run(exe,ok=False):raise AssertionError(label+": no assertion failure")
        root=temp/"files";root.mkdir()
        host=(store.HERE/"host_file_shim.hpp").read_text().replace('"tickframe_cp_"','"tickframe_ls_"').replace("HOST_ROOT",json.dumps(str(root)))
        exe=store.compile_source(pure+host+old_store+storage+fixture+(HERE/"snapshot_host.cpp").read_text(),args.cxx,temp,"snapshot_host")
        print(store.run(exe,"write"));print(store.run(exe,"read"))
        final=root/"tickframe_ls_fixture-account_demo_3.ls";saved=final.read_bytes()
        older=root/"tickframe_ls_fixture-account_demo_2.ls";old_bytes=older.read_bytes()
        # Independent literal fixture and Python zlib, not the native checksum.
        prefix=b"TFLS1|3|fixture-account|demo|2|4|7|1|7|100|10000|15000|1|1|1|1|1|1|8|3|1003|3|2|1|1001|1|0|0|1|0|2|2|1002|2|0|1|0|0|2|3|1003|3|0|999|3|1|2|3|1001|1|1|2|1001|5|5|1|"
        if saved!=prefix+str(zlib.adler32(prefix)).encode()+b"\n":raise AssertionError(f"Golden vector mismatch: {saved!r}")
        for end in range(len(saved)):
            final.write_bytes(saved[:end]);store.run(exe,"read",ok=False)
        final.write_bytes(saved)
        partial=root/"tickframe_ls_fixture-account_demo_3.part";partial.write_bytes(b"torn")
        store.run(exe,"read",ok=False);partial.unlink();final.unlink();store.run(exe,"read",ok=False)
        if older.read_bytes()!=old_bytes:raise AssertionError("Older snapshot altered")
        print(f"HOST_SNAPSHOT {len(saved)} strict truncations, ambiguous partial and missing exact generation refused; prior file unchanged; zlib golden bytes verified")
    print(f"LIFECYCLE_SNAPSHOT mutations caught {len(MUTATIONS)+len(storage_mutations)}/{len(MUTATIONS)+len(storage_mutations)}; not MetaEditor/Windows durability")


if __name__=="__main__":main()
