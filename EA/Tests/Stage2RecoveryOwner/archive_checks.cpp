void archive_seed(FixtureAuthority &a,UstsS2RecoveryOwner &o,int acknowledged=32) {
    reset_fs();a=FixtureAuthority();auto s=healthy_fixture();auto h=empty_history();auto c=empty_archive();
    for(int i=1;i<=acknowledged;i++) {
        UstsS2AppendEvent(s.state.events,1000+i,USTS_S2_EVENT_CHECKPOINT,i, i%10);
        UstsS2AuditRecord r;r.valid=true;r.account_scope="fixture-account";r.environment="demo";r.config_version=4;r.context=2;
        UstsS2PeekEvent(s.state.events,r.event);h.records[h.count++]=r;h.generation++;
        UstsS2EncodeAuditRecord(r,files[UstsS2AuditFileName(r,false)]);
        UstsS2AcknowledgeEvent(s.state.events,r.account_scope,r.environment,2,4,i,true);
    }
    a.head=fixture_root(s,h);files[UstsS2SnapshotFileName(s,false)]=encode(s);files[UstsS2AuditHistoryFileName(h,false)]=history_text(h);
    files[UstsS2ArchiveFileName(c,-1,false)]=archive_text(c);
    if(o.Open(a,"fixture-account","demo",4)!=USTS_S2_OWNER_COMMITTED){Print("FAILED archive fixture open");std::exit(1);}
}
string segment_text(const UstsS2ArchiveSegment &s) {string text;UstsS2EncodeArchiveSegment(s,text);return text;}
string raw_catalogue(const UstsS2ArchiveCatalogue &c) {
    string text="TFAC1|"+c.account_scope+"|"+c.environment+"|"+std::to_string(c.config_version)+"|"+std::to_string(c.count)+"|";
    for(int i=0;i<c.count;i++){string s=segment_text(c.segments[i]);text+=std::to_string(s.size())+"|"+s;}
    return text+std::to_string(UstsS2CheckpointChecksum(text))+"\n";
}
int main() {
    FixtureAuthority a;UstsS2RecoveryOwner o;archive_seed(a,o);auto initial=a.head;int oldwrites=writes;
    o.RequestMode(a,USTS_S2_LOCAL_PAPER);o.SelectInstrument(a,0);
    expect("archive first exact sixteen commits under root",o.ArchiveNextSegment(a)==USTS_S2_OWNER_COMMITTED&&a.head.generation_floor==5&&a.head.archive_floor==2&&a.writes_at_reserve==oldwrites&&o.RequestedMode()==USTS_S2_LOCAL_OFF);
    UstsS2LifecycleSnapshot s;UstsS2AuditHistory h;UstsS2ArchiveCatalogue c;
    expect("archive leaves full acknowledged history and safe state",o.Read(a,s)&&s.state.events.count==0&&s.state.events.next_sequence==33&&UstsS2OwnedStateNonAuthorising(s.state)&&a.head.history_text==initial.history_text);
    auto first=a.head;auto original=files;
    expect("second immutable segment commits",o.ArchiveNextSegment(a)==USTS_S2_OWNER_COMMITTED&&a.head.archive_floor==3&&a.head.generation_floor==6);
    expect("root catalogue full prefix verified",UstsS2DecodeArchiveCatalogue(a.head.archive_text,c)&&UstsS2DecodeAuditHistory(a.head.history_text,h)&&c.count==2&&UstsS2ArchiveMatchesHistory(c,h)&&UstsS2VerifyArchiveFiles(c));
    expect("immutable first segment unchanged",files[UstsS2ArchiveFileName(c,0,false)]==original[UstsS2ArchiveFileName(c,0,false)]);
    expect("second links exact first payload",c.segments[1].previous_checksum==UstsS2CheckpointChecksum(segment_text(c.segments[0])));
    string wire=segment_text(c.segments[0]);UstsS2ArchiveSegment decoded;
    for(int i=0;i<StringLen(wire);i++) {
        expect("every segment truncation refuses",!UstsS2DecodeArchiveSegment(wire.substr(0,i),decoded)&&!decoded.valid);
        string bad=wire;bad[i]=bad[i]=='X'?'Y':'X';expect("every segment byte corruption refuses",!UstsS2DecodeArchiveSegment(bad,decoded));
    }
    expect("canonical segment roundtrip",UstsS2DecodeArchiveSegment(wire,decoded)&&segment_text(decoded)==wire);
    auto fields=tokens(wire);
    for(int index : {3,4,5,6,7,8,9,10,11}) {
        for(const string invalid : {"00","-1","9223372036854775808"," 1","1.0"}) {
            auto f=fields;f[index]=invalid;expect("resealed noncanonical segment fields refuse",!UstsS2DecodeArchiveSegment(seal(f),decoded));
        }
    }
    for(auto pair : std::vector<std::pair<int,string>>{{0,"TFAS2"},{1,"../escape"},{2,"real"},{3,"0"},{4,"0"},{4,"5"},{5,"1"},{6,"0"},{7,"2"},{8,"0"},{9,"8"},{10,"2147483648"},{11,"11"}}) {
        auto f=fields;f[pair.first]=pair.second;expect("resealed semantically invalid segment refuses",!UstsS2DecodeArchiveSegment(seal(f),decoded));
    }
    wire=a.head.archive_text;UstsS2ArchiveCatalogue out;
    for(int i=0;i<StringLen(wire);i++) {
        expect("every catalogue truncation refuses",!UstsS2DecodeArchiveCatalogue(wire.substr(0,i),out)&&!out.valid);
        string bad=wire;bad[i]=bad[i]=='X'?'Y':'X';expect("every catalogue byte corruption refuses",!UstsS2DecodeArchiveCatalogue(bad,out));
    }
    string bad_checksum=wire.substr(0,wire.rfind('\n',wire.size()-2)+1);
    bad_checksum+=std::to_string(UstsS2CheckpointChecksum(bad_checksum)+1)+"\n";
    expect("numeric outer checksum mismatch alone refuses",!UstsS2DecodeArchiveCatalogue(bad_checksum,out));
    expect("catalogue canonical framing roundtrip",UstsS2DecodeArchiveCatalogue(wire,out)&&archive_text(out)==wire);
    expect("empty catalogue is explicit not missing",UstsS2DecodeArchiveCatalogue(archive_text(empty_archive()),out)&&out.count==0&&!UstsS2DecodeArchiveCatalogue("",out));
    expect("oversize and joined catalogue refuse",!UstsS2DecodeArchiveCatalogue(string(16385,'X'),out)&&!UstsS2DecodeArchiveCatalogue(wire+wire,out));
    expect("oversize and joined segments refuse",!UstsS2DecodeArchiveSegment(string(16385,'X'),decoded)&&!UstsS2DecodeArchiveSegment(segment_text(c.segments[0])+segment_text(c.segments[0]),decoded));
    for(int change=0;change<8;change++) {
        auto wrong=c;
        if(change==0)wrong.segments[1].previous_checksum++;
        if(change==1)std::swap(wrong.segments[0],wrong.segments[1]);
        if(change==2)wrong.segments[1].account_scope="other";
        if(change==3)wrong.environment="paper";
        if(change==4)wrong.segments[1].config_version++;
        if(change==5)wrong.segments[1].records[0].context=1;
        if(change==6)wrong.segments[1].records[0].event.observed_msc=1;
        if(change==7)wrong.segments[0].records[0].event.reason_code++;
        expect("resealed broken chain scope config boundary reorder refuses",!UstsS2DecodeArchiveCatalogue(raw_catalogue(wrong),out));
    }
    auto rewritten=c;rewritten.segments[0].records[0].event.reason_code++;
    rewritten.segments[1].previous_checksum=UstsS2CheckpointChecksum(segment_text(rewritten.segments[0]));
    expect("consistent local rechain is not history authority",UstsS2ArchiveCatalogueValid(rewritten)&&!UstsS2ArchiveMatchesHistory(rewritten,h));
    auto reduced=empty_archive();auto altered=c;altered.segments[0].records[0].event.reason_code++;
    expect("archive prefix cannot rewrite or regress",!UstsS2ArchiveExtends(c,reduced)&&!UstsS2ArchiveExtends(c,c)&&!UstsS2ArchiveExtends(c,altered));
    auto predecessor=c;predecessor.count=1;
    expect("prefix immutability applies across valid append",!UstsS2ArchiveExtends(predecessor,rewritten));
    auto bundle=backup(a);oldwrites=writes;auto before=a.head;
    expect("exact segment backup verified without state writes",o.VerifyBackup(a,bundle)&&writes==oldwrites);
    for(int damage=0;damage<6;damage++) {
        auto bad=bundle;
        if(damage==0)bad.archive_text=archive_text(empty_archive());
        if(damage==1)bad.segment_count--;
        if(damage==2)bad.segment_count=5;
        if(damage==3)bad.segments[0]+="X";
        if(damage==4)std::swap(bad.segments[0],bad.segments[1]);
        if(damage==5)bad.archive_text=archive_text(rewritten);
        expect("backup requires exact catalogue and every segment",!o.VerifyBackup(a,bad)&&!o.Faulted()&&UstsS2SameRecoveryRoot(before,a.head)&&writes==oldwrites);
    }
    oldwrites=writes;before=a.head;
    expect("incomplete next group refuses without reserve or eviction",o.ArchiveNextSegment(a)==USTS_S2_OWNER_REFUSED&&UstsS2SameRecoveryRoot(before,a.head)&&writes==oldwrites&&!o.MayDeleteHistory());
    // All ordinary acceptance paths must include the current archive, even with
    // healthy independent original events and an empty queue.
    for(int method=0;method<11;method++) {
        FixtureAuthority f;UstsS2RecoveryOwner n;archive_seed(f,n);n.ArchiveNextSegment(f);auto b=backup(f);
        UstsS2ArchiveCatalogue cat;UstsS2DecodeArchiveCatalogue(f.head.archive_text,cat);
        files.erase(UstsS2ArchiveFileName(cat,0,false));auto root=f.head;oldwrites=writes;int decision=99;long ack=99;
        if(method==0)expect("read includes archive",!n.Read(f,s)&&!s.valid);
        if(method==1)expect("management includes archive",n.Management(f,protection(),decision)==USTS_S2_OWNER_BLOCKED);
        if(method==2)expect("receipt includes archive",n.Receipt(f,"fixture-account","demo",4,3,1,decision)==USTS_S2_OWNER_BLOCKED);
        if(method==3)expect("simulated result includes archive",n.SimulatedOutcome(f,"fixture-account","demo",4,3,1,1,true,decision)==USTS_S2_OWNER_BLOCKED);
        if(method==4)expect("append includes archive",n.AppendEvent(f,3000,USTS_S2_EVENT_BOOT,0,-1,decision)==USTS_S2_OWNER_BLOCKED);
        if(method==5)expect("rebind includes archive",n.RebindAudit(f,3000)==USTS_S2_OWNER_BLOCKED);
        if(method==6)expect("empty drain includes archive",n.Drain(f,ack)==USTS_S2_OWNER_BLOCKED&&ack==0);
        if(method==7)expect("backup includes original archive",!n.VerifyBackup(f,b));
        ProofFixture proof;proof.bind(f.head);
        if(method==8)expect("checkpoint includes archive",n.AdvanceCheckpoint(f,proof)==USTS_S2_OWNER_BLOCKED);
        if(method==9)expect("Paper proposal includes archive",n.PaperEntry(f,proof,entry_fixture(),decision)==USTS_S2_OWNER_BLOCKED);
        if(method==10)expect("archive cannot bypass its lost predecessor",n.ArchiveNextSegment(f)==USTS_S2_OWNER_BLOCKED);
        expect("archive failure freezes without data or root advance",n.Faulted()&&UstsS2SameRecoveryRoot(root,f.head)&&writes==oldwrites&&n.MayManage(9)&&n.RequestMode(f,USTS_S2_LOCAL_OFF));
    }
    for(int damage=0;damage<12;damage++) {
        FixtureAuthority f;UstsS2RecoveryOwner n;archive_seed(f,n);n.ArchiveNextSegment(f);n.ArchiveNextSegment(f);n.Close(f);
        UstsS2ArchiveCatalogue cat;UstsS2DecodeArchiveCatalogue(f.head.archive_text,cat);
        if(damage==0)files.erase(UstsS2ArchiveFileName(cat,0,false));
        if(damage==1)files[UstsS2ArchiveFileName(cat,0,false)]+="X";
        if(damage==2)files[UstsS2ArchiveFileName(cat,0,true)]="partial";
        if(damage==3)files.erase(UstsS2ArchiveFileName(cat,-1,false));
        if(damage==4)files[UstsS2ArchiveFileName(cat,-1,false)]=archive_text(empty_archive());
        if(damage==5)files[UstsS2ArchiveFileName(cat,-1,true)]="partial";
        if(damage==6)files[UstsS2ArchiveFileName(cat,1,false)]=segment_text(cat.segments[0]);
        if(damage==7)files[UstsS2ArchiveFileName(cat,-1,false)]=archive_text(rewritten);
        if(damage==8)files.erase(UstsS2AuditFileName(cat.segments[0].records[0],false));
        if(damage==9)files.erase(UstsS2ArchiveFileName(empty_archive(),-1,false));
        if(damage==10){auto prefix=cat;prefix.count=1;files[UstsS2ArchiveFileName(prefix,-1,false)]+="X";}
        if(damage==11)files[UstsS2ArchiveFileName(empty_archive(),-1,true)]="ambiguous old catalogue";
        auto data=files;auto root=f.head;oldwrites=writes;UstsS2RecoveryOwner cold;
        expect("cold archive deletion rewrite partial old prefix refuses before recovery",cold.Open(f,"fixture-account","demo",4)==USTS_S2_OWNER_FAULT&&files==data&&writes==oldwrites&&UstsS2SameRecoveryRoot(root,f.head));
    }
    for(int failure=0;failure<14;failure++) {
        FixtureAuthority f;UstsS2RecoveryOwner n;archive_seed(f,n);auto data=files;auto root=f.head;oldwrites=writes;
        if(failure==0)f.fail_reserve=1;
        if(failure==1)f.fail_reserve=2;
        if(failure==2)faults.open_write=true;
        if(failure==3)faults.short_write=true;
        if(failure==4)faults.publish=true;
        if(failure==5)faults.publish_after=true;
        if(failure==6)f.fail_commit=1;
        if(failure==7)f.fail_commit=2;
        if(failure==8)f.fail_read_at=f.reads+2;
        if(failure==9)f.fail_read_at=f.reads+4;
        if(failure==10)faults.flush=true;
        if(failure==11)faults.write_error=true;
        if(failure==12)faults.open_write_error=true;
        if(failure==13)faults.race_destination=true;
        expect("archive ambiguity returns no success and freezes",n.ArchiveNextSegment(f)==USTS_S2_OWNER_FAULT&&n.Faulted()&&n.MayManage(0));
        if(failure<2||failure==8)expect("archive reserve verified before files",files==data&&writes==oldwrites);
        else expect("archive spends candidate before file writes",n.AttemptedGeneration()==root.generation_floor+1&&f.writes_at_reserve==oldwrites);
        expect("faulted archive never automatically retries",n.ArchiveNextSegment(f)==USTS_S2_OWNER_BLOCKED);
    }
    {
        FixtureAuthority f;UstsS2RecoveryOwner n;archive_seed(f,n);f.fail_commit=1;n.ArchiveNextSegment(f);
        auto pending=f.head;expect("published archive pending is a valid exact root",pending.pending&&pending.archive_floor==2&&UstsS2RecoveryRootValid(pending));
        for(int bad=0;bad<6;bad++) {
            auto r=pending;
            if(bad==0)r.archive_floor--;
            if(bad==1)r.reserved_archive=r.archive_text;
            if(bad==2)r.operation=USTS_S2_ROOT_CHANGE;
            if(bad==3){UstsS2LifecycleSnapshot snap;UstsS2DecodeLifecycleSnapshot(r.reserved_snapshot,snap);snap.state.recovery.retained.peak_cents++;UstsS2EncodeLifecycleSnapshot(snap,r.reserved_snapshot);}
            if(bad==4)r.archive_text="";
            if(bad==5)r.reserved_archive=archive_text(rewritten);
            expect("independent root rejects archive floor operation payload ambiguity",!UstsS2RecoveryRootValid(r));
        }
        n.Close(f);f.fail_commit=0;UstsS2RecoveryOwner recovery;oldwrites=writes;
        expect("fully published archive explicit seal only",recovery.RecoverPublished(f,"fixture-account","demo",4)==USTS_S2_OWNER_SEALED_ONLY&&!recovery.Read(f,s)&&writes==oldwrites&&!f.head.pending&&f.head.archive_floor==2);
    }
    {
        FixtureAuthority f;UstsS2RecoveryOwner n;archive_seed(f,n,64);
        for(int i=0;i<4;i++)expect("all four segments retain exact sixty-four prefix",n.ArchiveNextSegment(f)==USTS_S2_OWNER_COMMITTED&&f.head.archive_floor==i+2);
        auto root=f.head;auto data=files;oldwrites=writes;
        expect("fifth segment cannot reset or evict",n.ArchiveNextSegment(f)==USTS_S2_OWNER_REFUSED&&UstsS2SameRecoveryRoot(root,f.head)&&files==data&&writes==oldwrites&&!n.MayDeleteHistory());
        expect("archive materialisation does not reset active capacity",n.RebindAudit(f,3000)==USTS_S2_OWNER_COMMITTED);
        long ack=99;expect("sixty-fifth ack remains blocked without eviction",n.Drain(f,ack)==USTS_S2_OWNER_FAULT&&ack==0&&n.Faulted()&&n.MayManage(9));
    }
    {
        FixtureAuthority f;UstsS2RecoveryOwner n;archive_seed(f,n,15);auto root=f.head;oldwrites=writes;
        expect("partial segment never sealed",n.ArchiveNextSegment(f)==USTS_S2_OWNER_REFUSED&&writes==oldwrites&&UstsS2SameRecoveryRoot(root,f.head));
        n.Close(f);files.erase(UstsS2ArchiveFileName(empty_archive(),-1,false));UstsS2RecoveryOwner cold;
        expect("missing explicit genesis catalogue is not empty fallback",cold.Open(f,"fixture-account","demo",4)==USTS_S2_OWNER_FAULT&&writes==oldwrites);
    }
    for(int occupied=0;occupied<4;occupied++) {
        FixtureAuthority f;UstsS2RecoveryOwner n;archive_seed(f,n);UstsS2AuditHistory history;
        UstsS2DecodeAuditHistory(f.head.history_text,history);auto cat=empty_archive();cat.count=1;
        auto &seg=cat.segments[0];seg.valid=true;seg.account_scope=cat.account_scope;seg.environment=cat.environment;
        seg.config_version=cat.config_version;seg.ordinal=1;
        for(int i=0;i<16;i++)seg.records[i]=history.records[i];
        string name=UstsS2ArchiveFileName(cat,occupied<2?0:-1,occupied%2==0);files[name]="independent-occupied-object";
        expect("occupied archive candidate never overwrites or repairs",n.ArchiveNextSegment(f)==USTS_S2_OWNER_FAULT&&n.Faulted()&&files[name]=="independent-occupied-object");
    }
    {
        FixtureAuthority f;UstsS2RecoveryOwner n;archive_seed(f,n);auto candidate=c;candidate.count=1;
        faults.flush=true;long verified=99;
        expect("archive adapter alone must reject uncertain flush",UstsS2SaveArchiveCatalogue(candidate,empty_archive(),1,verified)!=USTS_S2_STORE_READBACK_OK&&verified==0);
    }
    expect("archive suite closes all handles",handles.empty());
    Print("ARCHIVE_SEGMENTS ",checked," checked; ",failed," failed");return failed?1:0;
}
