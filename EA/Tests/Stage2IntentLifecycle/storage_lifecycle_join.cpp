// Joined existing native file adapter + new coordinator over the file-fault model.
int main() {
    UstsS2FoundationLifecycle s;
    for(int fault=0;fault<4;fault++) {
        reset_fs();prepared(s);auto c=checkpoint();c.generation=8;
        const string old=UstsS2StoreName(s.recovery,7,false);
        string old_bytes;UstsS2EncodeCheckpoint(s.recovery.retained,old_bytes);files[old]=old_bytes;
        UstsS2BeginStorageProof(s,8);
        if(fault==0) faults.flush=true;
        if(fault==1) faults.publish_after=true;
        if(fault==2) faults.corrupt_at=2;
        if(fault==3) faults.close_at=3;
        long verified=99;auto result=UstsS2SaveCheckpoint(s.recovery,c,verified);
        expect("joined adapter fault refuses save",result!=USTS_S2_STORE_READBACK_OK && verified==0);
        expect("joined failed result enters lifecycle",!UstsS2FinishStorageProof(s,"fixture-account","demo",4,2,2,8,result==USTS_S2_STORE_READBACK_OK && verified==8));
        expect("joined storage fault blocks entry proposals",UstsS2PaperProposalGate(s,0)==USTS_S2_LOCAL_STORAGE_FAULT);
        expect("joined management eligibility independent",UstsS2LifecycleMayManage(s,0));
        expect("joined failed save retains trusted state",s.recovery.retained.generation==7 && s.recovery.retained.peak_cents==15000 && files.at(old)==old_bytes);
        UstsS2RestartLifecycle(s,3);UstsS2SetLocalMode(s,USTS_S2_LOCAL_PAPER);
        expect("joined fault survives restart and mode change",UstsS2PaperProposalGate(s,0)==USTS_S2_LOCAL_STORAGE_FAULT);
    }
    reset_fs();prepared(s);auto c=checkpoint();c.generation=8;
    UstsS2BeginStorageProof(s,8);long verified=0;
    expect("joined clean save",UstsS2SaveCheckpoint(s.recovery,c,verified)==USTS_S2_STORE_READBACK_OK && verified==8);
    expect("joined successful result accepted",UstsS2FinishStorageProof(s,"fixture-account","demo",4,2,2,8,true));
    expect("successful IO does not update recovery",s.recovery.retained.generation==7 && s.recovery.minimum_generation==7);
    expect("different loaded generation still blocks",UstsS2PaperProposalGate(s,0)==USTS_S2_LOCAL_STORAGE_UNVERIFIED);
    // Supplied test trust only: readback is NOT authentic broker/day evidence.
    UstsS2RestoreCheckpoint(s.recovery,c,true);
    expect("restoring newer checkpoint spends reconciliation",UstsS2PaperProposalGate(s,0)==USTS_S2_LOCAL_RECOVERY_BLOCKED);
    UstsS2ReconcileRecovery(s.recovery,"fixture-account","demo",2,8,100,true,true,0,0);
    expect("explicit full fixture requalification gives paper candidacy only",UstsS2PaperProposalGate(s,0)==USTS_S2_LOCAL_PAPER_CANDIDATE);
    expect("no proposal or position fabricated",s.intents.count==0);
    Print("STORAGE_LIFECYCLE_JOIN ",checked," checked; ",failed," failed");return failed ? 1:0;
}
