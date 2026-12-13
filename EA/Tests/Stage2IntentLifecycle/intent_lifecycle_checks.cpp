// Exact native helpers are inlined before these test-only C++ fixtures.
int checked=0, failed=0;
void expect(const string &name, bool ok) {
    checked++; if(!ok) {failed++; Print("FAILED ", name);}
}
UstsS2IntentProposal proposal(long id=1,int kind=USTS_S2_INTENT_ENTRY,int index=0,long reference=0,long context=2) {
    UstsS2IntentProposal p;
    p.account_scope="fixture-account";p.environment="demo";p.context=context;p.config_version=4;
    p.request_id=id;p.observed_msc=1000+id;p.kind=kind;p.instrument_index=index;p.reference_id=reference;
    return p;
}
void fresh(UstsS2IntentLedger &l,long floor=0) { UstsS2InitIntents(l,"fixture-account","demo",2,4,floor); }
int reconcile(UstsS2IntentLedger &l,long id,int outcome=1,bool proof=true,long context=2) {
    return UstsS2ReconcileSimulatedIntent(l,"fixture-account","demo",4,context,id,outcome,proof);
}
UstsS2Checkpoint checkpoint() {
    UstsS2Checkpoint c; UstsS2InitCheckpoint(c);
    c.account_scope="fixture-account";c.environment="demo";c.generation=7;c.server_day=100;
    c.day_start_cents=10000;c.peak_cents=15000;return c;
}
void prepared(UstsS2FoundationLifecycle &s) {
    UstsS2InitLifecycle(s,"fixture-account","demo",2,4,7,0);
    auto c=checkpoint();UstsS2RestoreCheckpoint(s.recovery,c,true);
    UstsS2RecoveryConnection(s.recovery,true);
    UstsS2ReconcileRecovery(s.recovery,"fixture-account","demo",2,7,100,true,true,0,0);
    UstsS2RecordMapping(s.instruments,0,"EURUSD.fixture");UstsS2SelectActive(s.instruments,0);
    UstsS2BeginStorageProof(s,7);
    UstsS2FinishStorageProof(s,"fixture-account","demo",4,2,1,7,true);
    UstsS2SetLocalMode(s,USTS_S2_LOCAL_PAPER);
}
int main() {
    UstsS2IntentLedger l; UstsS2FoundationLifecycle s;
    expect("real ledger refused",!UstsS2InitIntents(l,"a","real",2,4,0));
    expect("negative floor refused",!UstsS2InitIntents(l,"a","demo",2,4,-1));
    fresh(l);
    expect("record entry",UstsS2RecordIntent(l,proposal())==USTS_S2_INTENT_OK);
    expect("record is unresolved",UstsS2UnresolvedIntents(l)==1);
    expect("receipt not fill",UstsS2IntentReceipt(l,"fixture-account","demo",4,2,1)==USTS_S2_INTENT_OK && UstsS2UnresolvedIntents(l)==1);
    expect("duplicate receipt remains unresolved",UstsS2IntentReceipt(l,"fixture-account","demo",4,2,1)==USTS_S2_INTENT_OK && UstsS2UnresolvedIntents(l)==1);
    expect("duplicate ID refused",UstsS2RecordIntent(l,proposal())==USTS_S2_INTENT_STALE && l.count==1 && l.last_request_id==1);
    expect("wrong receipt account",UstsS2IntentReceipt(l,"other","demo",4,2,1)==USTS_S2_INTENT_SCOPE);
    expect("wrong receipt environment",UstsS2IntentReceipt(l,"fixture-account","paper",4,2,1)==USTS_S2_INTENT_SCOPE);
    expect("wrong receipt config",UstsS2IntentReceipt(l,"fixture-account","demo",5,2,1)==USTS_S2_INTENT_SCOPE);
    expect("unknown receipt",UstsS2IntentReceipt(l,"fixture-account","demo",4,2,99)==USTS_S2_INTENT_UNKNOWN);
    expect("cancel references existing entry",UstsS2RecordIntent(l,proposal(2,USTS_S2_INTENT_CANCEL,0,1))==USTS_S2_INTENT_OK);
    expect("cancel does not resolve its parent",UstsS2UnresolvedIntents(l)==2);
    expect("unverified reconcile unresolved",reconcile(l,1,1,false)==USTS_S2_INTENT_UNVERIFIED && UstsS2UnresolvedIntents(l)==2);
    expect("only simulated outcomes",reconcile(l,1,3)==USTS_S2_INTENT_UNVERIFIED);
    expect("reconcile simulated entry",reconcile(l,1)==USTS_S2_INTENT_OK && UstsS2UnresolvedIntents(l)==1);
    expect("repeat reconcile idempotent",reconcile(l,1)==USTS_S2_INTENT_OK && UstsS2UnresolvedIntents(l)==1);
    expect("receipt cannot undo final state",UstsS2IntentReceipt(l,"fixture-account","demo",4,2,1)==USTS_S2_INTENT_OK && l.rows[0].state==USTS_S2_INTENT_SIM_RECONCILED);
    expect("conflicting outcome reopens unresolved",reconcile(l,1,2)==USTS_S2_INTENT_CONFLICT && UstsS2UnresolvedIntents(l)==2 && l.rows[0].simulated_outcome==1);
    expect("explicit reverified original outcome",reconcile(l,1,1)==USTS_S2_INTENT_OK);
    expect("sim discard cancellation only",reconcile(l,2,2)==USTS_S2_INTENT_OK && UstsS2UnresolvedIntents(l)==0);
    expect("restart retains resolved rows",UstsS2RestartIntents(l,3) && l.count==2 && l.last_request_id==2);
    expect("old context reconciliation refused",reconcile(l,1,1,true,2)==USTS_S2_INTENT_STALE);
    expect("fresh context reverify permitted",reconcile(l,1,1,true,3)==USTS_S2_INTENT_OK);
    fresh(l);UstsS2RecordIntent(l,proposal());
    expect("restart retains outstanding request",UstsS2RestartIntents(l,3) && UstsS2UnresolvedIntents(l)==1 && l.rows[0].proposal.context==2 && l.last_request_id==1);
    expect("restart labels unresolved",l.rows[0].state==USTS_S2_INTENT_UNRESOLVED);
    auto after=proposal(2,USTS_S2_INTENT_PROTECT,0,999,3);
    expect("new-context management record",UstsS2RecordIntent(l,after)==USTS_S2_INTENT_OK);
    for(int which=0;which<16;which++) {
        fresh(l);auto p=proposal();
        int wanted=USTS_S2_INTENT_INVALID;
        if(which==0) p.request_id=0;
        if(which==1) p.request_id=2147483648L;
        if(which==2) p.observed_msc=0;
        if(which==3) p.kind=0;
        if(which==4) p.kind=5;
        if(which==5) p.instrument_index=-1;
        if(which==6) p.instrument_index=10;
        if(which==7) p.reference_id=1;
        if(which==8) {p.account_scope="other";wanted=USTS_S2_INTENT_SCOPE;}
        if(which==9) {p.environment="paper";wanted=USTS_S2_INTENT_SCOPE;}
        if(which==10) {p.config_version=3;wanted=USTS_S2_INTENT_SCOPE;}
        if(which==11) {p.context=1;wanted=USTS_S2_INTENT_STALE;}
        if(which==12) {p.kind=USTS_S2_INTENT_PROTECT;p.reference_id=0;}
        if(which==13) {p.kind=USTS_S2_INTENT_CLOSE;p.reference_id=-1;}
        if(which==14) {p.kind=USTS_S2_INTENT_CANCEL;p.reference_id=9;wanted=USTS_S2_INTENT_UNKNOWN;}
        if(which==15) {l.last_msc=2000;wanted=USTS_S2_INTENT_STALE;}
        expect("invalid proposal refused",UstsS2RecordIntent(l,p)==wanted);
        expect("refused proposal consumes no ID or row",l.count==0 && l.last_request_id==0);
    }
    fresh(l);UstsS2RecordIntent(l,proposal());
    UstsS2RecordIntent(l,proposal(2,USTS_S2_INTENT_CANCEL,0,1));reconcile(l,2,2);
    expect("cancel reconciliation never resolves parent entry",UstsS2UnresolvedIntents(l)==1 && l.rows[0].state==USTS_S2_INTENT_RECORDED);
    fresh(l);UstsS2RecordIntent(l,proposal());
    expect("cross-symbol cancel refused",UstsS2RecordIntent(l,proposal(2,USTS_S2_INTENT_CANCEL,7,1))==USTS_S2_INTENT_CONFLICT);
    fresh(l);
    for(int i=1;i<=32;i++) {
        expect("bounded record",UstsS2RecordIntent(l,proposal(i,USTS_S2_INTENT_PROTECT,0,999))==USTS_S2_INTENT_OK);
        expect("retired row retained",reconcile(l,i,2)==USTS_S2_INTENT_OK);
    }
    expect("full refuses eviction",UstsS2RecordIntent(l,proposal(33,USTS_S2_INTENT_CLOSE,0,999))==USTS_S2_INTENT_FULL && l.last_request_id==32 && l.count==32);
    fresh(l,2147483646);
    expect("maximum request ID",UstsS2RecordIntent(l,proposal(2147483647))==USTS_S2_INTENT_OK);
    expect("ID cannot wrap",UstsS2RecordIntent(l,proposal(2147483648L))==USTS_S2_INTENT_INVALID && l.last_request_id==2147483647);
    prepared(s);
    expect("paper prerequisite fixture ready",UstsS2PaperProposalGate(s,0)==USTS_S2_LOCAL_PAPER_CANDIDATE);
    expect("not-selected refused",UstsS2PaperProposalGate(s,7)==USTS_S2_LOCAL_NOT_SELECTED);
    for(int mode=0;mode<4;mode++) {
        prepared(s);UstsS2SetLocalMode(s,mode);
        int wanted=mode==1 ? USTS_S2_LOCAL_PAPER_CANDIDATE : (mode==0 ? USTS_S2_LOCAL_OFF_BLOCKED : USTS_S2_LOCAL_LIVE_DISABLED);
        expect("Off Paper On Auto distinct",UstsS2PaperProposalGate(s,0)==wanted);
        expect("mode never disables management eligibility",UstsS2LifecycleMayManage(s,7));
    }
    prepared(s);expect("invalid mode defaults Off",!UstsS2SetLocalMode(s,9) && s.mode==USTS_S2_LOCAL_OFF);
    prepared(s);expect("record one no-send entry",UstsS2ProposePaperEntry(s,proposal())==USTS_S2_LOCAL_PAPER_CANDIDATE && s.intents.count==1);
    expect("second outstanding entry blocked",UstsS2ProposePaperEntry(s,proposal(2))==USTS_S2_LOCAL_INTENT_UNRESOLVED && s.intents.last_request_id==1);
    UstsS2IntentReceipt(s.intents,"fixture-account","demo",4,2,1);
    expect("receipt cannot unblock new proposal",UstsS2PaperProposalGate(s,0)==USTS_S2_LOCAL_INTENT_UNRESOLVED);
    reconcile(s.intents,1,2);
    expect("simulated discard clears only ledger prerequisite",UstsS2PaperProposalGate(s,0)==USTS_S2_LOCAL_PAPER_CANDIDATE);
    expect("duplicate still refused after resolution",UstsS2ProposePaperEntry(s,proposal())==USTS_S2_LOCAL_INTENT_REFUSED && s.intents.count==1);
    for(int fault=0;fault<7;fault++) {
        prepared(s);UstsS2BeginStorageProof(s,8);
        expect("pending storage withdraws candidacy",UstsS2PaperProposalGate(s,0)==USTS_S2_LOCAL_STORAGE_PENDING);
        string scope=fault==0 ? "other":"fixture-account";
        string env=fault==1 ? "paper":"demo";
        long context=fault==2 ? 1:2,attempt=fault==3 ? 1:2,gen=fault==4 ? 7:8;
        expect("bad or failed storage callback refused",!UstsS2FinishStorageProof(s,scope,env,fault==6 ? 5:4,context,attempt,gen,fault!=5));
        expect("storage fault sticky",UstsS2PaperProposalGate(s,0)==USTS_S2_LOCAL_STORAGE_FAULT);
        if(s.storage_pending) UstsS2FinishStorageProof(s,"fixture-account","demo",4,2,2,8,true);
        UstsS2SetLocalMode(s,USTS_S2_LOCAL_OFF);UstsS2SetLocalMode(s,USTS_S2_LOCAL_PAPER);
        expect("good callback and mode toggle cannot heal fault",UstsS2PaperProposalGate(s,0)==USTS_S2_LOCAL_STORAGE_FAULT);
        expect("storage failure retains peak and management",s.recovery.retained.peak_cents==15000 && UstsS2LifecycleMayManage(s,0));
        expect("management proposal not trapped",UstsS2RecordManagementProposal(s,proposal(1,USTS_S2_INTENT_PROTECT,7,999))==USTS_S2_INTENT_OK);
    }
    prepared(s);expect("unsolicited storage callback faults",!UstsS2FinishStorageProof(s,"fixture-account","demo",4,2,1,7,true) && s.storage_fault);
    prepared(s);UstsS2BeginStorageProof(s,8);UstsS2FinishStorageProof(s,"fixture-account","demo",4,2,2,8,true);
    expect("successful different generation not enough",UstsS2PaperProposalGate(s,0)==USTS_S2_LOCAL_STORAGE_UNVERIFIED);
    prepared(s);s.recovery.retained.target_latched=true;
    expect("target lock blocks paper proposals",UstsS2PaperProposalGate(s,0)==USTS_S2_LOCAL_RECOVERY_BLOCKED);
    prepared(s);s.recovery.retained.drawdown_latched=true;
    expect("drawdown lock blocks paper proposals",UstsS2PaperProposalGate(s,0)==USTS_S2_LOCAL_RECOVERY_BLOCKED);
    prepared(s);UstsS2RecoveryConnection(s.recovery,false);
    expect("disconnect blocks proposals",UstsS2PaperProposalGate(s,0)==USTS_S2_LOCAL_RECOVERY_BLOCKED && UstsS2LifecycleMayManage(s,0));
    prepared(s);UstsS2AppendEvent(s.events,1000,USTS_S2_EVENT_BOOT,0,-1);
    expect("queued audit blocks",UstsS2PaperProposalGate(s,0)==USTS_S2_LOCAL_AUDIT_BLOCKED);
    UstsS2AcknowledgeEvent(s.events,"fixture-account","demo",2,4,1,false);
    UstsS2AcknowledgeEvent(s.events,"fixture-account","demo",2,4,1,true);
    expect("draining audit cannot heal fault",UstsS2PaperProposalGate(s,0)==USTS_S2_LOCAL_AUDIT_BLOCKED);
    for(int fault=0;fault<12;fault++) {
        prepared(s);int wanted=USTS_S2_LOCAL_RECOVERY_BLOCKED;
        if(fault==0) s.recovery.reconciled=false;
        if(fault==1) s.recovery.connected=false;
        if(fault==2) {s.events.audit_fault=true;wanted=USTS_S2_LOCAL_AUDIT_BLOCKED;}
        if(fault==3) {s.events.environment="paper";wanted=USTS_S2_LOCAL_AUDIT_BLOCKED;}
        if(fault==4) {s.events.account_scope="other";wanted=USTS_S2_LOCAL_AUDIT_BLOCKED;}
        if(fault==5) {s.events.config_version=5;wanted=USTS_S2_LOCAL_AUDIT_BLOCKED;}
        if(fault==6) {s.intents.account_scope="other";wanted=USTS_S2_LOCAL_INVALID;}
        if(fault==7) {s.intents.context=3;wanted=USTS_S2_LOCAL_INVALID;}
        if(fault==8) {s.intents.ready=false;wanted=USTS_S2_LOCAL_INVALID;}
        if(fault==9) {s.storage_verified=false;wanted=USTS_S2_LOCAL_STORAGE_UNVERIFIED;}
        if(fault==10) {s.storage_pending=true;wanted=USTS_S2_LOCAL_STORAGE_PENDING;}
        if(fault==11) {s.lifecycle_fault=true;wanted=USTS_S2_LOCAL_INVALID;}
        expect("each degraded prerequisite refuses candidacy",UstsS2PaperProposalGate(s,0)==wanted);
        expect("degraded prerequisite never disables management eligibility",UstsS2LifecycleMayManage(s,7));
    }
    prepared(s);UstsS2ProposePaperEntry(s,proposal());
    expect("restart changes context",UstsS2RestartLifecycle(s,3));
    expect("restart Off deselected unreconciled",s.mode==USTS_S2_LOCAL_OFF && s.instruments.active_index==-1 && !s.recovery.reconciled && !s.storage_verified);
    expect("restart retains outstanding and peak",UstsS2UnresolvedIntents(s.intents)==1 && s.intents.last_request_id==1 && s.recovery.retained.peak_cents==15000);
    expect("restart maintains management eligibility",UstsS2LifecycleMayManage(s,0));
    auto c=checkpoint();UstsS2RestoreCheckpoint(s.recovery,c,true);UstsS2RecoveryConnection(s.recovery,true);
    UstsS2ReconcileRecovery(s.recovery,"fixture-account","demo",3,7,100,true,true,0,0);
    UstsS2BeginStorageProof(s,7);UstsS2FinishStorageProof(s,"fixture-account","demo",4,3,2,7,true);
    UstsS2SelectActive(s.instruments,0);UstsS2SetLocalMode(s,USTS_S2_LOCAL_PAPER);
    expect("old audit context not accepted",UstsS2PaperProposalGate(s,0)==USTS_S2_LOCAL_AUDIT_BLOCKED);
    expect("healthy drained audit explicit rebind",UstsS2RebindDrainedAudit(s,2000) && s.events.context==3 && s.events.count==1 && s.events.next_sequence==2);
    expect("new transition must be acked",UstsS2PaperProposalGate(s,0)==USTS_S2_LOCAL_AUDIT_BLOCKED);
    UstsS2AcknowledgeEvent(s.events,"fixture-account","demo",3,4,1,true);
    expect("old proposal still unresolved after all other proofs",UstsS2PaperProposalGate(s,0)==USTS_S2_LOCAL_INTENT_UNRESOLVED);
    expect("fresh-context simulated evidence required",reconcile(s.intents,1,2,true,3)==USTS_S2_INTENT_OK);
    expect("explicit full requalification only paper candidacy",UstsS2PaperProposalGate(s,0)==USTS_S2_LOCAL_PAPER_CANDIDATE);
    prepared(s);UstsS2BeginStorageProof(s,8);UstsS2RestartLifecycle(s,3);
    expect("restart keeps ambiguous storage pending",s.storage_pending && s.storage_fault);
    expect("old storage result cannot complete new context",!UstsS2FinishStorageProof(s,"fixture-account","demo",4,2,2,8,true) && s.storage_pending);
    prepared(s);UstsS2AppendEvent(s.events,1000,USTS_S2_EVENT_BOOT,0,-1);UstsS2RestartLifecycle(s,3);
    expect("restart preserves undrained queue and latches lifecycle fault",s.events.count==1 && s.events.context==2 && s.lifecycle_fault);
    expect("cannot rebind undrained fault",!UstsS2RebindDrainedAudit(s,2000));
    prepared(s);expect("same context restart refused",!UstsS2RestartLifecycle(s,2) && s.lifecycle_fault && s.mode==USTS_S2_LOCAL_OFF);
    prepared(s);s.storage_attempt=2147483647;
    expect("storage attempt never wraps",!UstsS2BeginStorageProof(s,7) && s.storage_fault && s.storage_attempt==2147483647);
    expect("management invalid index refused",!UstsS2LifecycleMayManage(s,10));
    expect("management path cannot smuggle an entry",UstsS2RecordManagementProposal(s,proposal())==USTS_S2_INTENT_INVALID);
    Print("INTENT_LIFECYCLE_S2 ",checked," checked; ",failed," failed");return failed ? 1:0;
}
