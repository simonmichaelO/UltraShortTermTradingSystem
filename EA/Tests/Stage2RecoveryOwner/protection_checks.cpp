int main() {
    ProtectionFixture p;UstsS2ProtectionReport r;review(p,r);
    expect("exact observation twice",p.calls==2&&r.status==USTS_S2_PROTECTION_REVIEWED&&r.count==1&&r.revision==7&&r.observed_msc==3000);
    expect("tighten BUY advisory only",r.entry_blocked&&r.rows[0].advice==USTS_S2_PROTECTION_TIGHTEN_SUGGESTION&&r.rows[0].suggested_stop==950&&!r.rows[0].emergency_required&&r.emergency_count==0&&!r.emergency_required);
    expect("identity preserved",r.rows[0].ticket==17&&r.rows[0].instrument==9&&r.rows[0].origin==0);
    auto initial=p.e;review(p,r);expect("source input unchanged",UstsS2SameProtectionObservation(initial,p.e));
    UstsS2ProtectionSource unavailable;r.rows[31].suggested_stop=888;r.rows[31].emergency_required=false;
    UstsS2ReviewProtection(unavailable,"fixture-account","demo",4,3000,100,r);
    expect("default source refuses and clears stale report",r.status==USTS_S2_PROTECTION_SOURCE_REFUSED&&r.count==0&&r.entry_blocked&&r.rows[31].suggested_stop==0&&r.rows[31].emergency_required&&r.emergency_required);
    for(int i=1;i<=23;i++) {
        p=ProtectionFixture();p.change=i;review(p,r);
        expect("any second-read mutation scrubs suggestions",p.calls==2&&r.status==USTS_S2_PROTECTION_SOURCE_CHANGED&&r.count==0&&r.rows[0].suggested_stop==0&&r.entry_blocked&&r.emergency_required);
    }
    for(int i=1;i<=2;i++) {
        p=ProtectionFixture();p.fail_at=i;review(p,r);
        expect("source uncertainty never exposes report",p.calls==i&&r.status!=USTS_S2_PROTECTION_REVIEWED&&r.count==0&&r.rows[0].suggested_stop==0&&r.emergency_required);
    }
    for(int variant=0;variant<16;variant++) {
        p=ProtectionFixture();
        switch(variant) {
          case 0:p.e.valid=false;break;case 1:p.e.account_scope="other";break;
          case 2:p.e.environment="live";break;case 3:p.e.config_version++;break;
          case 4:p.e.revision=0;break;case 5:p.e.observed_msc=0;break;
          case 6:p.e.observed_msc=2899;break;case 7:p.e.observed_msc=3001;break;
          case 8:p.e.whole_account=false;break;case 9:p.e.connected=false;break;
          case 10:p.e.count=-1;break;case 11:p.e.count=33;break;
          case 12:p.e.account_scope="";break;case 13:p.e.environment="";break;
          case 14:p.e.config_version=0;break;case 15:p.e.revision=-1;break;
        }
        review(p,r);expect("bad source envelope refuses before indexing",r.status==USTS_S2_PROTECTION_SOURCE_REFUSED&&r.count==0&&p.calls==1);
    }
    for(int variant=0;variant<8;variant++) {
        p=ProtectionFixture();string scope="fixture-account",env="demo";long config=4,now=3000,age=100;
        switch(variant) {case 0:scope="../bad";break;case 1:env="live";break;case 2:config=0;break;
          case 3:now=0;break;case 4:age=0;break;case 5:age=60001;break;case 6:age=-1;break;case 7:scope="";break;}
        UstsS2ReviewProtection(p,scope,env,config,now,age,r);
        expect("invalid caller context refuses without source calls",p.calls==0&&r.count==0&&r.status==USTS_S2_PROTECTION_SOURCE_REFUSED);
    }
    p=ProtectionFixture();p.e.count=0;review(p,r);
    expect("verified empty whole account still never grants entry",r.count==0&&r.emergency_count==0&&r.status==USTS_S2_PROTECTION_REVIEWED&&r.entry_blocked&&p.calls==2);
    p=ProtectionFixture();p.e.environment="paper";
    UstsS2ReviewProtection(p,"fixture-account","paper",4,3000,100,r);
    expect("explicit paper scope supported",r.status==USTS_S2_PROTECTION_REVIEWED);
    for(int side:{1,-1})for(int origin=0;origin<3;origin++)for(int index=0;index<10;index++) {
        p=ProtectionFixture();auto &a=p.e.positions[0];a.side=side;a.origin=origin;a.instrument=index;
        if(side==-1){a.stop=1100;a.candidate=1050;}
        review(p,r);
        expect("all configured symbols/origins/sides reviewed",r.rows[0].advice==USTS_S2_PROTECTION_TIGHTEN_SUGGESTION&&r.rows[0].suggested_stop==a.candidate&&!r.rows[0].emergency_required&&r.rows[0].origin==origin&&r.rows[0].instrument==index&&r.entry_blocked);
        a.stop=0;review(p,r);
        expect("attachment remains emergency until broker confirmation",r.rows[0].advice==USTS_S2_PROTECTION_ATTACH_SUGGESTION&&r.rows[0].suggested_stop==a.candidate&&r.rows[0].emergency_required&&r.emergency_count==1&&r.emergency_required);
    }
    for(int side:{1,-1}) {
        p=ProtectionFixture();auto &a=p.e.positions[0];a.side=side;
        if(side==-1){a.stop=1100;a.candidate=1050;}
        for(int v=0;v<11;v++) {
            auto base=a;
            switch(v) {case 0:a.candidate=0;break;case 1:a.candidate=a.stop;break;
              case 2:a.candidate=a.stop-side;break;case 3:a.candidate=(side==1?a.bid:a.ask);break;
              case 4:a.candidate=(side==1?a.bid+1:a.ask-1);break;
              case 5:a.candidate_msc=2899;break;case 6:a.candidate_msc=3001;break;
              case 7:a.stop_distance=100;break;case 8:a.freeze_distance=100;break;
              case 9:a.candidate_msc=0;break;case 10:a.quote_msc=2999;break;}
            review(p,r);
            expect("unqualified candidate preserves broker stop",r.rows[0].advice==USTS_S2_PROTECTION_KEEP&&r.rows[0].suggested_stop==0&&!r.rows[0].emergency_required&&!r.emergency_required);
            a=base;
        }
        a.stop_distance=50;a.freeze_distance=49;
        a.candidate=(side==1?a.bid-50:a.ask+50);review(p,r);
        expect("stop-distance equality allowed beyond freeze",r.rows[0].suggested_stop==a.candidate);
        a.freeze_distance=50;review(p,r);
        expect("freeze-distance equality refuses conservatively",r.rows[0].suggested_stop==0);
        a.stop=(side==1?a.bid:a.ask);a.candidate=(side==1?950:1050);a.stop_distance=10;a.freeze_distance=5;review(p,r);
        expect("breached stop never widened",r.emergency_count==1&&r.rows[0].suggested_stop==0&&r.rows[0].advice==USTS_S2_PROTECTION_EMERGENCY_ASSESSMENT);
        a.stop=0;a.candidate=0;review(p,r);
        expect("no invented fallback stop",r.emergency_count==1&&r.rows[0].suggested_stop==0&&r.rows[0].advice==USTS_S2_PROTECTION_EMERGENCY_ASSESSMENT);
    }
    for(int v=0;v<34;v++) {
        p=ProtectionFixture();p.e.count=2;p.e.positions[1]=p.e.positions[0];p.e.positions[1].ticket=18;
        auto &a=p.e.positions[0];
        switch(v) {case 0:a.ticket=0;break;case 1:a.ticket=-1;break;case 2:a.instrument=-2;break;
          case 3:a.instrument=10;break;case 4:a.origin=-1;break;case 5:a.origin=3;break;
          case 6:a.side=0;break;case 7:a.side=2;break;case 8:a.quantity=0;break;
          case 9:a.quantity=-1;break;case 10:a.quantity=1000000000001;break;
          case 11:a.bid=0;break;case 12:a.bid=1000000000001;break;case 13:a.ask=a.bid-1;break;
          case 14:a.ask=1000000000001;break;case 15:a.stop=-1;break;case 16:a.stop=1000000000001;break;
          case 17:a.candidate=-1;break;case 18:a.candidate=1000000000001;break;
          case 19:a.stop_distance=-1;break;case 20:a.stop_distance=1000000000001;break;
          case 21:a.freeze_distance=-1;break;case 22:a.freeze_distance=1000000000001;break;
          case 23:a.position_msc=0;break;case 24:a.position_msc=2899;break;case 25:a.position_msc=3001;break;
          case 26:a.quote_msc=0;break;case 27:a.quote_msc=2899;break;case 28:a.quote_msc=3001;break;
          case 29:a.bid=-1;break;case 30:a.ask=-1;break;case 31:a.side=-2;break;
          case 32:p.e.observed_msc=2999;break;case 33:a.quantity=9223372036854775807;break;}
        review(p,r);
        expect("malformed row no suggestion and emergency",r.status==USTS_S2_PROTECTION_REVIEWED&&r.count==2&&r.rows[0].advice==USTS_S2_PROTECTION_INVALID_ROW&&r.rows[0].suggested_stop==0&&r.rows[0].emergency_required&&r.emergency_required);
        if(v!=32)expect("other position not starved by malformed row",r.rows[1].advice==USTS_S2_PROTECTION_TIGHTEN_SUGGESTION&&r.rows[1].suggested_stop==950);
    }
    p=ProtectionFixture();p.e.count=3;p.e.positions[1]=p.e.positions[0];p.e.positions[2]=p.e.positions[0];p.e.positions[2].ticket=18;
    review(p,r);expect("both duplicate aliases excluded but third reviewed",r.rows[0].advice==USTS_S2_PROTECTION_INVALID_ROW&&r.rows[1].advice==USTS_S2_PROTECTION_INVALID_ROW&&r.rows[0].suggested_stop==0&&r.rows[1].suggested_stop==0&&r.rows[2].suggested_stop==950&&r.emergency_count==2);
    p=ProtectionFixture();p.e.positions[0].instrument=-1;review(p,r);
    expect("outside configured set never silently omitted",r.count==1&&r.rows[0].advice==USTS_S2_PROTECTION_OUTSIDE_COVERAGE&&r.emergency_count==1&&r.rows[0].suggested_stop==0);
    p=ProtectionFixture();p.e.count=32;
    for(int i=1;i<32;i++){p.e.positions[i]=p.e.positions[0];p.e.positions[i].ticket=17+i;p.e.positions[i].instrument=i%10;}
    review(p,r);expect("diagnostic handles exposures above entry cap",r.count==32&&r.emergency_count==0&&r.status==USTS_S2_PROTECTION_REVIEWED);
    for(int i=0;i<32;i++)expect("last position never truncated",r.rows[i].suggested_stop==950);
    for(long now:{1L,9223372036854775807L}) {
        p=ProtectionFixture();auto &a=p.e.positions[0];p.e.observed_msc=now;
        a.position_msc=now;a.quote_msc=now;a.candidate_msc=now;a.quantity=1000000000000;
        a.bid=999999999998;a.ask=1000000000000;a.stop=999999999900;a.candidate=999999999950;
        UstsS2ReviewProtection(p,"fixture-account","demo",4,now,1,r);
        expect("bounded tick arithmetic near timestamp max",r.rows[0].suggested_stop==a.candidate&&r.status==USTS_S2_PROTECTION_REVIEWED);
    }
    expect("freshness inclusive boundary",UstsS2ProtectionFresh(2900,3000,100)&&!UstsS2ProtectionFresh(2899,3000,100));
    expect("freshness full bounds",UstsS2ProtectionFresh(1,60001,60000)&&!UstsS2ProtectionFresh(1,60002,60000)&&!UstsS2ProtectionFresh(9223372036854775807,1,1));
    // Integration: no storage/authority prerequisites; local Paper is always revoked.
    for(int state=0;state<6;state++) {
        FixtureAuthority authority;UstsS2RecoveryOwner owner;ProofFixture proof;
        if(state==1||state==2||state==3)proof_seed(authority,owner,proof);
        if(state==1)expect("Paper armed fixture",request(authority,owner,0));
        if(state==2){authority.head.revision++;UstsS2LifecycleSnapshot view;expect("fault setup",!owner.Read(authority,view)&&owner.Faulted());}
        if(state==3)owner.Close(authority);
        if(state==4){UstsS2RecoveryAuthority absent;owner.Open(absent,"fixture-account","demo",4);}
        if(state==5){UstsS2RecoveryOwner exporter;proof_seed(authority,exporter,proof);expect("diagnostic fixture copy",exporter.ExportBackup(authority)==USTS_S2_OWNER_BACKUP_EXPORTED);exporter.Close(authority);expect("diagnostic not ready",owner.VerifyRetainedBackupOnly(authority,"fixture-account","demo",4)==USTS_S2_OWNER_BACKUP_VERIFIED);}
        auto root=authority.head;auto disk=files;int io=file_calls,calls=authority.calls;bool fault=owner.Faulted();
        p=ProtectionFixture();owner.ReviewProtectionOnly(p,"fixture-account","demo",4,3000,100,r);
        expect("independent review in all owner states",p.calls==2&&r.status==USTS_S2_PROTECTION_REVIEWED&&r.rows[0].suggested_stop==950&&r.entry_blocked&&owner.RequestedMode()==USTS_S2_LOCAL_OFF&&owner.SelectedInstrument()==-1);
        expect("review never calls storage or recovery authority",file_calls==io&&authority.calls==calls&&files==disk&&UstsS2SameRecoveryRoot(root,authority.head)&&owner.Faulted()==fault);
        expect("all-symbol management independent",owner.MayManage(0)&&owner.MayManage(9)&&!owner.MayManage(10));
        if(state!=1){UstsS2LifecycleSnapshot view;expect("review never grants ready owner",!owner.Read(authority,view));}
        else {UstsS2LifecycleSnapshot view;expect("healthy owner remains ready non-authorising",owner.Read(authority,view)&&UstsS2OwnedStateNonAuthorising(view.state));}
        owner.Close(authority);
    }
    Print("PROTECTION_REVIEW ",checked," checked; ",failed," failed");return failed?1:0;
}
