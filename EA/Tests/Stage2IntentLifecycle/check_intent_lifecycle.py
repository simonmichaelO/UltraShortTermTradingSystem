"""Pure-source intent/lifecycle checks, no MT5, broker, order or filesystem API.

Host C++ compilation exercises exact MQL helpers through the existing shim.
This does not compile/run the foundation scaffold or establish native evidence.
"""
import argparse
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"Stage2Foundation"))
import check_native_sources as native
EA=HERE.parents[1]
LEDGER=EA/"Include/USTS/Execution/UstsNoSendIntents.mqh"
LIFECYCLE=EA/"Include/USTS/Recovery/UstsFoundationLifecycle.mqh"
LEDGER_CALLS={"UstsS2InitIntents","UstsS2FindIntent","UstsS2UnresolvedIntents","UstsS2RecordIntent",
    "UstsS2IntentReceipt","UstsS2ReconcileSimulatedIntent","UstsS2RestartIntents","if","for","return"}
LOCAL_CALLS={"UstsS2InitLifecycle","UstsS2SetLocalMode","UstsS2BeginStorageProof","UstsS2FinishStorageProof",
    "UstsS2PaperProposalGate","UstsS2ProposePaperEntry","UstsS2RecordManagementProposal",
    "UstsS2RebindDrainedAudit","UstsS2LifecycleMayManage","UstsS2RestartLifecycle"}
INCLUDES=[r"#include <USTS\Recovery\UstsRecoveryState.mqh>",r"#include <USTS\Data\UstsEventQueue.mqh>",
    r"#include <USTS\Instruments\UstsInstrumentManager.mqh>",r"#include <USTS\Execution\UstsNoSendIntents.mqh>"]
MUTATIONS=[
    ("reuse IDs","p.request_id <= l.last_request_id","p.request_id < l.last_request_id"),
    ("receipt treated as final","l.rows[i].state = USTS_S2_INTENT_RECEIPT;","l.rows[i].state = USTS_S2_INTENT_SIM_RECONCILED;"),
    ("ignore reconciliation evidence","!evidence_verified || simulated_outcome < 1","false || simulated_outcome < 1"),
    ("forget unresolved on restart","l.rows[i].state = USTS_S2_INTENT_UNRESOLVED;\n   if(!l.ready", "l.rows[i].state = USTS_S2_INTENT_SIM_RECONCILED;\n   if(!l.ready"),
    ("skip storage fault gate","if(s.storage_fault) return(USTS_S2_LOCAL_STORAGE_FAULT);","if(false) return(USTS_S2_LOCAL_STORAGE_FAULT);"),
    ("skip live-disabled gate","if(s.mode != USTS_S2_LOCAL_PAPER)","if(false)"),
    ("skip unresolved gate","if(UstsS2UnresolvedIntents(s.intents) != 0)","if(false)"),
    ("ignore callback context","|| environment != s.recovery.environment || context != s.recovery.context","|| environment != s.recovery.environment || false"),
    ("ignore callback generation","generation != s.storage_expected_generation","false"),
    ("heal fault on good callback","if(readback_verified) s.storage_verified_generation = generation;","if(readback_verified) { s.storage_verified_generation = generation; s.storage_fault = false; }"),
    ("ignore recovery gate","if(!UstsS2RecoveryPrerequisites(s.recovery))","if(false)"),
    ("management tied to entries","return(UstsS2MayManage(s.instruments, index));","return(UstsS2PaperProposalGate(s, index) == USTS_S2_LOCAL_PAPER_CANDIDATE);"),
    ("restart retains mode","s.mode = USTS_S2_LOCAL_OFF;\n   s.storage_verified = false;","s.storage_verified = false;"),
    ("restart clears storage ambiguity","if(s.storage_pending) s.storage_fault = true;","if(s.storage_pending) s.storage_pending = false;"),
]


def load():
    modules=[];calls=LEDGER_CALLS|LOCAL_CALLS
    for key in ("recovery","events","instruments"):
        case=native.CASES[key];native.combine(case)
        modules.append((EA/"Include/USTS"/case["header"]).read_text());calls|=case["calls"]
    ledger=LEDGER.read_text();lifecycle=LIFECYCLE.read_text()
    native.check_source(ledger,["#ifndef USTS_S2_NO_SEND_INTENTS_MQH","#define USTS_S2_NO_SEND_INTENTS_MQH",
        "#define USTS_S2_INTENT_CAPACITY 32","#define USTS_S2_INTENT_COUNTER_MAX 2147483647","#endif"],LEDGER_CALLS)
    native.check_source(lifecycle,["#ifndef USTS_S2_FOUNDATION_LIFECYCLE_MQH",
        "#define USTS_S2_FOUNDATION_LIFECYCLE_MQH",*INCLUDES,"#endif"],calls)
    probe=(HERE/"UstsIntentLifecycleCompile.mq5").read_text()
    native.check_source(probe,[
        '#property description "Tickframe no-send intent/lifecycle header type-check only; never execute in MT5."',
        r"#include <USTS\Recovery\UstsFoundationLifecycle.mqh>"],{"OnStart"})
    for include in INCLUDES:
        if lifecycle.count(include)!=1:raise AssertionError("Unexpected dependency include count")
        lifecycle=lifecycle.replace(include,"",1)
    return native.CPP_SHIM+"\n".join([*modules,ledger,lifecycle])


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--cxx",default="g++")
    args=parser.parse_args();helpers=load();tests=(HERE/"intent_lifecycle_checks.cpp").read_text()
    with TemporaryDirectory(prefix="tickframe-intents-") as folder:
        output=native.run_cpp(helpers+tests,args.cxx,Path(folder),"intent/lifecycle")
        print(output)
        expected="INTENT_LIFECYCLE_S2 235 checked; 0 failed"
        if output!=expected:raise AssertionError(f"Expected {expected!r}, got {output!r}")
        for label,old,new in MUTATIONS:
            if helpers.count(old)!=1:raise AssertionError(f"{label}: mutation anchor not unique")
            try:
                native.run_cpp(helpers.replace(old,new,1)+tests,args.cxx,Path(folder),label)
            except subprocess.CalledProcessError as error:
                if error.returncode!=1 or error.stderr or "FAILED " not in error.stdout:
                    raise AssertionError(f"{label}: unexpected failure, not a caught assertion") from error
            else:
                raise AssertionError(f"{label}: mutation survived")
        # Exercise actual storage adapter return values, not just callback booleans.
        sys.path.insert(0,str(HERE.parent/"Stage2CheckpointStore"))
        import check_checkpoint_store as store
        _, storage_source=store.load()
        memory=(HERE.parent/"Stage2CheckpointStore/memory_file_shim.hpp").read_text()
        setup=tests.split("int main() {",1)[0]
        integer_shim='\nstring IntegerToString(const long v) { return std::to_string(v); }\n'
        joined=helpers+integer_shim+memory+storage_source+setup+(HERE/"storage_lifecycle_join.cpp").read_text()
        output=native.run_cpp(joined,args.cxx,Path(folder),"storage/lifecycle joined")
        expected="STORAGE_LIFECYCLE_JOIN 31 checked; 0 failed"
        if output!=expected:raise AssertionError(f"Expected {expected!r}, got {output!r}")
        print(output)
    print(f"INTENT_LIFECYCLE mutations caught {len(MUTATIONS)}/{len(MUTATIONS)}; NO SEND; NOT MetaEditor")


if __name__=="__main__":main()
