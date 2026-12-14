// Supplied-fiction combined source, never an authenticated broker/valuation provider.
class SafetyFixture: public UstsS2AccountSafetySource {
public:
    UstsS2AccountSafetyObservation e;
    int calls=0,fail_at=0,change=0;
    SafetyFixture() {
        UstsS2InitAccountSafetyObservation(e);ProtectionFixture p;e.protection=p.e;
        e.equity_cents=10000;e.margin_cents=2000;e.valuation_count=1;e.pending_coverage=true;e.pending_count=1;
        bind();e.valuations[0].tick_unit_cents=2;e.valuations[0].cost_cents=3;
        auto &q=e.pending[0];q.id=88;q.instrument=8;q.origin=2;q.slots=1;q.known=true;
        q.risk_cents=100;q.margin_cents=50;
    }
    void bind() {
        e.valuation_count=e.protection.count;
        for(int i=0;i<e.protection.count;i++) {
            auto &v=e.valuations[i];auto &p=e.protection.positions[i];v.ticket=p.ticket;v.quantity=p.quantity;
            v.stop=p.stop;v.bid=p.bid;v.ask=p.ask;v.valuation_msc=e.protection.observed_msc;
            if(v.tick_unit_cents==0)v.tick_unit_cents=2;
        }
    }
    virtual bool Observe(UstsS2AccountSafetyObservation &out) {
        calls++;out=e;if(calls==fail_at)return false;
        if(calls==2) {
            auto &v=out.valuations[0];auto &p=out.pending[0];
            switch(change) {
              case 1:out.equity_cents++;break;case 2:out.margin_cents++;break;
              case 3:out.valuation_count++;break;case 4:out.pending_coverage=false;break;case 5:out.pending_count++;break;
              case 6:v.ticket++;break;case 7:v.quantity++;break;case 8:v.stop++;break;
              case 9:v.bid++;break;case 10:v.ask++;break;case 11:v.valuation_msc--;break;
              case 12:v.tick_unit_cents++;break;case 13:v.cost_cents++;break;
              case 14:p.id++;break;case 15:p.instrument=0;break;case 16:p.origin=0;break;
              case 17:p.slots++;break;case 18:p.known=false;break;case 19:p.cancel_requested=true;break;
              case 20:p.risk_cents++;break;case 21:p.margin_cents++;break;
            }
            if(change>=22){ProtectionFixture altered;altered.e=out.protection;altered.calls=1;altered.change=change-21;altered.Observe(out.protection);}
        }
        return true;
    }
};
void safety_review(SafetyFixture &s,UstsS2AccountSafetyReport &r) {
    s.calls=0;UstsS2ReviewAccountSafety(s,"fixture-account","demo",4,3000,100,r);
}
