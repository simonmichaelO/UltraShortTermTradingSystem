UstsS2AuditRecord audit_fixture() {
    auto s=fixture();UstsS2AuditRecord r;r.valid=true;r.account_scope="fixture-account";r.environment="demo";
    r.config_version=4;r.context=2;UstsS2PeekEvent(s.state.events,r.event);return r;
}
void seed_owner(UstsS2DurableLifecycle &owner) {
    reset_fs();auto s=fixture();files[UstsS2SnapshotFileName(s,false)]=encode(s);
    UstsS2InitDurableLifecycle(owner);
    if(UstsS2OpenDurableLifecycle("fixture-account","demo",4,3,3,2,3,7,3,true,owner)!=USTS_S2_DURABLE_COMMITTED)
        throw std::runtime_error("Owner fixture failed");
    read_opens=reads=sizes=closes=0;
}
int main() {
    auto r=audit_fixture();string wire;UstsS2AuditRecord decoded;
    expect("audit encode",UstsS2EncodeAuditRecord(r,wire));
    expect("audit decode",UstsS2DecodeAuditRecord(wire,decoded) && decoded.event.sequence==2 && decoded.context==2 && decoded.event.reason_code==5 && decoded.config_version==4);
    string second;expect("canonical audit",UstsS2EncodeAuditRecord(decoded,second) && wire==second);
    for(int i=0;i<StringLen(wire);i++) {
        expect("strict truncation",!UstsS2DecodeAuditRecord(wire.substr(0,i),decoded) && !decoded.valid);
        string corrupt=wire;corrupt[i]=(corrupt[i]=='X' ? 'Y' : 'X');
        expect("each byte corruption",!UstsS2DecodeAuditRecord(corrupt,decoded));
    }
    auto fields=tokens(wire);
    for(int i=3;i<10;i++) {
        for(const string bad : {"-1","00","9223372036854775808"," 1","1.0"}) {
            auto f=fields;f[i]=bad;
            expect("resealed noncanonical number rejected",!UstsS2DecodeAuditRecord(seal(f),decoded));
        }
    }
    const int indexes[]={0,1,2,3,4,5,6,7,8,9};
    const char* invalid[]={"TFAL2","../escape","real","0","0","2147483648","0","8","2147483648","11"};
    for(int i=0;i<10;i++) {
        auto f=fields;f[indexes[i]]=invalid[i];
        expect("resealed semantic invalid rejected",!UstsS2DecodeAuditRecord(seal(f),decoded));
    }
    expect("oversized audit refused",!UstsS2DecodeAuditRecord(string(513,'X'),decoded));
    expect("concatenation refused",!UstsS2DecodeAuditRecord(wire+wire,decoded));
    auto huge=r;huge.config_version=9223372036854775807L;huge.context=2147483647;huge.event.sequence=2147483647;
    huge.event.observed_msc=9223372036854775807L;huge.event.reason_code=2147483647;huge.event.instrument_index=9;
    expect("max fields bounded roundtrip",UstsS2EncodeAuditRecord(huge,second) && second.size()<=512 && UstsS2DecodeAuditRecord(second,decoded) && decoded.event.observed_msc==huge.event.observed_msc);
    bool verified=true;reset_fs();string name=UstsS2AuditFileName(r,false),part=UstsS2AuditFileName(r,true);
    expect("immutable audit save",UstsS2SaveAuditRecord(r,verified)==USTS_S2_STORE_READBACK_OK && verified && files.size()==1 && files[name]==wire);
    int written=writes;
    expect("exact existing record idempotent",UstsS2SaveAuditRecord(r,verified)==USTS_S2_STORE_READBACK_OK && verified && writes==written);
    auto conflict=r;conflict.event.reason_code=6;
    expect("same identity different data refuses",UstsS2SaveAuditRecord(conflict,verified)==USTS_S2_STORE_CONTENT_FAILED && !verified && files[name]==wire && writes==written);
    files[part]="torn";
    expect("partial ambiguity overrides matching final",UstsS2SaveAuditRecord(r,verified)==USTS_S2_STORE_PATH_OCCUPIED && !verified && files[name]==wire);
    for(int bad=0;bad<19;bad++) {
        reset_fs();verified=true;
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
        expect("log fault not success",UstsS2SaveAuditRecord(r,verified)!=USTS_S2_STORE_READBACK_OK && !verified);
        expect("log fault closes handles",handles.empty());
    }
    for(int bad=0;bad<5;bad++) {
        reset_fs();files[name]=wire;
        if(bad==0)faults.open_read_at=1;
        if(bad==1)faults.size_at=1;
        if(bad==2)faults.read_at=1;
        if(bad==3)faults.close_at=1;
        if(bad==4)faults.corrupt_at=1;
        expect("existing final must verify",UstsS2SaveAuditRecord(r,verified)!=USTS_S2_STORE_READBACK_OK && !verified && writes==0 && handles.empty());
    }
    UstsS2DurableLifecycle owner;seed_owner(owner);long ack=99;
    expect("drain log then state commit",UstsS2DrainOwnedAudit(owner,ack)==USTS_S2_AUDIT_DRAIN_COMMITTED && ack==2 && owner.committed.generation==5 && owner.committed.state.events.count==0);
    expect("independent log exists",files[name]==wire);
    expect("drain does not clear any faults or grant proof",owner.committed.state.events.audit_fault && owner.committed.state.lifecycle_fault && owner.committed.state.storage_fault && UstsS2OwnedStateNonAuthorising(owner.committed.state));
    int calls=file_calls;
    expect("empty drain no IO or stale ack",UstsS2DrainOwnedAudit(owner,ack)==USTS_S2_AUDIT_DRAIN_EMPTY && ack==0 && file_calls==calls);
    for(int bad=0;bad<6;bad++) {
        seed_owner(owner);ack=99;
        if(bad==0)faults.flush=true;
        if(bad==1)files[name]="different";
        if(bad==2)files[part]="ambiguous";
        if(bad==3)files["tickframe_ls_fixture-account_demo_5.part"]="occupied";
        if(bad==4)faults.corrupt_at=3; // audit readbacks 1/2; snapshot partial is 3
        if(bad==5)faults.corrupt_at=4; // snapshot final readback
        auto result=UstsS2DrainOwnedAudit(owner,ack);
        expect("failed stage never acknowledges",result==(bad<3 ? USTS_S2_AUDIT_DRAIN_LOG_FAILED : USTS_S2_AUDIT_DRAIN_STATE_FAILED) && ack==0);
        expect("failed drain freezes and retains queue",owner.fault && !owner.ready && owner.committed.generation==4 && owner.committed.state.events.count==1 && owner.committed.state.events.events[owner.committed.state.events.head].sequence==2);
        if(bad>=3)expect("log retained when ack save fails",files[name]==wire);
        calls=file_calls;faults=Faults();
        expect("faulted drain cannot retry",UstsS2DrainOwnedAudit(owner,ack)==USTS_S2_AUDIT_DRAIN_BLOCKED && ack==0 && file_calls==calls);
    }
    seed_owner(owner);files[name]=wire;written=writes;
    expect("preexisting exact log still requires ack snapshot",UstsS2DrainOwnedAudit(owner,ack)==USTS_S2_AUDIT_DRAIN_COMMITTED && ack==2 && writes==written+1 && owner.committed.state.events.count==0);
    Print("DURABLE_AUDIT ",checked," checked; ",failed," failed");return failed ? 1:0;
}
