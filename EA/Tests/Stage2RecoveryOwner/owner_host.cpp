int main(int argc,char **argv) {
    if(argc<2)return 2;
    string command=argv[1];HostAuthority a;UstsS2RecoveryOwner owner;UstsS2LifecycleSnapshot s;
    if(command=="prepare") {
        auto snapshot=genesis_fixture();auto h=empty_history();
        UstsS2RecoveryRoot r;UstsS2InitRecoveryRoot(r);r.valid=true;r.revision=1;r.account_scope="fixture-account";
        r.environment="demo";r.config_version=4;r.snapshot_text=encode(snapshot);r.history_text=history_text(h);
        r.generation_floor=3;r.context_floor=2;r.id_floor=3;r.checkpoint_floor=7;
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
        Print(root.generation_floor," ",root.context_floor," ",root.id_floor," ",root.pending," ",root.revision);return 0;
    }
    if(command=="restart") {if(argc!=3)return 2;authority_point=std::stoi(argv[2]);}
    if(command=="recover") {
        auto result=owner.RecoverPublished(a,"fixture-account","demo",4);
        bool ready=owner.Read(a,s);owner.Close(a);
        return result==USTS_S2_OWNER_SEALED_ONLY&&!ready&&!s.valid?0:1;
    }
    // Open never uses a caller-provided floor/context or skips history.
    auto result=owner.Open(a,"fixture-account","demo",4);
    if(result!=USTS_S2_OWNER_COMMITTED)return 1;
    if(command=="restart") {host_die(9);owner.Close(a);return 0;}
    if(command=="open") {
        if(!owner.Read(a,s)||s.state.recovery.context<3)return 1;
        owner.Close(a);return 0;
    }
    if(command=="drain") {
        if(argc!=3)return 2;
        authority_point=std::stoi(argv[2]);long ack=99;
        auto drained=owner.Drain(a,ack);host_die(9);
        if(drained!=USTS_S2_OWNER_COMMITTED||ack!=1)return 1;
        owner.Close(a);return 0;
    }
    if(command=="finish") {
        long ack=99;
        for(;;) {
            auto drained=owner.Drain(a,ack);
            if(drained==USTS_S2_OWNER_EMPTY)break;
            if(drained!=USTS_S2_OWNER_COMMITTED)return 1;
        }
        if(!owner.Read(a,s)||s.state.events.count!=0||!owner.MayManage(9))return 1;
        owner.Close(a);return 0;
    }
    return 2;
}
