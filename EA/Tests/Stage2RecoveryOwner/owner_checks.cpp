int main() {
    FixtureAuthority a;UstsS2RecoveryOwner o;opened(a,o);UstsS2LifecycleSnapshot s;
    expect("rooted open advances generation and context",o.Read(a,s)&&s.generation==4&&s.state.recovery.context==3&&a.head.generation_floor==4&&a.head.context_floor==3&&!a.head.pending);
    expect("rooted state non-authorising",UstsS2OwnedStateNonAuthorising(s.state));
    expect("retained facts survive rooted cold restore",s.state.intents.count==3&&UstsS2UnresolvedIntents(s.state.intents)==2&&s.state.intents.rows[2].simulated_outcome==1&&s.state.recovery.retained.peak_cents==15000&&s.state.recovery.retained.target_latched&&s.state.recovery.retained.drawdown_latched&&s.state.lifecycle_fault&&s.state.storage_fault&&s.state.storage_pending);
    expect("authority reserved before local write",a.writes_at_reserve==0&&a.reserves==1&&a.commits==1&&a.head.revision==3);
    UstsS2RecoveryAuthority unavailable;UstsS2RecoveryOwner absent;int original_calls=file_calls;
    expect("no provider no source-file IO",absent.Open(unavailable,"fixture-account","demo",4)==USTS_S2_OWNER_FAULT&&file_calls==original_calls&&absent.Faulted());
    expect("management eligibility not coupled to root failure",absent.MayManage(0)&&absent.MayManage(9)&&!absent.MayManage(-1)&&!absent.MayManage(10));
    int d=99;auto p=protection();auto bad=p;bad.kind=USTS_S2_INTENT_ENTRY;bad.reference_id=0;
    int old_writes=writes;
    expect("entry proposals still unavailable",o.Management(a,bad,d)==USTS_S2_OWNER_REFUSED&&d==USTS_S2_INTENT_INVALID&&writes==old_writes);
    expect("management transition rooted before decision",o.Management(a,p,d)==USTS_S2_OWNER_COMMITTED&&d==USTS_S2_INTENT_OK&&a.head.id_floor==4&&a.head.generation_floor==5&&a.writes_at_reserve==old_writes);
    expect("receipt is not settlement",o.Receipt(a,"fixture-account","demo",4,3,4,d)==USTS_S2_OWNER_COMMITTED&&o.Read(a,s)&&s.state.intents.rows[3].state==USTS_S2_INTENT_RECEIPT);
    expect("unverified simulated fact persists unresolved",o.SimulatedOutcome(a,"fixture-account","demo",4,3,4,1,false,d)==USTS_S2_OWNER_COMMITTED&&d==USTS_S2_INTENT_UNVERIFIED&&o.Read(a,s)&&s.state.intents.rows[3].state==USTS_S2_INTENT_UNRESOLVED);
    expect("verified outcome remains explicitly simulated",o.SimulatedOutcome(a,"fixture-account","demo",4,3,4,1,true,d)==USTS_S2_OWNER_COMMITTED&&d==USTS_S2_INTENT_OK&&o.Read(a,s)&&s.state.intents.rows[3].simulated_outcome==1);
    expect("old audit context cannot accept new events",o.AppendEvent(a,2100,USTS_S2_EVENT_REFUSAL,0,-1,d)==USTS_S2_OWNER_REFUSED);
    expect("nonempty audit cannot rebind",o.RebindAudit(a,2100)==USTS_S2_OWNER_REFUSED);
    long ack=99;
    expect("first ordered rooted drain",o.Drain(a,ack)==USTS_S2_OWNER_COMMITTED&&ack==1&&o.Read(a,s)&&s.state.events.count==1);
    expect("second rooted drain",o.Drain(a,ack)==USTS_S2_OWNER_COMMITTED&&ack==2&&o.Read(a,s)&&s.state.events.count==0);
    auto b=backup(a);old_writes=writes;
    expect("exact backup prefix verified without writes",o.VerifyBackup(a,b)&&writes==old_writes);
    expect("backup does not grant retention deletion",!o.MayDeleteHistory());
    for(int changed=0;changed<7;changed++) {
        auto invalid=b;
        if(changed==0)invalid.count--;
        if(changed==1)invalid.records[0]+="X";
        if(changed==2)invalid.snapshot_text=encode(genesis_fixture());
        if(changed==3)invalid.history_text=history_text(empty_history());
        if(changed==4)invalid.count=65;
        if(changed==5)std::swap(invalid.records[0],invalid.records[1]);
        if(changed==6)invalid.count=-1;
        auto root_before=a.head;
        expect("partial stale mixed or reordered backup refuses without repair",!o.VerifyBackup(a,invalid)&&!o.Faulted()&&UstsS2SameRecoveryRoot(root_before,a.head)&&writes==old_writes);
    }
    old_writes=writes;ack=99;
    expect("empty drain verifies full prefix but creates no state",o.Drain(a,ack)==USTS_S2_OWNER_EMPTY&&ack==0&&writes==old_writes);
    expect("draining cannot clear retained lifecycle fault for rebind",o.RebindAudit(a,2200)==USTS_S2_OWNER_REFUSED&&o.Read(a,s)&&s.state.events.context==2&&s.state.events.count==0&&s.state.lifecycle_fault&&s.state.storage_fault);
    expect("faulted stale-context append stays refused",o.AppendEvent(a,2201,USTS_S2_EVENT_REFUSAL,7,9,d)==USTS_S2_OWNER_REFUSED);
    expect("wrong receipt scope cannot mutate",o.Receipt(a,"other","demo",4,3,4,d)==USTS_S2_OWNER_REFUSED);
    expect("normal close releases lease but cannot reuse instance",o.Close(a)&&!a.held&&o.Open(a,"fixture-account","demo",4)==USTS_S2_OWNER_FAULT);

    // Every public lifecycle path must verify historical files, not just drain.
    for(int method=0;method<8;method++) {
        FixtureAuthority f;UstsS2RecoveryOwner n;opened(f,n);n.Drain(f,ack);n.Drain(f,ack);auto bundle=backup(f);
        UstsS2AuditHistory h;UstsS2DecodeAuditHistory(f.head.history_text,h);
        files.erase(UstsS2AuditFileName(h.records[0],false));auto old_root=f.head;old_writes=writes;d=99;ack=99;
        if(method==0)expect("read refuses deleted acknowledged file",!n.Read(f,s)&&!s.valid);
        if(method==1)expect("management cannot bypass empty-history verification",n.Management(f,protection(),d)==USTS_S2_OWNER_BLOCKED&&d==USTS_S2_INTENT_INVALID);
        if(method==2)expect("receipt cannot bypass history",n.Receipt(f,"fixture-account","demo",4,3,1,d)==USTS_S2_OWNER_BLOCKED);
        if(method==3)expect("outcome cannot bypass history",n.SimulatedOutcome(f,"fixture-account","demo",4,2,1,1,true,d)==USTS_S2_OWNER_BLOCKED);
        if(method==4)expect("append cannot bypass history",n.AppendEvent(f,2300,USTS_S2_EVENT_BOOT,0,-1,d)==USTS_S2_OWNER_BLOCKED);
        if(method==5)expect("rebind cannot bypass history",n.RebindAudit(f,2300)==USTS_S2_OWNER_BLOCKED);
        if(method==6)expect("empty drain cannot bypass history",n.Drain(f,ack)==USTS_S2_OWNER_BLOCKED&&ack==0);
        if(method==7)expect("backup cannot bypass missing original prefix",!n.VerifyBackup(f,bundle));
        expect("history loss freezes without advance",n.Faulted()&&writes==old_writes&&UstsS2SameRecoveryRoot(old_root,f.head)&&n.MayManage(0));
        expect("history failure cannot heal through next call",!n.Read(f,s)&&!s.valid);
    }
    for(int damage=0;damage<6;damage++) {
        FixtureAuthority f;UstsS2RecoveryOwner n;opened(f,n);n.Drain(f,ack);n.Drain(f,ack);n.Close(f);
        UstsS2AuditHistory h;UstsS2DecodeAuditHistory(f.head.history_text,h);auto before=f.head;old_writes=writes;
        if(damage==0)files.erase(UstsS2AuditFileName(h.records[0],false));
        if(damage==1){auto r=h.records[0];r.event.reason_code++;UstsS2EncodeAuditRecord(r,files[UstsS2AuditFileName(r,false)]);}
        if(damage==2)files[UstsS2AuditFileName(h.records[0],true)]="partial";
        if(damage==3)files[UstsS2AuditHistoryFileName(h,false)]=history_text(empty_history());
        if(damage==4){auto wrong=h;wrong.records[0].event.reason_code++;files[UstsS2AuditHistoryFileName(h,false)]=history_text(wrong);}
        if(damage==5)files.erase(UstsS2AuditHistoryFileName(h,false));
        UstsS2RecoveryOwner cold;
        expect("cold open must verify genesis before recovery write",cold.Open(f,"fixture-account","demo",4)==USTS_S2_OWNER_FAULT&&cold.Faulted()&&writes==old_writes&&UstsS2SameRecoveryRoot(before,f.head));
    }
    for(int damage=0;damage<16;damage++) {
        FixtureAuthority f;prepare(f);UstsS2RecoveryOwner n;auto &r=f.head;
        if(damage==0)r.valid=false;
        if(damage==1)r.generation_floor--;
        if(damage==2)r.context_floor++;
        if(damage==3)r.id_floor++;
        if(damage==4)r.checkpoint_floor++;
        if(damage==5)r.account_scope="other";
        if(damage==6)r.environment="paper";
        if(damage==7)r.config_version++;
        if(damage==8)r.revision=0;
        if(damage==9)r.pending=true;
        if(damage==10)r.reserved_snapshot=r.snapshot_text;
        if(damage==11)r.operation=USTS_S2_ROOT_DRAIN;
        if(damage==12)r.snapshot_text+="\n";
        if(damage==13)r.history_text+="\n";
        if(damage==14)f.fail_acquire=true;
        if(damage==15)r.generation_floor++;
        if(damage!=14)expect("exact independent root invariants",!UstsS2RecoveryRootValid(r));
        auto local=files;
        expect("malformed or mismatched authority cannot bootstrap",n.Open(f,"fixture-account","demo",4)==USTS_S2_OWNER_FAULT&&n.Faulted()&&files==local&&writes==0);
    }
    // Reservation/refusal/ambiguity and final root failures are all fail closed.
    for(int failure=0;failure<9;failure++) {
        FixtureAuthority f;UstsS2RecoveryOwner n;opened(f,n);auto before=f.head;auto previous=files;old_writes=writes;
        if(failure==0)f.fail_reserve=1;
        if(failure==1)f.fail_reserve=2;
        if(failure==2)f.fail_commit=1;
        if(failure==3)f.fail_commit=2;
        if(failure==4)f.fail_read_at=f.reads+1;
        if(failure==5)f.fail_read_at=f.reads+2;
        if(failure==6)f.fail_read_at=f.reads+4;
        if(failure==7)f.changed_receipt=true;
        if(failure==8)faults.short_write=true;
        d=99;auto result=n.Management(f,protection(),d);
        expect("uncertain reserve state or root outcome never returns accepted decision",result!=USTS_S2_OWNER_COMMITTED&&d==USTS_S2_INTENT_INVALID&&n.Faulted());
        if(failure==0||failure==1||failure==4||failure==5||failure==7)expect("no local writes before reservation verification",files==previous&&writes==old_writes);
        else expect("spent generation retained despite missing ack",n.AttemptedGeneration()==before.generation_floor+1);
        f.fail_read_at=f.fail_reserve=f.fail_commit=0;f.changed_receipt=false;faults=Faults();
        expect("failed instance never retries or reads valid snapshot",n.Management(f,protection(),d)==USTS_S2_OWNER_BLOCKED&&!n.Read(f,s)&&!s.valid);
    }
    for(int failure=0;failure<5;failure++) {
        FixtureAuthority f;UstsS2RecoveryOwner n;opened(f,n);old_writes=writes;
        if(failure==0)faults.open_write=true;
        if(failure==1)faults.publish=true;
        if(failure==2)faults.publish_after=true;
        if(failure==3)f.fail_commit=1;
        if(failure==4)f.fail_commit=2;
        ack=99;
        expect("rooted drain emits no early acknowledgement",n.Drain(f,ack)==USTS_S2_OWNER_FAULT&&ack==0&&n.Faulted());
        expect("drain spends target before data writes",f.writes_at_reserve==old_writes&&n.AttemptedGeneration()==5);
    }
    // Explicitly seal an uncertain *fully published* reserved state. No reuse of
    // its context, no old acknowledgement, and no automatic reconstruction.
    {
        FixtureAuthority f;UstsS2RecoveryOwner n;opened(f,n);f.fail_commit=1;d=99;n.Management(f,protection(),d);
        expect("uncertain published root stays pending",f.head.pending&&f.head.id_floor==4&&f.head.generation_floor==5&&d==USTS_S2_INTENT_INVALID);
        n.Close(f);f.fail_commit=0;UstsS2RecoveryOwner recovery;old_writes=writes;
        expect("explicit seal does not write local files or expose ready state",recovery.RecoverPublished(f,"fixture-account","demo",4)==USTS_S2_OWNER_SEALED_ONLY&&!f.head.pending&&writes==old_writes&&!recovery.Read(f,s)&&!s.valid);
        ack=99;expect("sealed-only owner cannot acknowledge",recovery.Drain(f,ack)==USTS_S2_OWNER_BLOCKED&&ack==0);recovery.Close(f);
        UstsS2RecoveryOwner next;expect("separate restart spends new context",next.Open(f,"fixture-account","demo",4)==USTS_S2_OWNER_COMMITTED&&next.Read(f,s)&&s.generation==6&&s.state.recovery.context==4&&s.state.intents.last_request_id==4&&s.state.intents.rows[3].state==USTS_S2_INTENT_UNRESOLVED);
        expect("replayed ID not accepted under new context",next.Management(f,protection(4),d)==USTS_S2_OWNER_REFUSED);
    }
    {
        FixtureAuthority f;UstsS2RecoveryOwner n;opened(f,n);f.fail_reserve=2;n.Management(f,protection(),d);n.Close(f);f.fail_reserve=0;
        UstsS2RecoveryOwner recovery;old_writes=writes;
        expect("missing reserved publication cannot fall back or synthesise",recovery.RecoverPublished(f,"fixture-account","demo",4)==USTS_S2_OWNER_FAULT&&f.head.pending&&writes==old_writes);
        recovery.Close(f);UstsS2RecoveryOwner blocked;
        expect("ordinary open refuses pending root",blocked.Open(f,"fixture-account","demo",4)==USTS_S2_OWNER_FAULT&&writes==old_writes);
    }
    {
        FixtureAuthority f;UstsS2RecoveryOwner n;opened(f,n);auto current=f.head;f.head.revision--;
        expect("running root rollback detected",!n.Read(f,s)&&!s.valid&&n.Faulted());f.head=current;
        expect("root correction is not fault repair",!n.Read(f,s));
    }
    {
        FixtureAuthority f;UstsS2RecoveryOwner n;opened(f,n);UstsS2RecoveryOwner second;old_writes=writes;
        expect("second scoped owner excluded",second.Open(f,"fixture-account","demo",4)==USTS_S2_OWNER_FAULT&&writes==old_writes);
        f.held=false;expect("lost writer lease blocks current owner",!n.Read(f,s)&&n.Faulted());
    }
    {
        FixtureAuthority f;prepare(f);auto healthy=genesis_fixture();
        UstsS2InitEvents(healthy.state.events,"fixture-account","demo",2,4);
        healthy.state.lifecycle_fault=false;healthy.state.storage_fault=false;healthy.state.storage_pending=false;
        auto h=empty_history();f.head=fixture_root(healthy,h);files[UstsS2SnapshotFileName(healthy,false)]=encode(healthy);
        UstsS2RecoveryOwner n;
        expect("healthy empty-prefix cold open",n.Open(f,"fixture-account","demo",4)==USTS_S2_OWNER_COMMITTED);
        expect("healthy explicit audit rebind rooted",n.RebindAudit(f,2200)==USTS_S2_OWNER_COMMITTED&&n.Read(f,s)&&s.state.events.context==3&&s.state.events.count==1);
        expect("current-context append rooted",n.AppendEvent(f,2201,USTS_S2_EVENT_REFUSAL,7,9,d)==USTS_S2_OWNER_COMMITTED&&d==USTS_S2_EVENT_OK);
        n.Drain(f,ack);n.Drain(f,ack);
        for(int i=2;i<64;i++) {
            expect("bounded prefix appends retain every record",n.AppendEvent(f,2300+i,USTS_S2_EVENT_CHECKPOINT,0,-1,d)==USTS_S2_OWNER_COMMITTED&&n.Drain(f,ack)==USTS_S2_OWNER_COMMITTED&&ack==i+1);
        }
        auto bundle=backup(f);expect("full prefix backup exact",bundle.count==64&&n.VerifyBackup(f,bundle));
        expect("capacity next event remains durable queued",n.AppendEvent(f,2400,USTS_S2_EVENT_CHECKPOINT,0,-1,d)==USTS_S2_OWNER_COMMITTED);
        auto root=f.head;auto data=files;old_writes=writes;ack=99;
        expect("capacity refuses without eviction reservation or ack",n.Drain(f,ack)==USTS_S2_OWNER_FAULT&&ack==0&&n.Faulted()&&UstsS2SameRecoveryRoot(root,f.head)&&files==data&&writes==old_writes&&!n.MayDeleteHistory()&&n.MayManage(0));
    }
    expect("all source adapter handles closed",handles.empty());
    Print("RECOVERY_OWNER ",checked," checked; ",failed," failed");return failed?1:0;
}
