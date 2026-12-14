#ifndef USTS_S2_QUOTE_INGRESS_MQH
#define USTS_S2_QUOTE_INGRESS_MQH
#include <USTS\Data\UstsTickPipeline.mqh>
#define USTS_S2_INGRESS_CAPACITY 64
#define USTS_S2_INGRESS_LONG_MAX 9223372036854775807
// Supplied cursor IDs are NOT MT5 timestamp IDs, provenance or durable recovery.
struct UstsS2IngressQuote { long sequence; long msc; long bid; long ask; };
struct UstsS2IngressBatch
  {
   string scope; string environment; string symbol;
   long config; long context; long before; long after; int count;
   UstsS2IngressQuote rows[USTS_S2_INGRESS_CAPACITY];
  };
struct UstsS2IngressOutput { UstsS2QuoteWindow windows[3]; };
struct UstsS2IngressReport
  {
   int status; // 0 accepted, 1 fault, 2 replay, 3 idle. Only 0 contains new output.
   bool entry_blocked;
   int count;
   UstsS2IngressOutput outputs[USTS_S2_INGRESS_CAPACITY];
  };
struct UstsS2QuoteIngress
  {
   bool ready; bool fault; bool cached;
   string scope; string environment; string symbol;
   long config; long context; long cursor;
   UstsS2TickPipeline pipeline;
   UstsS2IngressBatch last;
  };
void UstsS2InitIngressBatch(UstsS2IngressBatch &b)
  {
   b.scope=""; b.environment=""; b.symbol=""; b.config=0; b.context=0; b.before=0; b.after=0; b.count=0;
   for(int i=0;i<USTS_S2_INGRESS_CAPACITY;i++)
     { b.rows[i].sequence=0; b.rows[i].msc=0; b.rows[i].bid=0; b.rows[i].ask=0; }
  }
void UstsS2InitIngressReport(UstsS2IngressReport &r)
  {
   r.status=1; r.entry_blocked=true; r.count=0;
   for(int i=0;i<USTS_S2_INGRESS_CAPACITY;i++) for(int j=0;j<3;j++)
     {
      r.outputs[i].windows[j].width_msc=0; r.outputs[i].windows[j].completed_now=false;
      r.outputs[i].windows[j].skipped_now=0;
      UstsS2InitQuoteBucket(r.outputs[i].windows[j].forming);
      UstsS2InitQuoteBucket(r.outputs[i].windows[j].completed);
     }
  }
bool UstsS2InitQuoteIngress(UstsS2QuoteIngress &s,const string scope,const string environment,
                           const string symbol,const long config,const long context,const long floor)
  {
   s.ready=false; s.fault=true; s.cached=false; s.scope=scope; s.environment=environment; s.symbol=symbol;
   s.config=config; s.context=context; s.cursor=floor; UstsS2InitTickPipeline(s.pipeline); UstsS2InitIngressBatch(s.last);
   if(StringLen(scope)<1 || StringLen(scope)>64 || StringLen(symbol)<1 || StringLen(symbol)>64
      || (environment!="demo" && environment!="paper") || config<1 || context<1 || floor<0) return(false);
   s.ready=true; s.fault=false; return(true);
  }
class UstsS2QuoteBatchSource
  {
public:
   virtual bool Observe(UstsS2IngressBatch &b) { UstsS2InitIngressBatch(b); return(false); }
  };
bool UstsS2SameIngressBatch(const UstsS2IngressBatch &a,const UstsS2IngressBatch &b)
  {
   if(a.count<0 || a.count>USTS_S2_INGRESS_CAPACITY || b.count!=a.count
      || a.scope!=b.scope || a.environment!=b.environment || a.symbol!=b.symbol
      || a.config!=b.config || a.context!=b.context || a.before!=b.before || a.after!=b.after) return(false);
   for(int i=0;i<a.count;i++)
      if(a.rows[i].sequence!=b.rows[i].sequence || a.rows[i].msc!=b.rows[i].msc
         || a.rows[i].bid!=b.rows[i].bid || a.rows[i].ask!=b.rows[i].ask) return(false);
   return(true);
  }
int UstsS2IngressFault(UstsS2QuoteIngress &s) { s.fault=true; return(1); }
int UstsS2IngestQuotes(UstsS2QuoteIngress &s,UstsS2QuoteBatchSource &source,const long now,
                     const long age,UstsS2IngressReport &report)
  {
   UstsS2InitIngressReport(report);
   if(!s.ready || s.fault || now<1 || age<1 || age>60000) return(UstsS2IngressFault(s));
   UstsS2IngressBatch first,second; UstsS2InitIngressBatch(first); UstsS2InitIngressBatch(second);
   if(!source.Observe(first) || !source.Observe(second)) return(UstsS2IngressFault(s));
   if(first.count<0 || first.count>USTS_S2_INGRESS_CAPACITY || second.count<0 || second.count>USTS_S2_INGRESS_CAPACITY
      || !UstsS2SameIngressBatch(first,second)) return(UstsS2IngressFault(s));
   if(first.scope!=s.scope || first.environment!=s.environment || first.symbol!=s.symbol
      || first.config!=s.config || first.context!=s.context || first.before<0
      || first.before>USTS_S2_INGRESS_LONG_MAX-first.count || first.after!=first.before+first.count)
      return(UstsS2IngressFault(s));
   if(first.count==0)
     {
      if(first.before!=s.cursor) return(UstsS2IngressFault(s));
      report.status=3; return(3);
     }
   if(s.cached && first.after==s.cursor && UstsS2SameIngressBatch(first,s.last))
     { report.status=2; return(2); }
   if(first.before!=s.cursor) return(UstsS2IngressFault(s));
   UstsS2TickPipeline candidate=s.pipeline;
   UstsS2IngressReport work; UstsS2InitIngressReport(work);
   for(int i=0;i<first.count;i++)
     {
      UstsS2IngressQuote q=first.rows[i];
      if(q.sequence!=first.before+i+1 || q.msc>now
         || UstsS2PushQuote(candidate,q.msc,q.bid,q.ask)!=USTS_S2_TICK_ACCEPTED) return(UstsS2IngressFault(s));
      for(int j=0;j<3;j++) work.outputs[i].windows[j]=candidate.windows[j];
     }
   if(now-candidate.last_msc>age) return(UstsS2IngressFault(s));
   s.pipeline=candidate; s.cursor=first.after; s.last=first; s.cached=true;
   work.status=0; work.count=first.count; report=work;
   return(0);
  }
#endif
