int main() {
    SafetyFixture s;UstsS2AccountSafetyReport r;safety_review(s,r);
    expect("joined complete conservative report",s.calls==2&&r.status==USTS_S2_PROTECTION_REVIEWED&&r.entry_blocked&&!r.emergency_required&&r.risk_complete&&r.margin_complete&&r.slots_complete);
    expect("observed stop not suggestion determines risk",r.risk_cents==503&&r.position_known[0]&&r.position_risk[0]==403&&r.protection.rows[0].suggested_stop==950&&r.margin_cents==2050&&r.slots==2&&r.individual_breaches==0&&!r.aggregate_breach&&!r.margin_breach&&!r.slots_breach);
    auto original=s.e;safety_review(s,r);expect("source bytes unchanged",UstsS2SameAccountSafety(original,s.e));
    UstsS2AccountSafetySource absent;r.risk_cents=999;r.protection.rows[31].suggested_stop=777;
    UstsS2ReviewAccountSafety(absent,"fixture-account","demo",4,3000,100,r);
    expect("default provider refuses and clears",r.status==USTS_S2_PROTECTION_SOURCE_REFUSED&&r.entry_blocked&&r.emergency_required&&!r.risk_complete&&r.risk_cents==0&&r.protection.rows[31].suggested_stop==0);
    for(int change=1;change<=44;change++) {
        s=SafetyFixture();s.change=change;safety_review(s,r);
        expect("every changed combined field scrubs entire view",r.status==USTS_S2_PROTECTION_SOURCE_CHANGED&&r.entry_blocked&&r.emergency_required&&r.risk_cents==0&&r.margin_cents==0&&r.slots==0&&r.position_count==0&&r.pending_count==0&&r.protection.count==0&&r.protection.rows[0].suggested_stop==0);
    }
    for(int at=1;at<=2;at++) {
        s=SafetyFixture();s.fail_at=at;safety_review(s,r);
        expect("uncertain source no prior totals",s.calls==at&&r.status!=USTS_S2_PROTECTION_REVIEWED&&r.entry_blocked&&r.emergency_required&&r.risk_cents==0&&!r.risk_complete&&r.protection.count==0);
    }
    for(int v=0;v<10;v++) {
        s=SafetyFixture();switch(v) {case 0:s.e.equity_cents=0;break;case 1:s.e.equity_cents=-1;break;
          case 2:s.e.equity_cents=1000000000001;break;case 3:s.e.margin_cents=-1;break;case 4:s.e.margin_cents=1000000000001;break;
          case 5:s.e.valuation_count=-1;break;case 6:s.e.valuation_count=33;break;case 7:s.e.pending_count=-1;break;
          case 8:s.e.pending_count=33;break;case 9:s.e.protection.whole_account=false;break;}
        safety_review(s,r);expect("bad envelope refuses bounded indexing",s.calls==1&&r.status==USTS_S2_PROTECTION_SOURCE_REFUSED&&r.risk_cents==0&&r.emergency_required);
    }
    for(int v=0;v<8;v++) {
        s=SafetyFixture();string scope="fixture-account",environment="demo";long config=4,now=3000,age=100;
        switch(v){case 0:scope="";break;case 1:scope="../bad";break;case 2:environment="live";break;case 3:config=0;break;case 4:now=0;break;case 5:age=0;break;case 6:age=-1;break;case 7:age=60001;break;}
        UstsS2ReviewAccountSafety(s,scope,environment,config,now,age,r);
        expect("invalid review context no source call",s.calls==0&&r.status==USTS_S2_PROTECTION_SOURCE_REFUSED&&r.emergency_required);
    }
    for(int side:{1,-1})for(int origin=0;origin<3;origin++)for(int instrument=-1;instrument<10;instrument++) {
        s=SafetyFixture();auto &p=s.e.protection.positions[0];p.side=side;p.origin=origin;p.instrument=instrument;
        if(side==-1){p.stop=1102;p.candidate=1050;}s.bind();safety_review(s,r);
        expect("all exposure sides origins symbols included without netting",r.position_risk[0]==403&&r.risk_cents==503&&r.risk_complete&&r.protection.rows[0].origin==origin&&r.protection.rows[0].instrument==instrument);
        expect("outside coverage still assessed but cannot look healthy",instrument>=0||r.emergency_required);
    }
    for(int v=0;v<19;v++) {
        s=SafetyFixture();s.e.protection.count=2;s.e.protection.positions[1]=s.e.protection.positions[0];s.e.protection.positions[1].ticket=18;s.bind();
        auto &p=s.e.protection.positions[0];auto &a=s.e.valuations[0];
        switch(v){case 0:a.ticket++;break;case 1:a.quantity++;break;case 2:a.stop++;break;case 3:a.bid++;break;case 4:a.ask++;break;
          case 5:a.valuation_msc--;break;case 6:a.tick_unit_cents=0;break;case 7:a.tick_unit_cents=-1;break;case 8:a.tick_unit_cents=1000000000001;break;
          case 9:a.cost_cents=-1;break;case 10:a.cost_cents=1000000000001;break;
          case 11:p.stop=0;s.bind();break;case 12:p.stop=p.bid;s.bind();break;
          case 13:p.position_msc=2899;break;case 14:p.quote_msc=2899;break;case 15:p.quantity=0;s.bind();break;
          case 16:p.instrument=10;break;case 17:p.side=0;break;case 18:p.ticket=18;s.bind();break;}
        safety_review(s,r);
        expect("unknown position never valued as complete zero",r.status==USTS_S2_PROTECTION_REVIEWED&&!r.risk_complete&&r.emergency_required&&!r.position_known[0]&&r.position_risk[0]==0&&r.entry_blocked);
        if(v!=18)expect("good row remains known with partial gross sum",r.position_known[1]&&r.position_risk[1]==400&&r.risk_cents==500);
        else expect("both duplicate ticket risks unknown",!r.position_known[1]&&r.risk_cents==100);
    }
    s=SafetyFixture();s.e.valuation_count=0;safety_review(s,r);
    expect("missing valuation unknown but pending retained",!r.risk_complete&&!r.position_known[0]&&r.risk_cents==100&&r.emergency_required);
    s=SafetyFixture();s.e.valuation_count=2;safety_review(s,r);
    expect("extra unmatched valuation prevents complete risk",!r.risk_complete&&r.risk_cents==503&&r.emergency_required);
    s=SafetyFixture();s.e.pending_coverage=false;safety_review(s,r);
    expect("unproved pending coverage keeps all totals incomplete",!r.risk_complete&&!r.margin_complete&&!r.slots_complete&&r.risk_cents==503&&r.emergency_required);
    for(int origin=0;origin<3;origin++)for(int instrument=-1;instrument<10;instrument++) {
        s=SafetyFixture();auto &p=s.e.pending[0];p.origin=origin;p.instrument=instrument;p.cancel_requested=true;safety_review(s,r);
        expect("cancel requested retains every reservation",r.risk_complete&&r.risk_cents==503&&r.margin_cents==2050&&r.slots==2);
        p.known=false;safety_review(s,r);
        expect("unknown outcome never releases reservations",!r.risk_complete&&!r.margin_complete&&!r.slots_complete&&r.risk_cents==503&&r.margin_cents==2050&&r.slots==2&&r.emergency_required);
    }
    s=SafetyFixture();s.e.pending[0].risk_cents=0;s.e.pending[0].margin_cents=0;s.e.pending[0].known=false;s.e.pending[0].cancel_requested=true;safety_review(s,r);
    expect("zero unknown reservation retains uncertainty and slot",!r.risk_complete&&!r.margin_complete&&!r.slots_complete&&r.risk_cents==403&&r.slots==2&&r.emergency_required);
    for(int v=0;v<13;v++) {
        s=SafetyFixture();s.e.pending_count=2;s.e.pending[1]=s.e.pending[0];s.e.pending[1].id=89;
        auto &p=s.e.pending[0];switch(v){case 0:p.id=0;break;case 1:p.instrument=-2;break;case 2:p.instrument=10;break;
          case 3:p.origin=-1;break;case 4:p.origin=3;break;case 5:p.slots=0;break;case 6:p.slots=33;break;
          case 7:p.risk_cents=-1;break;case 8:p.risk_cents=1000000000001;break;case 9:p.margin_cents=-1;break;
          case 10:p.margin_cents=1000000000001;break;case 11:p.id=89;break;case 12:p.slots=-1;break;}
        safety_review(s,r);expect("bad pending exposure cannot be silently released",!r.risk_complete&&!r.margin_complete&&!r.slots_complete&&r.emergency_required&&r.pending_count==2);
        expect("good pending retained despite bad neighbour",r.risk_cents==(v==11?403:503)&&r.margin_cents==(v==11?2000:2050)&&r.slots==(v==11?1:2));
    }
    s=SafetyFixture();s.e.protection.count=0;s.e.valuation_count=0;s.e.pending_count=0;s.e.margin_cents=0;safety_review(s,r);
    expect("empty complete account diagnostic never authorises",r.risk_complete&&r.margin_complete&&r.slots_complete&&r.risk_cents==0&&r.slots==0&&!r.emergency_required&&r.entry_blocked);
    for(long equity:{1L,99L,100L,101L,9999L,10000L,1000000000000L})for(int percent:{10,40,70})
        expect("ceilings round down not up",UstsS2SafetyCeiling(equity,percent)==equity*percent/100);
    for(int extra=0;extra<=1;extra++) {
        s=SafetyFixture();s.e.pending_count=0;s.e.protection.positions[0].quantity=1;
        s.e.protection.positions[0].bid=1001+extra;s.e.protection.positions[0].ask=1002+extra;s.e.protection.positions[0].stop=1;
        s.bind();s.e.valuations[0].tick_unit_cents=1;s.e.valuations[0].cost_cents=0;safety_review(s,r);
        expect("active individual remaining-risk threshold",r.position_risk[0]==1000+extra&&r.individual_breaches==extra);
        s=SafetyFixture();s.e.protection.count=0;s.e.valuation_count=0;s.e.pending[0].risk_cents=1000+extra;safety_review(s,r);
        expect("individual 10 percent equality and one-cent breach",r.individual_breaches==extra&&r.risk_cents==1000+extra);
        s=SafetyFixture();s.e.protection.count=0;s.e.valuation_count=0;s.e.pending_count=4;
        for(int j=0;j<4;j++){s.e.pending[j]=s.e.pending[0];s.e.pending[j].id=100+j;s.e.pending[j].risk_cents=1000;}
        s.e.pending[3].risk_cents+=extra;safety_review(s,r);
        expect("aggregate 40 percent equality and one-cent breach",r.aggregate_breach==(extra==1)&&r.risk_cents==4000+extra);
        s=SafetyFixture();s.e.margin_cents=6950+extra;safety_review(s,r);
        expect("70 percent account plus reserved margin",r.margin_breach==(extra==1)&&r.margin_cents==7000+extra);
        s=SafetyFixture();s.e.pending[0].slots=4+extra;safety_review(s,r);
        expect("five-slot equality and one-slot breach",r.slots_breach==(extra==1)&&r.slots==5+extra);
    }
    s=SafetyFixture();s.e.equity_cents=101;s.e.protection.count=0;s.e.valuation_count=0;s.e.pending[0].risk_cents=11;s.e.margin_cents=21;s.e.pending[0].margin_cents=50;safety_review(s,r);
    expect("fractional-cent limits not rounded into permission",r.individual_breaches==1&&r.margin_breach&&r.margin_cents==71&&r.entry_blocked);
    long out=99;
    expect("checked add exact max",UstsS2SafetyAdd(9223372036854775806,1,out)&&out==9223372036854775807);
    expect("checked add overflow clears output",!UstsS2SafetyAdd(9223372036854775807,1,out)&&out==0);
    expect("checked multiply exact max",UstsS2SafetyMultiply(9223372036854775807,1,out)&&out==9223372036854775807);
    expect("checked multiply overflow clears output",!UstsS2SafetyMultiply(9223372036854775807,2,out)&&out==0);
    expect("checked arithmetic rejects negatives",!UstsS2SafetyAdd(-1,0,out)&&!UstsS2SafetyMultiply(-1,0,out)&&out==0);
    for(int v=0;v<3;v++) {
        s=SafetyFixture();auto &p=s.e.protection.positions[0];auto &a=s.e.valuations[0];p.bid=1000000000000;p.ask=p.bid;p.stop=1;
        if(v==0)p.quantity=1000000000000;
        if(v==1){p.quantity=1000000;a.tick_unit_cents=1000000;}
        if(v==2){p.bid=922337103687;p.ask=p.bid;p.stop=1;p.quantity=10000000;a.tick_unit_cents=1;a.cost_cents=1000000000000;}
        s.bind();safety_review(s,r);
        expect("multiplication and cost overflow never wrap",r.arithmetic_fault&&!r.risk_complete&&!r.position_known[0]&&r.position_risk[0]==0&&r.emergency_required&&r.risk_cents==100);
    }
    s=SafetyFixture();s.e.protection.count=2;s.e.protection.positions[0].bid=500000000001;s.e.protection.positions[0].ask=500000000001;s.e.protection.positions[0].stop=1;s.e.protection.positions[0].quantity=10000000;
    s.e.protection.positions[1]=s.e.protection.positions[0];s.e.protection.positions[1].ticket=18;s.bind();s.e.valuations[0].tick_unit_cents=1;s.e.valuations[0].cost_cents=0;s.e.valuations[1].tick_unit_cents=1;safety_review(s,r);
    expect("aggregate overflow keeps partial known risk not saturation",r.arithmetic_fault&&!r.risk_complete&&r.position_known[0]&&r.position_known[1]&&r.risk_cents==5000000000000000100&&r.aggregate_breach&&r.emergency_required);
    s=SafetyFixture();s.e.protection.count=32;
    for(int j=1;j<32;j++){s.e.protection.positions[j]=s.e.protection.positions[0];s.e.protection.positions[j].ticket=17+j;}
    s.bind();s.e.pending_count=32;
    for(int j=1;j<32;j++){s.e.pending[j]=s.e.pending[0];s.e.pending[j].id=88+j;}
    safety_review(s,r);expect("full account diagnostic capacity above entry budget",r.position_count==32&&r.pending_count==32&&r.slots==64&&r.slots_breach&&r.risk_complete&&r.risk_cents==16003&&r.margin_cents==3600);
    for(int state=0;state<6;state++) {
        FixtureAuthority a;UstsS2RecoveryOwner owner;ProofFixture proof;
        if(state==1||state==2||state==3)proof_seed(a,owner,proof);
        if(state==1)expect("Paper fixture armed",request(a,owner));
        if(state==2){a.head.revision++;UstsS2LifecycleSnapshot view;expect("fault setup",!owner.Read(a,view));}
        if(state==3)owner.Close(a);
        if(state==4){UstsS2RecoveryAuthority absent_root;owner.Open(absent_root,"fixture-account","demo",4);}
        if(state==5){UstsS2RecoveryOwner exporter;proof_seed(a,exporter,proof);expect("diagnostic export fixture",exporter.ExportBackup(a)==USTS_S2_OWNER_BACKUP_EXPORTED);exporter.Close(a);expect("diagnostic fixture",owner.VerifyRetainedBackupOnly(a,"fixture-account","demo",4)==USTS_S2_OWNER_BACKUP_VERIFIED);}
        auto head=a.head;auto disk=files;int io=file_calls,calls=a.calls;bool fault=owner.Faulted();
        s=SafetyFixture();owner.ReviewAccountSafetyOnly(s,"fixture-account","demo",4,3000,100,r);
        expect("joined review independent of owner readiness",s.calls==2&&r.status==USTS_S2_PROTECTION_REVIEWED&&r.risk_cents==503&&r.entry_blocked&&owner.RequestedMode()==USTS_S2_LOCAL_OFF&&owner.SelectedInstrument()==-1);
        expect("joined review no storage root or fault mutation",file_calls==io&&a.calls==calls&&files==disk&&UstsS2SameRecoveryRoot(head,a.head)&&fault==owner.Faulted());
        UstsS2LifecycleSnapshot view;expect("ready state unchanged",owner.Read(a,view)==(state==1));
        expect("management across instruments independent",owner.MayManage(0)&&owner.MayManage(9));owner.Close(a);
    }
    Print("ACCOUNT_SAFETY ",checked," checked; ",failed," failed");return failed?1:0;
}
