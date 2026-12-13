#include <vector>
#include <sstream>
// Exact native modules precede test-only helper definitions.
int checked=0,failed=0;
void expect(const string &name,bool ok) {checked++;if(!ok){failed++;Print("FAILED ",name);}}
UstsS2LifecycleSnapshot fixture(long generation=3) {
    UstsS2LifecycleSnapshot snap;snap.valid=true;snap.generation=generation;
    UstsS2InitLifecycle(snap.state,"fixture-account","demo",2,4,7,0);
    auto &s=snap.state;UstsS2Checkpoint c;UstsS2InitCheckpoint(c);
    c.account_scope="fixture-account";c.environment="demo";c.generation=7;c.server_day=100;
    c.day_start_cents=10000;c.peak_cents=15000;c.target_latched=true;c.drawdown_latched=true;
    UstsS2RestoreCheckpoint(s.recovery,c,true);
    for(int i=1;i<=3;i++) {
        UstsS2IntentProposal p;p.account_scope="fixture-account";p.environment="demo";
        p.config_version=4;p.context=2;p.request_id=i;p.observed_msc=1000+i;p.instrument_index=0;
        p.kind=i==1 ? USTS_S2_INTENT_ENTRY : (i==2 ? USTS_S2_INTENT_CANCEL : USTS_S2_INTENT_PROTECT);
        p.reference_id=i==1 ? 0 : (i==2 ? 1 : 999);UstsS2RecordIntent(s.intents,p);
    }
    UstsS2IntentReceipt(s.intents,"fixture-account","demo",4,2,1);
    UstsS2ReconcileSimulatedIntent(s.intents,"fixture-account","demo",4,2,3,1,true);
    UstsS2AppendEvent(s.events,1000,USTS_S2_EVENT_BOOT,0,-1);
    UstsS2AppendEvent(s.events,1001,USTS_S2_EVENT_RECONCILIATION,5,0);
    UstsS2AcknowledgeEvent(s.events,"fixture-account","demo",2,4,1,true);
    UstsS2AcknowledgeEvent(s.events,"fixture-account","demo",2,4,2,false);
    UstsS2BeginStorageProof(s,8);s.storage_fault=true;s.lifecycle_fault=true;
    s.mode=USTS_S2_LOCAL_AUTO;s.storage_verified=true;s.storage_verified_generation=7;
    s.recovery.connected=true;s.recovery.reconciled=true;
    UstsS2RecordMapping(s.instruments,0,"EURUSD.fixture");UstsS2SelectActive(s.instruments,0);
    return snap;
}
string encode(const UstsS2LifecycleSnapshot &s) {string t;UstsS2EncodeLifecycleSnapshot(s,t);return t;}
std::vector<string> tokens(const string &text) {
    std::vector<string> a;std::stringstream stream(text);string item;
    while(std::getline(stream,item,'|'))a.push_back(item);
    return a;
}
string seal(std::vector<string> a) {
    string prefix;for(std::size_t i=0;i+1<a.size();i++)prefix+=a[i]+"|";
    return prefix+std::to_string(UstsS2CheckpointChecksum(prefix))+"\n";
}
bool restore(const UstsS2LifecycleSnapshot &snap,UstsS2FoundationLifecycle &out,long generation=3,long context=2,long id=3,long day=7,long next=3,bool trust=true) {
    return UstsS2ColdRestoreSnapshot(snap,"fixture-account","demo",4,generation,context,id,day,next,trust,out);
}
int main() {
    auto snap=fixture();string wire;UstsS2LifecycleSnapshot decoded;
    expect("encode valid",UstsS2EncodeLifecycleSnapshot(snap,wire));
    expect("decode valid",UstsS2DecodeLifecycleSnapshot(wire,decoded));
    expect("roundtrip canonical",encode(decoded)==wire);
    expect("daily highwater and locks",decoded.state.recovery.retained.peak_cents==15000 && decoded.state.recovery.retained.target_latched && decoded.state.recovery.retained.drawdown_latched);
    expect("IDs states and outcome preserved",decoded.state.intents.last_request_id==3 && decoded.state.intents.count==3 && decoded.state.intents.rows[0].state==USTS_S2_INTENT_RECEIPT && decoded.state.intents.rows[2].simulated_outcome==1);
    expect("FIFO normalised without loss",decoded.state.events.head==0 && decoded.state.events.count==1 && decoded.state.events.events[0].sequence==2 && decoded.state.events.next_sequence==3);
    expect("faults pending and attempt preserved",decoded.state.lifecycle_fault && decoded.state.storage_fault && decoded.state.events.audit_fault && decoded.state.storage_pending && decoded.state.storage_attempt==1 && decoded.state.storage_expected_generation==8);
    expect("no ephemeral proof in decoded state",decoded.state.mode==USTS_S2_LOCAL_OFF && !decoded.state.storage_verified && !decoded.state.recovery.connected && !decoded.state.recovery.reconciled && !decoded.state.recovery.checkpoint_ok && decoded.state.instruments.active_index==-1);
    UstsS2FoundationLifecycle out;UstsS2InitColdTarget(out);
    expect("cold restore",restore(decoded,out));
    expect("context advanced",out.recovery.context==3 && out.intents.context==3 && out.events.context==2);
    expect("cold restore Off and unverified",out.mode==USTS_S2_LOCAL_OFF && !out.storage_verified && !out.recovery.connected && !out.recovery.reconciled && !out.recovery.checkpoint_ok);
    expect("pending rows remain outstanding",UstsS2UnresolvedIntents(out.intents)==2 && out.intents.rows[0].state==USTS_S2_INTENT_UNRESOLVED && out.intents.rows[1].state==USTS_S2_INTENT_UNRESOLVED);
    expect("final simulated outcome retained",out.intents.rows[2].state==USTS_S2_INTENT_SIM_RECONCILED && out.intents.rows[2].simulated_outcome==1);
    expect("all sticky flags retained",out.lifecycle_fault && out.storage_fault && out.storage_pending && out.events.audit_fault);
    expect("all instruments unmapped",out.instruments.active_index==-1 && out.instruments.rows[0].mapping==USTS_S2_MAPPING_UNKNOWN);
    expect("no storage callback survives context",!UstsS2FinishStorageProof(out,"fixture-account","demo",4,2,1,8,true) && out.storage_fault);
    expect("management eligibility remains",UstsS2LifecycleMayManage(out,0));
    for(int bad=0;bad<7;bad++) {
        UstsS2InitColdTarget(out);bool ok;
        if(bad==0)ok=restore(decoded,out,4);
        else if(bad==1)ok=restore(decoded,out,3,3);
        else if(bad==2)ok=restore(decoded,out,3,2,4);
        else if(bad==3)ok=restore(decoded,out,3,2,3,8);
        else if(bad==4)ok=restore(decoded,out,3,2,3,7,2);
        else if(bad==5)ok=restore(decoded,out,3,2,3,7,2147483648L);
        else ok=restore(decoded,out,3,2,3,7,3,false);
        expect("bad trust or floor refuses restore",!ok);
        expect("failed cold target blocked",out.lifecycle_fault && !out.ready && out.mode==USTS_S2_LOCAL_OFF);
    }
    UstsS2InitColdTarget(out);restore(decoded,out);long old_peak=out.recovery.retained.peak_cents;
    expect("cannot overwrite an active target",!restore(decoded,out));
    expect("refusal preserves existing retained facts",out.recovery.retained.peak_cents==old_peak && out.intents.count==3 && out.storage_fault);
    UstsS2InitColdTarget(out);
    expect("wrong scope refused",!UstsS2ColdRestoreSnapshot(decoded,"other","demo",4,3,2,3,7,3,true,out));
    UstsS2InitColdTarget(out);
    expect("wrong environment refused",!UstsS2ColdRestoreSnapshot(decoded,"fixture-account","paper",4,3,2,3,7,3,true,out));
    UstsS2InitColdTarget(out);
    expect("wrong config refused",!UstsS2ColdRestoreSnapshot(decoded,"fixture-account","demo",5,3,2,3,7,3,true,out));
    for(int i=0;i<StringLen(wire);i++) {
        decoded=snap;
        expect("every strict truncation refused",!UstsS2DecodeLifecycleSnapshot(wire.substr(0,i),decoded));
        expect("invalid decode revokes validity",!decoded.valid);
        string corrupt=wire;corrupt[i]=(corrupt[i]=='X' ? 'Y' : 'X');
        expect("every character corruption refused",!UstsS2DecodeLifecycleSnapshot(corrupt,decoded));
    }
    auto fields=tokens(wire);
    const int indexes[]={0,1,2,3,4,5,7,12,13,17,19,20,21,22,26,27,28,29,30,31};
    const char* replacements[]={"TFLS2","0","../escape","real","0","0","2","2","2","2147483648","2","0","0","33","10","10","10","4","4","3"};
    for(int i=0;i<20;i++) {
        auto changed=fields;changed[indexes[i]]=replacements[i];
        expect("rechecks field "+std::to_string(indexes[i]),!UstsS2DecodeLifecycleSnapshot(seal(changed),decoded));
    }
    for(std::size_t i=1;i+1<fields.size();i++) {
        if(i==2 || i==3)continue;
        for(const string invalid : {"00","-1","9223372036854775808"," 1","1 ","1.0"}) {
            auto changed=fields;changed[i]=invalid;
            expect("noncanonical numeric tokens rejected",!UstsS2DecodeLifecycleSnapshot(seal(changed),decoded));
        }
    }
    expect("oversized input refused",!UstsS2DecodeLifecycleSnapshot(string(16385,'X'),decoded));
    expect("concatenated records refused",!UstsS2DecodeLifecycleSnapshot(wire+wire,decoded));
    expect("extra LF refused",!UstsS2DecodeLifecycleSnapshot(wire+"\n",decoded));
    auto previous=fixture(3),next=fixture(4);
    expect("new generation supersedes",UstsS2SnapshotSupersedes(previous,next));
    for(int bad=0;bad<11;bad++) {
        next=fixture(4);
        if(bad==0) next.generation=3;
        if(bad==1) next.state.storage_fault=false;
        if(bad==2) next.state.lifecycle_fault=false;
        if(bad==3) next.state.events.audit_fault=false;
        if(bad==4) next.state.recovery.retained.target_latched=false;
        if(bad==5) next.state.recovery.retained.drawdown_latched=false;
        if(bad==6) next.state.recovery.retained.peak_cents--;
        if(bad==7) next.state.intents.rows[0].proposal.reference_id=1;
        if(bad==8) next.state.events.events[next.state.events.head].reason_code++;
        if(bad==9) next.state.storage_expected_generation++;
        if(bad==10) next.state.intents.rows[2].simulated_outcome=2;
        expect("cannot weaken or rewrite prior snapshot",!UstsS2SnapshotSupersedes(previous,next));
    }
    auto clean=fixture();UstsS2InitLifecycle(clean.state,"fixture-account","demo",2,4,0,10);
    expect("cold initial state roundtrip",UstsS2DecodeLifecycleSnapshot(encode(clean),decoded) && decoded.state.intents.last_request_id==10 && decoded.state.intents.count==0 && !decoded.state.recovery.has_retained);
    for(int i=0;i<32;i++) {
        UstsS2IntentProposal p;p.account_scope="fixture-account";p.environment="demo";p.context=2;p.config_version=4;
        p.request_id=11+i;p.observed_msc=9223372036854775700L+i;p.kind=USTS_S2_INTENT_PROTECT;p.instrument_index=9;p.reference_id=9223372036854775807L;
        UstsS2RecordIntent(clean.state.intents,p);
        UstsS2AppendEvent(clean.state.events,9223372036854775700L+i,USTS_S2_EVENT_REFUSAL,2147483647,9);
    }
    expect("full capacity bounded encoding",UstsS2EncodeLifecycleSnapshot(clean,wire) && wire.size()<=16384);
    expect("full capacity roundtrip",UstsS2DecodeLifecycleSnapshot(wire,decoded) && decoded.state.intents.count==32 && decoded.state.events.count==32 && decoded.state.intents.rows[31].proposal.reference_id==9223372036854775807L);
    Print("LIFECYCLE_SNAPSHOT ",checked," checked; ",failed," failed");return failed ? 1:0;
}
