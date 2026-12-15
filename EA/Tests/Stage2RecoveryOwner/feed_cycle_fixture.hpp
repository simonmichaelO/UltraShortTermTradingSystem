UstsS2FeedConfiguration feed_config(){UstsS2FeedConfiguration c;c.scope="fixture-account";c.environment="demo";c.config=4;c.context=3;
 const char *names[]={"EURUSD.fixture","GBPUSD.fixture","USDJPY.fixture","USDCHF.fixture","USDCAD.fixture","AUDUSD.fixture","NZDUSD.fixture","XAUUSD.fixture","BTCUSD.fixture","ETHUSD.fixture"};
 for(int i=0;i<10;i++){c.symbols[i]=names[i];c.floors[i]=0;}return c;}
class FeedSink : public UstsS2ManagementReportSink {
public:int calls=0;bool accept=true;
 virtual bool Deliver(const UstsS2AccountSafetyReport &r){calls++;return accept&&r.entry_blocked;}
};
class IndexedFixture : public UstsS2IndexedQuoteSource {
public:
 FeedSink &sink;UstsS2IngressBatch batches[10];int reads[10]={},selections[10]={};
 int active=-1,failed_selection=-1,failed_read=-1,changed=-1,last_sink=0;bool ordered=true;
 IndexedFixture(FeedSink &s):sink(s){auto c=feed_config();for(int i=0;i<10;i++){
  auto &b=batches[i];UstsS2InitIngressBatch(b);b.scope=c.scope;b.environment=c.environment;b.symbol=c.symbols[i];b.config=c.config;b.context=c.context;
  b.before=0;b.after=1;b.count=1;b.rows[0].sequence=1;b.rows[0].msc=3000;b.rows[0].bid=100+i;b.rows[0].ask=102+i;}}
 virtual bool Select(const int index){ordered=ordered&&sink.calls>last_sink;last_sink=sink.calls;
  if(index<0||index>=10){return false;}active=index;selections[index]++;return index!=failed_selection;}
 virtual bool Observe(UstsS2IngressBatch &b){if(active<0||active>=10){return false;}reads[active]++;b=batches[active];
  if(active==failed_read){return false;}if(active==changed&&reads[active]%2==0){b.rows[0].bid++;}return true;}
};
void feed_run(UstsS2FeedManagementCycle &cycle,UstsS2RecoveryOwner &o,SafetyFixture &s,FeedSink &sink,FixtureAuthority &a,DailyFixture &d,IndexedFixture &q,UstsS2FeedCycleReport &r,long now=3000){
 s.calls=0;d.calls=0;cycle.Run(o,s,sink,a,d,q,"fixture-account","demo",4,now,100,r);
}
class ReentrantIndexed : public IndexedFixture {
 UstsS2FeedManagementCycle &cycle;UstsS2RecoveryOwner &owner;SafetyFixture &safety;FixtureAuthority &authority;DailyFixture &daily;
public:bool nested_once=false;UstsS2FeedCycleReport nested;
 ReentrantIndexed(FeedSink &sink,UstsS2FeedManagementCycle &c,UstsS2RecoveryOwner &o,SafetyFixture &s,FixtureAuthority &a,DailyFixture &d):IndexedFixture(sink),cycle(c),owner(o),safety(s),authority(a),daily(d){}
 virtual bool Select(const int index){bool result=IndexedFixture::Select(index);if(!nested_once){nested_once=true;
  cycle.Run(owner,safety,sink,authority,daily,*this,"fixture-account","demo",4,3000,100,nested);}return result;}
};
