void proof_seed(FixtureAuthority &a,UstsS2RecoveryOwner &o,ProofFixture &p,int variant=0) {
    reset_fs();a=FixtureAuthority();auto s=healthy_fixture();auto h=empty_history();
    if(variant==1)s.state.storage_fault=true;
    if(variant==2)UstsS2BeginStorageProof(s.state,8);
    if(variant==3)s.state.lifecycle_fault=true;
    if(variant==4)s.state.recovery.retained.target_latched=true;
    if(variant==5)s.state.recovery.retained.drawdown_latched=true;
    if(variant==6)s.state.events.audit_fault=true;
    a.head=fixture_root(s,h);
    files[UstsS2SnapshotFileName(s,false)]=encode(s);files[UstsS2AuditHistoryFileName(h,false)]=history_text(h);
    auto catalogue=empty_archive();files[UstsS2ArchiveFileName(catalogue,-1,false)]=archive_text(catalogue);
    if(o.Open(a,"fixture-account","demo",4)!=USTS_S2_OWNER_COMMITTED) {
        Print("FAILED proof fixture setup");std::exit(1);
    }
    if(variant==3||variant==6||variant==7){p.bind(a.head);return;}
    if(o.RebindAudit(a,2000)!=USTS_S2_OWNER_COMMITTED){Print("FAILED proof rebind");std::exit(1);}
    long ack=0;if(o.Drain(a,ack)!=USTS_S2_OWNER_COMMITTED||ack!=1){Print("FAILED proof fixture drain");std::exit(1);}
    p.bind(a.head);
}
bool request(FixtureAuthority &a,UstsS2RecoveryOwner &o,int index=0) {
    return o.RequestMode(a,USTS_S2_LOCAL_PAPER)&&o.SelectInstrument(a,index);
}
class ChangingProof : public ProofFixture {
    FixtureAuthority &target;
    bool history_loss;
public:
    ChangingProof(FixtureAuthority &t,bool loss):target(t),history_loss(loss) {}
    virtual bool Observe(const UstsS2RecoveryRoot &root,UstsS2LifecycleEvidence &e) {
        bool result=ProofFixture::Observe(root,e);
        if(calls==2) {
            if(history_loss) {UstsS2AuditHistory h;UstsS2DecodeAuditHistory(target.head.history_text,h);files.erase(UstsS2AuditFileName(h.records[0],false));}
            else target.head.revision++;
        }
        return result;
    }
};
int main() {
    FixtureAuthority a;UstsS2RecoveryOwner o;ProofFixture proof;proof_seed(a,o,proof);
    UstsS2LifecycleSnapshot s;int gate=99,decision=99;
    expect("proof source defaults to refusal",o.RequestedMode()==USTS_S2_LOCAL_OFF&&o.SelectedInstrument()==-1);
    expect("On and Auto never authorise",!o.RequestMode(a,USTS_S2_LOCAL_ON)&&!o.RequestMode(a,USTS_S2_LOCAL_AUTO)&&!o.RequestMode(a,999));
    expect("Paper explicit request and one selection",request(a,o)&&o.RequestedMode()==USTS_S2_LOCAL_PAPER&&o.SelectedInstrument()==0);
    int oldwrites=writes;auto oldroot=a.head;
    expect("root-bound complete proof yields no-send readiness",o.PaperReadiness(a,proof,gate)&&gate==USTS_S2_LOCAL_PAPER_CANDIDATE&&writes==oldwrites&&UstsS2SameRecoveryRoot(oldroot,a.head)&&proof.calls==2);
    expect("diagnostic never publishes ephemeral authority",o.Read(a,s)&&UstsS2OwnedStateNonAuthorising(s.state)&&!s.state.recovery.checkpoint_ok&&!s.state.recovery.connected&&s.state.instruments.active_index==-1);
    auto entry=entry_fixture();
    expect("entry proposal commits before result",o.PaperEntry(a,proof,entry,decision)==USTS_S2_OWNER_COMMITTED&&decision==USTS_S2_LOCAL_PAPER_CANDIDATE&&a.head.id_floor==1&&a.head.generation_floor==7&&o.RequestedMode()==USTS_S2_LOCAL_OFF&&o.SelectedInstrument()==-1);
    expect("durable proposal and evidence receipt share safe snapshot",o.Read(a,s)&&UstsS2OwnedStateNonAuthorising(s.state)&&s.state.intents.count==1&&UstsS2UnresolvedIntents(s.state.intents)==1&&s.state.events.count==1&&s.state.events.events[s.state.events.head].reason_code==19&&s.state.events.events[s.state.events.head].kind==USTS_S2_EVENT_RECONCILIATION);
    expect("no implicit second entry",o.PaperEntry(a,proof,entry,decision)==USTS_S2_OWNER_REFUSED&&decision!=USTS_S2_LOCAL_PAPER_CANDIDATE);
    expect("management eligibility independent of selected entry",o.MayManage(0)&&o.MayManage(9)&&!o.MayManage(10));
    expect("fresh request cannot reuse old-root evidence",request(a,o)&&!o.PaperReadiness(a,proof,gate)&&o.RequestedMode()==USTS_S2_LOCAL_OFF);
    proof.bind(a.head);request(a,o);
    expect("actual unresolved intent blocks even complete observations",!o.PaperReadiness(a,proof,gate));
    proof.bind(a.head);proof.evidence.unresolved=0;request(a,o);
    expect("lying count cannot hide retained unresolved row",!o.PaperReadiness(a,proof,gate));
    long ack=99;o.Drain(a,ack);o.SimulatedOutcome(a,"fixture-account","demo",4,3,1,1,true,decision);
    proof.bind(a.head);request(a,o);
    expect("drained simulated reconciliation permits new explicit readiness",o.PaperReadiness(a,proof,gate));
    auto next=entry;next.request_id=2;
    expect("same ID cannot be reused",o.PaperEntry(a,proof,entry,decision)==USTS_S2_OWNER_REFUSED&&o.RequestedMode()==USTS_S2_LOCAL_OFF);
    proof.bind(a.head);request(a,o);
    expect("second entry only after explicit request and fresh proof",o.PaperEntry(a,proof,next,decision)==USTS_S2_OWNER_COMMITTED&&a.head.id_floor==2);
    // Every supplied fact is either exact-root-bound or a conservative native gate.
    for(int damage=0;damage<27;damage++) {
        FixtureAuthority f;UstsS2RecoveryOwner n;ProofFixture p;proof_seed(f,n,p);request(f,n);auto root=f.head;auto data=files;
        auto &e=p.evidence;
        if(damage==0)e.valid=false;
        if(damage==1)e.root.revision--;
        if(damage==2)e.root.context_floor--;
        if(damage==3)e.root.config_version++;
        if(damage==4)e.root.account_scope="other";
        if(damage==5)e.source_revision=0;
        if(damage==6)e.source_revision=2147483648L;
        if(damage==7)e.observed_msc=0;
        if(damage==8)e.connected=false;
        if(damage==9)e.whole_account=false;
        if(damage==10)e.coverage=false;
        if(damage==11)e.unresolved=-1;
        if(damage==12)e.unprotected=-1;
        if(damage==13)e.unprotected=1;
        if(damage==14)e.unresolved=1;
        if(damage==15)e.symbols[0]="";
        if(damage==16)e.symbols[9]=e.symbols[0];
        if(damage==17)e.symbols[0]=string(32,'X');
        if(damage==18)e.checkpoint_text+="\n";
        if(damage==19){UstsS2Checkpoint c;UstsS2DecodeCheckpoint(e.checkpoint_text,c);c.generation++;UstsS2EncodeCheckpoint(c,e.checkpoint_text);}
        if(damage==20){UstsS2Checkpoint c;UstsS2DecodeCheckpoint(e.checkpoint_text,c);c.peak_cents++;UstsS2EncodeCheckpoint(c,e.checkpoint_text);}
        if(damage==21)p.fail_at=1;
        if(damage==22)p.fail_at=2;
        if(damage==23)p.change_at=2;
        if(damage==24)e.root.history_text="";
        if(damage==25)e.root.environment="paper";
        if(damage==26)e.observed_msc=1999;
        gate=99;
        expect("bad incomplete stale changed evidence refuses readiness",!n.PaperReadiness(f,p,gate)&&gate!=USTS_S2_LOCAL_PAPER_CANDIDATE&&n.RequestedMode()==USTS_S2_LOCAL_OFF&&n.SelectedInstrument()==-1);
        expect("proof refusal changes no retained state",UstsS2SameRecoveryRoot(root,f.head)&&files==data&&!n.Faulted()&&n.MayManage(9));
        p.bind(f.head);
        expect("reconnect or corrected evidence never restores request",!n.PaperReadiness(f,p,gate)&&n.RequestedMode()==USTS_S2_LOCAL_OFF);
    }
    for(int index=0;index<10;index++) {
        FixtureAuthority f;UstsS2RecoveryOwner n;ProofFixture p;proof_seed(f,n,p);request(f,n,index);auto proposal=entry_fixture();proposal.instrument_index=index;
        expect("all ten individually selected no-send entries",n.PaperEntry(f,p,proposal,decision)==USTS_S2_OWNER_COMMITTED&&decision==USTS_S2_LOCAL_PAPER_CANDIDATE&&n.MayManage((index+1)%10));
    }
    for(int fault=0;fault<6;fault++) {
        FixtureAuthority f;UstsS2RecoveryOwner n;ProofFixture p;proof_seed(f,n,p);request(f,n);auto before=f.head;decision=99;
        if(fault==0)f.fail_reserve=1;
        if(fault==1)f.fail_reserve=2;
        if(fault==2)faults.publish_after=true;
        if(fault==3)f.fail_commit=1;
        if(fault==4)f.fail_commit=2;
        if(fault==5)f.fail_read_at=f.reads+5;
        expect("uncertain Paper proposal never emits accepted result",n.PaperEntry(f,p,entry_fixture(),decision)!=USTS_S2_OWNER_COMMITTED&&decision!=USTS_S2_LOCAL_PAPER_CANDIDATE&&n.RequestedMode()==USTS_S2_LOCAL_OFF&&n.Faulted());
        expect("Off cancellation works despite failed persistence",n.RequestMode(f,USTS_S2_LOCAL_OFF)&&n.MayManage(0));
        expect("faulted instance cannot retry entry",n.PaperEntry(f,p,entry_fixture(),decision)==USTS_S2_OWNER_BLOCKED);
    }
    // Same-day checkpoint updates preserve unresolved/unprotected facts and latches.
    for(int damage=0;damage<14;damage++) {
        FixtureAuthority f;UstsS2RecoveryOwner n;ProofFixture p;proof_seed(f,n,p);request(f,n);auto before=f.head;auto data=files;
        UstsS2Checkpoint c;UstsS2DecodeCheckpoint(p.evidence.checkpoint_text,c);c.generation++;c.peak_cents+=100;
        if(damage==0)c.generation--;
        if(damage==1)c.server_day++;
        if(damage==2)c.day_start_cents++;
        if(damage==3)c.peak_cents=10000;
        if(damage==4)c.account_scope="other";
        if(damage==5)c.environment="paper";
        if(damage==6)p.evidence.connected=false;
        if(damage==7)p.evidence.root.revision--;
        if(damage==8)p.fail_at=2;
        if(damage==9)p.change_at=2;
        if(damage==10)c.generation=2147483648L;
        if(damage==11)p.evidence.whole_account=false;
        if(damage==12)p.evidence.coverage=false;
        if(damage==13)p.evidence.observed_msc=1999;
        UstsS2EncodeCheckpoint(c,p.evidence.checkpoint_text);
        expect("checkpoint mismatch ambiguity rollback day rebase refuse",n.AdvanceCheckpoint(f,p)==USTS_S2_OWNER_REFUSED&&UstsS2SameRecoveryRoot(before,f.head)&&files==data&&n.RequestedMode()==USTS_S2_LOCAL_OFF);
    }
    {
        FixtureAuthority f;UstsS2RecoveryOwner n;ProofFixture p;proof_seed(f,n,p);
        n.Management(f,protection(),decision);p.bind(f.head);p.evidence.unprotected=2;
        UstsS2Checkpoint c;UstsS2DecodeCheckpoint(p.evidence.checkpoint_text,c);c.generation++;c.peak_cents=16000;c.target_latched=true;c.drawdown_latched=true;
        UstsS2EncodeCheckpoint(c,p.evidence.checkpoint_text);
        expect("checkpoint advances even with known unsafe outstanding exposure",n.AdvanceCheckpoint(f,p)==USTS_S2_OWNER_COMMITTED&&f.head.checkpoint_floor==8&&n.Read(f,s)&&s.state.recovery.retained.peak_cents==16000&&s.state.recovery.retained.target_latched&&s.state.recovery.retained.drawdown_latched&&UstsS2UnresolvedIntents(s.state.intents)==1&&UstsS2OwnedStateNonAuthorising(s.state));
        for(int clear=0;clear<2;clear++) {
            p.bind(f.head);c=s.state.recovery.retained;c.generation++;
            if(clear==0)c.target_latched=false;else c.drawdown_latched=false;
            UstsS2EncodeCheckpoint(c,p.evidence.checkpoint_text);auto before=f.head;
            expect("checkpoint cannot clear either sticky daily latch",n.AdvanceCheckpoint(f,p)==USTS_S2_OWNER_REFUSED&&UstsS2SameRecoveryRoot(before,f.head));
        }
    }
    {
        FixtureAuthority f;UstsS2RecoveryOwner n;ProofFixture p;proof_seed(f,n,p);request(f,n);UstsS2AuditHistory h;UstsS2DecodeAuditHistory(f.head.history_text,h);
        files.erase(UstsS2AuditFileName(h.records[0],false));auto before=f.head;oldwrites=writes;
        expect("proof readiness cannot bypass deleted empty-queue history",!n.PaperReadiness(f,p,gate)&&n.Faulted()&&writes==oldwrites&&UstsS2SameRecoveryRoot(before,f.head));
        expect("local Off independent of root failure",n.RequestMode(f,USTS_S2_LOCAL_OFF)&&n.RequestedMode()==USTS_S2_LOCAL_OFF);
    }
    {
        FixtureAuthority f;UstsS2RecoveryOwner n;ProofFixture p;proof_seed(f,n,p);request(f,n);
        expect("selection can switch but remains single",n.SelectInstrument(f,9)&&n.SelectedInstrument()==9&&n.MayManage(0));
        expect("unselected proposal refused without commit",n.PaperEntry(f,p,entry_fixture(),decision)==USTS_S2_OWNER_REFUSED&&n.RequestedMode()==USTS_S2_LOCAL_OFF);
        request(f,n);auto mismatched=entry_fixture();mismatched.observed_msc++;
        expect("proposal observation bound to exact proof",n.PaperEntry(f,p,mismatched,decision)==USTS_S2_OWNER_REFUSED&&decision!=USTS_S2_LOCAL_PAPER_CANDIDATE);
        request(f,n);expect("explicit local Off always revokes selection",n.RequestMode(f,USTS_S2_LOCAL_OFF)&&n.SelectedInstrument()==-1);
        expect("bad selection revokes request",request(f,n)&&!n.SelectInstrument(f,10)&&n.RequestedMode()==USTS_S2_LOCAL_OFF);
        UstsS2LifecycleEvidenceSource absent;request(f,n);expect("default absent proof source refuses",!n.PaperReadiness(f,absent,gate)&&n.RequestedMode()==USTS_S2_LOCAL_OFF);
    }
    for(int variant=1;variant<=7;variant++) {
        FixtureAuthority f;UstsS2RecoveryOwner n;ProofFixture p;proof_seed(f,n,p,variant);request(f,n);
        auto root=f.head;auto data=files;
        expect("retained storage lifecycle audit daily facts still block proof",!n.PaperReadiness(f,p,gate)&&gate!=USTS_S2_LOCAL_PAPER_CANDIDATE&&n.RequestedMode()==USTS_S2_LOCAL_OFF&&UstsS2SameRecoveryRoot(root,f.head)&&files==data&&n.MayManage(9));
    }
    for(int field=0;field<6;field++) {
        FixtureAuthority f;UstsS2RecoveryOwner n;ProofFixture p;proof_seed(f,n,p);request(f,n);
        auto proposal=entry_fixture();auto before=f.head;auto data=files;
        if(field==0)proposal.context--;
        if(field==1)proposal.config_version++;
        if(field==2)proposal.account_scope="other";
        if(field==3)proposal.environment="paper";
        if(field==4)proposal.kind=USTS_S2_INTENT_PROTECT;
        if(field==5)proposal.reference_id=999;
        expect("proposal must match context scope kind configuration",n.PaperEntry(f,p,proposal,decision)==USTS_S2_OWNER_REFUSED&&decision!=USTS_S2_LOCAL_PAPER_CANDIDATE&&n.RequestedMode()==USTS_S2_LOCAL_OFF&&UstsS2SameRecoveryRoot(before,f.head)&&files==data);
    }
    {
        FixtureAuthority f;UstsS2RecoveryOwner n;ProofFixture p;proof_seed(f,n,p);request(f,n);auto before=f.head;
        expect("identical checkpoint is not an advance",n.AdvanceCheckpoint(f,p)==USTS_S2_OWNER_REFUSED&&UstsS2SameRecoveryRoot(before,f.head));
    }
    {
        FixtureAuthority f;UstsS2RecoveryOwner n;ProofFixture p;proof_seed(f,n,p,1);
        UstsS2Checkpoint c;UstsS2DecodeCheckpoint(p.evidence.checkpoint_text,c);c.generation++;c.peak_cents++;
        UstsS2EncodeCheckpoint(c,p.evidence.checkpoint_text);
        expect("checkpoint cannot heal persistent storage fault",n.AdvanceCheckpoint(f,p)==USTS_S2_OWNER_COMMITTED&&n.Read(f,s)&&s.state.storage_fault&&f.head.checkpoint_floor==8);
        p.bind(f.head);request(f,n);expect("updated faulted checkpoint still cannot grant readiness",!n.PaperReadiness(f,p,gate));
    }
    for(int changed=0;changed<2;changed++) {
        FixtureAuthority f;UstsS2RecoveryOwner n;ProofFixture initial;proof_seed(f,n,initial);ChangingProof p(f,changed!=0);p.bind(f.head);request(f,n);oldwrites=writes;
        expect("second proof read cannot hide concurrent root or history change",!n.PaperReadiness(f,p,gate)&&n.Faulted()&&n.RequestedMode()==USTS_S2_LOCAL_OFF&&writes==oldwrites);
        int calls=f.calls,io=file_calls;
        expect("Off cancellation needs no authority or data IO",n.RequestMode(f,USTS_S2_LOCAL_OFF)&&f.calls==calls&&file_calls==io&&n.MayManage(9));
    }
    {
        FixtureAuthority f;UstsS2RecoveryOwner n;ProofFixture p;proof_seed(f,n,p);request(f,n);long ack=99;
        expect("empty drain revokes Paper request",n.Drain(f,ack)==USTS_S2_OWNER_EMPTY&&n.RequestedMode()==USTS_S2_LOCAL_OFF&&n.SelectedInstrument()==-1);
        request(f,n);expect("refused stale rebind also revokes local intent",n.RebindAudit(f,3000)==USTS_S2_OWNER_REFUSED&&n.RequestedMode()==USTS_S2_LOCAL_OFF);
        request(f,n);n.Close(f);expect("close does not retain local request or selection",n.RequestedMode()==USTS_S2_LOCAL_OFF&&n.SelectedInstrument()==-1);
    }
    expect("proof suite closes all adapter handles",handles.empty());
    Print("PROOF_LIFECYCLE ",checked," checked; ",failed," failed");return failed?1:0;
}
