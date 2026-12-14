#ifndef USTS_S2_ACCOUNT_SAFETY_REVIEW_MQH
#define USTS_S2_ACCOUNT_SAFETY_REVIEW_MQH
#include <USTS\PositionManagement\UstsProtectionReview.mqh>
#define USTS_S2_SAFETY_PENDING_CAPACITY 32
#define USTS_S2_SAFETY_CASH_MAX 1000000000000

// Supplied-fiction advisory view only. No entry permission, sender or FX provider.
struct UstsS2PositionValuation
  {
   long ticket;
   long quantity;
   long stop;
   long bid;
   long ask;
   long valuation_msc;
   long tick_unit_cents; // Upward-rounded supplied upper bound, not computed FX value.
   long cost_cents; // Whole-position supplied cost/slippage reserve.
  };
struct UstsS2PendingExposure
  {
   long id;
   int instrument;
   int origin;
   int slots;
   bool known;
   bool cancel_requested; // NEVER releases risk, margin or slots.
   long risk_cents;
   long margin_cents;
  };
struct UstsS2AccountSafetyObservation
  {
   UstsS2ProtectionObservation protection;
   long equity_cents; // Must include floating P/L; source qualification remains open.
   long margin_cents; // Total observed account margin; reservations added conservatively.
   int valuation_count;
   UstsS2PositionValuation valuations[USTS_S2_PROTECTION_CAPACITY];
   bool pending_coverage;
   int pending_count;
   UstsS2PendingExposure pending[USTS_S2_SAFETY_PENDING_CAPACITY];
  };
struct UstsS2AccountSafetyReport
  {
   int status; // Existing protection review status: reviewed does NOT mean safe.
   bool entry_blocked; // Always true, including complete within-ceiling reports.
   bool emergency_required;
   bool risk_complete;
   bool margin_complete;
   bool slots_complete;
   bool arithmetic_fault;
   long equity_cents;
   long risk_cents; // Known gross sum only; NOT a complete bound unless risk_complete.
   long margin_cents;
   long slots;
   int individual_breaches;
   bool aggregate_breach;
   bool margin_breach;
   bool slots_breach;
   int position_count;
   bool position_known[USTS_S2_PROTECTION_CAPACITY];
   long position_risk[USTS_S2_PROTECTION_CAPACITY];
   int pending_count;
   UstsS2ProtectionReport protection;
  };
void UstsS2InitAccountSafetyObservation(UstsS2AccountSafetyObservation &e)
  {
   UstsS2InitProtectionObservation(e.protection); e.equity_cents = 0; e.margin_cents = 0;
   e.valuation_count = 0; e.pending_coverage = false; e.pending_count = 0;
   for(int i = 0; i < USTS_S2_PROTECTION_CAPACITY; i++)
     {
      e.valuations[i].ticket = 0; e.valuations[i].quantity = 0; e.valuations[i].stop = 0;
      e.valuations[i].bid = 0; e.valuations[i].ask = 0; e.valuations[i].valuation_msc = 0;
      e.valuations[i].tick_unit_cents = 0; e.valuations[i].cost_cents = 0;
     }
   for(int j = 0; j < USTS_S2_SAFETY_PENDING_CAPACITY; j++)
     {
      e.pending[j].id = 0; e.pending[j].instrument = -1; e.pending[j].origin = -1;
      e.pending[j].slots = 0; e.pending[j].known = false; e.pending[j].cancel_requested = false;
      e.pending[j].risk_cents = 0; e.pending[j].margin_cents = 0;
     }
  }
void UstsS2InitAccountSafetyReport(UstsS2AccountSafetyReport &out)
  {
   out.status = USTS_S2_PROTECTION_SOURCE_REFUSED; out.entry_blocked = true; out.emergency_required = true;
   out.risk_complete = false; out.margin_complete = false; out.slots_complete = false; out.arithmetic_fault = false;
   out.equity_cents = 0; out.risk_cents = 0; out.margin_cents = 0; out.slots = 0; out.individual_breaches = 0;
   out.aggregate_breach = false; out.margin_breach = false; out.slots_breach = false;
   out.position_count = 0; out.pending_count = 0; UstsS2InitProtectionReport(out.protection);
   for(int i = 0; i < USTS_S2_PROTECTION_CAPACITY; i++) { out.position_known[i] = false; out.position_risk[i] = 0; }
  }
class UstsS2AccountSafetySource
  {
public:
   virtual bool Observe(UstsS2AccountSafetyObservation &e)
     { UstsS2InitAccountSafetyObservation(e); return(false); }
  };
bool UstsS2SafetyAdd(const long a, const long b, long &out)
  {
   out = 0;
   if(a < 0 || b < 0 || a > USTS_S2_CHECKPOINT_LONG_MAX - b) return(false);
   out = a + b; return(true);
  }
bool UstsS2SafetyMultiply(const long a, const long b, long &out)
  {
   out = 0;
   if(a < 0 || b < 0 || (b > 0 && a > USTS_S2_CHECKPOINT_LONG_MAX / b)) return(false);
   out = a * b; return(true);
  }
long UstsS2SafetyCeiling(const long equity, const int percent)
  {
   if(equity < 1 || equity > USTS_S2_SAFETY_CASH_MAX || percent < 1 || percent > 100) return(0);
   return((equity / 100) * percent + ((equity % 100) * percent) / 100);
  }
bool UstsS2SameAccountSafety(const UstsS2AccountSafetyObservation &a, const UstsS2AccountSafetyObservation &b)
  {
   if(!UstsS2SameProtectionObservation(a.protection, b.protection) || a.equity_cents != b.equity_cents
      || a.margin_cents != b.margin_cents || a.valuation_count != b.valuation_count
      || a.pending_coverage != b.pending_coverage || a.pending_count != b.pending_count
      || a.valuation_count < 0 || a.valuation_count > USTS_S2_PROTECTION_CAPACITY
      || a.pending_count < 0 || a.pending_count > USTS_S2_SAFETY_PENDING_CAPACITY) return(false);
   for(int i = 0; i < a.valuation_count; i++)
     {
      UstsS2PositionValuation x = a.valuations[i], y = b.valuations[i];
      if(x.ticket != y.ticket || x.quantity != y.quantity || x.stop != y.stop || x.bid != y.bid || x.ask != y.ask
         || x.valuation_msc != y.valuation_msc || x.tick_unit_cents != y.tick_unit_cents || x.cost_cents != y.cost_cents) return(false);
     }
   for(int j = 0; j < a.pending_count; j++)
     {
      UstsS2PendingExposure x = a.pending[j], y = b.pending[j];
      if(x.id != y.id || x.instrument != y.instrument || x.origin != y.origin || x.slots != y.slots
         || x.known != y.known || x.cancel_requested != y.cancel_requested
         || x.risk_cents != y.risk_cents || x.margin_cents != y.margin_cents) return(false);
     }
   return(true);
  }
bool UstsS2SafetyPositionRisk(const UstsS2ProtectionPosition &p, const UstsS2PositionValuation &v,
                            const long stamp, long &risk, bool &overflow)
  {
   risk = 0; overflow = false;
   if(v.ticket != p.ticket || v.quantity != p.quantity || v.stop != p.stop || v.bid != p.bid || v.ask != p.ask
      || v.valuation_msc != stamp || v.tick_unit_cents < 1 || v.tick_unit_cents > USTS_S2_SAFETY_CASH_MAX
      || v.cost_cents < 0 || v.cost_cents > USTS_S2_SAFETY_CASH_MAX || p.stop < 1) return(false);
   long distance = (p.side == 1 ? p.bid - p.stop : p.stop - p.ask);
   if(distance < 1) return(false);
   long units = 0, cash = 0;
   if(!UstsS2SafetyMultiply(distance, p.quantity, units) || !UstsS2SafetyMultiply(units, v.tick_unit_cents, cash)
      || !UstsS2SafetyAdd(cash, v.cost_cents, risk)) { overflow = true; return(false); }
   return(true);
  }
void UstsS2BuildAccountSafety(const UstsS2AccountSafetyObservation &e, UstsS2AccountSafetyReport &work)
  {
   // Shared protection builder has already validated envelope and classified rows.
   work.equity_cents = e.equity_cents; work.margin_cents = e.margin_cents;
   work.position_count = e.protection.count; work.pending_count = e.pending_count; work.slots = e.protection.count;
   work.risk_complete = e.pending_coverage && e.valuation_count == e.protection.count;
   work.margin_complete = e.pending_coverage; work.slots_complete = e.pending_coverage;
   for(int i = 0; i < e.protection.count; i++)
     {
      long risk = 0, sum = 0; bool overflow = false;
      bool known = i < e.valuation_count && work.protection.rows[i].advice != USTS_S2_PROTECTION_INVALID_ROW
         && UstsS2SafetyPositionRisk(e.protection.positions[i], e.valuations[i], e.protection.observed_msc, risk, overflow);
      work.position_known[i] = known; work.position_risk[i] = (known ? risk : 0);
      if(overflow) work.arithmetic_fault = true;
      if(work.protection.rows[i].advice == USTS_S2_PROTECTION_INVALID_ROW) work.slots_complete = false;
      if(!known) { work.risk_complete = false; continue; }
      if(risk > UstsS2SafetyCeiling(e.equity_cents, 10)) work.individual_breaches++;
      if(UstsS2SafetyAdd(work.risk_cents, risk, sum)) work.risk_cents = sum;
      else { work.risk_complete = false; work.arithmetic_fault = true; }
     }
   for(int j = 0; j < e.pending_count; j++)
     {
      UstsS2PendingExposure p = e.pending[j]; bool duplicate = false;
      for(int k = 0; k < e.pending_count; k++) if(k != j && e.pending[k].id == p.id) duplicate = true;
      if(duplicate || p.id < 1 || p.instrument < -1 || p.instrument > 9 || p.origin < 0 || p.origin > 2
         || p.slots < 1 || p.slots > USTS_S2_SAFETY_PENDING_CAPACITY
         || p.risk_cents < 0 || p.risk_cents > USTS_S2_SAFETY_CASH_MAX
         || p.margin_cents < 0 || p.margin_cents > USTS_S2_SAFETY_CASH_MAX)
        { work.risk_complete = false; work.margin_complete = false; work.slots_complete = false; continue; }
      if(!p.known) { work.risk_complete = false; work.margin_complete = false; work.slots_complete = false; }
      // Cancel requested, unknown outcome and opposite direction NEVER free reservations.
      long sum = 0;
      if(p.risk_cents > UstsS2SafetyCeiling(e.equity_cents, 10)) work.individual_breaches++;
      if(UstsS2SafetyAdd(work.risk_cents, p.risk_cents, sum)) work.risk_cents = sum;
      else { work.risk_complete = false; work.arithmetic_fault = true; }
      if(UstsS2SafetyAdd(work.margin_cents, p.margin_cents, sum)) work.margin_cents = sum;
      else { work.margin_complete = false; work.arithmetic_fault = true; }
      if(UstsS2SafetyAdd(work.slots, p.slots, sum)) work.slots = sum;
      else { work.slots_complete = false; work.arithmetic_fault = true; }
     }
   work.aggregate_breach = work.risk_cents > UstsS2SafetyCeiling(e.equity_cents, 40);
   work.margin_breach = work.margin_cents > UstsS2SafetyCeiling(e.equity_cents, 70);
   work.slots_breach = work.slots > 5;
   work.emergency_required = work.protection.emergency_required || !work.risk_complete || !work.margin_complete
      || !work.slots_complete || work.individual_breaches > 0 || work.aggregate_breach || work.margin_breach || work.slots_breach;
  }
void UstsS2ReviewAccountSafety(UstsS2AccountSafetySource &source, const string scope, const string environment,
                             const long config, const long now, const long age, UstsS2AccountSafetyReport &report)
  {
   UstsS2InitAccountSafetyReport(report);
   if(!UstsS2CheckpointScopeValid(scope) || (environment != "demo" && environment != "paper")
      || config < 1 || now < 1 || age < 1 || age > 60000) return;
   UstsS2AccountSafetyObservation e; UstsS2InitAccountSafetyObservation(e);
   if(!source.Observe(e) || e.equity_cents < 1 || e.equity_cents > USTS_S2_SAFETY_CASH_MAX
      || e.margin_cents < 0 || e.margin_cents > USTS_S2_SAFETY_CASH_MAX
      || e.valuation_count < 0 || e.valuation_count > USTS_S2_PROTECTION_CAPACITY
      || e.pending_count < 0 || e.pending_count > USTS_S2_SAFETY_PENDING_CAPACITY) return;
   UstsS2AccountSafetyReport work; UstsS2InitAccountSafetyReport(work);
   if(!UstsS2BuildProtectionReview(e.protection, scope, environment, config, now, age, work.protection)) return;
   UstsS2BuildAccountSafety(e, work);
   UstsS2AccountSafetyObservation confirmed; UstsS2InitAccountSafetyObservation(confirmed);
   if(!source.Observe(confirmed) || !UstsS2SameAccountSafety(e, confirmed))
     { report.status = USTS_S2_PROTECTION_SOURCE_CHANGED; return; }
   work.status = USTS_S2_PROTECTION_REVIEWED; report = work;
  }
#endif // USTS_S2_ACCOUNT_SAFETY_REVIEW_MQH
