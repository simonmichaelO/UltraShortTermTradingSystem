void seed() { reset_fs();auto s=fixture();files[UstsS2SnapshotFileName(s,false)]=encode(s); }
ENUM_USTS_S2_DURABLE_RESULT open(UstsS2DurableLifecycle &owner,long generation=3,long context=3,bool trust=true) {
    return UstsS2OpenDurableLifecycle("fixture-account","demo",4,generation,generation,2,3,7,context,trust,owner);
}
UstsS2IntentProposal proposal(long id=4) {
    UstsS2IntentProposal p;p.account_scope="fixture-account";p.environment="demo";p.config_version=4;
    p.context=3;p.request_id=id;p.observed_msc=1100;p.kind=USTS_S2_INTENT_PROTECT;p.instrument_index=0;p.reference_id=999;
    return p;
}
int main() {
    seed();UstsS2DurableLifecycle owner;UstsS2InitDurableLifecycle(owner);int decision=99;
    expect("open commits advanced context",open(owner)==USTS_S2_DURABLE_COMMITTED && owner.ready && !owner.fault && owner.committed.generation==4 && owner.committed.state.recovery.context==3);
    expect("restart snapshot exists",files.count("tickframe_ls_fixture-account_demo_4.ls")==1 && files.size()==2);
    UstsS2LifecycleSnapshot read;
    expect("read owner safe diagnostic",UstsS2ReadOwnedSnapshot(owner,read) && UstsS2OwnedStateNonAuthorising(read.state));
    auto p=proposal();
    expect("record is committed first",UstsS2CommitManagementProposal(owner,p,decision)==USTS_S2_DURABLE_COMMITTED && decision==USTS_S2_INTENT_OK && owner.committed.generation==5);
    UstsS2LifecycleSnapshot disk;
    expect("published proposal matches disk",UstsS2LoadLifecycleSnapshot("fixture-account","demo",4,5,5,disk)==USTS_S2_STORE_READBACK_OK && encode(disk)==encode(owner.committed) && disk.state.intents.last_request_id==4);
    expect("receipt commits not settles",UstsS2CommitIntentReceipt(owner,"fixture-account","demo",4,3,4,decision)==USTS_S2_DURABLE_COMMITTED && decision==USTS_S2_INTENT_OK && owner.committed.state.intents.rows[3].state==USTS_S2_INTENT_RECEIPT);
    expect("simulated outcome commits",UstsS2CommitSimulatedOutcome(owner,"fixture-account","demo",4,3,4,1,true,decision)==USTS_S2_DURABLE_COMMITTED && decision==USTS_S2_INTENT_OK && owner.committed.state.intents.rows[3].simulated_outcome==1);
    expect("conflict state commits without losing old outcome",UstsS2CommitSimulatedOutcome(owner,"fixture-account","demo",4,3,4,2,true,decision)==USTS_S2_DURABLE_COMMITTED && decision==USTS_S2_INTENT_CONFLICT && owner.committed.state.intents.rows[3].state==USTS_S2_INTENT_UNRESOLVED && owner.committed.state.intents.rows[3].simulated_outcome==1);
    expect("unverified state commits refusal",UstsS2CommitSimulatedOutcome(owner,"fixture-account","demo",4,3,4,1,false,decision)==USTS_S2_DURABLE_COMMITTED && decision==USTS_S2_INTENT_UNVERIFIED);
    expect("old-context event not misattributed",UstsS2CommitQueuedEvent(owner,1200,USTS_S2_EVENT_REFUSAL,9,0,decision)==USTS_S2_DURABLE_REFUSED && owner.committed.state.events.count==1);
    expect("faulty queued audit cannot rebind",UstsS2CommitAuditRebind(owner,1200)==USTS_S2_DURABLE_REFUSED);

    string before=encode(owner.committed);int calls=file_calls;
    p=proposal(5);p.kind=USTS_S2_INTENT_ENTRY;p.reference_id=0;
    expect("entry refused without IO",UstsS2CommitManagementProposal(owner,p,decision)==USTS_S2_DURABLE_REFUSED && file_calls==calls && decision==USTS_S2_INTENT_INVALID);
    p=proposal();
    expect("duplicate ID refused unchanged",UstsS2CommitManagementProposal(owner,p,decision)==USTS_S2_DURABLE_REFUSED && decision==USTS_S2_INTENT_STALE && encode(owner.committed)==before && file_calls==calls);
    expect("stale receipt no write",UstsS2CommitIntentReceipt(owner,"fixture-account","demo",4,2,4,decision)==USTS_S2_DURABLE_REFUSED && decision==USTS_S2_INTENT_STALE && file_calls==calls);
    expect("bad scope result no write",UstsS2CommitSimulatedOutcome(owner,"other","demo",4,3,4,1,true,decision)==USTS_S2_DURABLE_REFUSED && decision==USTS_S2_INTENT_SCOPE && file_calls==calls);
    for(int bad=0;bad<19;bad++) {
        seed();UstsS2InitDurableLifecycle(owner);open(owner);p=proposal();
        // Fault counters are reset after successful open, not the saved files.
        read_opens=reads=sizes=closes=0;decision=99;
        if(bad==0)faults.open_write=true;
        if(bad==1)faults.open_write_error=true;
        if(bad==2)faults.short_write=true;
        if(bad==3)faults.write_error=true;
        if(bad==4)faults.flush=true;
        if(bad==5)faults.close_at=1;
        if(bad==6)faults.close_at=2;
        if(bad==7)faults.close_at=3;
        if(bad==8)faults.open_read_at=1;
        if(bad==9)faults.open_read_at=2;
        if(bad==10)faults.read_at=1;
        if(bad==11)faults.read_at=2;
        if(bad==12)faults.size_at=1;
        if(bad==13)faults.size_at=2;
        if(bad==14)faults.corrupt_at=1;
        if(bad==15)faults.corrupt_at=2;
        if(bad==16)faults.publish=true;
        if(bad==17)faults.publish_after=true;
        if(bad==18)faults.race_destination=true;
        expect("save failure not published",UstsS2CommitManagementProposal(owner,p,decision)==USTS_S2_DURABLE_IO_FAULT && decision==USTS_S2_INTENT_INVALID);
        expect("last committed state unchanged",owner.committed.generation==4 && owner.committed.state.intents.last_request_id==3 && owner.committed.state.intents.count==3);
        expect("spent attempt and pending retained",owner.attempted_generation==5 && owner.pending.valid && owner.pending.state.intents.last_request_id==4);
        expect("owner frozen on error",!owner.ready && owner.fault && handles.empty());
        read=fixture();expect("no readable publication after failure",!UstsS2ReadOwnedSnapshot(owner,read) && !read.valid);
        calls=file_calls;faults=Faults();
        expect("retry forbidden even after fault clears",UstsS2CommitManagementProposal(owner,p,decision)==USTS_S2_DURABLE_BLOCKED && file_calls==calls);
        expect("mode free no reset through open",open(owner)==USTS_S2_DURABLE_BLOCKED && owner.fault && file_calls==calls);
    }
    for(int bad=0;bad<8;bad++) {
        seed();UstsS2InitDurableLifecycle(owner);
        if(bad==0)files["tickframe_ls_fixture-account_demo_3.part"]="ambiguous";
        if(bad==1)files.erase("tickframe_ls_fixture-account_demo_3.ls");
        if(bad==2)files["tickframe_ls_fixture-account_demo_3.ls"]="bad";
        if(bad==3)faults.open_write=true;
        auto result=open(owner,bad==4 ? 2 : 3,bad==5 ? 2 : 3,bad!=6);
        if(bad==6)expect("untrusted open performs no IO",file_calls==0);
        if(bad==7) { // A second open on a previously successful owner freezes it.
            expect("successful setup",result==USTS_S2_DURABLE_COMMITTED);result=open(owner);
        }
        expect("unsafe open fails closed",result!=USTS_S2_DURABLE_COMMITTED && owner.fault && !owner.ready);
        calls=file_calls;expect("cannot reopen faulted owner",open(owner)==USTS_S2_DURABLE_BLOCKED && file_calls==calls);
    }
    for(int bad=0;bad<8;bad++) {
        seed();UstsS2InitDurableLifecycle(owner);open(owner);auto unsafe=owner.committed.state;
        if(bad==0)unsafe.mode=USTS_S2_LOCAL_AUTO;
        if(bad==1)unsafe.storage_verified=true;
        if(bad==2)unsafe.storage_verified_generation=7;
        if(bad==3)unsafe.recovery.connected=true;
        if(bad==4)unsafe.recovery.reconciled=true;
        if(bad==5)unsafe.recovery.checkpoint_ok=true;
        if(bad==6)unsafe.instruments.active_index=0;
        if(bad==7)UstsS2RecordMapping(unsafe.instruments,0,"EURUSD.fixture");
        calls=file_calls;
        expect("internal candidate cannot authorise",UstsS2CommitOwnedState(owner,unsafe)==USTS_S2_DURABLE_BLOCKED && owner.fault && file_calls==calls);
    }
    seed();UstsS2InitDurableLifecycle(owner);open(owner);owner.committed.generation=USTS_S2_RECOVERY_MAX_COUNTER;owner.attempted_generation=owner.committed.generation;
    expect("generation exhaustion never wraps",UstsS2CommitOwnedState(owner,owner.committed.state)==USTS_S2_DURABLE_BLOCKED && owner.fault);
    seed();auto healthy=fixture();healthy.state.lifecycle_fault=false;healthy.state.storage_fault=false;healthy.state.storage_pending=false;
    UstsS2InitEvents(healthy.state.events,"fixture-account","demo",2,4);
    files[UstsS2SnapshotFileName(healthy,false)]=encode(healthy);
    UstsS2InitDurableLifecycle(owner);expect("healthy snapshot opens",open(owner)==USTS_S2_DURABLE_COMMITTED);
    calls=file_calls;
    expect("healthy audit still needs explicit rebind",UstsS2CommitQueuedEvent(owner,1200,USTS_S2_EVENT_REFUSAL,9,0,decision)==USTS_S2_DURABLE_REFUSED && file_calls==calls);
    expect("rebind commits pending restart event",UstsS2CommitAuditRebind(owner,1100)==USTS_S2_DURABLE_COMMITTED && owner.committed.state.events.context==3 && owner.committed.state.events.count==1 && owner.committed.state.events.events[0].kind==USTS_S2_EVENT_RESTART);
    expect("event commit retains pending queue",UstsS2CommitQueuedEvent(owner,1200,USTS_S2_EVENT_REFUSAL,9,0,decision)==USTS_S2_DURABLE_COMMITTED && decision==USTS_S2_EVENT_OK && owner.committed.state.events.count==2);
    expect("invalid event fault persists",UstsS2CommitQueuedEvent(owner,100,USTS_S2_EVENT_REFUSAL,9,0,decision)==USTS_S2_DURABLE_COMMITTED && decision==USTS_S2_EVENT_INVALID && owner.committed.state.events.audit_fault);
    expect("cannot clear audit fault via rebind",UstsS2CommitAuditRebind(owner,1300)==USTS_S2_DURABLE_REFUSED && owner.committed.state.events.audit_fault);
    for(int i=2;i<32;i++)expect("bounded queue append commits",UstsS2CommitQueuedEvent(owner,1200+i,USTS_S2_EVENT_REFUSAL,9,0,decision)==USTS_S2_DURABLE_COMMITTED);
    expect("overflow fault commits without eviction",UstsS2CommitQueuedEvent(owner,1300,USTS_S2_EVENT_REFUSAL,9,0,decision)==USTS_S2_DURABLE_COMMITTED && decision==USTS_S2_EVENT_FULL && owner.committed.state.events.count==32 && owner.committed.state.events.events[0].sequence==1);
    Print("DURABLE_LIFECYCLE ",checked," checked; ",failed," failed");return failed ? 1:0;
}
