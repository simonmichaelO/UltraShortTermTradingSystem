// Test-only in-memory independent authority. Never shipped as a platform root.
class FixtureAuthority : public UstsS2RecoveryAuthority {
public:
    UstsS2RecoveryRoot head;
    bool held=false;
    int calls=0,reads=0,reserves=0,commits=0,fail_read_at=0;
    int fail_reserve=0,fail_commit=0;
    bool fail_acquire=false,fail_release=false,changed_receipt=false;
    int writes_at_reserve=-1;
    FixtureAuthority() { UstsS2InitRecoveryRoot(head); }
    virtual bool Acquire(const string scope,const string environment,const long config,string &lease,UstsS2RecoveryRoot &out) {
        calls++;lease="";UstsS2InitRecoveryRoot(out);
        if(held||fail_acquire||head.account_scope!=scope||head.environment!=environment||head.config_version!=config)return false;
        held=true;lease="fixture-lease";out=head;return true;
    }
    virtual bool Read(const string lease,UstsS2RecoveryRoot &out) {
        calls++;reads++;UstsS2InitRecoveryRoot(out);
        if(!held||lease!="fixture-lease"||reads==fail_read_at)return false;
        out=head;if(changed_receipt&&head.pending)out.id_floor++;return true;
    }
    virtual bool Reserve(const string lease,const UstsS2RecoveryRoot &expected,const UstsS2RecoveryRoot &reserved) {
        calls++;reserves++;writes_at_reserve=writes;
        if(!held||lease!="fixture-lease"||!UstsS2SameRecoveryRoot(head,expected)||!UstsS2RecoveryRootValid(reserved)||fail_reserve==1)return false;
        head=reserved;return fail_reserve!=2;
    }
    virtual bool Commit(const string lease,const UstsS2RecoveryRoot &reserved,const UstsS2RecoveryRoot &closed) {
        calls++;commits++;
        if(!held||lease!="fixture-lease"||!UstsS2SameRecoveryRoot(head,reserved)||!UstsS2RecoveryRootValid(closed)||fail_commit==1)return false;
        head=closed;return fail_commit!=2;
    }
    virtual bool Release(const string lease) {calls++;if(!held||lease!="fixture-lease"||fail_release)return false;held=false;return true;}
};
UstsS2RecoveryRoot fixture_root(const UstsS2LifecycleSnapshot &s,const UstsS2AuditHistory &h) {
    UstsS2RecoveryRoot r;UstsS2InitRecoveryRoot(r);r.valid=true;r.revision=1;
    r.account_scope="fixture-account";r.environment="demo";r.config_version=4;
    UstsS2EncodeLifecycleSnapshot(s,r.snapshot_text);UstsS2EncodeAuditHistory(h,r.history_text);
    r.generation_floor=s.generation;r.context_floor=s.state.recovery.context;
    r.id_floor=s.state.intents.last_request_id;r.checkpoint_floor=s.state.recovery.minimum_generation;r.archive_text=archive_text(empty_archive());r.archive_floor=1;return r;
}
void prepare(FixtureAuthority &a) {
    reset_fs();a=FixtureAuthority();auto s=genesis_fixture();auto h=empty_history();a.head=fixture_root(s,h);
    files[UstsS2SnapshotFileName(s,false)]=encode(s);files[UstsS2AuditHistoryFileName(h,false)]=history_text(h);
    auto c=empty_archive();files[UstsS2ArchiveFileName(c,-1,false)]=archive_text(c);
    if(!UstsS2RecoveryRootValid(a.head))throw std::runtime_error("Fixture root invalid");
}
void opened(FixtureAuthority &a,UstsS2RecoveryOwner &o) {
    prepare(a);if(o.Open(a,"fixture-account","demo",4)!=USTS_S2_OWNER_COMMITTED){Print("FAILED integrated open must commit");std::exit(1);}
}
UstsS2IntentProposal protection(long context=3,long id=4) {
    UstsS2IntentProposal p;p.account_scope="fixture-account";p.environment="demo";p.config_version=4;
    p.context=context;p.request_id=id;p.observed_msc=2000;p.instrument_index=0;p.kind=USTS_S2_INTENT_PROTECT;p.reference_id=999;return p;
}
UstsS2RecoveryBundle backup(const FixtureAuthority &a) {
    UstsS2RecoveryBundle b;b.snapshot_text=a.head.snapshot_text;b.history_text=a.head.history_text;
    b.archive_text=a.head.archive_text;UstsS2ArchiveCatalogue c;UstsS2DecodeArchiveCatalogue(b.archive_text,c);b.segment_count=c.count;
    for(int i=0;i<c.count;i++)UstsS2EncodeArchiveSegment(c.segments[i],b.segments[i]);
    UstsS2AuditHistory h;UstsS2DecodeAuditHistory(b.history_text,h);b.count=h.count;
    for(int i=0;i<h.count;i++)UstsS2EncodeAuditRecord(h.records[i],b.records[i]);
    return b;
}
