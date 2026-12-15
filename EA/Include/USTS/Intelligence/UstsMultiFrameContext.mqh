#ifndef USTS_S2_MULTI_FRAME_CONTEXT_MQH
#define USTS_S2_MULTI_FRAME_CONTEXT_MQH
#include <USTS\Intelligence\UstsCompletedFeatures.mqh>
#define USTS_S2_MF_BARS 8
#define USTS_S2_MF_FRAMES 4
// Deterministic M1/M3/M5/H1 completed-bar aggregator and explainable integer metrics.
// No calibrated thresholds, probability, profitability claim, or entry permission.
struct UstsS2MfBar
  {
   bool present;
   long bar_index;
   long first_msc;
   long last_msc;
   long open_bid;
   long high_bid;
   long low_bid;
   long close_bid;
   long max_spread;
   long ticks;
  };
struct UstsS2MfFrame
  {
   bool known;
   bool fresh;
   int samples;
   long net;
   long path;
   long high;
   long low;
   long prior_high;
   long prior_low;
   int structure;
   long observations;
   long nominal_msc;
   long range_sum;
   long true_range_sum;
   long max_spread;
  };
struct UstsS2MfReport
  {
   int status;
   bool entry_blocked;
   bool consumed;
   bool fresh;
   bool lower_known;
   bool h1_known;
   int h1_bias;
   UstsS2MfFrame frames[USTS_S2_MF_FRAMES];
  };
struct UstsS2MfState
  {
   bool valid;
   bool fault;
   long cursor;
   int counts[USTS_S2_MF_FRAMES];
  };
struct UstsS2MfWindow
  {
   bool forming_active;
   long forming_last_10s;
   int filled_slots;
   UstsS2MfBar forming;
   int count;
   UstsS2MfBar bars[USTS_S2_MF_BARS];
  };
struct UstsS2MfInstrument
  {
   bool fault;
   bool fresh;
   long cursor;
   bool primed_10s;
   long last_10s;
   UstsS2MfWindow windows[USTS_S2_MF_FRAMES];
  };
int UstsS2MfSpan(const int frame)
  { return(frame==0 ? 6 : frame==1 ? 18 : frame==2 ? 30 : 360); }
long UstsS2MfWidth(const int frame)
  { return((long)UstsS2MfSpan(frame)*10000); }
void UstsS2InitMfBar(UstsS2MfBar &b)
  {
   b.present=false; b.bar_index=0; b.first_msc=0; b.last_msc=0;
   b.open_bid=0; b.high_bid=0; b.low_bid=0; b.close_bid=0; b.max_spread=0; b.ticks=0;
  }
void UstsS2InitMfFrame(UstsS2MfFrame &f)
  {
   f.known=false; f.fresh=false; f.samples=0; f.net=0; f.path=0; f.high=0; f.low=0;
   f.prior_high=0; f.prior_low=0; f.structure=0; f.observations=0; f.nominal_msc=0;
   f.range_sum=0; f.true_range_sum=0; f.max_spread=0;
  }
void UstsS2InitMfReport(UstsS2MfReport &r)
  {
   r.status=1; r.entry_blocked=true; r.consumed=false; r.fresh=false;
   r.lower_known=false; r.h1_known=false; r.h1_bias=0;
   for(int f=0;f<USTS_S2_MF_FRAMES;f++) UstsS2InitMfFrame(r.frames[f]);
  }
void UstsS2ClearMfWindows(UstsS2MfInstrument &s)
  {
   s.fresh=false; s.primed_10s=false; s.last_10s=0;
   for(int f=0;f<USTS_S2_MF_FRAMES;f++)
     {
      s.windows[f].forming_active=false; s.windows[f].forming_last_10s=0;
      s.windows[f].filled_slots=0; UstsS2InitMfBar(s.windows[f].forming);
      s.windows[f].count=0;
      for(int k=0;k<USTS_S2_MF_BARS;k++) UstsS2InitMfBar(s.windows[f].bars[k]);
     }
  }
bool UstsS2MfBarValid(const UstsS2MfBar &b,const long width)
  {
   return(width>0 && b.present && b.bar_index>=0 && b.first_msc>0 && b.last_msc>=b.first_msc
      && b.first_msc/width==b.bar_index && b.last_msc/width==b.bar_index
      && b.low_bid>0 && b.high_bid>=b.low_bid && b.open_bid>=b.low_bid && b.open_bid<=b.high_bid
      && b.close_bid>=b.low_bid && b.close_bid<=b.high_bid && b.max_spread>=0 && b.ticks>0);
  }
bool UstsS2BuildMfFrame(const UstsS2MfWindow &w,const long width,UstsS2MfFrame &f)
  {
   UstsS2InitMfFrame(f); f.samples=w.count;
   if(width<1 || w.count<0 || w.count>USTS_S2_MF_BARS) return(false);
   if(w.count<2) return(true);
   f.low=w.bars[0].low_bid; f.high=w.bars[0].high_bid;
   f.prior_low=f.low; f.prior_high=f.high; f.max_spread=w.bars[0].max_spread;
   for(int k=0;k<w.count;k++)
     {
      UstsS2MfBar b=w.bars[k]; long sum=0;
      if(!UstsS2MfBarValid(b,width)) return(false);
      if(b.high_bid>f.high) f.high=b.high_bid;
      if(b.low_bid<f.low) f.low=b.low_bid;
      if(b.max_spread>f.max_spread) f.max_spread=b.max_spread;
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
         long prior=w.bars[k-1].close_bid;
         if(!UstsS2FeatureAdd(f.path,UstsS2FeatureDistance(b.close_bid,prior),sum)) return(false);
         f.path=sum;
         long tr=b.high_bid-b.low_bid;
         long d=UstsS2FeatureDistance(b.high_bid,prior); if(d>tr) tr=d;
         d=UstsS2FeatureDistance(b.low_bid,prior); if(d>tr) tr=d;
         if(!UstsS2FeatureAdd(f.true_range_sum,tr,sum)) return(false);
         f.true_range_sum=sum;
        }
     }
   long latest=w.bars[w.count-1].close_bid;
   f.net=latest-w.bars[0].close_bid;
   f.structure=latest>f.prior_high ? 1 : latest<f.prior_low ? -1 : 0;
   f.nominal_msc=(long)w.count*width; f.known=true; return(true);
  }
class UstsS2MultiFrameContext
  {
private:
   UstsS2MfInstrument m_instruments[10];
   int Fault(const int index)
     { m_instruments[index].fault=true; m_instruments[index].fresh=false; return(1); }
   bool Push10s(UstsS2MfWindow &w,const int frame,const UstsS2QuoteBucket &b,bool &completed)
     {
      completed=false;
      int span=UstsS2MfSpan(frame);
      long bar_idx=b.interval_number/(long)span;
      long slot=b.interval_number%(long)span;
      if(!w.forming_active)
        {
         if(slot!=0) return(true);
         w.forming_active=true; w.forming_last_10s=b.interval_number; w.filled_slots=1;
         w.forming.present=true; w.forming.bar_index=bar_idx;
         w.forming.first_msc=b.first_msc; w.forming.last_msc=b.last_msc;
         w.forming.open_bid=b.open_bid; w.forming.high_bid=b.high_bid;
         w.forming.low_bid=b.low_bid; w.forming.close_bid=b.close_bid;
         w.forming.max_spread=b.max_spread; w.forming.ticks=b.ticks;
         return(true);
        }
      if(b.interval_number!=w.forming_last_10s+1 || bar_idx!=w.forming.bar_index
         || slot!=(long)w.filled_slots) return(false);
      long sum=0;
      if(!UstsS2FeatureAdd(w.forming.ticks,b.ticks,sum)) return(false);
      w.forming.ticks=sum;
      w.forming.last_msc=b.last_msc;
      if(b.high_bid>w.forming.high_bid) w.forming.high_bid=b.high_bid;
      if(b.low_bid<w.forming.low_bid) w.forming.low_bid=b.low_bid;
      w.forming.close_bid=b.close_bid;
      if(b.max_spread>w.forming.max_spread) w.forming.max_spread=b.max_spread;
      w.forming_last_10s=b.interval_number;
      w.filled_slots++;
      if(w.filled_slots==span)
        {
         if(w.count==USTS_S2_MF_BARS)
           { for(int k=1;k<USTS_S2_MF_BARS;k++) w.bars[k-1]=w.bars[k]; w.count--; }
         w.bars[w.count]=w.forming; w.count++;
         w.forming_active=false; w.forming_last_10s=0; w.filled_slots=0;
         UstsS2InitMfBar(w.forming);
         completed=true;
        }
      return(true);
     }
public:
   UstsS2MultiFrameContext(void)
     {
      for(int i=0;i<10;i++)
        { m_instruments[i].fault=false; m_instruments[i].cursor=0; UstsS2ClearMfWindows(m_instruments[i]); }
     }
   void Invalidate(const int index)
     { if(index>=0 && index<10) m_instruments[index].fresh=false; }
   bool State(const int index,UstsS2MfState &out)
     {
      out.valid=false; out.fault=true; out.cursor=0;
      for(int f=0;f<USTS_S2_MF_FRAMES;f++) out.counts[f]=0;
      if(index<0 || index>=10) return(false);
      out.valid=true; out.fault=m_instruments[index].fault; out.cursor=m_instruments[index].cursor;
      for(int f=0;f<USTS_S2_MF_FRAMES;f++) out.counts[f]=m_instruments[index].windows[f].count;
      return(true);
     }
   bool Inspect(const int index,UstsS2MfReport &r)
     {
      UstsS2InitMfReport(r);
      if(index<0 || index>=10 || m_instruments[index].fault) return(false);
      for(int f=0;f<USTS_S2_MF_FRAMES;f++)
         if(!UstsS2BuildMfFrame(m_instruments[index].windows[f],UstsS2MfWidth(f),r.frames[f])) return(false);
      r.lower_known=r.frames[0].known && r.frames[1].known && r.frames[2].known;
      r.h1_known=r.frames[3].known;
      r.h1_bias=r.h1_known ? (r.frames[3].net>0 ? 1 : r.frames[3].net<0 ? -1 : 0) : 0;
      r.status=3; return(true);
     }
   int Consume(const int index,const long cursor,const UstsS2IngressReport &batch,UstsS2MfReport &report)
     {
      UstsS2InitMfReport(report);
      if(index<0 || index>=10) return(1);
      if(m_instruments[index].fault) return(1);
      m_instruments[index].fresh=false;
      if(batch.status!=0 || !batch.entry_blocked || batch.count<1 || batch.count>USTS_S2_INGRESS_CAPACITY
         || cursor<1 || cursor<m_instruments[index].cursor) return(Fault(index));
      if(cursor==m_instruments[index].cursor) { report.status=2; return(2); }
      UstsS2MfInstrument candidate=m_instruments[index];
      bool changed[USTS_S2_MF_FRAMES];
      for(int f=0;f<USTS_S2_MF_FRAMES;f++) changed[f]=false;
      for(int i=0;i<batch.count;i++)
        {
         for(int j=0;j<3;j++)
           {
            UstsS2QuoteWindow row=batch.outputs[i].windows[j]; long width=UstsS2FeatureWidth(j);
            if(row.width_msc!=width || row.skipped_now<0 || (!row.completed_now && row.skipped_now!=0))
               return(Fault(index));
            if(row.completed_now && !UstsS2FeatureBucketValid(row.completed,width)) return(Fault(index));
           }
         UstsS2QuoteWindow row10=batch.outputs[i].windows[2];
         if(!row10.completed_now) continue;
         if(candidate.primed_10s && row10.completed.interval_number<=candidate.last_10s) return(Fault(index));
         bool gap=row10.skipped_now>0 || (candidate.primed_10s && row10.completed.interval_number-candidate.last_10s>1);
         if(gap)
           { UstsS2ClearMfWindows(candidate); for(int f=0;f<USTS_S2_MF_FRAMES;f++) changed[f]=false; }
         if(!candidate.primed_10s)
           { candidate.primed_10s=true; candidate.last_10s=row10.completed.interval_number; continue; }
         for(int f=0;f<USTS_S2_MF_FRAMES;f++)
           {
            bool done=false;
            if(!Push10s(candidate.windows[f],f,row10.completed,done)) return(Fault(index));
            if(done) changed[f]=true;
           }
         candidate.last_10s=row10.completed.interval_number;
        }
      UstsS2MfReport work; UstsS2InitMfReport(work);
      for(int f=0;f<USTS_S2_MF_FRAMES;f++)
        {
         if(!UstsS2BuildMfFrame(candidate.windows[f],UstsS2MfWidth(f),work.frames[f])) return(Fault(index));
         work.frames[f].fresh=changed[f] && work.frames[f].known;
         if(work.frames[f].fresh) work.fresh=true;
        }
      work.lower_known=work.frames[0].known && work.frames[1].known && work.frames[2].known;
      work.h1_known=work.frames[3].known;
      work.h1_bias=work.h1_known ? (work.frames[3].net>0 ? 1 : work.frames[3].net<0 ? -1 : 0) : 0;
      candidate.cursor=cursor; candidate.fresh=work.fresh; m_instruments[index]=candidate;
      work.status=0; work.consumed=true; report=work; return(0);
     }
  };
#endif
