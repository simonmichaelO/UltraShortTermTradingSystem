// Supplied-fiction test provider, NOT a production/authenticated observation source.
class ProtectionFixture: public UstsS2ProtectionSource {
public:
    UstsS2ProtectionObservation e;
    int calls=0,fail_at=0,change=0;
    ProtectionFixture() {
        UstsS2InitProtectionObservation(e);e.valid=true;e.account_scope="fixture-account";
        e.environment="demo";e.config_version=4;e.revision=7;e.observed_msc=3000;
        e.whole_account=true;e.connected=true;e.count=1;
        auto &p=e.positions[0];p.ticket=17;p.instrument=9;p.origin=0;p.side=1;p.quantity=2;
        p.bid=1000;p.ask=1002;p.stop=900;p.candidate=950;p.stop_distance=10;p.freeze_distance=5;
        p.position_msc=3000;p.quote_msc=3000;p.candidate_msc=3000;
    }
    virtual bool Observe(UstsS2ProtectionObservation &out) {
        calls++;out=e;
        if(calls==fail_at)return false;
        if(calls==2) {
            auto &p=out.positions[0];
            switch(change) {
              case 1:out.valid=false;break;case 2:out.account_scope="changed";break;
              case 3:out.environment="paper";break;case 4:out.config_version++;break;
              case 5:out.revision++;break;case 6:out.observed_msc++;break;
              case 7:out.whole_account=false;break;case 8:out.connected=false;break;
              case 9:out.count++;break;case 10:p.ticket++;break;case 11:p.instrument=8;break;
              case 12:p.origin=2;break;case 13:p.side=-1;break;case 14:p.quantity++;break;
              case 15:p.bid++;break;case 16:p.ask++;break;case 17:p.stop++;break;
              case 18:p.candidate++;break;case 19:p.stop_distance++;break;case 20:p.freeze_distance++;break;
              case 21:p.position_msc--;break;case 22:p.quote_msc--;break;case 23:p.candidate_msc--;break;
            }
        }
        return true;
    }
};
void review(ProtectionFixture &p,UstsS2ProtectionReport &r) {
    p.calls=0;UstsS2ReviewProtection(p,"fixture-account","demo",4,3000,100,r);
}
