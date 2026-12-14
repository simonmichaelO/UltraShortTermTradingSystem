int main(int argc,char **argv) {
    if(argc<2)return 2;
    string command=argv[1];HostAuthority a;UstsS2RecoveryOwner owner;UstsS2LifecycleSnapshot s;
    if(command=="prepare") {
        auto snapshot=healthy_fixture();auto h=empty_history();
        UstsS2RecoveryRoot r;UstsS2InitRecoveryRoot(r);r.valid=true;r.revision=1;r.account_scope="fixture-account";
        r.environment="demo";r.config_version=4;r.snapshot_text=encode(snapshot);r.history_text=history_text(h);
        r.generation_floor=3;r.context_floor=2;r.id_floor=0;r.checkpoint_floor=7;
        UstsS2LifecycleSnapshot none;none.valid=false;long saved=0;
        if(UstsS2SaveLifecycleSnapshot(snapshot,none,0,saved)!=USTS_S2_STORE_READBACK_OK)return 1;
        UstsS2AuditHistory nohistory;UstsS2InitAuditHistory(nohistory);
        if(UstsS2SaveAuditHistory(h,nohistory,0,saved)!=USTS_S2_STORE_READBACK_OK)return 1;
        auto catalogue=empty_archive();UstsS2ArchiveCatalogue noarchive;UstsS2InitArchiveCatalogue(noarchive);
        r.archive_text=archive_text(catalogue);r.archive_floor=1;
        if(UstsS2SaveArchiveCatalogue(catalogue,noarchive,0,saved)!=USTS_S2_STORE_READBACK_OK)return 1;
        save_root(r);return 0;
    }
    if(command=="inspect") {
        UstsS2RecoveryRoot root;if(!read_root(root))return 1;
        Print(root.generation_floor," ",root.context_floor," ",root.id_floor," ",root.checkpoint_floor," ",root.pending," ",root.revision);return 0;
    }
    if(command=="recover") {
        auto result=owner.RecoverPublished(a,"fixture-account","demo",4);
        bool ready=owner.Read(a,s);owner.Close(a);
        return result==USTS_S2_OWNER_SEALED_ONLY&&!ready&&!s.valid?0:1;
    }
    if(owner.Open(a,"fixture-account","demo",4)!=USTS_S2_OWNER_COMMITTED)return 1;
    if(command=="open") {owner.Close(a);return 0;}
    if(command=="verify") {
        if(argc!=3||!owner.Read(a,s)||!UstsS2OwnedStateNonAuthorising(s.state)||s.state.recovery.context!=4
           ||owner.RequestedMode()!=USTS_S2_LOCAL_OFF||owner.SelectedInstrument()!=-1)return 1;
        bool paper=string(argv[2])=="paper";
        if(paper&&(s.state.intents.count!=1||s.state.intents.rows[0].state!=USTS_S2_INTENT_UNRESOLVED
                   ||s.state.intents.last_request_id!=1||s.state.events.count!=1))return 1;
        if(!paper&&(s.state.recovery.minimum_generation!=8||s.state.recovery.retained.peak_cents!=16000||s.state.intents.count!=0))return 1;
        UstsS2RecoveryRoot root;if(!read_root(root))return 1;ProofFixture proof;proof.bind(root);int gate=99;
        if(owner.PaperReadiness(a,proof,gate)||gate==USTS_S2_LOCAL_PAPER_CANDIDATE)return 1;
        owner.Close(a);return 0;
    }
    if(command!="paper"&&command!="checkpoint")return 2;
    if(argc!=3)return 2;
    if(owner.RebindAudit(a,2000)!=USTS_S2_OWNER_COMMITTED)return 1;
    long ack=0;if(owner.Drain(a,ack)!=USTS_S2_OWNER_COMMITTED||ack!=1)return 1;
    UstsS2RecoveryRoot root;if(!read_root(root))return 1;ProofFixture proof;proof.bind(root);
    if(!owner.RequestMode(a,USTS_S2_LOCAL_PAPER)||!owner.SelectInstrument(a,0))return 1;
    authority_point=std::stoi(argv[2]);int decision=99;
    ENUM_USTS_S2_RECOVERY_OWNER_RESULT result=USTS_S2_OWNER_REFUSED;
    if(command=="paper")result=owner.PaperEntry(a,proof,entry_fixture(),decision);
    else {
        auto checkpoint=healthy_fixture().state.recovery.retained;checkpoint.generation=8;checkpoint.peak_cents=16000;
        UstsS2EncodeCheckpoint(checkpoint,proof.evidence.checkpoint_text);
        result=owner.AdvanceCheckpoint(a,proof);
    }
    host_die(9);
    if(result!=USTS_S2_OWNER_COMMITTED||owner.RequestedMode()!=USTS_S2_LOCAL_OFF||owner.SelectedInstrument()!=-1)return 1;
    if(command=="paper"&&decision!=USTS_S2_LOCAL_PAPER_CANDIDATE)return 1;
    owner.Close(a);return 0;
}
