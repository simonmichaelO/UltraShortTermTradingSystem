int main(int argc,char **argv) {
    if(argc<2)return 2;
    string command=argv[1];HostAuthority authority;UstsS2RecoveryOwner owner;UstsS2LifecycleSnapshot s;
    if(command=="prepare") {
        auto snapshot=healthy_fixture();auto h=empty_history();auto catalogue=empty_archive();
        UstsS2AuditHistory nohistory;UstsS2InitAuditHistory(nohistory);long saved=0;
        if(UstsS2SaveAuditHistory(h,nohistory,0,saved)!=USTS_S2_STORE_READBACK_OK)return 1;
        for(int i=1;i<=32;i++) {
            UstsS2AppendEvent(snapshot.state.events,1000+i,USTS_S2_EVENT_CHECKPOINT,i,i%10);
            UstsS2AuditRecord r;r.valid=true;r.account_scope="fixture-account";r.environment="demo";r.config_version=4;r.context=2;
            UstsS2PeekEvent(snapshot.state.events,r.event);bool verified=false;
            if(UstsS2SaveAuditRecord(r,verified)!=USTS_S2_STORE_READBACK_OK||!verified)return 1;
            auto previous=h;h.records[h.count++]=r;h.generation++;
            if(UstsS2SaveAuditHistory(h,previous,previous.generation,saved)!=USTS_S2_STORE_READBACK_OK)return 1;
            UstsS2AcknowledgeEvent(snapshot.state.events,r.account_scope,r.environment,2,4,i,true);
        }
        UstsS2LifecycleSnapshot none;none.valid=false;
        if(UstsS2SaveLifecycleSnapshot(snapshot,none,0,saved)!=USTS_S2_STORE_READBACK_OK)return 1;
        UstsS2ArchiveCatalogue nocatalogue;UstsS2InitArchiveCatalogue(nocatalogue);
        if(UstsS2SaveArchiveCatalogue(catalogue,nocatalogue,0,saved)!=USTS_S2_STORE_READBACK_OK)return 1;
        UstsS2RecoveryRoot r;UstsS2InitRecoveryRoot(r);r.valid=true;r.revision=1;r.account_scope="fixture-account";
        r.environment="demo";r.config_version=4;r.snapshot_text=encode(snapshot);r.history_text=history_text(h);
        r.archive_text=archive_text(catalogue);r.archive_floor=1;r.generation_floor=3;r.context_floor=2;r.id_floor=0;r.checkpoint_floor=7;
        save_root(r);return 0;
    }
    if(command=="inspect") {
        UstsS2RecoveryRoot r;if(!read_root(r))return 1;
        Print(r.generation_floor," ",r.context_floor," ",r.archive_floor," ",r.pending," ",r.revision);return 0;
    }
    if(command=="recover") {
        auto result=owner.RecoverPublished(authority,"fixture-account","demo",4);
        bool ready=owner.Read(authority,s);owner.Close(authority);
        return result==USTS_S2_OWNER_SEALED_ONLY&&!ready&&!s.valid?0:1;
    }
    if(owner.Open(authority,"fixture-account","demo",4)!=USTS_S2_OWNER_COMMITTED)return 1;
    if(command=="open") {owner.Close(authority);return 0;}
    if(command=="archive") {
        if(argc!=3)return 2;
        authority_point=std::stoi(argv[2]);auto result=owner.ArchiveNextSegment(authority);host_die(9);
        if(result!=USTS_S2_OWNER_COMMITTED)return 1;
    } else if(command=="verify") {
        if(!owner.Read(authority,s)||s.state.recovery.context!=4||s.state.events.count!=0
           ||s.state.events.next_sequence!=33||!UstsS2OwnedStateNonAuthorising(s.state)
           ||owner.RequestedMode()!=USTS_S2_LOCAL_OFF||owner.SelectedInstrument()!=-1)return 1;
        UstsS2RecoveryRoot r;if(!read_root(r)||r.archive_floor!=2)return 1;
    } else if(command=="second") {
        if(owner.ArchiveNextSegment(authority)!=USTS_S2_OWNER_COMMITTED)return 1;
        UstsS2RecoveryRoot r;if(!read_root(r)||r.archive_floor!=3)return 1;
    } else return 2;
    owner.Close(authority);return 0;
}
