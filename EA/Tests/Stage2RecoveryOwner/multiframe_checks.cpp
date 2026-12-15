class MfQuotes : public UstsS2QuoteBatchSource {
public:
 UstsS2IngressBatch b;
 MfQuotes(){UstsS2InitIngressBatch(b);b.scope="fixture-account";b.environment="demo";b.symbol="EURUSD.fixture";b.config=4;b.context=3;}
 void fill_10s(long start_seq,int count,long start_msc,int mode=0){
  b.before=start_seq-1;b.after=start_seq+count-1;b.count=count;
  for(int i=0;i<count;i++){
   long seq=start_seq+i;
   b.rows[i].sequence=seq;
   b.rows[i].msc=start_msc+(long)i*10000;
   long bid=mode==0?(1000+seq*2):mode==1?(50000-seq*2):2000;
   b.rows[i].bid=bid;b.rows[i].ask=bid+3+(seq%4);
  }
 }
 virtual bool Observe(UstsS2IngressBatch &out){out=b;return true;}
};
int feed_stream(UstsS2QuoteIngress &ing,MfQuotes &q,UstsS2MultiFrameContext &mf,int slot,
                long &seq,long &msc,int total,int chunk,int mode,UstsS2MfReport &r){
 int status=0;
 int done=0;
 while(done<total){
  int n=(total-done)<chunk?(total-done):chunk;
  q.fill_10s(seq,n,msc,mode);
  UstsS2IngressReport ir;
  long end_msc=msc+(long)(n-1)*10000;
  if(UstsS2IngestQuotes(ing,q,end_msc,100,ir)!=0){Print("FAILED mf ingress seed");std::exit(1);}
  seq+=n;msc+=(long)n*10000;done+=n;
  status=mf.Consume(slot,seq-1,ir,r);
 }
 return status;
}
int main(){
 // 1. Cold-start partial-bar exclusion & exact M1 aligned completion.
 {
  UstsS2MultiFrameContext mf;UstsS2QuoteIngress ing;MfQuotes q;UstsS2MfReport r;UstsS2MfState st;
  UstsS2InitQuoteIngress(ing,"fixture-account","demo","EURUSD.fixture",4,3,0);
  long seq=1,msc=10000; // starts at 10s interval 1 (mid M1 bar 0)
  // Feed 12 quotes (msc 10000..120000): completes 10s intervals 1..11.
  // Int 1 primes; ints 2..5 mid-M1 ignored; ints 6..11 form & complete M1 bar 1 (samples=1, !known).
  expect("cold partial bar excluded and 1st aligned M1 completes",
   feed_stream(ing,q,mf,0,seq,msc,12,12,0,r)==0&&r.consumed&&r.entry_blocked&&!r.fresh&&!r.frames[0].known&&r.frames[0].samples==1&&!r.lower_known&&!r.h1_known);
  // Feed 6 more quotes (msc 130000..180000): completes 10s intervals 12..17 -> M1 bar 2 complete!
  expect("second aligned M1 bar makes M1 known and fresh",
   feed_stream(ing,q,mf,0,seq,msc,6,6,0,r)==0&&r.consumed&&r.fresh&&r.frames[0].known&&r.frames[0].fresh&&r.frames[0].samples==2&&!r.lower_known&&!r.h1_known);
  // Bar 1: intervals 6..11 -> seqs 6..11 -> bids 1012..1022 (range=10), max_spread=6 (seq 7%4=3 -> 6)
  // Bar 2: intervals 12..17 -> seqs 12..17 -> bids 1024..1034 (range=10), prior close=1022, tr=max(10,|1034-1022|=12,|1024-1022|=2)=12
  expect("exact M1 explainable integer measurements",
   r.frames[0].net==12&&r.frames[0].path==12&&r.frames[0].low==1012&&r.frames[0].high==1034
   &&r.frames[0].prior_low==1012&&r.frames[0].prior_high==1022&&r.frames[0].structure==1
   &&r.frames[0].observations==12&&r.frames[0].nominal_msc==120000&&r.frames[0].range_sum==20
   &&r.frames[0].true_range_sum==12&&r.frames[0].max_spread==6);
  // Inspect is strictly historical (never fresh).
  UstsS2MfReport insp;
  expect("inspect is historical never fresh",mf.Inspect(0,insp)&&insp.status==3&&!insp.consumed&&!insp.fresh&&insp.frames[0].known&&!insp.frames[0].fresh&&insp.frames[0].samples==2);
  expect("state tracks cursor and frame counts",mf.State(0,st)&&st.valid&&!st.fault&&st.cursor==18&&st.counts[0]==2&&st.counts[1]==0&&st.counts[2]==0&&st.counts[3]==0);
  // Replay same cursor returns 2 without mutating retained bars.
  UstsS2IngressReport dummy;UstsS2InitIngressReport(dummy);dummy.status=0;dummy.count=1;
  expect("cursor replay returns 2 without consuming",mf.Consume(0,18,dummy,r)==2&&!r.consumed&&!r.fresh&&mf.State(0,st)&&st.cursor==18&&st.counts[0]==2);
 }
 // 2. M1 + M3 + M5 lower_known WITHOUT H1 (H1 strictly optional).
 {
  UstsS2MultiFrameContext mf;UstsS2QuoteIngress ing;MfQuotes q;UstsS2MfReport r;
  UstsS2InitQuoteIngress(ing,"fixture-account","demo","EURUSD.fixture",4,3,0);
  long seq=1,msc=10000;
  // 100 consecutive 10s quotes -> ints 1..99: M5 bar 1 (30..59) & bar 2 (60..89) complete; M3 bars complete; H1 still 0!
  expect("lower frames known while optional H1 still unknown",
   feed_stream(ing,q,mf,1,seq,msc,100,50,0,r)==0&&r.lower_known&&r.frames[0].known&&r.frames[1].known&&r.frames[2].known&&!r.h1_known&&r.h1_bias==0&&r.frames[0].samples==8&&r.frames[1].samples==4&&r.frames[2].samples==2);
  // Rolling M1 cap stays strictly at 8 bars even after 16 M1 bars.
  expect("rolling M1 capped at 8 bars",r.frames[0].samples==8&&r.frames[0].nominal_msc==480000);
 }
 // 3. Chunking invariance (1-row batches vs 64-row batches produce identical measurements).
 {
  UstsS2MultiFrameContext a,b;UstsS2QuoteIngress ia,ib;MfQuotes qa,qb;UstsS2MfReport ra,rb;
  UstsS2InitQuoteIngress(ia,"fixture-account","demo","EURUSD.fixture",4,3,0);
  UstsS2InitQuoteIngress(ib,"fixture-account","demo","EURUSD.fixture",4,3,0);
  long sa=1,ma=10000,sb=1,mb=10000;
  feed_stream(ia,qa,a,0,sa,ma,100,1,0,ra);
  feed_stream(ib,qb,b,0,sb,mb,100,64,0,rb);
  bool same=ra.lower_known==rb.lower_known&&ra.h1_known==rb.h1_known;
  for(int f=0;f<4;f++)
   same=same&&ra.frames[f].known==rb.frames[f].known&&ra.frames[f].samples==rb.frames[f].samples
       &&ra.frames[f].net==rb.frames[f].net&&ra.frames[f].path==rb.frames[f].path
       &&ra.frames[f].high==rb.frames[f].high&&ra.frames[f].low==rb.frames[f].low
       &&ra.frames[f].prior_high==rb.frames[f].prior_high&&ra.frames[f].prior_low==rb.frames[f].prior_low
       &&ra.frames[f].structure==rb.frames[f].structure&&ra.frames[f].observations==rb.frames[f].observations
       &&ra.frames[f].range_sum==rb.frames[f].range_sum&&ra.frames[f].true_range_sum==rb.frames[f].true_range_sum
       &&ra.frames[f].max_spread==rb.frames[f].max_spread;
  expect("1-row and 64-row chunking produce identical measurements",same);
 }
 // 4. Optional H1 completion and directional bias (+1 up, -1 down, 0 flat).
 for(int mode=0;mode<3;mode++){
  UstsS2MultiFrameContext mf;UstsS2QuoteIngress ing;MfQuotes q;UstsS2MfReport r;
  UstsS2InitQuoteIngress(ing,"fixture-account","demo","EURUSD.fixture",4,3,0);
  // Start at 10s interval 359 (t=3590000): int 359 primes, ints 360..719 = H1 bar 1, ints 720..1079 = H1 bar 2 -> need 722 quotes.
  long seq=1,msc=3590000;
  expect("H1 completes cleanly across 64-row batches",
   feed_stream(ing,q,mf,mode,seq,msc,722,64,mode,r)==0&&r.lower_known&&r.h1_known&&r.frames[3].samples==2&&r.frames[3].nominal_msc==7200000&&r.h1_bias==(mode==0?1:mode==1?-1:0)&&r.frames[3].structure==(mode==0?1:mode==1?-1:0));
  UstsS2MfReport hin;
  expect("H1 inspect preserves historical bias",mf.Inspect(mode,hin)&&hin.h1_known&&!hin.fresh&&hin.h1_bias==(mode==0?1:mode==1?-1:0));
 }
 // 4b. Cold start directly on an aligned M1 boundary (interval 6) MUST still discard the first 10s bucket!
 {
  UstsS2MultiFrameContext mf;UstsS2QuoteIngress ing;MfQuotes q;UstsS2MfReport r;
  UstsS2InitQuoteIngress(ing,"fixture-account","demo","EURUSD.fixture",4,3,0);
  long seq=1,msc=60000; // interval 6 (6 % 6 == 0)
  expect("cold start on aligned boundary still discards first 10s bucket",
   feed_stream(ing,q,mf,0,seq,msc,7,7,0,r)==0&&r.consumed&&r.frames[0].samples==0&&!r.frames[0].known);
 }
 // 5. Gap on 10s stream wipes all four higher frames and re-warms cleanly with no fabricated bars.
 {
  UstsS2MultiFrameContext mf;UstsS2QuoteIngress ing;MfQuotes q;UstsS2MfReport r;UstsS2MfState st;
  UstsS2InitQuoteIngress(ing,"fixture-account","demo","EURUSD.fixture",4,3,0);
  long seq=1,msc=10000;
  feed_stream(ing,q,mf,0,seq,msc,100,50,0,r);
  expect("pre-gap state has lower_known",r.lower_known&&r.frames[0].samples==8);
  // Jump msc forward by 30000 (skipping two 10s intervals!).
  msc+=30000;
  feed_stream(ing,q,mf,0,seq,msc,2,2,0,r);
  expect("10s gap clears all higher frames without fabricating bars",!r.lower_known&&!r.fresh&&!r.frames[0].known&&r.frames[0].samples==0&&!r.frames[1].known&&!r.frames[2].known&&mf.State(0,st)&&!st.fault&&st.counts[0]==0);
  // Feed 20 consecutive post-gap 10s quotes -> cleanly re-warms M1 to 2+ bars.
  feed_stream(ing,q,mf,0,seq,msc,20,20,0,r);
  expect("post-gap stream re-warms aligned M1 cleanly",r.consumed&&r.frames[0].known&&r.frames[0].samples>=2&&!r.frames[2].known);
 }
 // 6. No-completion quote (same 10s interval) is consumed but NOT fresh.
 {
  UstsS2MultiFrameContext mf;UstsS2QuoteIngress ing;MfQuotes q;UstsS2MfReport r;
  UstsS2InitQuoteIngress(ing,"fixture-account","demo","EURUSD.fixture",4,3,0);
  long seq=1,msc=10000;
  feed_stream(ing,q,mf,0,seq,msc,18,18,0,r);
  expect("M1 fresh right after 2nd bar",r.fresh&&r.frames[0].fresh);
  // Add one quote 100ms after last quote (same 10s interval -> no 10s completion).
  q.b.before=seq-1;q.b.after=seq;q.b.count=1;q.b.rows[0].sequence=seq;q.b.rows[0].msc=msc-10000+100;q.b.rows[0].bid=9999;q.b.rows[0].ask=10001;
  UstsS2IngressReport ir;UstsS2IngestQuotes(ing,q,q.b.rows[0].msc,100,ir);
  expect("no-completion quote is consumed but never fresh",mf.Consume(0,seq,ir,r)==0&&r.consumed&&!r.fresh&&r.frames[0].known&&!r.frames[0].fresh);
 }
 // 7. Distinct range_sum vs previous-close true_range_sum (gap between bar 1 close and bar 2 open).
 {
  UstsS2MultiFrameContext mf;UstsS2MfReport r;UstsS2IngressReport ir;
  // Synthetic exact consecutive 10s completions: int 5 primes; ints 6..11 = M1 bar 1 (bids 100..110, close 100);
  // ints 12..17 = M1 bar 2 (bids 150..160, close 160 -> bar range 10, true range against prior close 100 = 60!).
  UstsS2InitIngressReport(ir);ir.status=0;ir.count=13;
  for(int i=0;i<13;i++){
   for(int j=0;j<3;j++) ir.outputs[i].windows[j].width_msc=UstsS2FeatureWidth(j);
   auto &w=ir.outputs[i].windows[2];w.completed_now=true;auto &b=w.completed;
   long iv=5+i;b.present=true;b.interval_number=iv;b.first_msc=iv*10000;b.last_msc=iv*10000+5000;b.ticks=2;b.max_spread=4;
   if(iv<12){b.open_bid=100;b.high_bid=110;b.low_bid=100;b.close_bid=100;}
   else{b.open_bid=150;b.high_bid=160;b.low_bid=150;b.close_bid=160;}
  }
  expect("range_sum and prior-close true_range_sum distinct",
   mf.Consume(0,13,ir,r)==0&&r.fresh&&r.frames[0].known&&r.frames[0].samples==2&&r.frames[0].range_sum==20&&r.frames[0].true_range_sum==60&&r.frames[0].net==60&&r.frames[0].path==60&&r.frames[0].observations==24);
 }
 // 8. Late malformed data, cursor rollback, arithmetic overflow -> atomic sticky fault.
 for(int v=0;v<13;v++){
  UstsS2MultiFrameContext bad;UstsS2QuoteIngress ing;MfQuotes q;UstsS2MfReport r;UstsS2MfState st;
  UstsS2InitQuoteIngress(ing,"fixture-account","demo","EURUSD.fixture",4,3,0);
  long seq=1,msc=10000;
  feed_stream(ing,q,bad,0,seq,msc,18,18,0,r);
  q.fill_10s(seq,3,msc,0);UstsS2IngressReport ir;UstsS2IngestQuotes(ing,q,msc+20000,100,ir);
  long cur=seq+2;
  switch(v){
   case 0:cur=17;break; // cursor rollback
   case 1:ir.status=2;break;
   case 2:ir.entry_blocked=false;break;
   case 3:ir.count=0;break;
   case 4:ir.count=65;break;
   case 5:ir.outputs[1].windows[2].width_msc=5000;break;
   case 6:ir.outputs[1].windows[2].skipped_now=-1;break;
   case 7:ir.outputs[1].windows[0].completed_now=false;ir.outputs[1].windows[0].skipped_now=1;break;
   case 8:ir.outputs[1].windows[2].completed.present=false;break;
   case 9:ir.outputs[1].windows[2].completed.interval_number=10;break; // reversed 10s interval
   case 10:ir.outputs[1].windows[2].completed.low_bid=0;break;
   case 11:ir.outputs[1].windows[2].completed.high_bid=ir.outputs[1].windows[2].completed.low_bid-1;break;
   case 12:ir.outputs[1].windows[2].completed.ticks=0;break;
  }
  expect("malformed input latches sticky fault atomically",bad.Consume(0,cur,ir,r)==1&&!r.consumed&&!r.fresh&&r.entry_blocked&&bad.State(0,st)&&st.fault&&st.cursor==18&&st.counts[0]==2);
  expect("faulted instrument refuses inspect and never self-heals",!bad.Inspect(0,r)&&bad.Consume(0,cur+10,ir,r)==1);
 }
 // 9. Arithmetic overflow (range_sum & path_sum) refuses atomically without UB.
 for(int ov=0;ov<2;ov++){
  UstsS2MultiFrameContext bad;UstsS2MfReport r;UstsS2MfState st;UstsS2IngressReport ir;
  UstsS2InitIngressReport(ir);ir.status=0;ir.count=13;
  for(int i=0;i<13;i++){
   for(int j=0;j<3;j++) ir.outputs[i].windows[j].width_msc=UstsS2FeatureWidth(j);
   auto &w=ir.outputs[i].windows[2];w.completed_now=true;auto &b=w.completed;
   long iv=5+i;b.present=true;b.interval_number=iv;b.first_msc=iv*10000;b.last_msc=iv*10000;b.ticks=1;b.max_spread=0;
   if(ov==0){b.low_bid=1;b.high_bid=USTS_S2_INGRESS_LONG_MAX;b.open_bid=1;b.close_bid=1;}
   else{long c=(iv>=12&&iv<18)?USTS_S2_INGRESS_LONG_MAX:1;b.low_bid=c;b.high_bid=c;b.open_bid=c;b.close_bid=c;}
  }
  if(ov==1){
   // Add 3rd bar back to 1 so path overflows: 1 -> LONG_MAX -> 1 = 2*(LONG_MAX-1) overflows!
   ir.count=19;
   for(int i=13;i<19;i++){
    for(int j=0;j<3;j++) ir.outputs[i].windows[j].width_msc=UstsS2FeatureWidth(j);
    auto &w=ir.outputs[i].windows[2];w.completed_now=true;auto &b=w.completed;
    long iv=5+i;b.present=true;b.interval_number=iv;b.first_msc=iv*10000;b.last_msc=iv*10000;b.ticks=1;b.max_spread=0;
    b.low_bid=1;b.high_bid=1;b.open_bid=1;b.close_bid=1;
   }
  }
  expect("multi-frame arithmetic overflow refuses atomically",bad.Consume(0,ir.count,ir,r)==1&&!r.consumed&&bad.State(0,st)&&st.fault&&st.cursor==0&&st.counts[0]==0);
 }
 // 10. Bounds and 10-instrument isolation.
 {
  UstsS2MultiFrameContext iso;UstsS2MfReport r;UstsS2MfState st;UstsS2IngressReport dummy;UstsS2InitIngressReport(dummy);
  expect("out-of-range indices rejected cleanly",!iso.State(-1,st)&&!st.valid&&!iso.State(10,st)&&!iso.Inspect(-1,r)&&!iso.Inspect(10,r)&&iso.Consume(-1,1,dummy,r)==1&&iso.Consume(10,1,dummy,r)==1);
  UstsS2QuoteIngress i0,i9;MfQuotes q0,q9;
  UstsS2InitQuoteIngress(i0,"fixture-account","demo","EURUSD.fixture",4,3,0);
  UstsS2InitQuoteIngress(i9,"fixture-account","demo","EURUSD.fixture",4,3,0);
  long s0=1,m0=10000,s9=1,m9=10000;
  feed_stream(i0,q0,iso,0,s0,m0,18,18,0,r);
  feed_stream(i9,q9,iso,9,s9,m9,18,18,1,r);
  UstsS2MfReport r0,r9;
  expect("instruments 0 and 9 isolated",iso.Inspect(0,r0)&&iso.Inspect(9,r9)&&r0.frames[0].structure==1&&r9.frames[0].structure==-1);
  iso.Invalidate(0);
  expect("invalidate does not erase history",iso.Inspect(0,r0)&&r0.frames[0].known&&!r0.fresh&&r0.frames[0].samples==2);
 }
 Print("MULTI_FRAME ",checked," checked; ",failed," failed");
 return failed?1:0;
}
