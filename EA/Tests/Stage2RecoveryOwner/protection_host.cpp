int main(int argc,char **argv) {
    if(argc!=2)return 2;
    string command=argv[1];ProtectionFixture source;UstsS2RecoveryOwner owner;
    if(command=="fault") {UstsS2RecoveryAuthority absent;owner.Open(absent,"fixture-account","demo",4);}
    else if(command=="closed") {UstsS2RecoveryAuthority absent;owner.Close(absent);}
    else if(command=="missing")source.fail_at=1;
    else if(command=="changed")source.change=17;
    else if(command!="review")return 2;
    int before=file_calls;UstsS2ProtectionReport r;
    owner.ReviewProtectionOnly(source,"fixture-account","demo",4,3000,100,r);
    if(file_calls!=before||!files.empty()||!handles.empty()||!r.entry_blocked
       ||owner.RequestedMode()!=USTS_S2_LOCAL_OFF||owner.SelectedInstrument()!=-1)return 1;
    bool success=(command!="missing"&&command!="changed");
    if(success && (r.status!=USTS_S2_PROTECTION_REVIEWED||r.count!=1||r.rows[0].suggested_stop!=950))return 1;
    if(!success && (r.status==USTS_S2_PROTECTION_REVIEWED||r.count!=0||r.rows[0].suggested_stop!=0||!r.emergency_required))return 1;
    if(command=="fault"&&!owner.Faulted())return 1;
    Print("HOST_PROTECTION ",command," suggestion ",r.rows[0].suggested_stop);return 0;
}
