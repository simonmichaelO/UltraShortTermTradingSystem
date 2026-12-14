std::map<string,string> primary_files() {
    std::map<string,string> result;
    for(const auto &row:files)if(row.first.rfind("tickframe_bk_",0)!=0)result.insert(row);
    return result;
}
std::map<string,string> backup_files() {
    std::map<string,string> result;
    for(const auto &row:files)if(row.first.rfind("tickframe_bk_",0)==0)result.insert(row);
    return result;
}
void remove_primaries() {
    for(auto it=files.begin();it!=files.end();) {
        if(it->first.rfind("tickframe_bk_",0)!=0)it=files.erase(it);else ++it;
    }
}
class BackupChangingAuthority: public FixtureAuthority {
public:
    int change_at=0;
    bool delete_backup=false;
    virtual bool Read(const string lease,UstsS2RecoveryRoot &out) {
        if(reads+1==change_at) {
            if(delete_backup)files.erase(UstsS2BackupFileName(head,"snapshot",false));else head.revision++;
        }
        return FixtureAuthority::Read(lease,out);
    }
};
string reseal_backup_field(string text,int index,const string &value) {
    std::size_t start=0;
    for(int i=0;i<index;i++)start=text.find('|',start)+1;
    auto end=text.find('|',start);text.replace(start,end-start,value);
    auto checksum_start=text.rfind('\n',text.size()-2)+1;
    text=text.substr(0,checksum_start);
    return text+std::to_string(UstsS2CheckpointChecksum(text))+"\n";
}
int main() {
    FixtureAuthority a;UstsS2RecoveryOwner owner;opened(a,owner);
    auto root=a.head;auto primary=primary_files();int reserves=a.reserves,commits=a.commits;
    backup_published.clear();
    owner.RequestMode(a,USTS_S2_LOCAL_PAPER);owner.SelectInstrument(a,0);
    expect("backup exports with distinct non-lifecycle result",owner.ExportBackup(a)==USTS_S2_OWNER_BACKUP_EXPORTED&&owner.RequestedMode()==USTS_S2_LOCAL_OFF&&owner.SelectedInstrument()==-1);
    expect("derived export advances no root or primary state",UstsS2SameRecoveryRoot(root,a.head)&&primary_files()==primary&&a.reserves==reserves&&a.commits==commits&&owner.AttemptedGeneration()==root.generation_floor);
    expect("completion manifest published last after all payloads",backup_published.size()==4&&backup_published.back()==UstsS2BackupFileName(root,"manifest",false));
    expect("exact root-backed backup complete",UstsS2VerifyBackupExport(root));
    UstsS2BackupSet set;expect("empty acknowledged prefix still explicit three objects",UstsS2BuildBackupSet(root,set)&&set.count==3&&set.valid&&set.keys[0]=="snapshot"&&set.keys[1]=="history"&&set.keys[2]=="catalogue_1");
    string manifest;UstsS2RecoveryRoot decoded;
    expect("canonical committed root roundtrip",UstsS2EncodeBackupRoot(root,manifest)&&UstsS2DecodeBackupRoot(manifest,decoded)&&UstsS2SameRecoveryRoot(root,decoded));
    string encoded;UstsS2EncodeBackupRoot(decoded,encoded);expect("manifest exact roundtrip",encoded==manifest);
    for(int i=0;i<StringLen(manifest);i++) {
        expect("every backup root truncation refuses",!UstsS2DecodeBackupRoot(manifest.substr(0,i),decoded)&&!decoded.valid);
        string bad=manifest;bad[i]=bad[i]=='X'?'Y':'X';expect("every backup root byte mutation refuses",!UstsS2DecodeBackupRoot(bad,decoded)&&!decoded.valid);
    }
    for(int field : {3,4,5,6,7,8,9,10}) {
        for(const string value : {"00","-1","9223372036854775808"," 1","1.0"}) {
            expect("resealed noncanonical root metadata refuses",!UstsS2DecodeBackupRoot(reseal_backup_field(manifest,field,value),decoded));
        }
    }
    for(auto invalid : std::vector<std::pair<int,string>>{{0,"TFBR2"},{1,"../path"},{2,"real"},{3,"0"},{4,"0"},{5,"0"},{6,"0"},{7,"0"},{8,"0"},{9,"0"},{10,"0"}}) {
        expect("resealed root identity floor frame mismatch refuses",!UstsS2DecodeBackupRoot(reseal_backup_field(manifest,invalid.first,invalid.second),decoded));
    }
    string forged=reseal_backup_field(manifest,4,"7");
    expect("self-consistent different root is not retained authority",UstsS2DecodeBackupRoot(forged,decoded)&&!UstsS2SameRecoveryRoot(root,decoded));
    string checksum_bad=manifest.substr(0,manifest.rfind('\n',manifest.size()-2)+1);
    checksum_bad+=std::to_string(UstsS2CheckpointChecksum(checksum_bad)+1)+"\n";
    expect("numeric outer checksum mismatch alone refuses",!UstsS2DecodeBackupRoot(checksum_bad,decoded)&&!decoded.valid);
    expect("oversize and concatenated manifests refuse",!UstsS2DecodeBackupRoot(string(65537,'X'),decoded)&&!UstsS2DecodeBackupRoot(manifest+manifest,decoded));
    for(int changed=0;changed<5;changed++) {
        auto r=root;
        if(changed==0)r.pending=true;
        if(changed==1)r.reserved_snapshot=r.snapshot_text;
        if(changed==2)r.archive_floor++;
        if(changed==3)r.valid=false;
        if(changed==4)r.account_scope="../escape";
        encoded="old";expect("invalid or pending root cannot export",!UstsS2EncodeBackupRoot(r,encoded)&&encoded=="");
    }
    expect("backup path has no caller path escape",UstsS2BackupFileName(root,"../path",false)==""&&UstsS2BackupFileName(root,"",false)=="");
    auto copies=backup_files();auto unchanged=a.head;owner.Close(a);remove_primaries();auto remaining=files;int oldwrites=writes;
    UstsS2RecoveryOwner diagnostic;UstsS2LifecycleSnapshot state;
    expect("retained-root verification works without primary files",diagnostic.VerifyRetainedBackupOnly(a,"fixture-account","demo",4)==USTS_S2_OWNER_BACKUP_VERIFIED&&files==remaining&&writes==oldwrites&&UstsS2SameRecoveryRoot(unchanged,a.head));
    expect("backup verification restores no lifecycle or proofs",!diagnostic.Read(a,state)&&!state.valid&&diagnostic.RequestedMode()==USTS_S2_LOCAL_OFF&&diagnostic.SelectedInstrument()==-1&&diagnostic.MayManage(9)&&!diagnostic.MayDeleteHistory());
    expect("verified-only owner cannot export or arm",diagnostic.ExportBackup(a)==USTS_S2_OWNER_BLOCKED&&!diagnostic.RequestMode(a,USTS_S2_LOCAL_PAPER));
    diagnostic.Close(a);UstsS2RecoveryOwner cold;
    expect("backup never silently repairs primary loss",cold.Open(a,"fixture-account","demo",4)==USTS_S2_OWNER_FAULT&&files==remaining&&writes==oldwrites&&UstsS2SameRecoveryRoot(unchanged,a.head));cold.Close(a);
    for(int damage=0;damage<8;damage++) {
        files=copies;
        if(damage==0)files.erase(UstsS2BackupFileName(root,"manifest",false));
        if(damage==1)files[UstsS2BackupFileName(root,"manifest",true)]="ambiguous";
        if(damage==2)files.erase(UstsS2BackupFileName(root,"snapshot",false));
        if(damage==3)files[UstsS2BackupFileName(root,"snapshot",false)]+="X";
        if(damage==4)files[UstsS2BackupFileName(root,"snapshot",true)]="ambiguous";
        if(damage==5)files[UstsS2BackupFileName(root,"manifest",false)]=forged;
        if(damage==6)files[UstsS2BackupFileName(root,"manifest",false)]=string(65537,'X');
        if(damage==7)files[UstsS2BackupFileName(root,"history",false)]="";
        auto before=files;oldwrites=writes;UstsS2RecoveryOwner refused;
        expect("incomplete altered partial self-rooted backup refuses without repair",refused.VerifyRetainedBackupOnly(a,"fixture-account","demo",4)==USTS_S2_OWNER_FAULT&&refused.Faulted()&&files==before&&writes==oldwrites&&refused.MayManage(0));refused.Close(a);
    }
    {
        FixtureAuthority f;UstsS2RecoveryOwner n;archive_seed(f,n,64);
        for(int i=0;i<4;i++)n.ArchiveNextSegment(f);
        auto reference=f.head;auto originals=primary_files();
        expect("maximum inventory bounded to seventy-five payloads",UstsS2BuildBackupSet(reference,set)&&set.count==75);
        backup_published.clear();
        expect("maximum exact prefix export",n.ExportBackup(f)==USTS_S2_OWNER_BACKUP_EXPORTED&&UstsS2VerifyBackupExport(reference)&&primary_files()==originals&&UstsS2SameRecoveryRoot(reference,f.head));
        expect("maximum inventory marker still last",backup_published.size()==76&&backup_published.back()==UstsS2BackupFileName(reference,"manifest",false));
        for(int object=0;object<set.count;object++) {
            string name=UstsS2BackupFileName(reference,set.keys[object],false),saved=files[name];files.erase(name);
            expect("each inventory member is mandatory",!UstsS2VerifyBackupExport(reference));files[name]=saved;
        }
        oldwrites=writes;auto all=files;
        expect("completed target never adopted as automatic retry",n.ExportBackup(f)==USTS_S2_OWNER_FAULT&&n.Faulted()&&writes==oldwrites&&files==all&&n.MayManage(9));
    }
    for(int occupied=0;occupied<4;occupied++) {
        FixtureAuthority f;UstsS2RecoveryOwner n;opened(f,n);auto reference=f.head;
        string key=occupied<2?"manifest":"catalogue_1";
        string name=UstsS2BackupFileName(reference,key,occupied%2==0);files[name]="existing-object";auto all=files;oldwrites=writes;
        expect("any target occupancy refuses before first write",n.ExportBackup(f)==USTS_S2_OWNER_FAULT&&files==all&&writes==oldwrites&&UstsS2SameRecoveryRoot(reference,f.head));
        expect("occupied backup failure still permits local Off",n.RequestMode(f,USTS_S2_LOCAL_OFF)&&n.MayManage(9));
    }
    for(int fault=0;fault<10;fault++) {
        FixtureAuthority f;UstsS2RecoveryOwner n;opened(f,n);auto reference=f.head;auto originals=primary_files();
        if(fault==0)faults.open_write=true;
        if(fault==1)faults.short_write=true;
        if(fault==2)faults.write_error=true;
        if(fault==3)faults.flush=true;
        if(fault==4)faults.open_write_error=true;
        if(fault==5)faults.publish=true;
        if(fault==6)faults.publish_after=true;
        if(fault==7)faults.race_destination=true;
        if(fault==8)f.fail_read_at=f.reads+1;
        if(fault==9)f.fail_read_at=f.reads+2;
        expect("backup uncertainty never acknowledges and freezes",n.ExportBackup(f)!=USTS_S2_OWNER_BACKUP_EXPORTED&&n.Faulted()&&UstsS2SameRecoveryRoot(reference,f.head)&&primary_files()==originals&&n.RequestedMode()==USTS_S2_LOCAL_OFF);
        int seen=writes;expect("frozen export never retries",n.ExportBackup(f)==USTS_S2_OWNER_BLOCKED&&writes==seen&&n.MayManage(0));
    }
    for(int change=0;change<2;change++) {
        BackupChangingAuthority f;UstsS2RecoveryOwner n;opened(f,n);auto originals=primary_files();f.change_at=f.reads+2;f.delete_backup=change!=0;
        expect("final anchor or completed-copy change cannot return exported",n.ExportBackup(f)==USTS_S2_OWNER_FAULT&&n.Faulted()&&primary_files()==originals);
    }
    {
        FixtureAuthority f;UstsS2RecoveryOwner n;opened(f,n);auto old=f.head;n.ExportBackup(f);int decision=99;n.Management(f,protection(),decision);auto latest=f.head;
        UstsS2BackupSet oldset;UstsS2BuildBackupSet(old,oldset);
        for(int i=0;i<oldset.count;i++)files[UstsS2BackupFileName(latest,oldset.keys[i],false)]=oldset.payloads[i];
        files[UstsS2BackupFileName(latest,"manifest",false)]=oldset.manifest;n.Close(f);UstsS2RecoveryOwner stale;
        expect("consistent older export cannot replace retained current root",stale.VerifyRetainedBackupOnly(f,"fixture-account","demo",4)==USTS_S2_OWNER_FAULT&&stale.Faulted()&&UstsS2SameRecoveryRoot(latest,f.head));stale.Close(f);
    }
    {
        UstsS2RecoveryAuthority absent;UstsS2RecoveryOwner n;int io=file_calls;
        expect("no authority means no backup self-trust or file IO",n.VerifyRetainedBackupOnly(absent,"fixture-account","demo",4)==USTS_S2_OWNER_FAULT&&file_calls==io);
    }
    {
        FixtureAuthority f;UstsS2RecoveryOwner n;opened(f,n);f.fail_commit=1;n.Management(f,protection(),oldwrites);n.Close(f);UstsS2RecoveryOwner pending;int io=file_calls;
        encoded="old";expect("valid pending root cannot be encoded as committed backup",UstsS2RecoveryRootValid(f.head)&&!UstsS2EncodeBackupRoot(f.head,encoded)&&encoded=="");
        expect("pending roots cannot be inspected as committed backup",pending.VerifyRetainedBackupOnly(f,"fixture-account","demo",4)==USTS_S2_OWNER_FAULT&&file_calls==io);pending.Close(f);
    }
    {
        FixtureAuthority f;UstsS2RecoveryOwner n;opened(f,n);n.ExportBackup(f);n.Close(f);auto before=files;auto reference=f.head;oldwrites=writes;
        UstsS2RecoveryOwner pristine;
        expect("verified-only diagnostic never loads healthy primaries either",pristine.VerifyRetainedBackupOnly(f,"fixture-account","demo",4)==USTS_S2_OWNER_BACKUP_VERIFIED&&!pristine.Read(f,state)&&!state.valid&&files==before&&writes==oldwrites&&UstsS2SameRecoveryRoot(reference,f.head));pristine.Close(f);
        f.fail_read_at=f.reads+2;UstsS2RecoveryOwner uncertain;
        expect("diagnostic final authority readback is mandatory",uncertain.VerifyRetainedBackupOnly(f,"fixture-account","demo",4)==USTS_S2_OWNER_FAULT&&uncertain.Faulted()&&files==before&&writes==oldwrites);uncertain.Close(f);
    }
    {
        BackupChangingAuthority f;UstsS2RecoveryOwner n;opened(f,n);n.ExportBackup(f);n.Close(f);f.change_at=f.reads+2;
        UstsS2RecoveryOwner changed;oldwrites=writes;
        expect("diagnostic cannot accept changed retained authority",changed.VerifyRetainedBackupOnly(f,"fixture-account","demo",4)==USTS_S2_OWNER_FAULT&&changed.Faulted()&&writes==oldwrites);changed.Close(f);
    }
    {
        FixtureAuthority f;UstsS2RecoveryOwner n;opened(f,n);auto reference=f.head;auto originals=primary_files();
        // This fixture's Gate reads three primary files; three payloads each have
        // two readbacks, then three pre-manifest reads and two marker readbacks.
        faults.read_at=reads+14;
        expect("complete-copy uncertain reply still freezes exporter",n.ExportBackup(f)==USTS_S2_OWNER_FAULT&&n.Faulted()&&UstsS2VerifyBackupExport(reference)&&primary_files()==originals&&UstsS2SameRecoveryRoot(reference,f.head));
        n.Close(f);UstsS2RecoveryOwner verify;
        expect("uncertain complete copy can only be newly verified",verify.VerifyRetainedBackupOnly(f,"fixture-account","demo",4)==USTS_S2_OWNER_BACKUP_VERIFIED&&!verify.Read(f,state)&&!state.valid);verify.Close(f);
    }
    {
        FixtureAuthority f;UstsS2RecoveryOwner n;opened(f,n);auto reference=f.head;
        string part=UstsS2BackupFileName(reference,"snapshot",true);files[part]="do-not-overwrite";
        expect("backup writer independently refuses existing partial",UstsS2WriteBackupPayload(reference,"snapshot",reference.snapshot_text)==USTS_S2_STORE_PATH_OCCUPIED&&files[part]=="do-not-overwrite");
    }
    {
        FixtureAuthority f;UstsS2RecoveryOwner n;opened(f,n);auto reference=f.head;faults.close_at=closes+1;
        expect("backup writer independently refuses uncertain close",UstsS2WriteBackupPayload(reference,"snapshot",reference.snapshot_text)==USTS_S2_STORE_WRITE_FAILED);
    }
    expect("backup suite closes every adapter handle",handles.empty());
    Print("BACKUP_EXPORT ",checked," checked; ",failed," failed");return failed?1:0;
}
