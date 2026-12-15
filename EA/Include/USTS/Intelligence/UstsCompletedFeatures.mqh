#ifndef USTS_S2_COMPLETED_FEATURES_MQH
#define USTS_S2_COMPLETED_FEATURES_MQH
#include <USTS\Data\UstsQuoteIngress.mqh>
#define USTS_S2_FEATURE_BUCKETS 8
struct UstsS2FeatureFrame
  {
   bool known; bool fresh; int samples;
   long net; long path; long high; long low; long prior_high; long prior_low;
   int structure; long observations; long nominal_msc; long range_sum; long true_range_sum;
  };
struct UstsS2FeatureReport
  { int status; bool entry_blocked; bool consumed; bool fresh; UstsS2FeatureFrame frames[3]; };
struct UstsS2FeatureState
  { bool valid; bool fault; long cursor; int counts[3]; };
struct UstsS2FeatureWindow
  { bool primed; long last_interval; int count; UstsS2QuoteBucket buckets[USTS_S2_FEATURE_BUCKETS]; };
struct UstsS2FeatureInstrument
  { bool fault; bool fresh; long cursor; UstsS2FeatureWindow windows[3]; };
void UstsS2InitFeatureFrame(UstsS2FeatureFrame &f)
  {
   f.known=false; f.fresh=false; f.samples=0; f.net=0; f.path=0; f.high=0; f.low=0;
   f.prior_high=0; f.prior_low=0; f.structure=0; f.observations=0; f.nominal_msc=0;
   f.range_sum=0; f.true_range_sum=0;
  }
void UstsS2InitFeatureReport(UstsS2FeatureReport &r)
  {
   r.status=1; r.entry_blocked=true; r.consumed=false; r.fresh=false;
   for(int j=0;j<3;j++) UstsS2InitFeatureFrame(r.frames[j]);
  }
void UstsS2ClearFeatureWindows(UstsS2FeatureInstrument &s)
  {
   s.fresh=false;
   for(int j=0;j<3;j++)
     {
      s.windows[j].primed=false; s.windows[j].last_interval=0; s.windows[j].count=0;
      for(int k=0;k<USTS_S2_FEATURE_BUCKETS;k++) UstsS2InitQuoteBucket(s.windows[j].buckets[k]);
     }
  }
long UstsS2FeatureWidth(const int frame) { return(frame==0 ? 1000 : frame==1 ? 5000 : 10000); }
bool UstsS2FeatureAdd(const long a,const long b,long &out)
  {
   out=0;
   if(a<0 || b<0 || a>USTS_S2_INGRESS_LONG_MAX-b) return(false);
   out=a+b; return(true);
  }
long UstsS2FeatureDistance(const long a,const long b) { return(a>b ? a-b : b-a); }
bool UstsS2FeatureBucketValid(const UstsS2QuoteBucket &b,const long width)
  {
   return(width>0 && b.present && b.interval_number>=0 && b.first_msc>0 && b.last_msc>=b.first_msc
      && b.first_msc/width==b.interval_number && b.last_msc/width==b.interval_number
      && b.low_bid>0 && b.high_bid>=b.low_bid && b.open_bid>=b.low_bid && b.open_bid<=b.high_bid
      && b.close_bid>=b.low_bid && b.close_bid<=b.high_bid && b.max_spread>=0
      && b.ticks>0 && b.ticks<=USTS_S2_TICK_COUNT_MAX);
  }
bool UstsS2BuildFeatureFrame(const UstsS2FeatureWindow &w,const long width,UstsS2FeatureFrame &f)
  {
   UstsS2InitFeatureFrame(f); f.samples=w.count;
   if(width<1 || w.count<0 || w.count>USTS_S2_FEATURE_BUCKETS) return(false);
   if(w.count<2) return(true);
   f.low=w.buckets[0].low_bid; f.high=w.buckets[0].high_bid;
   f.prior_low=f.low; f.prior_high=f.high;
   for(int k=0;k<w.count;k++)
     {
      UstsS2QuoteBucket b=w.buckets[k]; long sum=0;
      if(!UstsS2FeatureBucketValid(b,width)) return(false);
      if(b.high_bid>f.high) f.high=b.high_bid;
      if(b.low_bid<f.low) f.low=b.low_bid;
      if(k<w.count-1)
        {
         if(b.high_bid>f.prior_high) f.prior_high=b.high_bid;
         if(b.low_bid<f.prior_low) f.prior_low=b.low_bid;
        }
      if(!UstsS2FeatureAdd(f.observations,b.ticks,sum)) return(false);
      f.observations=sum;
      if(!UstsS2FeatureAdd(f.range_sum,b.high_bid-b.low_bid,sum)) return(false);
      f.range_sum=sum;
      if(k>0)
        {
         long prior=w.buckets[k-1].close_bid;
         if(!UstsS2FeatureAdd(f.path,UstsS2FeatureDistance(b.close_bid,prior),sum)) return(false);
         f.path=sum;
         long tr=b.high_bid-b.low_bid;
         long distance=UstsS2FeatureDistance(b.high_bid,prior); if(distance>tr) tr=distance;
         distance=UstsS2FeatureDistance(b.low_bid,prior); if(distance>tr) tr=distance;
         if(!UstsS2FeatureAdd(f.true_range_sum,tr,sum)) return(false);
         f.true_range_sum=sum;
        }
     }
   long latest=w.buckets[w.count-1].close_bid;
   f.net=latest-w.buckets[0].close_bid;
   f.structure=latest>f.prior_high ? 1 : latest<f.prior_low ? -1 : 0;
   f.nominal_msc=w.count*width; f.known=true; return(true);
  }
class UstsS2CompletedFeatures
  {
private:
   UstsS2FeatureInstrument m_instruments[10];
   int Fault(const int index)
     { m_instruments[index].fault=true; m_instruments[index].fresh=false; return(1); }
public:
   UstsS2CompletedFeatures(void)
     {
      for(int i=0;i<10;i++)
        { m_instruments[i].fault=false; m_instruments[i].cursor=0; UstsS2ClearFeatureWindows(m_instruments[i]); }
     }
   void Invalidate(const int index)
     { if(index>=0 && index<10) m_instruments[index].fresh=false; }
   bool Inspect(const int index,UstsS2FeatureReport &r)
     {
      UstsS2InitFeatureReport(r);
      if(index<0 || index>=10 || m_instruments[index].fault) return(false);
      for(int j=0;j<3;j++)
         if(!UstsS2BuildFeatureFrame(m_instruments[index].windows[j],UstsS2FeatureWidth(j),r.frames[j])) return(false);
      r.status=3; return(true);
     }
   bool State(const int index,UstsS2FeatureState &out)
     {
      out.valid=false; out.fault=true; out.cursor=0; for(int j=0;j<3;j++) out.counts[j]=0;
      if(index<0 || index>=10) return(false);
      out.valid=true; out.fault=m_instruments[index].fault; out.cursor=m_instruments[index].cursor;
      for(int j=0;j<3;j++) out.counts[j]=m_instruments[index].windows[j].count;
      return(true);
     }
   int Consume(const int index,const long cursor,const UstsS2IngressReport &batch,UstsS2FeatureReport &report)
     {
      UstsS2InitFeatureReport(report);
      if(index<0 || index>=10) return(1);
      if(m_instruments[index].fault) return(1);
      m_instruments[index].fresh=false;
      if(batch.status!=0 || !batch.entry_blocked || batch.count<1 || batch.count>USTS_S2_INGRESS_CAPACITY
         || cursor<1 || cursor<m_instruments[index].cursor) return(Fault(index));
      if(cursor==m_instruments[index].cursor) { report.status=2; return(2); }
      UstsS2FeatureInstrument candidate=m_instruments[index]; bool changed[3];
      for(int j=0;j<3;j++) changed[j]=false;
      for(int i=0;i<batch.count;i++)
        {
         bool gap=false;
         for(int j=0;j<3;j++)
           {
            UstsS2QuoteWindow row=batch.outputs[i].windows[j]; long width=UstsS2FeatureWidth(j);
            if(row.width_msc!=width || row.skipped_now<0 || (!row.completed_now && row.skipped_now!=0)) return(Fault(index));
            if(row.completed_now)
              {
               if(!UstsS2FeatureBucketValid(row.completed,width)) return(Fault(index));
               if(candidate.windows[j].primed && row.completed.interval_number<=candidate.windows[j].last_interval) return(Fault(index));
               if(row.skipped_now>0 || (candidate.windows[j].primed && row.completed.interval_number-candidate.windows[j].last_interval>1)) gap=true;
              }
           }
         if(gap)
           { UstsS2ClearFeatureWindows(candidate); for(int j=0;j<3;j++) changed[j]=false; }
         for(int j=0;j<3;j++)
           {
            UstsS2QuoteWindow row=batch.outputs[i].windows[j]; if(!row.completed_now) continue;
            UstsS2FeatureWindow w=candidate.windows[j];
            if(!w.primed) { w.primed=true; w.last_interval=row.completed.interval_number; candidate.windows[j]=w; continue; }
            if(w.count==USTS_S2_FEATURE_BUCKETS)
              { for(int k=1;k<USTS_S2_FEATURE_BUCKETS;k++) w.buckets[k-1]=w.buckets[k]; w.count--; }
            w.buckets[w.count]=row.completed; w.count++; w.last_interval=row.completed.interval_number;
            candidate.windows[j]=w; changed[j]=true;
           }
        }
      UstsS2FeatureReport work; UstsS2InitFeatureReport(work);
      for(int j=0;j<3;j++)
        {
         if(!UstsS2BuildFeatureFrame(candidate.windows[j],UstsS2FeatureWidth(j),work.frames[j])) return(Fault(index));
         work.frames[j].fresh=changed[j] && work.frames[j].known;
         if(work.frames[j].fresh) work.fresh=true;
        }
      candidate.cursor=cursor; candidate.fresh=work.fresh; m_instruments[index]=candidate;
      work.status=0; work.consumed=true; report=work; return(0);
     }
  };
#endif
