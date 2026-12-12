#ifndef USTS_S2_RECOVERY_STATE_MQH
#define USTS_S2_RECOVERY_STATE_MQH

// S2-04: supplied-checkpoint validation and non-authorising restart lifecycle.
// NO disk, terminal, network, broker, clock or order API. An adapter must verify
// closed-file integrity and account/environment scope BEFORE supplying a record.
// integrity_verified is an assertion from that adapter, NOT a checksum here.
// No reset API: broker-day transition/cash flows require a later state machine.
// This helper can NEVER arm trading. It does not manage or close positions.

#define USTS_S2_CHECKPOINT_VERSION 1
#define USTS_S2_RECOVERY_MAX_COUNTER 2147483647

enum ENUM_USTS_S2_RECOVERY_RESULT
  {
   USTS_S2_RECOVERY_OK = 0,
   USTS_S2_RECOVERY_INVALID,
   USTS_S2_RECOVERY_SCOPE,
   USTS_S2_RECOVERY_INTEGRITY,
   USTS_S2_RECOVERY_STALE,
   USTS_S2_RECOVERY_CONFLICT,
   USTS_S2_RECOVERY_UNVERIFIED
  };

struct UstsS2Checkpoint
  {
   int version;
   string account_scope;       // opaque local alias, not a credential or login
   string environment;         // demo or paper only
   long generation;
   long server_day;            // supplied positive opaque broker day key
   long day_start_cents;
   long peak_cents;
   bool target_latched;
   bool drawdown_latched;
  };

struct UstsS2RecoveryState
  {
   string account_scope;
   string environment;
   long context;               // must advance on restart, never restored
   long minimum_generation;    // trusted externally retained anti-rollback floor
   UstsS2Checkpoint retained;
   bool has_retained;
   bool checkpoint_ok;
   bool reconciled;
   bool connected;
  };

void UstsS2InitCheckpoint(UstsS2Checkpoint &c)
  {
   c.version = USTS_S2_CHECKPOINT_VERSION;
   c.account_scope = "";
   c.environment = "";
   c.generation = 0;
   c.server_day = 0;
   c.day_start_cents = 0;
   c.peak_cents = 0;
   c.target_latched = false;
   c.drawdown_latched = false;
  }

// Fresh construction only. Do not reinitialise to recover an existing account:
// use RestartRecovery to retain high-water/latches and the generation floor.
ENUM_USTS_S2_RECOVERY_RESULT UstsS2InitRecovery(UstsS2RecoveryState &s,
                            const string account_scope, const string environment,
                            const long context, const long minimum_generation)
  {
   s.account_scope = "";
   s.environment = "";
   s.context = 0;
   s.minimum_generation = 0;
   UstsS2InitCheckpoint(s.retained);
   s.has_retained = false;
   s.checkpoint_ok = false;
   s.reconciled = false;
   s.connected = false;
   if(account_scope == "" || (environment != "demo" && environment != "paper")
      || context < 1 || context > USTS_S2_RECOVERY_MAX_COUNTER
      || minimum_generation < 0 || minimum_generation > USTS_S2_RECOVERY_MAX_COUNTER)
      return(USTS_S2_RECOVERY_INVALID);
   s.account_scope = account_scope;
   s.environment = environment;
   s.context = context;
   s.minimum_generation = minimum_generation;
   return(USTS_S2_RECOVERY_OK);
  }

ENUM_USTS_S2_RECOVERY_RESULT UstsS2RestartRecovery(UstsS2RecoveryState &s,
                                                   const long new_context)
  {
   // Even a rejected restart spends every ephemeral proof.
   s.checkpoint_ok = false;
   s.reconciled = false;
   s.connected = false;
   if(s.context < 1 || new_context <= s.context
      || new_context > USTS_S2_RECOVERY_MAX_COUNTER)
      return(USTS_S2_RECOVERY_STALE);
   s.context = new_context;
   return(USTS_S2_RECOVERY_OK);
  }

ENUM_USTS_S2_RECOVERY_RESULT UstsS2RestoreCheckpoint(UstsS2RecoveryState &s,
                                  const UstsS2Checkpoint &c,
                                  const bool integrity_verified)
  {
   s.checkpoint_ok = false;
   s.reconciled = false;
   if(s.context < 1 || c.version != USTS_S2_CHECKPOINT_VERSION
      || c.generation < 1 || c.generation > USTS_S2_RECOVERY_MAX_COUNTER
      || c.server_day < 1 || c.day_start_cents < 1 || c.peak_cents < c.day_start_cents)
      return(USTS_S2_RECOVERY_INVALID);
   if(c.account_scope != s.account_scope || c.environment != s.environment)
      return(USTS_S2_RECOVERY_SCOPE);
   if(!integrity_verified)
      return(USTS_S2_RECOVERY_INTEGRITY);
   if(c.generation < s.minimum_generation)
      return(USTS_S2_RECOVERY_STALE);
   if(s.has_retained)
     {
      // Neither a new day nor changed capital baseline is inferred from a file.
      if(c.server_day != s.retained.server_day
         || c.day_start_cents != s.retained.day_start_cents
         || c.peak_cents < s.retained.peak_cents
         || (s.retained.target_latched && !c.target_latched)
         || (s.retained.drawdown_latched && !c.drawdown_latched))
         return(USTS_S2_RECOVERY_CONFLICT);
      // Repeating a generation is allowed only for an identical payload.
      if(c.generation == s.retained.generation
         && (c.peak_cents != s.retained.peak_cents
             || c.target_latched != s.retained.target_latched
             || c.drawdown_latched != s.retained.drawdown_latched))
         return(USTS_S2_RECOVERY_CONFLICT);
     }
   s.retained = c;
   s.has_retained = true;
   s.minimum_generation = c.generation;
   s.checkpoint_ok = true;
   return(USTS_S2_RECOVERY_OK);
  }

void UstsS2RecoveryConnection(UstsS2RecoveryState &s, const bool connected)
  {
   // A reconnect never resurrects a previously supplied reconciliation.
   if(!connected || !s.connected)
      s.reconciled = false;
   s.connected = connected;
  }

ENUM_USTS_S2_RECOVERY_RESULT UstsS2ReconcileRecovery(UstsS2RecoveryState &s,
                  const string account_scope, const string environment,
                  const long context, const long generation, const long server_day,
                  const bool whole_account_verified, const bool coverage_verified,
                  const int unresolved_intents, const int unprotected_positions)
  {
   s.reconciled = false;
   if(account_scope != s.account_scope || environment != s.environment)
      return(USTS_S2_RECOVERY_SCOPE);
   if(context != s.context || !s.checkpoint_ok || !s.has_retained
      || generation != s.retained.generation || server_day != s.retained.server_day)
      return(USTS_S2_RECOVERY_STALE);
   if(unresolved_intents < 0 || unprotected_positions < 0)
      return(USTS_S2_RECOVERY_INVALID);
   if(!s.connected || !whole_account_verified || !coverage_verified
      || unresolved_intents != 0 || unprotected_positions != 0)
      return(USTS_S2_RECOVERY_UNVERIFIED);
   s.reconciled = true;
   return(USTS_S2_RECOVERY_OK);
  }

// Readiness of THESE prerequisites ONLY, never authorisation to enter.
// No fresh manual authorisation is accepted or restored by this module.
bool UstsS2RecoveryPrerequisites(const UstsS2RecoveryState &s)
  {
   return(s.checkpoint_ok && s.has_retained && s.reconciled && s.connected
          && !s.retained.target_latched && !s.retained.drawdown_latched);
  }

#endif // USTS_S2_RECOVERY_STATE_MQH
