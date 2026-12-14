class CycleSink : public UstsS2ManagementReportSink {
public:
 FixtureAuthority &authority;DailyFixture &daily;SafetyFixture &safety;
 int calls=0,expected_reads=0,expected_writes=0;bool accept=true,ordered=false;
 UstsS2AccountSafetyReport delivered;
 CycleSink(FixtureAuthority &a,DailyFixture &d,SafetyFixture &s):authority(a),daily(d),safety(s){arm();}
 void arm(){expected_reads=authority.reads;expected_writes=writes;ordered=false;}
 virtual bool Deliver(const UstsS2AccountSafetyReport &r){calls++;delivered=r;
  ordered=authority.reads==expected_reads&&writes==expected_writes&&daily.calls==0&&safety.calls==2;
  return accept;}
};
class ReentrantSink : public CycleSink {
 UstsS2ManagementCycle &cycle;UstsS2RecoveryOwner &owner;
public:
 UstsS2ManagementCycleReport nested;
 ReentrantSink(FixtureAuthority &a,DailyFixture &d,SafetyFixture &s,UstsS2ManagementCycle &c,UstsS2RecoveryOwner &o):CycleSink(a,d,s),cycle(c),owner(o){}
 virtual bool Deliver(const UstsS2AccountSafetyReport &r){
  bool result=CycleSink::Deliver(r);cycle.Run(owner,safety,*this,authority,daily,"fixture-account","demo",4,3000,100,nested);return result;
 }
};
