#ifndef USTS_PAPER_SYSTEM_MQH
#define USTS_PAPER_SYSTEM_MQH
#include <USTS\Data\UstsTickPipeline.mqh>
#include <USTS\Instruments\UstsInstrumentManager.mqh>
#include <USTS\Execution\UstsNoSendIntents.mqh>
#define USTS_PAPER_POSITIONS 5
#define USTS_PAPER_BARS 16
#define USTS_PAPER_EVENTS 512
#define USTS_PAPER_TRADES 32

// INTEGRATED SUPPLIED-FICTION KERNEL. No terminal/account/order/file/network API.
// Integer synthetic price units; one unit = one fictional cent per position unit.
// NOT broker lots/contracts, a verified strategy, calibrated probability or live authority.
// Fixture sizing seeks 1% (not the 10% ceiling); costs/margin are fictional constants.
struct UstsPaperFeature
  {
   long close_price;
   long momentum;
   long mean_range;
   long deviation_bp;
   long prior_high;
   long prior_low;
   long tick_count;
   long spread;
   int direction;
   int regime; // 0 warming, 1 range, 2 up breakout, 3 down breakout
   int samples;
  };
struct UstsPaperPosition
  {
   bool open;
   long id;
   int instrument;
   int side;
   long entry;
   long stop;
   long initial_distance;
   long target;
   long units;
   long opened_msc;
   long margin;
  };
struct UstsPaperTrade
  {
   long id;
   int instrument;
   int side;
   long entry;
   long exit_price;
   long units;
   long pnl_cents;
   long closed_msc;
   int reason; // 1 stop/gap, 2 target, 3 explicit synthetic close
  };
struct UstsPaperEvent
  {
   long sequence;
   long msc;
   int kind; // 1 mode, 2 select, 3 candidate, 4 entry, 5 close, 6 restart, 7 fault, 8 unresolved, 9 reconcile
   int instrument;
   int reason;
   long reference;
  };
struct UstsPaperSystem
  {
   UstsS2InstrumentBook instruments;
   UstsS2TickPipeline feeds[10];
   UstsS2QuoteBucket bars[160];
   int bar_count[10];
   UstsPaperFeature features[10];
   long bid[10];
   long ask[10];
   UstsPaperPosition positions[USTS_PAPER_POSITIONS];
   UstsPaperTrade trades[USTS_PAPER_TRADES];
   UstsPaperEvent events[USTS_PAPER_EVENTS];
   UstsS2IntentLedger intents;
   long cash_cents;
   long equity_cents;
   long day_start_cents;
   long peak_cents;
   long realised_cents;
   long now_msc;
   long context;
   long evaluated;
   long accepted;
   long refused;
   int trade_count;
   int event_count;
   int lost_events;
   int requested_mode; // 0 Off, 1 Paper ONLY
   int last_gate;
   bool feed_online;
   bool day_known;
   bool audit_fault;
   bool storage_fault;
   bool target_latched;
   bool drawdown_latched;
   bool unknown_next;
   long pending_id;
   long reserved_risk;
   long reserved_margin;
  };
// Gate vocabulary is shared with the host serializer, not arbitrary free text.
// 0 ready; 1 Off; 2 unselected; 3 offline; 4 unknown day; 5 daily drawdown;
// 6 daily target; 7 audit; 8 storage; 9 unresolved; 10 warmup/gap; 11 spread;
// 12 no breakout; 13 illegal minimum size; 14 individual risk; 15 aggregate;
// 16 margin; 17 position limit; 18 ledger full; 19 bounds.
void UstsPaperLog(UstsPaperSystem &s, const int kind, const int instrument, const int reason, const long reference)
  {
   if(s.event_count >= USTS_PAPER_EVENTS) { s.audit_fault = true; s.lost_events++; return; }
   int i = s.event_count++;
   s.events[i].sequence = i + 1; s.events[i].msc = s.now_msc; s.events[i].kind = kind;
   s.events[i].instrument = instrument; s.events[i].reason = reason; s.events[i].reference = reference;
  }
int UstsPaperPositionCount(const UstsPaperSystem &s)
  {
   int n = 0;
   for(int i = 0; i < USTS_PAPER_POSITIONS; i++) if(s.positions[i].open) n++;
   return(n);
  }
long UstsPaperOpenRisk(const UstsPaperSystem &s)
  {
   long risk = s.reserved_risk;
   for(int i = 0; i < USTS_PAPER_POSITIONS; i++)
     {
      UstsPaperPosition p = s.positions[i];
      if(!p.open) continue;
      long distance = p.side * (p.entry - p.stop);
      if(distance < 0) distance = 0; // never credit profits to offset another stop
      risk += (distance + 5) * p.units;
     }
   return(risk);
  }
long UstsPaperMargin(const UstsPaperSystem &s)
  {
   long margin = s.reserved_margin;
   for(int i = 0; i < USTS_PAPER_POSITIONS; i++) if(s.positions[i].open) margin += s.positions[i].margin;
   return(margin);
  }
void UstsPaperMark(UstsPaperSystem &s)
  {
   long equity = s.cash_cents;
   for(int i = 0; i < USTS_PAPER_POSITIONS; i++)
     {
      UstsPaperPosition p = s.positions[i];
      if(p.open) equity += p.side * ((p.side == 1 ? s.bid[p.instrument] : s.ask[p.instrument]) - p.entry) * p.units;
     }
   s.equity_cents = equity;
   if(equity > s.peak_cents) s.peak_cents = equity;
   if(equity * 100 <= s.peak_cents * 60) s.drawdown_latched = true;
   if(equity >= s.day_start_cents * 16) s.target_latched = true;
  }
bool UstsPaperInit(UstsPaperSystem &s, const long initial_cents)
  {
   if(initial_cents < 100 || initial_cents > 10000000) return(false);
   UstsS2InitInstrumentBook(s.instruments);
   for(int i = 0; i < 10; i++)
     {
      // Synthetic bindings live only in this supplied-fiction book.
      UstsS2RecordMapping(s.instruments, i, "SIM." + UstsS2CanonicalName(i));
      UstsS2InitTickPipeline(s.feeds[i]); s.bar_count[i] = 0; s.bid[i] = 0; s.ask[i] = 0;
      s.features[i].close_price = 0; s.features[i].momentum = 0; s.features[i].mean_range = 0;
      s.features[i].deviation_bp = 0; s.features[i].prior_high = 0; s.features[i].prior_low = 0;
      s.features[i].tick_count = 0; s.features[i].spread = 0; s.features[i].direction = 0;
      s.features[i].regime = 0; s.features[i].samples = 0;
     }
   for(int i = 0; i < 160; i++) UstsS2InitQuoteBucket(s.bars[i]);
   for(int i = 0; i < USTS_PAPER_POSITIONS; i++)
     {
      s.positions[i].open = false; s.positions[i].id = 0; s.positions[i].instrument = 0; s.positions[i].side = 0;
      s.positions[i].entry = 0; s.positions[i].stop = 0; s.positions[i].initial_distance = 0;
      s.positions[i].target = 0; s.positions[i].units = 0; s.positions[i].opened_msc = 0; s.positions[i].margin = 0;
     }
   for(int i = 0; i < USTS_PAPER_TRADES; i++)
     {
      s.trades[i].id = 0; s.trades[i].instrument = 0; s.trades[i].side = 0; s.trades[i].entry = 0;
      s.trades[i].exit_price = 0; s.trades[i].units = 0; s.trades[i].pnl_cents = 0; s.trades[i].closed_msc = 0; s.trades[i].reason = 0;
     }
   for(int i = 0; i < USTS_PAPER_EVENTS; i++)
     { s.events[i].sequence = 0; s.events[i].msc = 0; s.events[i].kind = 0; s.events[i].instrument = -1; s.events[i].reason = 0; s.events[i].reference = 0; }
   s.cash_cents = initial_cents; s.equity_cents = initial_cents; s.day_start_cents = initial_cents;
   s.peak_cents = initial_cents; s.realised_cents = 0; s.now_msc = 0; s.context = 1;
   s.evaluated = 0; s.accepted = 0; s.refused = 0; s.trade_count = 0; s.event_count = 0; s.lost_events = 0;
   s.requested_mode = 0; s.last_gate = 1; s.feed_online = true; s.day_known = true;
   s.audit_fault = false; s.storage_fault = false; s.target_latched = false; s.drawdown_latched = false;
   s.unknown_next = false; s.pending_id = 0; s.reserved_risk = 0; s.reserved_margin = 0;
   return(UstsS2InitIntents(s.intents, "synthetic-paper", "paper", 1, 1, 0));
  }
int UstsPaperGate(const UstsPaperSystem &s, const int instrument)
  {
   if(s.requested_mode != 1) return(1);
   if(instrument < 0 || instrument > 9 || s.instruments.active_index != instrument) return(2);
   if(!s.feed_online) return(3);
   if(!s.day_known) return(4);
   if(s.drawdown_latched) return(5);
   if(s.target_latched) return(6);
   if(s.audit_fault || s.event_count >= USTS_PAPER_EVENTS - 2) return(7);
   if(s.storage_fault) return(8);
   if(s.pending_id != 0) return(9);
   if(s.feeds[instrument].last_msc != s.now_msc || s.bar_count[instrument] < 6) return(10);
   if(s.ask[instrument] - s.bid[instrument] > s.features[instrument].mean_range) return(11);
   if(s.features[instrument].direction == 0) return(12);
   if(UstsPaperPositionCount(s) >= USTS_PAPER_POSITIONS) return(17);
   if(s.intents.count >= USTS_S2_INTENT_CAPACITY) return(18);
   if(s.equity_cents <= 0 || s.equity_cents > 1000000000000) return(19);
   return(0);
  }
void UstsPaperClose(UstsPaperSystem &s, const int slot, const int reason)
  {
   if(slot < 0 || slot >= USTS_PAPER_POSITIONS || !s.positions[slot].open) return;
   UstsPaperPosition p = s.positions[slot];
   if(s.bid[p.instrument] <= 0 || !s.feed_online || s.feeds[p.instrument].last_msc != s.now_msc) return; // no fabricated exit during missing feed
   long exit_price = p.side == 1 ? s.bid[p.instrument] : s.ask[p.instrument];
   long gross = p.side * (exit_price - p.entry) * p.units;
   s.cash_cents += gross - 2 * p.units; s.realised_cents += gross - 4 * p.units;
   s.positions[slot].open = false;
   if(s.trade_count < USTS_PAPER_TRADES)
     {
      int j = s.trade_count++;
      s.trades[j].id = p.id; s.trades[j].instrument = p.instrument; s.trades[j].side = p.side;
      s.trades[j].entry = p.entry; s.trades[j].exit_price = exit_price; s.trades[j].units = p.units;
      s.trades[j].pnl_cents = gross - 4 * p.units; s.trades[j].closed_msc = s.now_msc; s.trades[j].reason = reason;
     }
   else s.audit_fault = true;
   UstsPaperLog(s, 5, p.instrument, reason, p.id);
   UstsPaperMark(s);
  }
void UstsPaperManage(UstsPaperSystem &s, const int instrument)
  {
   for(int i = 0; i < USTS_PAPER_POSITIONS; i++)
     {
      UstsPaperPosition p = s.positions[i];
      if(!p.open || p.instrument != instrument) continue;
      long executable = p.side == 1 ? s.bid[instrument] : s.ask[instrument];
      if(p.side * (executable - p.stop) <= 0) { UstsPaperClose(s, i, 1); continue; }
      if(p.side * (executable - p.target) >= 0) { UstsPaperClose(s, i, 2); continue; }
      long candidate = executable - p.side * p.initial_distance;
      if(p.side * (candidate - p.stop) > 0) s.positions[i].stop = candidate; // never widen
     }
  }
void UstsPaperFeatures(UstsPaperSystem &s, const int instrument)
  {
   int base = instrument * USTS_PAPER_BARS, n = s.bar_count[instrument];
   s.features[instrument].samples = n;
   if(n < 6)
     {
      s.features[instrument].regime = 0; s.features[instrument].direction = 0;
      s.features[instrument].close_price = 0; s.features[instrument].momentum = 0; s.features[instrument].mean_range = 0;
      s.features[instrument].deviation_bp = 0; s.features[instrument].prior_high = 0; s.features[instrument].prior_low = 0;
      s.features[instrument].tick_count = 0; s.features[instrument].spread = 0; return;
     }
   UstsPaperFeature f = s.features[instrument];
   long sum = 0, ranges = 0, ticks = 0;
   f.prior_high = s.bars[base + n - 6].high_bid; f.prior_low = s.bars[base + n - 6].low_bid;
   for(int j = n - 6; j < n; j++)
     {
      UstsS2QuoteBucket b = s.bars[base + j];
      sum += b.close_bid; ranges += b.high_bid - b.low_bid; ticks += b.ticks;
      if(j < n - 1 && b.high_bid > f.prior_high) f.prior_high = b.high_bid;
      if(j < n - 1 && b.low_bid < f.prior_low) f.prior_low = b.low_bid;
     }
   f.close_price = s.bars[base + n - 1].close_bid;
   f.momentum = f.close_price - s.bars[base + n - 6].close_bid;
   f.mean_range = ranges / 6; f.tick_count = ticks; f.spread = s.bars[base + n - 1].max_spread;
   f.deviation_bp = (f.close_price * 6 - sum) * 10000 / sum;
   f.direction = 0; f.regime = 1;
   if(f.close_price > f.prior_high) { f.direction = 1; f.regime = 2; }
   if(f.close_price < f.prior_low) { f.direction = -1; f.regime = 3; }
   s.features[instrument] = f;
  }
int UstsPaperRiskLimits(const long equity, const long individual, const long aggregate, const long margin)
  {
   if(equity <= 0 || equity > 1000000000000 || individual < 0 || aggregate < individual || margin < 0
      || individual > 1000000000000000 || aggregate > 1000000000000000 || margin > 1000000000000000) return(19);
   if(individual * 100 > equity * 10) return(14);
   if(aggregate * 100 > equity * 40) return(15);
   if(margin * 100 > equity * 70) return(16);
   return(0);
  }

void UstsPaperEvaluate(UstsPaperSystem &s, const int instrument)
  {
   s.evaluated++;
   int gate = UstsPaperGate(s, instrument);
   UstsPaperFeature f = s.features[instrument];
   long entry = f.direction == 1 ? s.ask[instrument] : s.bid[instrument];
   long stop = f.direction == 1 ? f.prior_low - 1 : f.prior_high + s.ask[instrument] - s.bid[instrument] + 1;
   long distance = f.direction * (entry - stop);
   long units = 0, risk = 0, margin = 0;
   if(gate == 0)
     {
      if(distance <= 0 || distance > 1000000000 || stop <= 0) gate = 19;
      else
        {
         units = (s.equity_cents / 100) / (distance + 5); // floor; never round to minimum
         if(units < 1) gate = 13;
         else if(units > 1000000) gate = 19;
         else
           {
            risk = (distance + 5) * units; margin = units * 20; // explicit fictional costs/contract
            long projected_equity = s.equity_cents - (2 + s.ask[instrument] - s.bid[instrument]) * units;
            gate = UstsPaperRiskLimits(projected_equity, risk, UstsPaperOpenRisk(s) + risk, UstsPaperMargin(s) + margin);
           }
        }
     }
   s.last_gate = gate;
   UstsPaperLog(s, 3, instrument, gate, 0);
   if(gate != 0) { s.refused++; return; }
   UstsS2IntentProposal p;
   p.account_scope = "synthetic-paper"; p.environment = "paper"; p.config_version = 1; p.context = s.context;
   p.request_id = s.intents.last_request_id + 1; p.observed_msc = s.now_msc; p.kind = USTS_S2_INTENT_ENTRY;
   p.instrument_index = instrument; p.reference_id = 0;
   if(UstsS2RecordIntent(s.intents, p) != USTS_S2_INTENT_OK) { s.refused++; s.last_gate = 18; return; }
   UstsS2IntentReceipt(s.intents, "synthetic-paper", "paper", 1, s.context, p.request_id);
   if(s.unknown_next)
     {
      s.unknown_next = false; s.pending_id = p.request_id; s.reserved_risk = risk; s.reserved_margin = margin;
      s.refused++; s.last_gate = 9; UstsPaperLog(s, 8, instrument, 9, p.request_id); return;
     }
   for(int i = 0; i < USTS_PAPER_POSITIONS; i++)
      if(!s.positions[i].open)
        {
         s.positions[i].open = true; s.positions[i].id = p.request_id; s.positions[i].instrument = instrument;
         s.positions[i].side = f.direction; s.positions[i].entry = entry; s.positions[i].stop = stop;
         s.positions[i].initial_distance = distance; s.positions[i].target = entry + f.direction * 2 * distance;
         s.positions[i].units = units; s.positions[i].opened_msc = s.now_msc; s.positions[i].margin = margin;
         s.cash_cents -= 2 * units;
         UstsS2ReconcileSimulatedIntent(s.intents, "synthetic-paper", "paper", 1, s.context, p.request_id, 1, true);
         s.accepted++; UstsPaperLog(s, 4, instrument, 0, p.request_id); UstsPaperMark(s); return;
        }
  }
bool UstsPaperPush(UstsPaperSystem &s, const int instrument, const long msc, const long bid, const long ask)
  {
   if(instrument < 0 || instrument > 9 || msc < s.now_msc || msc > 1000000000
      || bid < 100 || ask < bid || ask > 1000000000 || ask - bid > 100000) return(false);
   s.now_msc = msc;
   if(!s.feed_online) return(false);
   if(UstsS2PushQuote(s.feeds[instrument], msc, bid, ask) != USTS_S2_TICK_ACCEPTED) return(false);
   s.bid[instrument] = bid; s.ask[instrument] = ask;
   UstsPaperMark(s); // preserve floating peak before management realises a result
   UstsPaperManage(s, instrument); // never depends on selection, entry mode or entry faults
   UstsPaperMark(s);
   if(s.feeds[instrument].windows[0].completed_now)
     {
      if(s.feeds[instrument].windows[0].skipped_now > 0) s.bar_count[instrument] = 0;
      else
        {
         int n = s.bar_count[instrument], base = instrument * USTS_PAPER_BARS;
         if(n == USTS_PAPER_BARS)
           {
            for(int j = 1; j < USTS_PAPER_BARS; j++) s.bars[base + j - 1] = s.bars[base + j];
            n--;
           }
         s.bars[base + n] = s.feeds[instrument].windows[0].completed; s.bar_count[instrument] = n + 1;
        }
      UstsPaperFeatures(s, instrument);
      if(s.instruments.active_index == instrument) UstsPaperEvaluate(s, instrument);
     }
   return(true);
  }
// Commands change only this explicitly synthetic experiment, never an EA/account.
bool UstsPaperCommand(UstsPaperSystem &s, const int command, const int argument)
  {
   if(command == 1) // requested Off/Paper
     {
      if(argument < 0 || argument > 1) return(false);
      s.requested_mode = argument; UstsPaperLog(s, 1, -1, argument, 0); return(true);
     }
   if(command == 2)
     {
      if(UstsS2SelectActive(s.instruments, argument) != USTS_S2_INSTRUMENT_OK) return(false);
      UstsPaperLog(s, 2, argument, 0, 0); return(true);
     }
   if(command == 3) // restart: keep exposure, unresolved IDs, daily facts/faults; revoke entry request/selection
     {
      if(s.context >= USTS_S2_INTENT_COUNTER_MAX) return(false);
      s.context++; s.requested_mode = 0; UstsS2ClearActive(s.instruments);
      UstsS2RestartIntents(s.intents, s.context);
      for(int i = 0; i < 10; i++) { UstsS2InitTickPipeline(s.feeds[i]); s.bar_count[i] = 0; s.features[i].samples = 0; s.features[i].direction = 0; s.features[i].regime = 0; UstsPaperFeatures(s, i); }
      UstsPaperLog(s, 6, -1, 0, s.context); return(true);
     }
   if(command == 4) // supplied feed status; reconnect never requests Paper
     {
      if(argument < 0 || argument > 1) return(false);
      s.feed_online = (argument == 1);
      if(!s.feed_online) s.requested_mode = 0;
      UstsPaperLog(s, 7, -1, s.feed_online ? 0 : 3, 0); return(true);
     }
   if(command == 5) { s.audit_fault = true; UstsPaperLog(s, 7, -1, 7, 0); return(true); }
   if(command == 6) { s.storage_fault = true; UstsPaperLog(s, 7, -1, 8, 0); return(true); }
   if(command == 7) { s.unknown_next = true; return(true); }
   if(command == 8)
     {
      if(s.pending_id == 0) return(false);
      if(UstsS2ReconcileSimulatedIntent(s.intents, "synthetic-paper", "paper", 1, s.context, s.pending_id, 2, true) != USTS_S2_INTENT_OK) return(false);
      UstsPaperLog(s, 9, -1, 2, s.pending_id); s.pending_id = 0; s.reserved_risk = 0; s.reserved_margin = 0; return(true);
     }
   if(command == 9) { s.day_known = false; return(true); }
   if(command == 10) { for(int i = 0; i < USTS_PAPER_POSITIONS; i++) UstsPaperClose(s, i, 3); return(true); }
   return(false);
  }
#endif // USTS_PAPER_SYSTEM_MQH
