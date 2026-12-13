UstsS2AuditHistory empty_history() {
    UstsS2AuditHistory h;UstsS2InitAuditHistory(h);h.valid=true;h.generation=1;h.account_scope="fixture-account";
    h.environment="demo";h.config_version=4;h.count=0;return h;
}
string history_text(const UstsS2AuditHistory &h) {string text;UstsS2EncodeAuditHistory(h,text);return text;}
UstsS2LifecycleSnapshot genesis_fixture() {
    auto s=fixture();UstsS2InitEvents(s.state.events,"fixture-account","demo",2,4);
    UstsS2AppendEvent(s.state.events,1000,USTS_S2_EVENT_BOOT,0,-1);
    UstsS2AppendEvent(s.state.events,1001,USTS_S2_EVENT_REFUSAL,5,0);
    return s;
}
void seed(UstsS2DurableLifecycle &owner,UstsS2AuditHistory &history) {
    reset_fs();auto s=genesis_fixture();history=empty_history();
    files[UstsS2SnapshotFileName(s,false)]=encode(s);
    UstsS2InitDurableLifecycle(owner);
    if(UstsS2OpenDurableLifecycle("fixture-account","demo",4,3,3,2,3,7,3,true,owner)!=USTS_S2_DURABLE_COMMITTED)throw std::runtime_error("Fixture open failed");
    files[UstsS2AuditHistoryFileName(history,false)]=history_text(history);
    read_opens=reads=sizes=closes=0;
}
int main() {
    UstsS2DurableLifecycle owner;UstsS2AuditHistory h;seed(owner,h);long attempted=99,ack=99;
    expect("genesis binding",UstsS2VerifyOwnedAuditHistory(owner,h,true));
    expect("first history drain",UstsS2DrainWithAuditHistory(owner,h,true,attempted,ack)==USTS_S2_HISTORY_DRAIN_COMMITTED && attempted==2 && ack==1 && h.count==1 && owner.committed.generation==5 && owner.committed.state.events.count==1);
    string wire=history_text(h);UstsS2AuditHistory decoded;
    expect("history codec roundtrip",UstsS2DecodeAuditHistory(wire,decoded) && history_text(decoded)==wire && decoded.records[0].context==2 && decoded.records[0].event.instrument_index==-1);
    for(int i=0;i<StringLen(wire);i++) {
        expect("every strict history truncation",!UstsS2DecodeAuditHistory(wire.substr(0,i),decoded) && !decoded.valid);
        string corrupt=wire;corrupt[i]=(corrupt[i]=='X' ? 'Y' : 'X');
        expect("every history byte corruption",!UstsS2DecodeAuditHistory(corrupt,decoded));
    }
    auto fields=tokens(wire);
    for(int i : {1,4,5,6,7,8,9,10,11}) {
        for(const string invalid : {"00","-1","9223372036854775808"," 1","1.0"}) {
            auto f=fields;f[i]=invalid;
            expect("resealed noncanonical fields refused",!UstsS2DecodeAuditHistory(seal(f),decoded));
        }
    }
    const int indexes[]={0,1,2,3,4,5,6,7,8,9,10,11};
    const char* bad_fields[]={"TFAH2","0","../escape","real","0","65","0","2","0","8","2147483648","11"};
    for(int i=0;i<12;i++) {auto f=fields;f[indexes[i]]=bad_fields[i];expect("resealed semantic invalid",!UstsS2DecodeAuditHistory(seal(f),decoded));}
    expect("oversize history refused",!UstsS2DecodeAuditHistory(string(16385,'X'),decoded));
    expect("joined histories refused",!UstsS2DecodeAuditHistory(wire+wire,decoded));
    expect("second history drain",UstsS2DrainWithAuditHistory(owner,h,true,attempted,ack)==USTS_S2_HISTORY_DRAIN_COMMITTED && ack==2 && h.count==2 && h.generation==3 && owner.committed.state.events.count==0);
    auto overshot=owner;overshot.committed.state.events=genesis_fixture().state.events;
    expect("index cannot be more than one pending row ahead",!UstsS2VerifyOwnedAuditHistory(overshot,h,true));
    expect("all acknowledged rows verified with empty queue",UstsS2VerifyOwnedAuditHistory(owner,h,true));
    string first_name=UstsS2AuditFileName(h.records[0],false),original=files[first_name];
    for(int bad=0;bad<5;bad++) {
        if(bad==0)files.erase(first_name);
        if(bad==1)files[first_name]="corrupt";
        if(bad==2)files[UstsS2AuditFileName(h.records[0],true)]="ambiguous";
        if(bad==3) {auto changed=h.records[0];changed.event.reason_code=99;UstsS2EncodeAuditRecord(changed,files[first_name]);}
        if(bad==4)files[first_name]=string(513,'X');
        expect("historical loss detected even when queue empty",!UstsS2VerifyOwnedAuditHistory(owner,h,true));
        files[first_name]=original;files.erase(UstsS2AuditFileName(h.records[0],true));
    }
    int calls=file_calls;
    expect("untrusted history no IO",!UstsS2VerifyOwnedAuditHistory(owner,h,false) && file_calls==calls);
    expect("history empty path still verifies records",UstsS2DrainWithAuditHistory(owner,h,true,attempted,ack)==USTS_S2_HISTORY_DRAIN_EMPTY && attempted==0 && ack==0 && file_calls>calls);
    auto limits=empty_history();limits.generation=2;limits.count=1;limits.config_version=9223372036854775807L;
    auto &limit=limits.records[0];limit=h.records[0];limit.config_version=limits.config_version;
    limit.context=2147483647;limit.event.observed_msc=9223372036854775807L;limit.event.reason_code=2147483647;limit.event.instrument_index=9;
    expect("history signed-long maxima roundtrip",UstsS2DecodeAuditHistory(history_text(limits),decoded) && decoded.records[0].event.observed_msc==9223372036854775807L);
    auto older=empty_history();
    expect("rollback or missing genesis prefix refused",!UstsS2VerifyOwnedAuditHistory(owner,older,true));
    files.erase(first_name);
    expect("loss freezes rather than clearing history",UstsS2DrainWithAuditHistory(owner,h,true,attempted,ack)==USTS_S2_HISTORY_DRAIN_INVALID && owner.fault && h.count==2 && ack==0);
    for(int bad=0;bad<19;bad++) {
        seed(owner,h);UstsS2AuditHistory previous;previous.valid=false;files.erase(UstsS2AuditHistoryFileName(h,false));long verified=99;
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
        expect("history save fault not success",UstsS2SaveAuditHistory(h,previous,0,verified)!=USTS_S2_STORE_READBACK_OK && verified==0);
        expect("history fault closes handles",handles.empty());
    }
    for(int bad=0;bad<5;bad++) {
        seed(owner,h);
        if(bad==0)files["tickframe_ah_fixture-account_demo_4_2.part"]="occupied";
        if(bad==1)faults.corrupt_at=3; // independent log verified first, history partial read
        if(bad==2)faults.corrupt_at=4; // history final read
        if(bad==3)files["tickframe_ls_fixture-account_demo_5.part"]="occupied";
        if(bad==4)faults.corrupt_at=7; // snapshot partial after log 2 + index 2 + idempotent log 1
        auto result=UstsS2DrainWithAuditHistory(owner,h,true,attempted,ack);
        expect("coordinated failure emits no ack",result==(bad<3 ? USTS_S2_HISTORY_DRAIN_INDEX_FAILED : USTS_S2_HISTORY_DRAIN_STATE_FAILED) && ack==0 && attempted==2);
        expect("index failure preserves candidate evidence and queue",owner.fault && !owner.ready && owner.committed.state.events.count==2 && h.count==(bad<3 ? 0 : 1));
        calls=file_calls;faults=Faults();
        expect("no same-owner retry",UstsS2DrainWithAuditHistory(owner,h,true,attempted,ack)==USTS_S2_HISTORY_DRAIN_BLOCKED && ack==0 && file_calls==calls);
    }
    seed(owner,h);long verified=0;
    UstsS2AuditHistory previous;previous.valid=false;
    expect("no history overwrite",UstsS2SaveAuditHistory(h,previous,0,verified)==USTS_S2_STORE_PATH_OCCUPIED && verified==0);
    decoded=h;calls=file_calls;
    expect("load floor no IO and invalidates",UstsS2LoadAuditHistory("fixture-account","demo",4,1,2,true,decoded)==USTS_S2_STORE_INVALID && !decoded.valid && file_calls==calls);
    expect("load exact history",UstsS2LoadAuditHistory("fixture-account","demo",4,1,1,true,decoded)==USTS_S2_STORE_READBACK_OK && decoded.count==0);
    files["tickframe_ah_fixture-account_demo_4_1.part"]="ambiguous";
    expect("load partial ambiguity",UstsS2LoadAuditHistory("fixture-account","demo",4,1,1,true,decoded)==USTS_S2_STORE_PATH_OCCUPIED && !decoded.valid);
    seed(owner,h);UstsS2DrainWithAuditHistory(owner,h,true,attempted,ack);
    auto next=h;next.generation++;next.records[1].valid=true;next.records[1].account_scope="fixture-account";
    next.records[1].environment="demo";next.records[1].config_version=4;next.records[1].context=2;
    UstsS2PeekEvent(owner.committed.state.events,next.records[1].event);next.count++;
    auto rewritten=next;rewritten.records[0].event.reason_code++;
    calls=file_calls;
    expect("catalogue cannot rewrite prior record",UstsS2SaveAuditHistory(rewritten,h,h.generation,verified)==USTS_S2_STORE_RECORD_REFUSED && verified==0 && calls==file_calls);
    auto gap=next;gap.records[1].event.sequence=3;
    expect("history cannot skip sequences",!UstsS2AuditHistoryValid(gap));
    auto forged_generation=h;forged_generation.generation++;
    expect("generation tied to covered prefix",!UstsS2AuditHistoryValid(forged_generation));
    auto late=h;late.records[0].context=3;
    expect("different overlap cannot be adopted",!UstsS2VerifyOwnedAuditHistory(owner,late,true));
    auto legacy=fixture();files[UstsS2SnapshotFileName(legacy,false)]=encode(legacy);
    UstsS2InitDurableLifecycle(owner);files.erase("tickframe_ls_fixture-account_demo_4.ls");
    UstsS2OpenDurableLifecycle("fixture-account","demo",4,3,3,2,3,7,3,true,owner);
    auto blank=empty_history();
    expect("legacy acknowledged prefix cannot be guessed",!UstsS2VerifyOwnedAuditHistory(owner,blank,true));
    seed(owner,h);auto huge=h;huge.generation=65;huge.count=64;
    for(int i=0;i<64;i++) {
        auto &r=huge.records[i];r.valid=true;r.account_scope=huge.account_scope;r.environment=huge.environment;
        r.config_version=4;r.context=2;r.event.sequence=i+1;r.event.observed_msc=1000+i;r.event.kind=1;r.event.reason_code=2147483647;r.event.instrument_index=-1;
        UstsS2EncodeAuditRecord(r,files[UstsS2AuditFileName(r,false)]);
    }
    expect("full bounded history codec",UstsS2DecodeAuditHistory(history_text(huge),decoded) && decoded.count==64);
    auto &q=owner.committed.state.events;q.count=1;q.head=0;q.next_sequence=66;q.last_msc=2000;
    q.events[0].sequence=65;q.events[0].observed_msc=2000;q.events[0].kind=1;q.events[0].reason_code=0;q.events[0].instrument_index=-1;
    calls=file_calls;
    expect("full history never evicts",UstsS2DrainWithAuditHistory(owner,huge,true,attempted,ack)==USTS_S2_HISTORY_DRAIN_FULL && huge.count==64 && ack==0 && attempted==0 && owner.fault && owner.committed.state.events.count==1 && writes==1);
    Print("AUDIT_HISTORY ",checked," checked; ",failed," failed");return failed ? 1:0;
}
