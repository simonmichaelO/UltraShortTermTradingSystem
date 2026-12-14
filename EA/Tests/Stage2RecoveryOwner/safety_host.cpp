int main(int argc,char **argv) {
    if(argc!=2)return 2;
    string command=argv[1];SafetyFixture source;UstsS2RecoveryOwner owner;
    if(command=="fault"){UstsS2RecoveryAuthority absent;owner.Open(absent,"fixture-account","demo",4);}
    else if(command=="closed"){UstsS2RecoveryAuthority absent;owner.Close(absent);}
    else if(command=="missing")source.fail_at=1;
    else if(command=="changed")source.change=12;
    else if(command=="unknown"){source.e.pending[0].known=false;source.e.pending[0].cancel_requested=true;}
    else if(command!="review")return 2;
    int before=file_calls;UstsS2AccountSafetyReport r;
    owner.ReviewAccountSafetyOnly(source,"fixture-account","demo",4,3000,100,r);
    if(file_calls!=before||!files.empty()||!handles.empty()||!r.entry_blocked||owner.RequestedMode()!=USTS_S2_LOCAL_OFF||owner.SelectedInstrument()!=-1)return 1;
    bool reviewed=(command!="missing"&&command!="changed");
    if(reviewed&&(r.status!=USTS_S2_PROTECTION_REVIEWED||r.risk_cents!=503||r.margin_cents!=2050||r.slots!=2))return 1;
    if(!reviewed&&(r.status==USTS_S2_PROTECTION_REVIEWED||r.risk_cents!=0||r.protection.count!=0||!r.emergency_required))return 1;
    if(command=="unknown"&&(r.risk_complete||r.margin_complete||r.slots_complete||!r.emergency_required))return 1;
    if(command=="fault"&&!owner.Faulted())return 1;
    Print("HOST_SAFETY ",command," risk ",r.risk_cents);return 0;
}
