int main(int argc,char **argv) {
    if(argc<2)return 2;
    string command=argv[1];
    // Reuse the existing exact-source archive fixture preparation/inspection.
    if(command=="prepare"||command=="inspect"||command=="open")return archive_fixture_process(argc,argv);
    HostAuthority authority;UstsS2RecoveryOwner owner;UstsS2LifecycleSnapshot state;
    if(command=="verify") {
        auto result=owner.VerifyRetainedBackupOnly(authority,"fixture-account","demo",4);
        bool ready=owner.Read(authority,state);
        if(result!=USTS_S2_OWNER_BACKUP_VERIFIED) {owner.Close(authority);return 1;}
        if(ready||state.valid||owner.RequestedMode()!=USTS_S2_LOCAL_OFF||owner.SelectedInstrument()!=-1
           ||owner.ExportBackup(authority)!=USTS_S2_OWNER_BLOCKED||!owner.MayManage(9))return 1;
        owner.Close(authority);return 0;
    }
    if(command!="export"||argc!=3)return 2;
    if(owner.Open(authority,"fixture-account","demo",4)!=USTS_S2_OWNER_COMMITTED
       ||owner.ArchiveNextSegment(authority)!=USTS_S2_OWNER_COMMITTED)return 1;
    UstsS2RecoveryRoot before;if(!read_root(before))return 1;
    if(!owner.RequestMode(authority,USTS_S2_LOCAL_PAPER)||!owner.SelectInstrument(authority,0))return 1;
    authority_point=std::stoi(argv[2]);auto result=owner.ExportBackup(authority);host_die(6);
    UstsS2RecoveryRoot after;
    if(result!=USTS_S2_OWNER_BACKUP_EXPORTED||!read_root(after)||!UstsS2SameRecoveryRoot(before,after)
       ||owner.RequestedMode()!=USTS_S2_LOCAL_OFF||owner.SelectedInstrument()!=-1)return 1;
    owner.Close(authority);return 0;
}
