#ifndef USTS_DECISION_PIPELINE_MQH
#define USTS_DECISION_PIPELINE_MQH
#include <USTS\Integration\UstsPaperSystem.mqh>
#define USTS_DECISION_BARS 32
#define USTS_DECISION_FRAMES 4
// Research-only supplied-data baseline. No terminal, order, file, clock or network API.
// Frame 0=M1 refinement, 1=M3 setup, 2=M5 structure, 3=H1 OPTIONAL context.
// Fixed rules are NOT calibrated probabilities, validated thresholds or profitability evidence.
struct UstsDecisionBar
  {
   long end_msc;
   long open;
   long high;
   long low;
   long close;
   long ticks;
  };
struct UstsDecisionInsight
  {
   int gate; // 0 candidate, 20 frame warmup/gap, 21 unsuitable regime,
             // 22 setup absent, 23 tick disagreement, 24 costs, 25 context conflict, 26 micro warmup, 27 micro disagreement
   int strategy; // 0 none, 1 breakout continuation, 2 trend pullback, 3 range reversion
   int direction;
   int regime; // 0 warming, 1 trend, 2 range, 3 quiet, 4 expansion
   int h1_bias;
   bool h1_known;
   long structure_high;
   long structure_low;
   long mean;
   long mad;
   long atr;
   long net_move;
   long path;
   bool micro_ready;
   long micro5_momentum;
   long micro10_momentum;
   long tick_delta;
   long tick_acceleration;
   long ticks_per_second;
   long target_gross_unit;
   long stop_price;
   long roundtrip_cost_unit;
  };
struct UstsDecisionBook
  {
   UstsDecisionBar bars[1280]; // 10 instruments x 4 frames x 32 COMPLETED bars
   UstsDecisionBar forming[40];
   int counts[40];
   int forming_minutes[40];
   UstsDecisionBar minute[10];
   bool minute_present[10];
   bool minute_full[10];
   long last_quote[10];
   long last_bid[10];
   long last_delta[10];
   long last_minute_end[10];
   int strategy_for_id[33]; // existing bounded no-send ledger issues at most 32 IDs
   UstsDecisionInsight insight[10];
  };
long UstsDecisionAbs(const long value) { return(value < 0 ? -value : value); }
int UstsDecisionSign(const long value) { return(value > 0 ? 1 : value < 0 ? -1 : 0); }
long UstsDecisionWidth(const int frame)
  {
   if(frame == 0) return(60000);
   if(frame == 1) return(180000);
   if(frame == 2) return(300000);
   return(3600000);
  }
void UstsDecisionEmptyBar(UstsDecisionBar &b)
  { b.end_msc = 0; b.open = 0; b.high = 0; b.low = 0; b.close = 0; b.ticks = 0; }
void UstsDecisionEmptyInsight(UstsDecisionInsight &v)
  {
   v.gate = 20; v.strategy = 0; v.direction = 0; v.regime = 0; v.h1_bias = 0; v.h1_known = false;
   v.structure_high = 0; v.structure_low = 0; v.mean = 0; v.mad = 0; v.atr = 0;
   v.net_move = 0; v.path = 0; v.micro_ready = false; v.micro5_momentum = 0; v.micro10_momentum = 0; v.tick_delta = 0; v.tick_acceleration = 0; v.ticks_per_second = 0;
   v.target_gross_unit = 0; v.stop_price = 0; v.roundtrip_cost_unit = 0;
  }
void UstsDecisionClearInstrument(UstsDecisionBook &b, const int instrument)
  {
   for(int f = 0; f < 4; f++)
     {
      int k = instrument * 4 + f;
      b.counts[k] = 0; b.forming_minutes[k] = 0; UstsDecisionEmptyBar(b.forming[k]);
      for(int j = 0; j < USTS_DECISION_BARS; j++) UstsDecisionEmptyBar(b.bars[k * USTS_DECISION_BARS + j]);
     }
   b.minute_present[instrument] = false; b.minute_full[instrument] = false; UstsDecisionEmptyBar(b.minute[instrument]);
   b.last_quote[instrument] = 0; b.last_bid[instrument] = 0; b.last_delta[instrument] = 0; b.last_minute_end[instrument] = 0;
   UstsDecisionEmptyInsight(b.insight[instrument]);
  }
void UstsDecisionInit(UstsDecisionBook &b)
  {
   for(int i = 0; i < 10; i++) UstsDecisionClearInstrument(b, i);
   for(int j = 0; j < 33; j++) b.strategy_for_id[j] = 0;
  }
void UstsDecisionRestart(UstsDecisionBook &b)
  {
   // Do not regenerate historical warmup, restore entry request or discard outcome attribution.
   for(int i = 0; i < 10; i++) UstsDecisionClearInstrument(b, i);
  }
void UstsDecisionStoreBar(UstsDecisionBook &b, const int key, const UstsDecisionBar &bar)
  {
   int n = b.counts[key], base = key * USTS_DECISION_BARS;
   if(n == USTS_DECISION_BARS)
     {
      for(int j = 1; j < USTS_DECISION_BARS; j++) b.bars[base + j - 1] = b.bars[base + j];
      n--;
     }
   b.bars[base + n] = bar; b.counts[key] = n + 1;
  }
bool UstsDecisionSupplyMinute(UstsDecisionBook &b, const int instrument, const UstsDecisionBar &bar, const long asof_msc)
  {
   if(instrument < 0 || instrument >= 10 || bar.end_msc < 60000 || bar.end_msc > asof_msc || asof_msc > 1000000000
      || bar.end_msc > 1000000000 || bar.end_msc % 60000 != 0 || bar.low < 100 || bar.high > 1000000000
      || bar.open < bar.low || bar.open > bar.high || bar.close < bar.low || bar.close > bar.high
      || bar.ticks < 1 || bar.ticks > 2147483647) return(false);
   long prior = b.last_minute_end[instrument];
   if(prior > 0 && bar.end_msc <= prior) return(false);
   if(prior > 0 && bar.end_msc != prior + 60000) UstsDecisionClearInstrument(b, instrument);
   b.last_minute_end[instrument] = bar.end_msc;
   for(int f = 0; f < 4; f++)
     {
      int k = instrument * 4 + f;
      long width = UstsDecisionWidth(f), end = ((bar.end_msc - 1) / width + 1) * width;
      if(b.forming_minutes[k] == 0 || b.forming[k].end_msc != end)
        {
         b.forming[k] = bar; b.forming[k].end_msc = end; b.forming_minutes[k] = 1;
        }
      else
        {
         if(bar.high > b.forming[k].high) b.forming[k].high = bar.high;
         if(bar.low < b.forming[k].low) b.forming[k].low = bar.low;
         b.forming[k].close = bar.close; b.forming[k].ticks += bar.ticks; b.forming_minutes[k]++;
        }
      if(bar.end_msc == end)
        {
         // Partial left-edge aggregates never become complete timeframe bars.
         if(b.forming_minutes[k] == width / 60000) UstsDecisionStoreBar(b, k, b.forming[k]);
         else b.counts[k] = 0;
         b.forming_minutes[k] = 0;
        }
     }
   return(true);
  }
void UstsDecisionPushQuote(UstsDecisionBook &b, const int instrument, const long msc, const long bid, const long ask)
  {
   if(instrument < 0 || instrument >= 10 || msc < 1 || msc > 1000000000 || bid < 100 || ask < bid || ask > 1000000000) return;
   long previous = b.last_quote[instrument];
   if(previous > 0 && msc <= previous) return;
   if(previous > 0 && msc - previous > 1000) { UstsDecisionClearInstrument(b, instrument); previous = 0; }
   long delta = previous > 0 ? bid - b.last_bid[instrument] : 0;
   long elapsed = previous > 0 ? msc - previous : 0;
   b.insight[instrument].tick_acceleration = delta - b.last_delta[instrument];
   b.insight[instrument].tick_delta = delta;
   b.insight[instrument].ticks_per_second = elapsed > 0 ? 1000 / elapsed : 0;
   b.last_quote[instrument] = msc; b.last_bid[instrument] = bid; b.last_delta[instrument] = delta;
   long minute_end = (msc / 60000 + 1) * 60000;
   if(b.minute_present[instrument] && b.minute[instrument].end_msc != minute_end)
     {
      if(b.minute_full[instrument]) UstsDecisionSupplyMinute(b, instrument, b.minute[instrument], msc);
      else UstsDecisionClearInstrument(b, instrument);
      b.minute_present[instrument] = false;
     }
   if(!b.minute_present[instrument])
     {
      UstsDecisionEmptyBar(b.minute[instrument]); b.minute[instrument].end_msc = minute_end;
      b.minute[instrument].open = bid; b.minute[instrument].high = bid; b.minute[instrument].low = bid;
      b.minute_present[instrument] = true; b.minute_full[instrument] = msc % 60000 <= 1000;
     }
   if(bid > b.minute[instrument].high) b.minute[instrument].high = bid;
   if(bid < b.minute[instrument].low) b.minute[instrument].low = bid;
   b.minute[instrument].close = bid; b.minute[instrument].ticks++;
  }
bool UstsDecisionFrameReady(const UstsDecisionBook &b, const int key, const long now_msc)
  {
   if(key < 0 || key >= 40 || now_msc < 1 || now_msc > 1000000000 || b.counts[key] < (key % 4 == 2 ? 7 : 6)) return(false);
   long end = b.bars[key * USTS_DECISION_BARS + b.counts[key] - 1].end_msc;
   return(end <= now_msc && now_msc - end < UstsDecisionWidth(key % 4));
  }
void UstsDecisionAnalyse(UstsDecisionBook &b, const int instrument, const long now_msc, const long bid, const long ask)
  {
   if(instrument < 0 || instrument >= 10) return;
   UstsDecisionInsight v;
   UstsDecisionEmptyInsight(v);
   if(now_msc < 1 || now_msc > 1000000000 || bid < 100 || ask < bid || ask > 1000000000) { b.insight[instrument] = v; return; }
   v.tick_delta = b.insight[instrument].tick_delta; v.tick_acceleration = b.insight[instrument].tick_acceleration;
   v.ticks_per_second = b.insight[instrument].ticks_per_second;
   int key = instrument * 4;
   if(b.last_quote[instrument] != now_msc || !UstsDecisionFrameReady(b, key, now_msc) || !UstsDecisionFrameReady(b, key + 1, now_msc)
      || !UstsDecisionFrameReady(b, key + 2, now_msc)) { b.insight[instrument] = v; return; }
   int base = (key + 2) * USTS_DECISION_BARS, n = b.counts[key + 2];
   UstsDecisionBar first = b.bars[base + n - 6], last = b.bars[base + n - 1];
   v.structure_high = first.high; v.structure_low = first.low;
   long sum = 0, ranges = 0, path = 0;
   for(int j = n - 6; j < n; j++)
     {
      UstsDecisionBar x = b.bars[base + j];
      sum += x.close;
      if(x.high > v.structure_high) v.structure_high = x.high;
      if(x.low < v.structure_low) v.structure_low = x.low;
      long true_range = x.high - x.low;
      if(j > 0)
        {
         long prior_close = b.bars[base + j - 1].close;
         if(UstsDecisionAbs(x.high - prior_close) > true_range) true_range = UstsDecisionAbs(x.high - prior_close);
         if(UstsDecisionAbs(x.low - prior_close) > true_range) true_range = UstsDecisionAbs(x.low - prior_close);
        }
      if(j > n - 6) path += UstsDecisionAbs(x.close - b.bars[base + j - 1].close);
      ranges += true_range;
     }
   v.mean = sum / 6; v.atr = ranges / 6; v.net_move = last.close - first.close; v.path = path;
   for(int j = n - 6; j < n; j++) v.mad += UstsDecisionAbs(b.bars[base + j].close - v.mean);
   v.mad /= 6;
   v.h1_known = UstsDecisionFrameReady(b, key + 3, now_msc);
   if(v.h1_known)
     {
      int h = (key + 3) * USTS_DECISION_BARS, hn = b.counts[key + 3];
      v.h1_bias = UstsDecisionSign(b.bars[h + hn - 1].close - b.bars[h + hn - 6].close);
     }
   v.regime = path > 0 && UstsDecisionAbs(v.net_move) * 3 >= path * 2 ? 1 : 2;
   long spread = ask - bid;
   if(v.atr <= spread * 2) v.regime = 3;
   if(UstsDecisionAbs(v.tick_delta) > v.atr * 3 && v.atr > 0) v.regime = 4;
   v.gate = 21;
   if(v.regime == 1)
     {
      int bias = UstsDecisionSign(v.net_move);
      if((bias == 1 && bid > v.structure_high) || (bias == -1 && ask < v.structure_low))
        { v.strategy = 1; v.direction = bias; }
      else if((bias == 1 && bid <= v.mean && bid > v.structure_low) || (bias == -1 && ask >= v.mean && ask < v.structure_high))
        { v.strategy = 2; v.direction = bias; }
     }
   if(v.regime == 2 && v.mad > 0)
     {
      if(bid < v.mean - 2 * v.mad) { v.strategy = 3; v.direction = 1; }
      if(ask > v.mean + 2 * v.mad) { v.strategy = 3; v.direction = -1; }
     }
   if(v.direction != 0)
     {
      int m1 = key * USTS_DECISION_BARS, mn = b.counts[key];
      int m3 = (key + 1) * USTS_DECISION_BARS, sn = b.counts[key + 1];
      long refine = b.bars[m1 + mn - 1].close - b.bars[m1 + mn - 2].close;
      long setup = b.bars[m3 + sn - 1].close - b.bars[m3 + sn - 2].close;
      v.gate = 0;
      if(v.strategy != 3 && (refine * v.direction <= 0 || setup * v.direction <= 0)) v.gate = 22;
      if(v.tick_delta * v.direction <= 0) v.gate = 23;
      if(v.h1_known && v.h1_bias * v.direction < 0 && v.strategy != 3) v.gate = 25;
      long entry = v.direction == 1 ? ask : bid;
      long stop = v.direction == 1 ? v.structure_low - 1 : v.structure_high + spread + 1;
      if(v.strategy == 3) stop = v.direction == 1 ? bid - v.atr - 1 : ask + v.atr + 1;
      v.stop_price = stop;
      long distance = (entry - stop) * v.direction;
      v.target_gross_unit = distance * 2; v.roundtrip_cost_unit = spread + 5;
      if(distance <= 0 || v.target_gross_unit <= v.roundtrip_cost_unit) v.gate = 24;
     }
   b.insight[instrument] = v;
  }
void UstsDecisionMicro(const UstsPaperSystem &s, UstsDecisionBook &b, const int instrument)
  {
   UstsDecisionInsight v = b.insight[instrument];
   UstsS2QuoteBucket five = s.feeds[instrument].windows[1].completed;
   UstsS2QuoteBucket ten = s.feeds[instrument].windows[2].completed;
   v.micro_ready = five.present && ten.present && five.interval_number == s.now_msc / 5000 - 1
                   && ten.interval_number == s.now_msc / 10000 - 1;
   v.micro5_momentum = five.present ? five.close_bid - five.open_bid : 0;
   v.micro10_momentum = ten.present ? ten.close_bid - ten.open_bid : 0;
   if(v.gate == 0)
     {
      if(!v.micro_ready) v.gate = 26;
      else if(v.micro5_momentum * v.direction < 0 || v.micro10_momentum * v.direction < 0) v.gate = 27;
     }
   b.insight[instrument] = v;
  }
int UstsDecisionEntryGate(const UstsPaperSystem &s, const UstsDecisionBook &b, const int instrument)
  {
   int gate = UstsPaperGate(s, instrument);
   if(gate != 0 && gate != 12) return(gate);
   if(b.insight[instrument].gate != 0) return(b.insight[instrument].gate);
   UstsPaperSystem view = s;
   view.features[instrument].direction = b.insight[instrument].direction;
   return(UstsPaperGate(view, instrument));
  }
void UstsDecisionEvaluate(UstsPaperSystem &s, UstsDecisionBook &b, const int instrument)
  {
   int gate = UstsPaperGate(s, instrument);
   if(gate != 0 && gate != 12) { UstsPaperEvaluate(s, instrument); return; }
   UstsDecisionInsight v = b.insight[instrument];
   if(v.gate != 0)
     { s.evaluated++; s.refused++; s.last_gate = v.gate; UstsPaperLog(s, 3, instrument, v.gate, v.strategy); return; }
   UstsPaperFeature original = s.features[instrument];
   s.features[instrument].direction = v.direction;
   s.features[instrument].prior_low = v.stop_price + 1;
   s.features[instrument].prior_high = v.stop_price - (s.ask[instrument] - s.bid[instrument]) - 1;
   long prior_id = s.intents.last_request_id;
   UstsPaperEvaluate(s, instrument); // all existing costs, risk, lifecycle and capacity vetoes remain mandatory
   if(s.intents.last_request_id > prior_id && s.intents.last_request_id <= 32)
      b.strategy_for_id[s.intents.last_request_id] = v.strategy;
   s.features[instrument] = original;
  }
bool UstsDecisionPush(UstsPaperSystem &s, UstsDecisionBook &b, const int instrument,
                      const long msc, const long market_msc, const long bid, const long ask)
  {
   int selected = s.instruments.active_index;
   s.instruments.active_index = -1; // core still manages existing positions; suppress its old fixture entry evaluator
   bool accepted = UstsPaperPush(s, instrument, msc, bid, ask);
   s.instruments.active_index = selected;
   if(!accepted) return(false);
   UstsDecisionPushQuote(b, instrument, market_msc, bid, ask);
   UstsDecisionAnalyse(b, instrument, market_msc, bid, ask);
   UstsDecisionMicro(s, b, instrument);
   if(s.feeds[instrument].windows[0].completed_now && selected == instrument) UstsDecisionEvaluate(s, b, instrument);
   return(true);
  }
#endif // USTS_DECISION_PIPELINE_MQH
