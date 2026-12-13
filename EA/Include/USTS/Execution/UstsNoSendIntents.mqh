#ifndef USTS_S2_NO_SEND_INTENTS_MQH
#define USTS_S2_NO_SEND_INTENTS_MQH
#define USTS_S2_INTENT_CAPACITY 32
#define USTS_S2_INTENT_COUNTER_MAX 2147483647

// Bounded IN-MEMORY proposal ledger only; no broker, file or terminal APIs.
// No volume/price/order builder exists. Reconciled outcomes are SIMULATED only,
// never evidence of a fill, stop, cancellation, flat position or released risk.
// Fresh constructors are not reset commands; the future owner must enforce this.
enum ENUM_USTS_S2_INTENT_KIND
  {
   USTS_S2_INTENT_ENTRY = 1,
   USTS_S2_INTENT_CANCEL,
   USTS_S2_INTENT_PROTECT,
   USTS_S2_INTENT_CLOSE
  };
enum ENUM_USTS_S2_INTENT_STATE
  {
   USTS_S2_INTENT_RECORDED = 0,
   USTS_S2_INTENT_RECEIPT,
   USTS_S2_INTENT_UNRESOLVED,
   USTS_S2_INTENT_SIM_RECONCILED
  };
enum ENUM_USTS_S2_INTENT_RESULT
  {
   USTS_S2_INTENT_OK = 0,
   USTS_S2_INTENT_INVALID,
   USTS_S2_INTENT_SCOPE,
   USTS_S2_INTENT_STALE,
   USTS_S2_INTENT_FULL,
   USTS_S2_INTENT_UNKNOWN,
   USTS_S2_INTENT_UNVERIFIED,
   USTS_S2_INTENT_CONFLICT
  };
struct UstsS2IntentProposal
  {
   string account_scope;
   string environment;
   long context;
   long config_version;
   long request_id;
   long observed_msc;
   int kind;
   int instrument_index;
   long reference_id;  // entry: 0; cancel: proposal ID; protect/close: opaque synthetic ticket
  };
struct UstsS2IntentRow
  {
   UstsS2IntentProposal proposal;
   int state;
   int simulated_outcome; // 0 unknown; 1 simulated done; 2 discarded without sending
  };
struct UstsS2IntentLedger
  {
   string account_scope;
   string environment;
   long context;
   long config_version;
   long last_request_id;
   long last_msc;
   int count;
   bool ready;
   UstsS2IntentRow rows[USTS_S2_INTENT_CAPACITY];
  };

bool UstsS2InitIntents(UstsS2IntentLedger &l, const string scope, const string environment,
                       const long context, const long config_version, const long trusted_id_floor)
  {
   l.ready = false;
   l.account_scope = scope;
   l.environment = environment;
   l.context = context;
   l.config_version = config_version;
   l.last_request_id = trusted_id_floor;
   l.last_msc = 0;
   l.count = 0;
   if(scope == "" || (environment != "demo" && environment != "paper")
      || context < 1 || context > USTS_S2_INTENT_COUNTER_MAX || config_version < 1
      || trusted_id_floor < 0 || trusted_id_floor > USTS_S2_INTENT_COUNTER_MAX) return(false);
   l.ready = true;
   return(true);
  }
int UstsS2FindIntent(const UstsS2IntentLedger &l, const long request_id)
  {
   for(int i = 0; i < l.count; i++)
      if(l.rows[i].proposal.request_id == request_id) return(i);
   return(-1);
  }
int UstsS2UnresolvedIntents(const UstsS2IntentLedger &l)
  {
   int count = 0;
   for(int i = 0; i < l.count; i++)
      if(l.rows[i].state != USTS_S2_INTENT_SIM_RECONCILED) count++;
   return(count);
  }
ENUM_USTS_S2_INTENT_RESULT UstsS2RecordIntent(UstsS2IntentLedger &l, const UstsS2IntentProposal &p)
  {
   if(!l.ready || p.request_id < 1 || p.request_id > USTS_S2_INTENT_COUNTER_MAX
      || p.observed_msc < 1 || p.kind < USTS_S2_INTENT_ENTRY || p.kind > USTS_S2_INTENT_CLOSE
      || p.instrument_index < 0 || p.instrument_index > 9) return(USTS_S2_INTENT_INVALID);
   if(p.account_scope != l.account_scope || p.environment != l.environment
      || p.config_version != l.config_version) return(USTS_S2_INTENT_SCOPE);
   if(p.context != l.context || p.request_id <= l.last_request_id || p.observed_msc < l.last_msc)
      return(USTS_S2_INTENT_STALE);
   if(p.kind == USTS_S2_INTENT_ENTRY && p.reference_id != 0) return(USTS_S2_INTENT_INVALID);
   if(p.kind != USTS_S2_INTENT_ENTRY && p.reference_id < 1) return(USTS_S2_INTENT_INVALID);
   if(p.kind == USTS_S2_INTENT_CANCEL)
     {
      int target = UstsS2FindIntent(l, p.reference_id);
      if(target < 0) return(USTS_S2_INTENT_UNKNOWN);
      if(l.rows[target].proposal.kind != USTS_S2_INTENT_ENTRY
         || l.rows[target].proposal.instrument_index != p.instrument_index
         || l.rows[target].state == USTS_S2_INTENT_SIM_RECONCILED) return(USTS_S2_INTENT_CONFLICT);
     }
   if(l.count >= USTS_S2_INTENT_CAPACITY) return(USTS_S2_INTENT_FULL);
   l.rows[l.count].proposal = p;
   l.rows[l.count].state = USTS_S2_INTENT_RECORDED;
   l.rows[l.count].simulated_outcome = 0;
   l.count++;
   l.last_request_id = p.request_id;
   l.last_msc = p.observed_msc;
   return(USTS_S2_INTENT_OK);
  }
ENUM_USTS_S2_INTENT_RESULT UstsS2IntentReceipt(UstsS2IntentLedger &l,
                              const string scope, const string environment, const long config_version,
                              const long context, const long request_id)
  {
   if(scope != l.account_scope || environment != l.environment || config_version != l.config_version)
      return(USTS_S2_INTENT_SCOPE);
   if(!l.ready || context != l.context) return(USTS_S2_INTENT_STALE);
   int i = UstsS2FindIntent(l, request_id);
   if(i < 0) return(USTS_S2_INTENT_UNKNOWN);
   if(l.rows[i].state != USTS_S2_INTENT_SIM_RECONCILED)
      l.rows[i].state = USTS_S2_INTENT_RECEIPT;
   return(USTS_S2_INTENT_OK);
  }
ENUM_USTS_S2_INTENT_RESULT UstsS2ReconcileSimulatedIntent(UstsS2IntentLedger &l,
                        const string scope, const string environment, const long config_version,
                        const long context, const long request_id,
                        const int simulated_outcome, const bool evidence_verified)
  {
   if(scope != l.account_scope || environment != l.environment || config_version != l.config_version)
      return(USTS_S2_INTENT_SCOPE);
   if(!l.ready || context != l.context) return(USTS_S2_INTENT_STALE);
   int i = UstsS2FindIntent(l, request_id);
   if(i < 0) return(USTS_S2_INTENT_UNKNOWN);
   if(!evidence_verified || simulated_outcome < 1 || simulated_outcome > 2)
     {
      l.rows[i].state = USTS_S2_INTENT_UNRESOLVED;
      return(USTS_S2_INTENT_UNVERIFIED);
     }
   if(l.rows[i].simulated_outcome != 0 && l.rows[i].simulated_outcome != simulated_outcome)
     {
      l.rows[i].state = USTS_S2_INTENT_UNRESOLVED;
      return(USTS_S2_INTENT_CONFLICT);
     }
   l.rows[i].simulated_outcome = simulated_outcome;
   l.rows[i].state = USTS_S2_INTENT_SIM_RECONCILED;
   return(USTS_S2_INTENT_OK);
  }
bool UstsS2RestartIntents(UstsS2IntentLedger &l, const long new_context)
  {
   // Even a rejected restart withdraws non-final proof, preserving IDs and rows.
   for(int i = 0; i < l.count; i++)
      if(l.rows[i].state != USTS_S2_INTENT_SIM_RECONCILED)
         l.rows[i].state = USTS_S2_INTENT_UNRESOLVED;
   if(!l.ready || new_context <= l.context || new_context > USTS_S2_INTENT_COUNTER_MAX) return(false);
   l.context = new_context;
   return(true);
  }
#endif // USTS_S2_NO_SEND_INTENTS_MQH
