class FeatureQuotes : public UstsS2QuoteBatchSource {
public:UstsS2IngressBatch b;
 FeatureQuotes(){UstsS2InitIngressBatch(b);b.scope="fixture-account";b.environment="demo";b.symbol="EURUSD.fixture";b.config=4;b.context=3;}
 void fill(int before,int count){b.before=before;b.after=before+count;b.count=count;
  for(int i=0;i<count;i++){long seq=before+i+1;b.rows[i].sequence=seq;b.rows[i].msc=seq*1000;b.rows[i].bid=100+(seq-1)*10;b.rows[i].ask=b.rows[i].bid+2;}}
 virtual bool Observe(UstsS2IngressBatch &out){out=b;return true;}
};
void feature_seed(UstsS2QuoteIngress &ingress,FeatureQuotes &q,UstsS2IngressReport &out,int count=5){
 UstsS2InitQuoteIngress(ingress,"fixture-account","demo","EURUSD.fixture",4,3,0);q.fill(0,count);
 if(UstsS2IngestQuotes(ingress,q,count*1000,100,out)!=0){Print("FAILED feature seed");std::exit(1);}}
class ReentrantMarketQuotes : public IndexedFixture {
 UstsS2MarketFeatureCycle &cycle;UstsS2RecoveryOwner &owner;SafetyFixture &safety;FixtureAuthority &authority;DailyFixture &daily;
public:bool nested_once=false;UstsS2MarketFeatureReport nested;
 ReentrantMarketQuotes(FeedSink &sink,UstsS2MarketFeatureCycle &c,UstsS2RecoveryOwner &o,SafetyFixture &s,FixtureAuthority &a,DailyFixture &d):IndexedFixture(sink),cycle(c),owner(o),safety(s),authority(a),daily(d){}
 virtual bool Select(const int index){bool result=IndexedFixture::Select(index);if(!nested_once){nested_once=true;
  cycle.Run(owner,safety,sink,authority,daily,*this,"fixture-account","demo",4,3000,100,nested);}return result;}
};
int main(){
 UstsS2CompletedFeatures book;UstsS2QuoteIngress ingress;FeatureQuotes q;UstsS2IngressReport input;UstsS2FeatureReport r;UstsS2FeatureState state;
 feature_seed(ingress,q,input);expect("consume every accepted per-row completion",book.Consume(0,5,input,r)==0&&r.consumed&&r.entry_blocked&&r.fresh&&r.frames[0].known&&r.frames[0].fresh&&r.frames[0].samples==3);
 expect("explainable exact numerators",r.frames[0].net==20&&r.frames[0].path==20&&r.frames[0].high==130&&r.frames[0].low==110&&r.frames[0].prior_high==120&&r.frames[0].prior_low==110&&r.frames[0].structure==1&&r.frames[0].observations==3&&r.frames[0].nominal_msc==3000&&r.frames[0].range_sum==0&&r.frames[0].true_range_sum==20&&!r.frames[1].known);
 expect("cursor replay never reconsumes",book.Consume(0,5,input,r)==2&&!r.consumed&&!r.fresh&&book.State(0,state)&&state.cursor==5&&state.counts[0]==3);
 expect("inspection is historical never fresh",book.Inspect(0,r)&&r.frames[0].known&&!r.frames[0].fresh&&!r.fresh&&!r.consumed);
 {UstsS2CompletedFeatures full;feature_seed(ingress,q,input,64);full.Consume(0,64,input,r);
 expect("rolling bounded windows across every frame",r.fresh&&r.frames[0].samples==8&&r.frames[1].samples==8&&r.frames[2].samples==5&&r.frames[0].net==70&&r.frames[0].path==70&&r.frames[0].nominal_msc==8000&&r.frames[0].structure==1);}
 {UstsS2CompletedFeatures split;UstsS2QuoteIngress stream;UstsS2InitQuoteIngress(stream,"fixture-account","demo","EURUSD.fixture",4,3,0);
 for(int i=0;i<64;i++){q.fill(i,1);UstsS2IngestQuotes(stream,q,(i+1)*1000,100,input);split.Consume(0,i+1,input,r);}
 expect("chunking cannot change final feature sample",r.frames[0].samples==8&&r.frames[1].samples==8&&r.frames[2].samples==5&&r.frames[0].net==70&&r.frames[0].true_range_sum==70);}
 {UstsS2CompletedFeatures warm;feature_seed(ingress,q,input,3);warm.Consume(0,3,input,r);expect("cold partial bucket cannot count toward known features",r.consumed&&!r.fresh&&!r.frames[0].known&&r.frames[0].samples==1);}
 {UstsS2CompletedFeatures gap;feature_seed(ingress,q,input);gap.Consume(0,5,input,r);q.fill(5,4);
 for(int i=0;i<4;i++)q.b.rows[i].msc=10000+i*1000;
 UstsS2IngestQuotes(ingress,q,13000,100,input);gap.Consume(0,9,input,r);
 expect("gaps rewarm all frames without fake samples",r.consumed&&r.frames[0].samples==2&&r.frames[0].net==10&&r.frames[0].low==160&&!r.frames[1].known&&!r.frames[2].known);}
 for(int variant=0;variant<19;variant++){
  UstsS2CompletedFeatures bad;feature_seed(ingress,q,input);bad.Consume(0,5,input,r);q.fill(5,3);UstsS2IngestQuotes(ingress,q,8000,100,input);
  auto &row=input.outputs[2].windows[0];auto &b=row.completed;
  switch(variant){case 0:input.count=65;break;case 1:input.count=0;break;case 2:input.status=2;break;case 3:input.entry_blocked=false;break;case 4:row.width_msc=0;break;case 5:b.present=false;break;case 6:b.interval_number=-1;break;case 7:b.first_msc=0;break;case 8:b.last_msc=b.first_msc-1;break;case 9:b.last_msc=9000;break;case 10:b.low_bid=0;break;case 11:b.high_bid=b.low_bid-1;break;case 12:b.open_bid=b.low_bid-1;break;case 13:b.close_bid=b.high_bid+1;break;case 14:b.max_spread=-1;break;case 15:b.ticks=0;break;case 16:b.ticks=2147483648;break;case 17:row=input.outputs[1].windows[0];break;case 18:input.outputs[2].windows[2].skipped_now=1;break;}
  expect("late malformed data never partially publishes",bad.Consume(0,8,input,r)==1&&!r.fresh&&!r.consumed&&r.entry_blocked&&!r.frames[0].known&&bad.State(0,state)&&state.fault&&state.cursor==5&&state.counts[0]==3);
  feature_seed(ingress,q,input);expect("feature faults never self heal",bad.Consume(0,9,input,r)==1&&!r.consumed&&!bad.Inspect(0,r));
 }
 for(int overflow=0;overflow<2;overflow++){
  UstsS2CompletedFeatures bad;UstsS2InitIngressReport(input);input.status=0;input.count=4;
  for(int i=0;i<4;i++)for(int j=0;j<3;j++){auto &w=input.outputs[i].windows[j];w.width_msc=UstsS2FeatureWidth(j);
   if(j==0){w.completed_now=true;auto &b=w.completed;b.present=true;b.interval_number=i+1;b.first_msc=b.last_msc=(i+1)*1000;b.ticks=1;b.low_bid=1;b.high_bid=USTS_S2_INGRESS_LONG_MAX;b.open_bid=b.close_bid=1;
    if(overflow==1){b.close_bid=i==2?USTS_S2_INGRESS_LONG_MAX:1;b.open_bid=b.close_bid;b.low_bid=b.high_bid=b.close_bid;}}}
  expect("range/path arithmetic overflow refuses atomically",bad.Consume(0,4,input,r)==1&&!r.consumed&&bad.State(0,state)&&state.fault&&state.cursor==0&&state.counts[0]==0);
 }
 long sum=999;expect("checked sum exact max",UstsS2FeatureAdd(USTS_S2_INGRESS_LONG_MAX,0,sum)&&sum==USTS_S2_INGRESS_LONG_MAX);
 expect("checked sum overflow clears output",!UstsS2FeatureAdd(USTS_S2_INGRESS_LONG_MAX,1,sum)&&sum==0);
 expect("diagnostic bounds cleared",!book.State(-1,state)&&!state.valid&&!book.Inspect(10,r)&&!r.fresh);

 for(int mode=0;mode<3;mode++){
  UstsS2CompletedFeatures directed;feature_seed(ingress,q,input);q.fill(0,5);
  for(int i=0;i<5;i++){long price=mode==0?200-i*10:mode==1?100:(i<3?100+i*10:120);q.b.rows[i].bid=price;q.b.rows[i].ask=price+2;}
  UstsS2InitQuoteIngress(ingress,"fixture-account","demo","EURUSD.fixture",4,3,0);UstsS2IngestQuotes(ingress,q,5000,100,input);directed.Consume(0,5,input,r);
  expect("downward flat and equality structures",r.fresh&&r.frames[0].known&&r.frames[0].net==(mode==0?-20:mode==1?0:10)&&r.frames[0].path==(mode==0?20:mode==1?0:10)&&r.frames[0].structure==(mode==0?-1:0));
 }
 {UstsS2CompletedFeatures tr;feature_seed(ingress,q,input);q.fill(0,7);long prices[]={100,110,120,90,95,105,110};
 for(int i=0;i<7;i++){q.b.rows[i].msc=1000+i*500;q.b.rows[i].bid=prices[i];q.b.rows[i].ask=prices[i]+2;}
 UstsS2InitQuoteIngress(ingress,"fixture-account","demo","EURUSD.fixture",4,3,0);UstsS2IngestQuotes(ingress,q,4000,100,input);tr.Consume(0,7,input,r);
 expect("range and previous-close true range distinct",r.fresh&&r.frames[0].samples==2&&r.frames[0].range_sum==40&&r.frames[0].true_range_sum==15&&r.frames[0].observations==4&&r.frames[0].net==15&&r.frames[0].path==15);}
 {UstsS2CompletedFeatures rollback;feature_seed(ingress,q,input);rollback.Consume(0,5,input,r);
 expect("cursor rollback cannot publish measurements",rollback.Consume(0,4,input,r)==1&&rollback.State(0,state)&&state.fault&&state.cursor==5&&state.counts[0]==3);}
 expect("invalid instrument never mutates a valid instrument",book.Consume(-1,9,input,r)==1&&book.Inspect(0,r)&&r.frames[0].samples==3);
 {UstsS2CompletedFeatures empty;expect("empty diagnostics are not measured data",empty.Inspect(0,r)&&!r.fresh&&!r.frames[0].known&&r.frames[0].samples==0);}
 expect("negative arithmetic operands refused",!UstsS2FeatureAdd(-1,1,sum)&&sum==0&&!UstsS2FeatureAdd(1,-1,sum));
 FixtureAuthority a;UstsS2RecoveryOwner owner;SafetyFixture safety;DailyFixture day;FeedSink sink;IndexedFixture quotes(sink);UstsS2MarketFeatureCycle market;UstsS2MarketFeatureReport report;auto config=feed_config();
 expect("wrapper config remains one-shot",market.Configure(config)&&!market.Configure(config));
 for(int index=0;index<10;index++){
  q.fill(0,64);auto identity=quotes.batches[index];quotes.batches[index]=q.b;auto &b=quotes.batches[index];b.scope=identity.scope;b.symbol=identity.symbol;
 }
 for(int round=0;round<3;round++)for(int index=0;index<10;index++){
  if(round==2){auto &b=quotes.batches[index];b.count=0;b.before=b.after=64;}
  safety.calls=0;day.calls=0;market.Run(owner,safety,sink,a,day,quotes,"fixture-account","demo",4,64000,100,report);
  expect("management-feed-feature path remains ordered",report.entered&&report.entry_blocked&&report.feed.instrument==index&&report.feed.management.management_delivered&&quotes.ordered&&sink.calls==round*10+index+1);
  expect("only new accepted completions are fresh",report.features_attempted==(round==0)&&report.features.fresh==(round==0)&&report.features.frames[0].known&&report.features.frames[0].samples==8&&report.features.entry_blocked);
 }
 auto &b=quotes.batches[0];b.count=1;b.before=64;b.after=65;b.rows[0].sequence=65;b.rows[0].msc=64001;b.rows[0].bid=900;b.rows[0].ask=902;
 market.Run(owner,safety,sink,a,day,quotes,"fixture-account","demo",4,64001,100,report);
 expect("fresh quote without completion is not fresh feature",report.features_attempted&&report.features.consumed&&!report.features.fresh&&report.features.frames[0].known&&market.FeatureState(0,state)&&state.cursor==65);
 for(int i=1;i<10;i++)market.Run(owner,safety,sink,a,day,quotes,"fixture-account","demo",4,64001,100,report);
 b.rows[0].bid++;market.Run(owner,safety,sink,a,day,quotes,"fixture-account","demo",4,64001,100,report);
 expect("failed feed only exposes historical feature diagnostics",report.feed.quotes.status==1&&!report.features_attempted&&!report.features.fresh&&report.features.frames[0].known&&report.entry_blocked);
 {UstsS2MarketFeatureCycle x;FeedSink out;x.Configure(config);ReentrantMarketQuotes source(out,x,owner,safety,a,day);
 x.Run(owner,safety,out,a,day,source,"fixture-account","demo",4,3000,100,report);
 expect("wrapper reentrancy does no nested work",report.features_attempted&&out.calls==1&&!source.nested.entered&&!source.nested.feed.entered&&!source.nested.features_attempted&&source.nested.entry_blocked);}
 Print("MARKET_FEATURES ",checked," checked; ",failed," failed");return failed?1:0;
}
