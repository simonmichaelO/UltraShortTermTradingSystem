"""Off-only source owner: commit-before-publication and process crash windows."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"Stage2LifecycleSnapshot"))
import check_lifecycle_snapshot as snapshot
native=snapshot.native;store=snapshot.store
HEADER=snapshot.EA/"Include/USTS/Recovery/UstsDurableLifecycle.mqh"
INCLUDE=r"#include <USTS\Recovery\UstsLifecycleSnapshotStore.mqh>"
CALLS=snapshot.CALLS|store.CALLS|native.CASES["events"]["calls"]|{
    "UstsS2SnapshotFileName","UstsS2ReadSnapshotText","UstsS2SaveLifecycleSnapshot","UstsS2LoadLifecycleSnapshot",
    "UstsS2InitDurableLifecycle","UstsS2OwnedStateNonAuthorising","UstsS2CommitOwnedState","UstsS2OpenDurableLifecycle",
    "UstsS2ReadOwnedSnapshot","UstsS2CommitManagementProposal","UstsS2CommitIntentReceipt",
    "UstsS2CommitSimulatedOutcome","UstsS2CommitQueuedEvent","UstsS2CommitAuditRebind"}
MUTATIONS=[
    ("publish despite failed readback","owner.last_store_result != USTS_S2_STORE_READBACK_OK || verified != owner.pending.generation","false"),
    ("reuse failed attempt","{ owner.ready = false; owner.fault = true; return(USTS_S2_DURABLE_IO_FAULT); }","{ return(USTS_S2_DURABLE_IO_FAULT); }"),
    ("expose pending changes before save","owner.pending.state = candidate;","owner.pending.state = candidate; owner.committed.state = candidate;"),
    ("skip restart commit","return(UstsS2CommitOwnedState(owner, cold));","return(USTS_S2_DURABLE_COMMITTED);"),
    ("emit successful decision on failed save","decision = USTS_S2_INTENT_INVALID;\n   if(!owner.ready || owner.fault) return(USTS_S2_DURABLE_BLOCKED);\n   if(proposal.kind", "decision = USTS_S2_INTENT_OK;\n   if(!owner.ready || owner.fault) return(USTS_S2_DURABLE_BLOCKED);\n   if(proposal.kind"),
    ("ignore provenance","if(!provenance_verified || generation >= USTS_S2_RECOVERY_MAX_COUNTER)","if(generation >= USTS_S2_RECOVERY_MAX_COUNTER)"),
    ("ignore owner mode safety","s.mode != USTS_S2_LOCAL_OFF","false"),
    ("append in stale audit context","if(next.events.context != next.recovery.context)","if(false)"),
    ("skip rebind persistence","return(UstsS2CommitOwnedState(owner, next));","return(USTS_S2_DURABLE_COMMITTED);"),
    ("receipt becomes final","int result = (int)UstsS2IntentReceipt(next.intents, scope, environment, config_version, context, request_id);",
     "int result = (int)UstsS2IntentReceipt(next.intents, scope, environment, config_version, context, request_id); next.intents.rows[3].state = USTS_S2_INTENT_SIM_RECONCILED; next.intents.rows[3].simulated_outcome = 1;"),
]


def load():
    pure,old,storage=snapshot.load();source=HEADER.read_text()
    native.check_source(source,["#ifndef USTS_S2_DURABLE_LIFECYCLE_MQH","#define USTS_S2_DURABLE_LIFECYCLE_MQH",INCLUDE,"#endif"],CALLS)
    native.check_source((HERE/"UstsDurableLifecycleCompile.mq5").read_text(),[
        '#property description "Tickframe durable owner header type-check only; never execute in MT5."',
        r"#include <USTS\Recovery\UstsDurableLifecycle.mqh>"],{"OnStart"})
    if source.count(INCLUDE)!=1:raise AssertionError("Unexpected include")
    old=old[old.index("enum ENUM_USTS_S2_STORE_RESULT"):old.rindex("#endif")]
    fixture=(snapshot.HERE/"snapshot_checks.cpp").read_text().split("int main()",1)[0]
    return pure,old+storage,fixture,source.replace(INCLUDE,"",1)


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--cxx",default="g++");args=parser.parse_args()
    pure,adapters,fixture,source=load()
    memory=(store.HERE/"memory_file_shim.hpp").read_text().replace('"tickframe_cp_"','"tickframe_ls_"')
    tests=(HERE/"owner_checks.cpp").read_text()
    with TemporaryDirectory(prefix="tickframe-owner-") as folder:
        temp=Path(folder);base=pure+memory+adapters+fixture
        exe=store.compile_source(base+source+tests,args.cxx,temp,"owner")
        output=store.run(exe);print(output)
        if output!="DURABLE_LIFECYCLE 212 checked; 0 failed":raise AssertionError(output)
        for label,old,new in MUTATIONS:
            if source.count(old)!=1:raise AssertionError(label+": nonunique anchor")
            exe=store.compile_source(base+source.replace(old,new,1)+tests,args.cxx,temp,"mutant")
            if "FAILED " not in store.run(exe,ok=False):raise AssertionError(label+": no assertion failure")
        # Death injection is test-only, in the confined POSIX file shim. Every
        # recovery is a new process with explicit trusted identity/floor inputs.
        host=(store.HERE/"host_file_shim.hpp").read_text().replace('"tickframe_cp_"','"tickframe_ls_"')
        host='#include <cstdlib>\nint crashpoint=0,host_closes=0;\n'+host
        edits=[
            ('f.flush();if(!f) last_error=1;', 'f.flush();if(!f) last_error=1; if(crashpoint==1)std::_Exit(71);'),
            ('std::filesystem::rename(src,dst,error);','if(crashpoint==2){std::_Exit(72);} std::filesystem::rename(src,dst,error); if(crashpoint==3 && !error)std::_Exit(73);'),
            ('handles.erase(h);','handles.erase(h); if(++host_closes==3 && crashpoint==4)std::_Exit(74);'),
        ]
        for old,new in edits:
            if host.count(old)!=1:raise AssertionError("Host death hook not unique")
            host=host.replace(old,new,1)
        root=temp/"host-files";root.mkdir()
        exe=store.compile_source(pure+host.replace("HOST_ROOT",json.dumps(str(root)))+adapters+fixture+source+(HERE/"owner_host.cpp").read_text(),args.cxx,temp,"owner_host")
        for point in range(6):
            for path in root.iterdir():path.unlink()
            store.run(exe,"prepare")
            old=(root/"tickframe_ls_fixture-account_demo_3.ls").read_bytes()
            result=subprocess.run([str(exe),"transition",str(point)],capture_output=True,text=True,timeout=10)
            expected=0 if point==0 else 70+point
            if result.returncode!=expected or result.stderr:raise AssertionError(f"Crash {point}: {result}")
            final=root/"tickframe_ls_fixture-account_demo_5.ls";partial=root/"tickframe_ls_fixture-account_demo_5.part"
            if point in (1,2):
                if final.exists() or not partial.exists():raise AssertionError("Wrong pre-publication crash evidence")
                store.run(exe,"recover","5","5","4",ok=False)
            else:
                if not final.exists() or partial.exists():raise AssertionError("Wrong post-publication crash evidence")
                print(store.run(exe,"recover","5","5","4"))
            # A caller cannot recover the older generation under the spent floor.
            store.run(exe,"recover","4","5","4",ok=False)
            if (root/"tickframe_ls_fixture-account_demo_3.ls").read_bytes()!=old:raise AssertionError("Old snapshot was changed")
        print("HOST_OWNER normal commit plus 5 process-death/reply-loss windows passed; exact floors required, old bytes unchanged")
    print(f"DURABLE_LIFECYCLE mutations caught {len(MUTATIONS)}/{len(MUTATIONS)}; not native MT5")


if __name__=="__main__":main()
