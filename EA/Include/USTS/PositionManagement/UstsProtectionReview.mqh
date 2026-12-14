#ifndef USTS_S2_PROTECTION_REVIEW_MQH
#define USTS_S2_PROTECTION_REVIEW_MQH
#include <USTS\Recovery\UstsCheckpointCodec.mqh>
#define USTS_S2_PROTECTION_CAPACITY 32
#define USTS_S2_PROTECTION_VALUE_MAX 1000000000000

// Advisory only. No runtime invokes this source; no broker request or authority.
// All prices/distances are integer ticks from a separately qualified source.
enum ENUM_USTS_S2_PROTECTION_ADVICE
  {
   USTS_S2_PROTECTION_UNREVIEWED = 0,
   USTS_S2_PROTECTION_KEEP,
   USTS_S2_PROTECTION_ATTACH_SUGGESTION,
   USTS_S2_PROTECTION_TIGHTEN_SUGGESTION,
   USTS_S2_PROTECTION_EMERGENCY_ASSESSMENT,
   USTS_S2_PROTECTION_INVALID_ROW,
   USTS_S2_PROTECTION_OUTSIDE_COVERAGE
  };
enum ENUM_USTS_S2_PROTECTION_REVIEW_STATUS
  {
   USTS_S2_PROTECTION_SOURCE_REFUSED = 0,
   USTS_S2_PROTECTION_SOURCE_CHANGED,
   USTS_S2_PROTECTION_REVIEWED
  };
struct UstsS2ProtectionPosition
  {
   long ticket;
   int instrument;
   int origin; // 0 manual, 1 EA, 2 other; none are excluded from review.
   int side; // +1 BUY, -1 SELL
   long quantity;
   long bid;
   long ask;
   long stop;
   long candidate;
   long stop_distance;
   long freeze_distance;
   long position_msc;
   long quote_msc;
   long candidate_msc;
  };
struct UstsS2ProtectionObservation
  {
   bool valid;
   string account_scope;
   string environment;
   long config_version;
   long revision;
   long observed_msc;
   bool whole_account;
   bool connected;
   int count;
   UstsS2ProtectionPosition positions[USTS_S2_PROTECTION_CAPACITY];
  };
struct UstsS2ProtectionAdvice
  {
   long ticket;
   int instrument;
   int origin;
   int advice;
   bool emergency_required;
   long suggested_stop;
  };
struct UstsS2ProtectionReport
  {
   int status;
   bool entry_blocked; // Always true: review is never entry/protection authority.
   int count;
   int emergency_count;
   bool emergency_required; // Unknown observation also requires assessment, even with zero rows.
   long revision;
   long observed_msc;
   UstsS2ProtectionAdvice rows[USTS_S2_PROTECTION_CAPACITY];
  };
void UstsS2InitProtectionPosition(UstsS2ProtectionPosition &p)
  {
   p.ticket = 0; p.instrument = -1; p.origin = -1; p.side = 0; p.quantity = 0;
   p.bid = 0; p.ask = 0; p.stop = 0; p.candidate = 0; p.stop_distance = 0;
   p.freeze_distance = 0; p.position_msc = 0; p.quote_msc = 0; p.candidate_msc = 0;
  }
void UstsS2InitProtectionObservation(UstsS2ProtectionObservation &e)
  {
   e.valid = false; e.account_scope = ""; e.environment = ""; e.config_version = 0;
   e.revision = 0; e.observed_msc = 0; e.whole_account = false; e.connected = false; e.count = 0;
   for(int i = 0; i < USTS_S2_PROTECTION_CAPACITY; i++) UstsS2InitProtectionPosition(e.positions[i]);
  }
void UstsS2InitProtectionReport(UstsS2ProtectionReport &r)
  {
   r.status = USTS_S2_PROTECTION_SOURCE_REFUSED; r.entry_blocked = true; r.count = 0;
   r.emergency_count = 0; r.emergency_required = true; r.revision = 0; r.observed_msc = 0;
   for(int i = 0; i < USTS_S2_PROTECTION_CAPACITY; i++)
     {
      r.rows[i].ticket = 0; r.rows[i].instrument = -1; r.rows[i].origin = -1;
      r.rows[i].advice = USTS_S2_PROTECTION_UNREVIEWED; r.rows[i].emergency_required = true;
      r.rows[i].suggested_stop = 0;
     }
  }
class UstsS2ProtectionSource
  {
public:
   virtual bool Observe(UstsS2ProtectionObservation &e)
     { UstsS2InitProtectionObservation(e); return(false); }
  };
bool UstsS2ProtectionFresh(const long stamp, const long now, const long age)
  { return(stamp > 0 && now > 0 && age >= 1 && age <= 60000 && stamp <= now && now - stamp <= age); }
bool UstsS2SameProtectionPosition(const UstsS2ProtectionPosition &a, const UstsS2ProtectionPosition &b)
  {
   return(a.ticket == b.ticket && a.instrument == b.instrument && a.origin == b.origin && a.side == b.side
      && a.quantity == b.quantity && a.bid == b.bid && a.ask == b.ask && a.stop == b.stop
      && a.candidate == b.candidate && a.stop_distance == b.stop_distance && a.freeze_distance == b.freeze_distance
      && a.position_msc == b.position_msc && a.quote_msc == b.quote_msc && a.candidate_msc == b.candidate_msc);
  }
bool UstsS2SameProtectionObservation(const UstsS2ProtectionObservation &a, const UstsS2ProtectionObservation &b)
  {
   if(a.valid != b.valid || a.account_scope != b.account_scope || a.environment != b.environment
      || a.config_version != b.config_version || a.revision != b.revision || a.observed_msc != b.observed_msc
      || a.whole_account != b.whole_account || a.connected != b.connected || a.count != b.count
      || a.count < 0 || a.count > USTS_S2_PROTECTION_CAPACITY) return(false);
   for(int i = 0; i < a.count; i++)
      if(!UstsS2SameProtectionPosition(a.positions[i], b.positions[i])) return(false);
   return(true);
  }
bool UstsS2ProtectionRowValid(const UstsS2ProtectionPosition &p, const long observed, const long now, const long age)
  {
   return(p.ticket > 0 && p.instrument >= -1 && p.instrument < 10 && p.origin >= 0 && p.origin <= 2
      && (p.side == 1 || p.side == -1) && p.quantity > 0 && p.quantity <= USTS_S2_PROTECTION_VALUE_MAX
      && p.bid > 0 && p.bid <= USTS_S2_PROTECTION_VALUE_MAX && p.ask >= p.bid && p.ask <= USTS_S2_PROTECTION_VALUE_MAX
      && p.stop >= 0 && p.stop <= USTS_S2_PROTECTION_VALUE_MAX
      && p.candidate >= 0 && p.candidate <= USTS_S2_PROTECTION_VALUE_MAX
      && p.stop_distance >= 0 && p.stop_distance <= USTS_S2_PROTECTION_VALUE_MAX
      && p.freeze_distance >= 0 && p.freeze_distance <= USTS_S2_PROTECTION_VALUE_MAX
      && UstsS2ProtectionFresh(p.position_msc, now, age) && p.position_msc <= observed
      && UstsS2ProtectionFresh(p.quote_msc, now, age) && p.quote_msc <= observed);
  }
void UstsS2ReviewProtectionRow(const UstsS2ProtectionPosition &p, const long now, const long age,
                              UstsS2ProtectionAdvice &r)
  {
   // Caller has validated shape and duplicate exclusion before arithmetic.
   r.ticket = p.ticket; r.instrument = p.instrument; r.origin = p.origin;
   r.suggested_stop = 0; r.emergency_required = true;
   if(p.instrument == -1) { r.advice = USTS_S2_PROTECTION_OUTSIDE_COVERAGE; return; }
   bool protected_stop = p.stop > 0 && (p.side == 1 ? p.stop < p.bid : p.stop > p.ask);
   r.emergency_required = !protected_stop;
   r.advice = protected_stop ? USTS_S2_PROTECTION_KEEP : USTS_S2_PROTECTION_EMERGENCY_ASSESSMENT;
   if(p.candidate < 1 || !UstsS2ProtectionFresh(p.candidate_msc, now, age)
      || p.candidate_msc > p.position_msc || p.candidate_msc > p.quote_msc) return;
   long distance = (p.side == 1 ? p.bid - p.candidate : p.candidate - p.ask);
   if(distance <= 0 || distance < p.stop_distance || distance <= p.freeze_distance) return;
   // Strict freeze exclusion is conservative at the freeze boundary. Never widen
   // ANY positive observed stop, including a breached/malformed protective side.
   if(p.stop > 0 && (p.side == 1 ? p.candidate <= p.stop : p.candidate >= p.stop)) return;
   r.suggested_stop = p.candidate;
   r.advice = (p.stop == 0 ? USTS_S2_PROTECTION_ATTACH_SUGGESTION : USTS_S2_PROTECTION_TIGHTEN_SUGGESTION);
  }
// Shared pure builder. Caller must still confirm the observation before publishing.
bool UstsS2BuildProtectionReview(const UstsS2ProtectionObservation &e, const string scope, const string environment,
                               const long config, const long now, const long age, UstsS2ProtectionReport &work)
  {
   UstsS2InitProtectionReport(work);
   if(!UstsS2CheckpointScopeValid(scope) || (environment != "demo" && environment != "paper")
      || config < 1 || now < 1 || age < 1 || age > 60000) return(false);
   if(!e.valid || e.account_scope != scope || e.environment != environment
      || e.config_version != config || e.revision < 1 || !e.whole_account || !e.connected
      || e.count < 0 || e.count > USTS_S2_PROTECTION_CAPACITY
      || !UstsS2ProtectionFresh(e.observed_msc, now, age)) return(false);
   work.count = e.count; work.revision = e.revision; work.observed_msc = e.observed_msc;
   for(int i = 0; i < e.count; i++)
     {
      bool duplicate = false;
      for(int j = 0; j < e.count; j++) if(i != j && e.positions[i].ticket == e.positions[j].ticket) duplicate = true;
      if(duplicate || !UstsS2ProtectionRowValid(e.positions[i], e.observed_msc, now, age))
        {
         work.rows[i].ticket = e.positions[i].ticket; work.rows[i].instrument = e.positions[i].instrument;
         work.rows[i].origin = e.positions[i].origin; work.rows[i].advice = USTS_S2_PROTECTION_INVALID_ROW;
        }
      else UstsS2ReviewProtectionRow(e.positions[i], now, age, work.rows[i]);
      if(work.rows[i].emergency_required) work.emergency_count++;
     }
   work.emergency_required = (work.emergency_count > 0);
   work.status = USTS_S2_PROTECTION_REVIEWED; return(true);
  }
void UstsS2ReviewProtection(UstsS2ProtectionSource &source, const string scope, const string environment,
                          const long config, const long now, const long age, UstsS2ProtectionReport &report)
  {
   UstsS2InitProtectionReport(report);
   if(!UstsS2CheckpointScopeValid(scope) || (environment != "demo" && environment != "paper")
      || config < 1 || now < 1 || age < 1 || age > 60000) return;
   UstsS2ProtectionObservation e; UstsS2InitProtectionObservation(e);
   if(!source.Observe(e)) return;
   UstsS2ProtectionReport work;
   if(!UstsS2BuildProtectionReview(e, scope, environment, config, now, age, work)) return;
   UstsS2ProtectionObservation confirmed; UstsS2InitProtectionObservation(confirmed);
   if(!source.Observe(confirmed) || !UstsS2SameProtectionObservation(e, confirmed))
     { report.status = USTS_S2_PROTECTION_SOURCE_CHANGED; return; }
   report = work;
  }
#endif // USTS_S2_PROTECTION_REVIEW_MQH
