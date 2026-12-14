// Supplied-fiction test observations ONLY; not account provenance.
class ProofFixture : public UstsS2LifecycleEvidenceSource {
public:
    UstsS2LifecycleEvidence evidence;
    int calls=0,fail_at=0,change_at=0;
    bool root_change=false;
    ProofFixture() {UstsS2InitLifecycleEvidence(evidence);}
    virtual bool Observe(const UstsS2RecoveryRoot &root,UstsS2LifecycleEvidence &e) {
        calls++;e=evidence;
        if(calls==fail_at)return false;
        if(calls==change_at)e.source_revision++;
        if(root_change)e.root.revision=root.revision-1;
        return true;
    }
    void bind(const UstsS2RecoveryRoot &root) {
        UstsS2InitLifecycleEvidence(evidence);evidence.valid=true;evidence.root=root;
        evidence.source_revision=19;evidence.observed_msc=3000;
        UstsS2LifecycleSnapshot s;UstsS2DecodeLifecycleSnapshot(root.snapshot_text,s);
        UstsS2EncodeCheckpoint(s.state.recovery.retained,evidence.checkpoint_text);
        evidence.connected=evidence.whole_account=evidence.coverage=true;
        evidence.unresolved=UstsS2UnresolvedIntents(s.state.intents);evidence.unprotected=0;
        for(int i=0;i<10;i++)evidence.symbols[i]=UstsS2CanonicalName(i)+".fixture";
        calls=fail_at=change_at=0;root_change=false;
    }
};
UstsS2LifecycleSnapshot healthy_fixture() {
    auto s=genesis_fixture();
    // New fixture genesis, NOT resetting an existing owner/account.
    UstsS2InitLifecycle(s.state,"fixture-account","demo",2,4,7,0);
    auto c=fixture().state.recovery.retained;c.target_latched=false;c.drawdown_latched=false;
    UstsS2RestoreCheckpoint(s.state.recovery,c,true);return s;
}
UstsS2IntentProposal entry_fixture() {
    UstsS2IntentProposal p;p.account_scope="fixture-account";p.environment="demo";p.config_version=4;
    p.context=3;p.request_id=1;p.observed_msc=3000;p.kind=USTS_S2_INTENT_ENTRY;p.instrument_index=0;p.reference_id=0;return p;
}
