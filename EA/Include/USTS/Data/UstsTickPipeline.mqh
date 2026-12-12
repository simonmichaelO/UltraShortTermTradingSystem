#ifndef USTS_S2_TICK_PIPELINE_MQH
#define USTS_S2_TICK_PIPELINE_MQH

// Supplied-quote pipeline only. Own one pipeline per exact mapped symbol.
// No CopyTicks, clock read, timer, file or execution call. Prices are positive
// integer units on a caller-verified price grid; timestamp is supplied ms.
// No volume or order-flow inference. Closed buckets contain only observations
// already seen. Missing intervals are counted, never filled with fake quotes.
// A bucket with no successor is still forming, NOT a completed signal input.
// Feed freshness, verified sessions and bounded terminal cursors remain separate
// integration gates; accepting a tick here is not entry eligibility.

#define USTS_S2_TICK_COUNT_MAX 2147483647

enum ENUM_USTS_S2_TICK_RESULT
  {
   USTS_S2_TICK_ACCEPTED = 0,
   USTS_S2_TICK_INVALID,
   USTS_S2_TICK_OUT_OF_ORDER,
   USTS_S2_TICK_CAPACITY
  };

struct UstsS2QuoteBucket
  {
   bool present;
   long interval_number;
   long first_msc;
   long last_msc;
   long open_bid;
   long high_bid;
   long low_bid;
   long close_bid;
   long max_spread;
   long ticks;
  };

struct UstsS2QuoteWindow
  {
   long width_msc;
   UstsS2QuoteBucket forming;
   UstsS2QuoteBucket completed;
   bool completed_now;       // completion pulse for this accepted observation
   long skipped_now;         // wholly empty intervals before the new forming one
  };

struct UstsS2TickPipeline
  {
   UstsS2QuoteWindow windows[3];
   long last_msc;
   bool ready;
  };

void UstsS2InitQuoteBucket(UstsS2QuoteBucket &b)
  {
   b.present = false;
   b.interval_number = 0;
   b.first_msc = 0;
   b.last_msc = 0;
   b.open_bid = 0;
   b.high_bid = 0;
   b.low_bid = 0;
   b.close_bid = 0;
   b.max_spread = 0;
   b.ticks = 0;
  }

void UstsS2InitTickPipeline(UstsS2TickPipeline &p)
  {
   p.last_msc = 0;
   p.ready = true;
   for(int i = 0; i < 3; i++)
     {
      if(i == 0) p.windows[i].width_msc = 1000;
      if(i == 1) p.windows[i].width_msc = 5000;
      if(i == 2) p.windows[i].width_msc = 10000;
      UstsS2InitQuoteBucket(p.windows[i].forming);
      UstsS2InitQuoteBucket(p.windows[i].completed);
      p.windows[i].completed_now = false;
      p.windows[i].skipped_now = 0;
     }
  }

void UstsS2AdvanceQuoteWindow(UstsS2QuoteWindow &w, const long msc,
                               const long bid, const long ask)
  {
   long number = msc / w.width_msc;
   w.completed_now = false;
   w.skipped_now = 0;
   if(w.forming.present && w.forming.interval_number != number)
     {
      w.completed = w.forming;
      w.completed_now = true;
      w.skipped_now = number - w.forming.interval_number - 1;
      UstsS2InitQuoteBucket(w.forming);
     }
   if(!w.forming.present)
     {
      w.forming.present = true;
      w.forming.interval_number = number;
      w.forming.first_msc = msc;
      w.forming.open_bid = bid;
      w.forming.high_bid = bid;
      w.forming.low_bid = bid;
     }
   w.forming.last_msc = msc;
   w.forming.close_bid = bid;
   if(bid > w.forming.high_bid) w.forming.high_bid = bid;
   if(bid < w.forming.low_bid) w.forming.low_bid = bid;
   if(ask - bid > w.forming.max_spread) w.forming.max_spread = ask - bid;
   w.forming.ticks++;
  }

ENUM_USTS_S2_TICK_RESULT UstsS2PushQuote(UstsS2TickPipeline &p,
                                       const long msc, const long bid, const long ask)
  {
   // Refused input leaves ALL state unchanged, including completion pulses.
   // The caller must consume output only after TICK_ACCEPTED, once per push.
   if(!p.ready || msc <= 0 || bid <= 0 || ask < bid)
      return(USTS_S2_TICK_INVALID);
   if(msc < p.last_msc)
      return(USTS_S2_TICK_OUT_OF_ORDER);
   for(int i = 0; i < 3; i++)
     {
      if(p.windows[i].width_msc <= 0)
         return(USTS_S2_TICK_INVALID);
      if(p.windows[i].forming.present
         && p.windows[i].forming.interval_number == msc / p.windows[i].width_msc
         && p.windows[i].forming.ticks >= USTS_S2_TICK_COUNT_MAX)
         return(USTS_S2_TICK_CAPACITY);
     }
   for(int i = 0; i < 3; i++)
      UstsS2AdvanceQuoteWindow(p.windows[i], msc, bid, ask);
   p.last_msc = msc;
   return(USTS_S2_TICK_ACCEPTED);
  }

#endif // USTS_S2_TICK_PIPELINE_MQH
