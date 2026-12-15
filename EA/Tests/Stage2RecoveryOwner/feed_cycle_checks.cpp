int main(){
 FixtureAuthority a;UstsS2RecoveryOwner owner;ProofFixture proof;DailyFixture day;SafetyFixture safety;FeedSink sink;UstsS2FeedCycleReport r;UstsS2FeedStatus status;
 UstsS2FeedManagementCycle cycle;IndexedFixture quotes(sink);auto config=feed_config();
 expect("cold feed diagnostics refuse and clear",!cycle.FeedStatus(0,status)&&!status.valid&&status.fault&&status.symbol=="");
 feed_run(cycle,owner,safety,sink,a,day,quotes,r);
 expect("unconfigured still delivers management without quotes",r.entered&&r.entry_blocked&&r.management.management_delivered&&sink.calls==1&&!r.feed_attempted&&r.instrument==-1&&!r.management.daily.accepted);
 expect("cold configuration one shot",cycle.Configure(config)&&!cycle.Configure(config));
 for(int round=0;round<3;round++)for(int index=0;index<10;index++){
  if(round==2){auto &b=quotes.batches[index];b.count=0;b.before=b.after=1;}
  feed_run(cycle,owner,safety,sink,a,day,quotes,r);
  expect("one exact round-robin slot per cycle",r.entered&&r.entry_blocked&&r.management.management_delivered&&r.instrument==index&&r.feed_attempted&&r.selected&&quotes.ordered&&quotes.selections[index]==round+1&&quotes.reads[index]==(round+1)*2);
  expect("fresh replay idle statuses distinct",r.quotes.status==(round==0?0:round==1?2:3)&&r.quotes.count==(round==0?1:0)&&r.quotes.entry_blocked);
  expect("per-symbol cursor isolation",cycle.FeedStatus(index,status)&&status.valid&&!status.fault&&status.cursor==1&&status.last_msc==3000&&status.symbol==config.symbols[index]);
 }
 expect("invalid diagnostic index scrubbed",!cycle.FeedStatus(10,status)&&!status.valid&&status.cursor==0&&!cycle.FeedStatus(-1,status));
 for(int variant=0;variant<10;variant++){
  UstsS2FeedManagementCycle x;auto bad=feed_config();
  switch(variant){case 0:bad.scope="";break;case 1:bad.scope=string(65,'x');break;case 2:bad.environment="live";break;case 3:bad.config=0;break;case 4:bad.context=0;break;case 5:bad.symbols[9]="";break;case 6:bad.symbols[9]=string(65,'x');break;case 7:bad.symbols[9]=bad.symbols[0];break;case 8:bad.floors[9]=-1;break;case 9:bad.symbols[0]="";break;}
  expect("invalid config cannot be retried or expose feeds",!x.Configure(bad)&&!x.Configure(config)&&!x.FeedStatus(0,status));
 }
 for(int fault=0;fault<4;fault++){
  UstsS2FeedManagementCycle x;FeedSink out;IndexedFixture q(out);x.Configure(config);
  if(fault==0)q.failed_selection=0;
  if(fault==1)q.failed_read=0;
  if(fault==2)q.changed=0;
  if(fault==3)q.batches[0].symbol="wrong-symbol";
  for(int index=0;index<20;index++){
   feed_run(x,owner,safety,out,a,day,q,r);
   expect("faulted feed never starves nine peers",r.management.management_delivered&&q.ordered&&r.instrument==index%10&&out.calls==index+1&&r.entry_blocked);
   if(index%10==0)expect("fault remains local without automatic retry",x.FeedStatus(0,status)&&status.fault&&status.cursor==0&&r.quotes.status==1&&(index==0?r.feed_attempted:!r.feed_attempted)&&q.selections[0]==1);
   else expect("healthy peer advances independently",r.quotes.status==(index<10?0:2)&&r.feed_attempted&&x.FeedStatus(index%10,status)&&!status.fault&&status.cursor==1);
  }
 }
 {UstsS2FeedManagementCycle x;FeedSink out;IndexedFixture q(out);x.Configure(config);UstsS2IndexedQuoteSource absent;
 x.Run(owner,safety,out,a,day,absent,"fixture-account","demo",4,3000,100,r);
 expect("default indexed source faults one feed",r.management.management_delivered&&r.feed_attempted&&!r.selected&&x.FeedStatus(0,status)&&status.fault);}
 for(int mismatch=0;mismatch<3;mismatch++){
  UstsS2FeedManagementCycle x;FeedSink out;IndexedFixture q(out);x.Configure(config);string scope="fixture-account",environment="demo";long version=4;
  if(mismatch==0)scope="other";
  if(mismatch==1)environment="paper";
  if(mismatch==2)version=5;
  x.Run(owner,safety,out,a,day,q,scope,environment,version,3000,100,r);
  expect("context mismatch leaves feed schedule untouched",r.management.management_delivered&&!r.feed_attempted&&r.instrument==-1&&out.calls==1);
  feed_run(x,owner,safety,out,a,day,q,r);expect("first matching context starts at zero",r.instrument==0&&r.quotes.status==0&&q.ordered);
 }
 {UstsS2FeedManagementCycle x;FeedSink out;IndexedFixture q(out);x.Configure(config);out.accept=false;
 feed_run(x,owner,safety,out,a,day,q,r);expect("analysis cannot upgrade sink refusal",!r.management.management_delivered&&r.management.assessment_required&&r.quotes.status==0&&r.entry_blocked);}
 {UstsS2FeedManagementCycle x;FeedSink out;x.Configure(config);ReentrantIndexed q(out,x,owner,safety,a,day);
 feed_run(x,owner,safety,out,a,day,q,r);expect("nested feed run does zero management or quote work",r.quotes.status==0&&out.calls==1&&q.reads[0]==2&&q.selections[0]==1&&!q.nested.entered&&!q.nested.management.entered&&!q.nested.feed_attempted&&q.nested.entry_blocked);}
 {UstsS2RecoveryOwner healthy;DailyFixture d;daily_seed(a,healthy,proof,d);UstsS2FeedManagementCycle x;FeedSink out;IndexedFixture q(out);x.Configure(config);request(a,healthy);
 feed_run(x,healthy,safety,out,a,d,q,r);expect("durable management and ingress both integrated",r.management.daily.accepted&&r.management.audit_result==USTS_S2_OWNER_COMMITTED&&r.management.audit_ack==2&&r.quotes.status==0&&q.ordered&&healthy.RequestedMode()==USTS_S2_LOCAL_OFF&&healthy.SelectedInstrument()==-1);}
 {UstsS2FeedManagementCycle x;FeedSink out;IndexedFixture q(out);auto c=feed_config();c.floors[0]=5;x.Configure(c);
 feed_run(x,owner,safety,out,a,day,q,r);expect("supplied floor not silently lowered",r.quotes.status==1&&x.FeedStatus(0,status)&&status.fault&&status.cursor==5);}
 Print("FEED_CYCLE ",checked," checked; ",failed," failed");return failed?1:0;
}
