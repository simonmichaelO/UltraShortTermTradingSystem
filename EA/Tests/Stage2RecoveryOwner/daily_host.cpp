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
        string mode=argv[2];auto c=s.state.recovery.retained;
        if(mode=="target"&&(!c.target_latched||c.drawdown_latched||c.peak_cents!=160000||c.generation!=8))return 1;
        if(mode=="drawdown"&&(!c.drawdown_latched||c.peak_cents!=15000||c.generation!=8))return 1;
        if(mode=="hold"&&(!s.state.lifecycle_fault||c.peak_cents!=15000||c.generation!=7))return 1;
        if(s.state.events.count!=1||!owner.MayManage(0)||!owner.MayManage(9))return 1;
        owner.Close(a);return 0;
    }
    if(command!="target"&&command!="drawdown"&&command!="hold")return 2;
    if(argc!=3)return 2;
    if(owner.RebindAudit(a,2000)!=USTS_S2_OWNER_COMMITTED)return 1;
    long ack=0;if(owner.Drain(a,ack)!=USTS_S2_OWNER_COMMITTED||ack!=1)return 1;
    DailyFixture proof;proof.observation.day=healthy_fixture().state.recovery.retained.server_day;
    proof.observation.equity_cents=command=="target"?160000:9000;
    proof.observation.flat=true;proof.observation.cash_changed=command=="hold";
    if(!owner.RequestMode(a,USTS_S2_LOCAL_PAPER)||!owner.SelectInstrument(a,0))return 1;
    authority_point=std::stoi(argv[2]);UstsS2DailyReport report;
    auto result=owner.ObserveDaily(a,proof,report);
    host_die(9);
    if(result!=USTS_S2_OWNER_COMMITTED||report.accepted!=(command!="hold")||!report.entry_blocked
       ||report.emergency_required!=(command!="target")||report.monitoring_only!=(command=="target")
       ||owner.RequestedMode()!=USTS_S2_LOCAL_OFF||owner.SelectedInstrument()!=-1)return 1;
    owner.Close(a);return 0;
}
