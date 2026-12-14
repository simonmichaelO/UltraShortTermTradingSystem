#include <sstream>
int checked=0,failed=0;
void expect(const char *name,bool ok){checked++;if(!ok){failed++;std::cout<<"FAILED "<<name<<"\n";}}
string bucket_text(const UstsS2QuoteBucket &b){std::ostringstream o;o<<b.present<<' '<<b.interval_number<<' '<<b.first_msc<<' '<<b.last_msc<<' '<<b.open_bid<<' '<<b.high_bid<<' '<<b.low_bid<<' '<<b.close_bid<<' '<<b.max_spread<<' '<<b.ticks<<' ';return o.str();}
string pipeline_text(const UstsS2TickPipeline &p){std::ostringstream o;o<<p.ready<<' '<<p.last_msc<<' ';for(auto &w:p.windows)o<<w.width_msc<<' '<<w.completed_now<<' '<<w.skipped_now<<' '<<bucket_text(w.forming)<<bucket_text(w.completed);return o.str();}
class QuoteFixture:public UstsS2QuoteBatchSource{
public:
 UstsS2IngressBatch b;int calls=0,fail_at=0,change=0;
 QuoteFixture(){UstsS2InitIngressBatch(b);b.scope="fixture";b.environment="demo";b.symbol="EURUSD.fixture";b.config=4;b.context=3;b.before=0;b.after=3;b.count=3;
  for(int i=0;i<3;i++){b.rows[i].sequence=i+1;b.rows[i].msc=(i+1)*1000;b.rows[i].bid=100+i;b.rows[i].ask=101+i;}}
 virtual bool Observe(UstsS2IngressBatch &out){calls++;out=b;if(calls==fail_at)return false;
  if(calls==2)switch(change){case 1:out.scope+="x";break;case 2:out.environment="paper";break;case 3:out.symbol+="x";break;case 4:out.config++;break;case 5:out.context++;break;case 6:out.before++;break;case 7:out.after++;break;case 8:out.count++;break;case 9:out.rows[0].sequence++;break;case 10:out.rows[0].msc++;break;case 11:out.rows[0].bid++;break;case 12:out.rows[0].ask++;break;case 13:out.count=65;break;}
  return true;}
};
void seed(UstsS2QuoteIngress &s,long floor=0){if(!UstsS2InitQuoteIngress(s,"fixture","demo","EURUSD.fixture",4,3,floor)){std::cout<<"FAILED seed\n";std::exit(1);}}
bool scrubbed(const UstsS2IngressReport &r){if(r.status!=1||!r.entry_blocked||r.count!=0)return false;for(auto &out:r.outputs)for(auto &w:out.windows)if(w.completed_now||w.skipped_now||w.completed.present||w.forming.present||w.width_msc)return false;return true;}
int main(){
 UstsS2QuoteIngress s;UstsS2IngressReport r;QuoteFixture f;seed(s);
 expect("whole batch accepted exactly twice read",UstsS2IngestQuotes(s,f,3000,100,r)==0&&r.status==0&&r.entry_blocked&&r.count==3&&f.calls==2&&s.cursor==3&&s.cached&&!s.fault);
 expect("all intermediate completions retained",!r.outputs[0].windows[0].completed_now&&r.outputs[1].windows[0].completed_now&&r.outputs[1].windows[0].completed.close_bid==100&&r.outputs[2].windows[0].completed_now&&r.outputs[2].windows[0].completed.close_bid==101);
 auto old=pipeline_text(s.pipeline);auto cache=s.last;f.calls=0;
 expect("exact replay emits no new rows",UstsS2IngestQuotes(s,f,3000,100,r)==2&&r.count==0&&r.entry_blocked&&pipeline_text(s.pipeline)==old&&s.cursor==3&&!s.fault);
 f.b.count=0;f.b.before=f.b.after=3;f.calls=0;
 expect("idle does not fabricate close or time",UstsS2IngestQuotes(s,f,9000,100,r)==3&&r.count==0&&pipeline_text(s.pipeline)==old&&UstsS2SameIngressBatch(s.last,cache));
 f=QuoteFixture();f.b.rows[0].bid++;old=pipeline_text(s.pipeline);
 expect("changed replay faults without overwrite",UstsS2IngestQuotes(s,f,3000,100,r)==1&&scrubbed(r)&&s.fault&&pipeline_text(s.pipeline)==old&&s.cursor==3);
 f=QuoteFixture();expect("fault never self heals",UstsS2IngestQuotes(s,f,3000,100,r)==1&&f.calls==0&&scrubbed(r));
 for(int change=1;change<=13;change++){
  seed(s);f=QuoteFixture();f.change=change;old=pipeline_text(s.pipeline);
  expect("every second-read active field checked",UstsS2IngestQuotes(s,f,3000,100,r)==1&&f.calls==2&&s.fault&&s.cursor==0&&!s.cached&&pipeline_text(s.pipeline)==old&&scrubbed(r));
 }
 for(int variant=0;variant<22;variant++){
  seed(s);f=QuoteFixture();long now=3000,age=100;
  switch(variant){case 0:f.fail_at=1;break;case 1:f.fail_at=2;break;case 2:f.b.count=-1;break;case 3:f.b.count=65;break;case 4:f.b.scope="other";break;case 5:f.b.environment="paper";break;case 6:f.b.symbol="EURUSD";break;case 7:f.b.config++;break;case 8:f.b.context++;break;case 9:f.b.before=-1;break;case 10:f.b.after++;break;case 11:f.b.rows[0].sequence=0;break;case 12:f.b.rows[1].sequence++;break;case 13:f.b.rows[1].msc=999;break;case 14:f.b.rows[2].msc=3001;break;case 15:f.b.rows[0].bid=0;break;case 16:f.b.rows[0].ask=99;break;case 17:f.b.rows[2].msc=0;break;case 18:now=3101;break;case 19:age=0;break;case 20:age=60001;break;case 21:now=0;break;}
  old=pipeline_text(s.pipeline);expect("invalid batch is atomic sticky fault",UstsS2IngestQuotes(s,f,now,age,r)==1&&s.fault&&s.cursor==0&&!s.cached&&pipeline_text(s.pipeline)==old&&scrubbed(r));
 }
 seed(s);f=QuoteFixture();f.b.rows[1].msc=1000;f.b.rows[2].msc=1000;
 expect("same-ms distinct IDs are distinct observations",UstsS2IngestQuotes(s,f,1000,100,r)==0&&s.pipeline.windows[0].forming.ticks==3&&!r.outputs[2].windows[0].completed_now);
 seed(s);f=QuoteFixture();expect("freshness equality accepted",UstsS2IngestQuotes(s,f,3100,100,r)==0);
 seed(s);f=QuoteFixture();f.b.count=64;f.b.after=64;
 for(int i=0;i<64;i++){f.b.rows[i].sequence=i+1;f.b.rows[i].msc=(i+1)*1000;f.b.rows[i].bid=100+i;f.b.rows[i].ask=102+i;}
 expect("capacity64 accepted without truncated pulses",UstsS2IngestQuotes(s,f,64000,100,r)==0&&r.count==64&&s.cursor==64);
 for(int i=1;i<64;i++)expect("each one-second completion in order",r.outputs[i].windows[0].completed_now&&r.outputs[i].windows[0].completed.close_bid==99+i);
 expect("all frame completions at ten seconds",r.outputs[9].windows[0].completed_now&&r.outputs[9].windows[1].completed_now&&r.outputs[9].windows[2].completed_now);
 seed(s);f=QuoteFixture();f.b.rows[2].msc=10000;
 expect("missing intervals counted not synthesized",UstsS2IngestQuotes(s,f,10000,100,r)==0&&r.outputs[2].windows[0].skipped_now==7&&r.outputs[2].windows[1].skipped_now==1&&r.outputs[2].windows[2].skipped_now==0);
 seed(s,USTS_S2_INGRESS_LONG_MAX-1);f=QuoteFixture();f.b.count=1;f.b.before=USTS_S2_INGRESS_LONG_MAX-1;f.b.after=USTS_S2_INGRESS_LONG_MAX;f.b.rows[0].sequence=USTS_S2_INGRESS_LONG_MAX;
 expect("exact max cursor accepted",UstsS2IngestQuotes(s,f,1000,100,r)==0&&s.cursor==USTS_S2_INGRESS_LONG_MAX);
 f.b.before=USTS_S2_INGRESS_LONG_MAX;f.b.rows[0].sequence=0;f.calls=0;old=pipeline_text(s.pipeline);
 expect("cursor overflow refused before arithmetic",UstsS2IngestQuotes(s,f,1000,100,r)==1&&s.cursor==USTS_S2_INGRESS_LONG_MAX&&pipeline_text(s.pipeline)==old&&scrubbed(r));
 seed(s);f=QuoteFixture();f.b.count=1;f.b.after=1;f.b.rows[0].msc=USTS_S2_INGRESS_LONG_MAX;f.b.rows[0].bid=USTS_S2_INGRESS_LONG_MAX-1;f.b.rows[0].ask=USTS_S2_INGRESS_LONG_MAX;
 expect("max timestamp and price do not overflow",UstsS2IngestQuotes(s,f,USTS_S2_INGRESS_LONG_MAX,100,r)==0);
 seed(s);f=QuoteFixture();UstsS2QuoteBatchSource absent;old=pipeline_text(s.pipeline);
 expect("default provider refuses",UstsS2IngestQuotes(s,absent,3000,100,r)==1&&s.fault&&pipeline_text(s.pipeline)==old&&scrubbed(r));
 seed(s);f=QuoteFixture();f.b.count=0;f.b.after=0;f.b.before=1;old=pipeline_text(s.pipeline);
 expect("malformed empty batch cannot advance",UstsS2IngestQuotes(s,f,3000,100,r)==1&&scrubbed(r)&&pipeline_text(s.pipeline)==old);
 seed(s);f=QuoteFixture();UstsS2IngestQuotes(s,f,3000,100,r);s.pipeline.windows[2].width_msc=0;old=pipeline_text(s.pipeline);f.b.before=3;f.b.after=6;f.calls=0;
 for(int i=0;i<3;i++){f.b.rows[i].sequence=4+i;f.b.rows[i].msc=4000+i;}
 expect("pipeline rejection preserves entire batch",UstsS2IngestQuotes(s,f,4002,100,r)==1&&scrubbed(r)&&s.cursor==3&&pipeline_text(s.pipeline)==old&&UstsS2SameIngressBatch(s.last,cache));

 const char *symbols[]={"EURUSD","GBPUSD","USDJPY","USDCHF","USDCAD","AUDUSD","NZDUSD","XAUUSD","BTCUSD","ETHUSD"};
 for(auto symbol:symbols){f=QuoteFixture();f.b.symbol=string(symbol)+".fixture";UstsS2InitQuoteIngress(s,"fixture","demo",f.b.symbol,4,3,0);
 expect("ten independently bound symbols supported",UstsS2IngestQuotes(s,f,3000,100,r)==0&&s.symbol==f.b.symbol&&s.cursor==3);}
 for(int variant=0;variant<8;variant++){
  string scope="fixture",symbol="EURUSD.fixture",environment="demo";long config=4,context=3,floor=0;
  switch(variant){case 0:scope="";break;case 1:scope=string(65,'x');break;case 2:symbol="";break;case 3:symbol=string(65,'x');break;case 4:environment="live";break;case 5:config=0;break;case 6:context=0;break;case 7:floor=-1;break;}
  f=QuoteFixture();expect("invalid fresh setup never consumes source",!UstsS2InitQuoteIngress(s,scope,environment,symbol,config,context,floor)&&UstsS2IngestQuotes(s,f,3000,100,r)==1&&f.calls==0&&scrubbed(r));
 }
 seed(s);f=QuoteFixture();f.b.before=1;f.b.after=4;for(int i=0;i<3;i++)f.b.rows[i].sequence=i+2;old=pipeline_text(s.pipeline);
 expect("source cursor gap never silently resynchronizes",UstsS2IngestQuotes(s,f,3000,100,r)==1&&s.cursor==0&&pipeline_text(s.pipeline)==old&&scrubbed(r));
 seed(s);f=QuoteFixture();UstsS2IngestQuotes(s,f,3000,100,r);s.pipeline.windows[0].forming.ticks=USTS_S2_TICK_COUNT_MAX;old=pipeline_text(s.pipeline);
 f.b.before=3;f.b.after=4;f.b.count=1;f.b.rows[0].sequence=4;f.b.rows[0].msc=3000;f.calls=0;
 expect("pipeline capacity refusal remains batch atomic",UstsS2IngestQuotes(s,f,3000,100,r)==1&&s.cursor==3&&pipeline_text(s.pipeline)==old&&scrubbed(r));
 seed(s);f=QuoteFixture();f.b.count=0;f.b.before=f.b.after=1;
 expect("shape-valid empty cursor mismatch refused",UstsS2IngestQuotes(s,f,3000,100,r)==1&&s.cursor==0&&scrubbed(r));
 Print("QUOTE_INGRESS ",checked," checked; ",failed," failed");return failed?1:0;
}
