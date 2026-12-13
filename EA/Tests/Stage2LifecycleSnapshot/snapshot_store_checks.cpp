int main() {
    auto snap=fixture(),previous=fixture(2);long verified=99;
    string final=UstsS2SnapshotFileName(snap,false),partial=UstsS2SnapshotFileName(snap,true);
    expect("snapshot isolated filename",final=="tickframe_ls_fixture-account_demo_3.ls");
    expect("save complete state",UstsS2SaveLifecycleSnapshot(snap,previous,2,verified)==USTS_S2_STORE_READBACK_OK && verified==3);
    expect("original checkpoint namespace untouched",files.size()==1 && files.count(final)==1);
    UstsS2LifecycleSnapshot loaded;
    expect("load exact generation",UstsS2LoadLifecycleSnapshot("fixture-account","demo",4,3,3,loaded)==USTS_S2_STORE_READBACK_OK && encode(loaded)==encode(snap));
    string saved=files[final];
    expect("no overwrite",UstsS2SaveLifecycleSnapshot(snap,previous,2,verified)==USTS_S2_STORE_PATH_OCCUPIED && verified==0 && files[final]==saved);
    UstsS2FoundationLifecycle cold;UstsS2InitColdTarget(cold);
    expect("cold target from loaded storage",restore(loaded,cold));
    UstsS2LifecycleSnapshot after;after.valid=true;after.generation=4;after.state=cold;
    expect("resnapshot after cold restart",UstsS2SaveLifecycleSnapshot(after,loaded,3,verified)==USTS_S2_STORE_READBACK_OK && verified==4);
    expect("saving never grants runtime proof",!after.state.storage_verified && after.state.mode==USTS_S2_LOCAL_OFF);
    expect("old saved bytes retained",files[final]==saved);
    const int fault_count=19;
    for(int bad=0;bad<fault_count;bad++) {
        reset_fs();verified=99;
        if(bad==0)faults.open_write=true;
        if(bad==1)faults.open_write_error=true;
        if(bad==2)faults.short_write=true;
        if(bad==3)faults.write_error=true;
        if(bad==4)faults.flush=true;
        if(bad==5)faults.close_at=1;
        if(bad==6)faults.close_at=2;
        if(bad==7)faults.close_at=3;
        if(bad==8)faults.open_read_at=1;
        if(bad==9)faults.open_read_at=2;
        if(bad==10)faults.read_at=1;
        if(bad==11)faults.read_at=2;
        if(bad==12)faults.size_at=1;
        if(bad==13)faults.size_at=2;
        if(bad==14)faults.corrupt_at=1;
        if(bad==15)faults.corrupt_at=2;
        if(bad==16)faults.publish=true;
        if(bad==17)faults.publish_after=true;
        if(bad==18)faults.race_destination=true;
        expect("fault cannot report save success",UstsS2SaveLifecycleSnapshot(snap,previous,2,verified)!=USTS_S2_STORE_READBACK_OK);
        expect("fault revokes generation proof",verified==0);
        expect("fault closes all handles",handles.empty());
        if(bad!=0)expect("failed attempt leaves evidence",!files.empty());
        faults=Faults();string before=files.count(final) ? files[final] : "";
        expect("retry cannot overwrite ambiguous attempt",bad==0 || UstsS2SaveLifecycleSnapshot(snap,previous,2,verified)==USTS_S2_STORE_PATH_OCCUPIED);
        expect("original evidence not changed",!files.count(final) || files[final]==before);
    }
    reset_fs();files[final]=saved;
    for(int bad=0;bad<10;bad++) {
        faults=Faults();read_opens=reads=sizes=closes=0;loaded=snap;
        if(bad==0)faults.open_read_at=1;
        if(bad==1)faults.size_at=1;
        if(bad==2)faults.read_at=1;
        if(bad==3)faults.close_at=1;
        if(bad==4)faults.corrupt_at=1;
        if(bad==5)files[partial]="ambiguous";
        long config=bad==6 ? 5 : 4,generation=bad==7 ? 4 : 3,floor=bad==8 ? 4 : 3;
        if(bad==9)files[final]=string(16385,'X');
        expect("bad load refused",UstsS2LoadLifecycleSnapshot("fixture-account","demo",config,generation,floor,loaded)!=USTS_S2_STORE_READBACK_OK);
        expect("bad load invalidates output",!loaded.valid);
        expect("bad load closes handles",handles.empty());
        files.erase(partial);files[final]=saved;
    }
    reset_fs();
    expect("save floor prevents IO",UstsS2SaveLifecycleSnapshot(snap,previous,3,verified)==USTS_S2_STORE_RECORD_REFUSED && file_calls==0);
    snap.state.storage_fault=false;
    expect("save compares retained faults",UstsS2SaveLifecycleSnapshot(snap,previous,2,verified)==USTS_S2_STORE_RECORD_REFUSED && file_calls==0);
    Print("LIFECYCLE_SNAPSHOT_STORE ",checked," checked; ",failed," failed");return failed ? 1:0;
}
