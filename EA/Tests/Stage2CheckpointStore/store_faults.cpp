// Test-only C++ fixture; native MQL headers are inserted before this file.
int checked=0, failed=0;
void expect(const string &name,bool ok) {
    checked++;
    if(!ok) { failed++; Print("FAILED ",name); }
}
UstsS2Checkpoint fixture(long generation=2) {
    UstsS2Checkpoint c; UstsS2InitCheckpoint(c);
    c.account_scope="fixture-account"; c.environment="demo";
    c.generation=generation; c.server_day=100;
    c.day_start_cents=10000; c.peak_cents=15000;
    c.target_latched=true; c.drawdown_latched=true; return c;
}
UstsS2RecoveryState known_state() {
    UstsS2RecoveryState s;
    UstsS2InitRecovery(s,"fixture-account","demo",2,1);
    auto old=fixture(1); UstsS2RestoreCheckpoint(s,old,true);
    return s;
}
string encoded(const UstsS2Checkpoint &c) { string text; UstsS2EncodeCheckpoint(c,text); return text; }
void seed(const UstsS2RecoveryState &s) { files[UstsS2StoreName(s,1,false)]=encoded(fixture(1)); }
int main() {
    auto s=known_state(); auto c=fixture(); UstsS2Checkpoint out;
    const string old=UstsS2StoreName(s,1,false), dest=UstsS2StoreName(s,2,false), part=UstsS2StoreName(s,2,true);
    long generation=99;
    reset_fs(); seed(s);
    expect("save readback",UstsS2SaveCheckpoint(s,c,generation)==USTS_S2_STORE_READBACK_OK);
    expect("verified generation only after success",generation==2);
    expect("old immutable checkpoint preserved",files.at(old)==encoded(fixture(1)));
    expect("publish removes partial",!files.count(part) && files.at(dest)==encoded(c));
    expect("runtime not silently changed",s.minimum_generation==1 && s.retained.generation==1 && !s.reconciled);
    expect("load exact generation",UstsS2LoadCheckpoint(s,2,out)==USTS_S2_STORE_READBACK_OK);
    expect("loaded peak and latches",out.peak_cents==15000 && out.target_latched && out.drawdown_latched);
    expect("same final never replaced",UstsS2SaveCheckpoint(s,c,generation)==USTS_S2_STORE_PATH_OCCUPIED && generation==0);
    expect("no handle leak clean path",handles.empty());
    for(int fault=0;fault<18;fault++) {
        reset_fs(); seed(s); generation=99;
        if(fault==0) faults.open_write=true;
        if(fault==1) faults.short_write=true;
        if(fault==2) faults.write_error=true;
        if(fault==3) faults.flush=true;
        if(fault==4) faults.close_at=1;
        if(fault==5) faults.open_read_at=1;
        if(fault==6) faults.read_at=1;
        if(fault==7) faults.corrupt_at=1;
        if(fault==8) faults.size_at=1;
        if(fault==9) faults.close_at=2;
        if(fault==10) faults.publish=true;
        if(fault==11) faults.open_read_at=2;
        if(fault==12) faults.corrupt_at=2;
        if(fault==13) faults.publish_after=true;
        if(fault==14) faults.read_at=2;
        if(fault==15) faults.size_at=2;
        if(fault==16) faults.close_at=3;
        if(fault==17) faults.open_write_error=true;
        expect("every save fault refuses success",UstsS2SaveCheckpoint(s,c,generation)!=USTS_S2_STORE_READBACK_OK);
        expect("failure cannot export successful generation",generation==0);
        expect("failed save preserves old bytes",files.at(old)==encoded(fixture(1)));
        expect("failed save preserves known floor and latches",s.minimum_generation==1 && s.retained.target_latched && s.retained.drawdown_latched);
        expect("all simulated handles closed",handles.empty());
    }
    reset_fs(); seed(s); files[part]="torn";
    expect("partial quarantine blocks same generation",UstsS2SaveCheckpoint(s,c,generation)==USTS_S2_STORE_PATH_OCCUPIED && files.at(part)=="torn");
    files[dest]=encoded(c); out=c;
    expect("ambiguous partial blocks load",UstsS2LoadCheckpoint(s,2,out)==USTS_S2_STORE_PATH_OCCUPIED && out.generation==0);
    reset_fs(); seed(s); faults.race_destination=true;
    expect("race cannot replace final",UstsS2SaveCheckpoint(s,c,generation)==USTS_S2_STORE_PUBLISH_FAILED && files.at(dest)=="independent-existing-record");
    expect("race preserves original generation",files.at(old)==encoded(fixture(1)));
    reset_fs(); seed(s);
    expect("save equal floor refused",UstsS2SaveCheckpoint(s,fixture(1),generation)==USTS_S2_STORE_RECORD_REFUSED && file_calls==0);
    auto bad=c; bad.account_scope="other";
    expect("cross-account save before IO",UstsS2SaveCheckpoint(s,bad,generation)==USTS_S2_STORE_RECORD_REFUSED && file_calls==0);
    bad=c; bad.environment="paper";
    expect("cross-environment save before IO",UstsS2SaveCheckpoint(s,bad,generation)==USTS_S2_STORE_RECORD_REFUSED && file_calls==0);
    bad=c; bad.peak_cents=14000;
    expect("save cannot reduce retained peak",UstsS2SaveCheckpoint(s,bad,generation)==USTS_S2_STORE_RECORD_REFUSED && file_calls==0);
    bad=c; bad.target_latched=false;
    expect("save cannot clear target",UstsS2SaveCheckpoint(s,bad,generation)==USTS_S2_STORE_RECORD_REFUSED && file_calls==0);
    bad=c; bad.drawdown_latched=false;
    expect("save cannot clear drawdown",UstsS2SaveCheckpoint(s,bad,generation)==USTS_S2_STORE_RECORD_REFUSED && file_calls==0);
    bad=c; bad.server_day++;
    expect("save cannot infer reset",UstsS2SaveCheckpoint(s,bad,generation)==USTS_S2_STORE_RECORD_REFUSED && file_calls==0);
    auto bad_scope=s; bad_scope.account_scope="../escape";
    expect("invalid scope no filename",UstsS2StoreName(bad_scope,2,false).empty());
    expect("invalid scope save before IO",UstsS2SaveCheckpoint(bad_scope,c,generation)==USTS_S2_STORE_INVALID && file_calls==0);
    expect("invalid scope load before IO",UstsS2LoadCheckpoint(bad_scope,2,out)==USTS_S2_STORE_INVALID && file_calls==0);
    for(int fault=0;fault<16;fault++) {
        reset_fs(); seed(s); files[dest]=encoded(c); out=c;
        if(fault==0) files.erase(dest);
        if(fault==1) files[dest]="";
        if(fault==2) files[dest]=string(257,'X');
        if(fault==3) files[dest]="torn";
        if(fault==4) faults.open_read_at=1;
        if(fault==5) faults.read_at=1;
        if(fault==6) faults.size_at=1;
        if(fault==7) faults.close_at=1;
        if(fault==8) { auto other=c;other.account_scope="other";files[dest]=encoded(other); }
        if(fault==9) { auto other=c;other.environment="paper";files[dest]=encoded(other); }
        if(fault==10) files[dest]=encoded(fixture(3));
        if(fault==11) { auto other=c;other.target_latched=false;files[dest]=encoded(other); }
        if(fault==12) { auto other=c;other.drawdown_latched=false;files[dest]=encoded(other); }
        if(fault==13) { auto other=c;other.peak_cents--;files[dest]=encoded(other); }
        if(fault==14) { auto other=c;other.server_day++;files[dest]=encoded(other); }
        if(fault==15) { auto other=encoded(c);other[0]='X';files[dest]=other; }
        expect("every load fault refuses success",UstsS2LoadCheckpoint(s,2,out)!=USTS_S2_STORE_READBACK_OK);
        expect("failed load clears output",out.generation==0 && out.account_scope.empty() && out.peak_cents==0);
        expect("failed load never changes retained state",s.minimum_generation==1 && s.retained.generation==1);
        expect("failed load never deletes old file",files.at(old)==encoded(fixture(1)));
        expect("failed load closes simulated handles",handles.empty());
    }
    reset_fs(); seed(s); out=c;
    expect("no silent fallback",UstsS2LoadCheckpoint(s,2,out)==USTS_S2_STORE_OPEN_FAILED && out.generation==0);
    expect("load valid exact floor",UstsS2LoadCheckpoint(s,1,out)==USTS_S2_STORE_READBACK_OK && out.generation==1);
    auto higher=s;higher.minimum_generation=2;
    expect("load stale floor refused",UstsS2LoadCheckpoint(higher,1,out)==USTS_S2_STORE_RECORD_REFUSED && out.generation==0);
    expect("zero generation refused",UstsS2LoadCheckpoint(s,0,out)==USTS_S2_STORE_INVALID);
    expect("generation overflow refused",UstsS2LoadCheckpoint(s,2147483648L,out)==USTS_S2_STORE_INVALID);
    Print("CHECKPOINT_STORE_FAULTS ",checked," checked; ",failed," failed");
    return failed ? 1 : 0;
}
