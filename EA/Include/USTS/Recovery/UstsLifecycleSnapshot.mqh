#ifndef USTS_S2_LIFECYCLE_SNAPSHOT_MQH
#define USTS_S2_LIFECYCLE_SNAPSHOT_MQH
#define USTS_S2_SNAPSHOT_TEXT_MAX 16384
#include <USTS\Recovery\UstsFoundationLifecycle.mqh>
#include <USTS\Recovery\UstsCheckpointCodec.mqh>

// TFLS1: separate from TFCP1. Daily facts, proposal rows, FIFO and fault/counter
// state only. NO mode, authorisation, connection, selection, mapping, quote or
// proof freshness is encoded. Adler-32 is corruption detection, not provenance.
struct UstsS2LifecycleSnapshot
  {
   bool valid;
   long generation;
   UstsS2FoundationLifecycle state;
  };

bool UstsS2SnapshotStateValid(const UstsS2FoundationLifecycle &s)
  {
   if(!s.ready || !s.intents.ready || !s.events.ready
      || !UstsS2CheckpointScopeValid(s.recovery.account_scope)
      || (s.recovery.environment != "demo" && s.recovery.environment != "paper")
      || s.recovery.context < 1 || s.recovery.context > USTS_S2_RECOVERY_MAX_COUNTER
      || s.intents.account_scope != s.recovery.account_scope || s.events.account_scope != s.recovery.account_scope
      || s.intents.environment != s.recovery.environment || s.events.environment != s.recovery.environment
      || s.intents.context != s.recovery.context || s.events.context < 1 || s.events.context > s.recovery.context
      || s.intents.config_version < 1 || s.events.config_version != s.intents.config_version
      || s.recovery.minimum_generation < 0 || s.recovery.minimum_generation > USTS_S2_RECOVERY_MAX_COUNTER)
      return(false);
   if(s.recovery.has_retained)
     {
      if(!UstsS2CheckpointShapeValid(s.recovery.retained)
         || s.recovery.retained.account_scope != s.recovery.account_scope
         || s.recovery.retained.environment != s.recovery.environment
         || s.recovery.retained.generation > s.recovery.minimum_generation) return(false);
     }
   else if(s.recovery.retained.generation != 0 || s.recovery.retained.server_day != 0
      || s.recovery.retained.day_start_cents != 0 || s.recovery.retained.peak_cents != 0
      || s.recovery.retained.target_latched || s.recovery.retained.drawdown_latched) return(false);
   if(s.storage_attempt < 0 || s.storage_attempt > USTS_S2_RECOVERY_MAX_COUNTER
      || s.storage_expected_generation < 0 || s.storage_expected_generation > USTS_S2_RECOVERY_MAX_COUNTER
      || ((s.storage_attempt == 0) != (s.storage_expected_generation == 0))
      || (s.storage_pending && s.storage_attempt == 0)
      || s.intents.count < 0 || s.intents.count > USTS_S2_INTENT_CAPACITY
      || s.intents.last_request_id < 0 || s.intents.last_request_id > USTS_S2_INTENT_COUNTER_MAX
      || s.intents.last_msc < 0) return(false);
   long previous_id = 0, previous_msc = 0, previous_context = 0;
   for(int i = 0; i < s.intents.count; i++)
     {
      UstsS2IntentRow row = s.intents.rows[i];
      UstsS2IntentProposal p = row.proposal;
      if(p.account_scope != s.recovery.account_scope || p.environment != s.recovery.environment
         || p.config_version != s.intents.config_version || p.context < 1 || p.context > s.recovery.context
         || p.context < previous_context || p.request_id <= previous_id || p.request_id > s.intents.last_request_id
         || p.observed_msc < 1 || p.observed_msc < previous_msc || p.observed_msc > s.intents.last_msc
         || p.instrument_index < 0 || p.instrument_index > 9 || p.kind < 1 || p.kind > 4
         || row.state < 0 || row.state > 3 || row.simulated_outcome < 0 || row.simulated_outcome > 2
         || (row.state == USTS_S2_INTENT_RECORDED && row.simulated_outcome != 0)
         || (row.state == USTS_S2_INTENT_SIM_RECONCILED && row.simulated_outcome == 0)
         || (p.kind == USTS_S2_INTENT_ENTRY && p.reference_id != 0)
         || (p.kind != USTS_S2_INTENT_ENTRY && p.reference_id < 1)) return(false);
      if(p.kind == USTS_S2_INTENT_CANCEL)
        {
         int target = UstsS2FindIntent(s.intents, p.reference_id);
         if(target < 0 || target >= i || s.intents.rows[target].proposal.kind != USTS_S2_INTENT_ENTRY
            || s.intents.rows[target].proposal.instrument_index != p.instrument_index) return(false);
        }
      previous_id = p.request_id; previous_msc = p.observed_msc; previous_context = p.context;
     }
   if(s.intents.count > 0 && (previous_id != s.intents.last_request_id || previous_msc != s.intents.last_msc)) return(false);
   if(s.events.head < 0 || s.events.head >= USTS_S2_EVENT_CAPACITY || s.events.count < 0
      || s.events.count > USTS_S2_EVENT_CAPACITY || s.events.next_sequence < 1
      || s.events.next_sequence > (long)USTS_S2_EVENT_MAX_SEQUENCE + 1 || s.events.last_msc < 0) return(false);
   previous_msc = 0;
   for(int i = 0; i < s.events.count; i++)
     {
      UstsS2Event e = s.events.events[(s.events.head + i) % USTS_S2_EVENT_CAPACITY];
      if(e.sequence < 1 || e.sequence != s.events.next_sequence - s.events.count + i
         || e.observed_msc < 1 || e.observed_msc < previous_msc || e.observed_msc > s.events.last_msc
         || e.kind < 1 || e.kind > USTS_S2_EVENT_AUDIT_FAULT || e.reason_code < 0
         || e.instrument_index < -1 || e.instrument_index > 9) return(false);
      previous_msc = e.observed_msc;
     }
   return(s.events.count == 0 || previous_msc == s.events.last_msc);
  }

void UstsS2SnapshotNumber(string &text, const long value)
  {
   text += IntegerToString(value) + "|";
  }
bool UstsS2EncodeLifecycleSnapshot(const UstsS2LifecycleSnapshot &snapshot, string &text)
  {
   text = "";
   if(!snapshot.valid || snapshot.generation < 1 || snapshot.generation > USTS_S2_RECOVERY_MAX_COUNTER
      || !UstsS2SnapshotStateValid(snapshot.state)) return(false);
   UstsS2FoundationLifecycle s = snapshot.state;
   string prefix = "TFLS1|";
   UstsS2SnapshotNumber(prefix, snapshot.generation);
   prefix += s.recovery.account_scope + "|" + s.recovery.environment + "|";
   UstsS2SnapshotNumber(prefix, s.recovery.context); UstsS2SnapshotNumber(prefix, s.intents.config_version);
   UstsS2SnapshotNumber(prefix, s.recovery.minimum_generation); UstsS2SnapshotNumber(prefix, s.recovery.has_retained ? 1 : 0);
   UstsS2SnapshotNumber(prefix, s.recovery.retained.generation); UstsS2SnapshotNumber(prefix, s.recovery.retained.server_day);
   UstsS2SnapshotNumber(prefix, s.recovery.retained.day_start_cents); UstsS2SnapshotNumber(prefix, s.recovery.retained.peak_cents);
   UstsS2SnapshotNumber(prefix, s.recovery.retained.target_latched ? 1 : 0); UstsS2SnapshotNumber(prefix, s.recovery.retained.drawdown_latched ? 1 : 0);
   UstsS2SnapshotNumber(prefix, s.lifecycle_fault ? 1 : 0); UstsS2SnapshotNumber(prefix, s.storage_fault ? 1 : 0);
   UstsS2SnapshotNumber(prefix, s.storage_pending ? 1 : 0); UstsS2SnapshotNumber(prefix, s.storage_attempt);
   UstsS2SnapshotNumber(prefix, s.storage_expected_generation); UstsS2SnapshotNumber(prefix, s.intents.last_request_id);
   UstsS2SnapshotNumber(prefix, s.intents.last_msc); UstsS2SnapshotNumber(prefix, s.intents.count);
   for(int i = 0; i < s.intents.count; i++)
     {
      UstsS2IntentRow r = s.intents.rows[i];
      UstsS2SnapshotNumber(prefix, r.proposal.context); UstsS2SnapshotNumber(prefix, r.proposal.request_id);
      UstsS2SnapshotNumber(prefix, r.proposal.observed_msc); UstsS2SnapshotNumber(prefix, r.proposal.kind);
      UstsS2SnapshotNumber(prefix, r.proposal.instrument_index); UstsS2SnapshotNumber(prefix, r.proposal.reference_id);
      UstsS2SnapshotNumber(prefix, r.state); UstsS2SnapshotNumber(prefix, r.simulated_outcome);
     }
   UstsS2SnapshotNumber(prefix, s.events.context); UstsS2SnapshotNumber(prefix, s.events.next_sequence);
   UstsS2SnapshotNumber(prefix, s.events.last_msc); UstsS2SnapshotNumber(prefix, s.events.count);
   UstsS2SnapshotNumber(prefix, s.events.audit_fault ? 1 : 0);
   for(int i = 0; i < s.events.count; i++)
     {
      UstsS2Event e = s.events.events[(s.events.head + i) % USTS_S2_EVENT_CAPACITY];
      UstsS2SnapshotNumber(prefix, e.sequence); UstsS2SnapshotNumber(prefix, e.observed_msc);
      UstsS2SnapshotNumber(prefix, e.kind); UstsS2SnapshotNumber(prefix, e.reason_code);
      UstsS2SnapshotNumber(prefix, e.instrument_index + 1);
     }
   string encoded = prefix + IntegerToString(UstsS2CheckpointChecksum(prefix)) + "\n";
   if(StringLen(encoded) > USTS_S2_SNAPSHOT_TEXT_MAX) return(false);
   text = encoded;
   return(true);
  }

bool UstsS2SnapshotReadNumber(const string text, int &cursor, const long maximum, long &value)
  {
   string token;
   if(!UstsS2ReadCheckpointToken(text, cursor, token)) return(false);
   return(UstsS2ReadCheckpointNumber(token, maximum, value));
  }
bool UstsS2DecodeLifecycleSnapshot(const string text, UstsS2LifecycleSnapshot &snapshot)
  {
   // Keep previous facts inaccessible, not replaced by stale/partially parsed data.
   snapshot.valid = false;
   int n = StringLen(text), cursor = 0;
   if(n < 1 || n > USTS_S2_SNAPSHOT_TEXT_MAX || StringGetCharacter(text, n - 1) != 10) return(false);
   string token, scope, environment;
   long generation = 0;
   if(!UstsS2ReadCheckpointToken(text, cursor, token) || token != "TFLS1"
      || !UstsS2SnapshotReadNumber(text, cursor, USTS_S2_RECOVERY_MAX_COUNTER, generation)
      || generation < 1
      || !UstsS2ReadCheckpointToken(text, cursor, scope) || !UstsS2ReadCheckpointToken(text, cursor, environment)) return(false);
   // Eighteen header values: context/config/floor, retained daily facts,
   // fault/pending flags, attempt/expected generation and intent ID/time/count.
   long values[18];
   for(int i = 0; i < 18; i++)
      if(!UstsS2SnapshotReadNumber(text, cursor, USTS_S2_CHECKPOINT_LONG_MAX, values[i])) return(false);
   UstsS2LifecycleSnapshot candidate;
   candidate.valid = true; candidate.generation = generation;
   UstsS2InitLifecycle(candidate.state, scope, environment, values[0], values[1], values[2], values[15]);
   UstsS2FoundationLifecycle s = candidate.state;
   if(values[3] > 1 || values[8] > 1 || values[9] > 1 || values[10] > 1 || values[11] > 1 || values[12] > 1
      || values[17] > USTS_S2_INTENT_CAPACITY || values[15] > USTS_S2_INTENT_COUNTER_MAX) return(false);
   s.recovery.has_retained = (values[3] == 1);
   s.recovery.retained.generation = values[4]; s.recovery.retained.server_day = values[5];
   s.recovery.retained.day_start_cents = values[6]; s.recovery.retained.peak_cents = values[7];
   s.recovery.retained.target_latched = (values[8] == 1); s.recovery.retained.drawdown_latched = (values[9] == 1);
   if(s.recovery.has_retained) { s.recovery.retained.account_scope = scope; s.recovery.retained.environment = environment; }
   s.lifecycle_fault = (values[10] == 1); s.storage_fault = (values[11] == 1); s.storage_pending = (values[12] == 1);
   s.storage_attempt = values[13]; s.storage_expected_generation = values[14];
   s.intents.last_request_id = values[15]; s.intents.last_msc = values[16]; s.intents.count = (int)values[17];
   for(int i = 0; i < s.intents.count; i++)
     {
      long row[8];
      for(int j = 0; j < 8; j++)
         if(!UstsS2SnapshotReadNumber(text, cursor, USTS_S2_CHECKPOINT_LONG_MAX, row[j])) return(false);
      if(row[3] > 4 || row[4] > 9 || row[6] > 3 || row[7] > 2) return(false);
      s.intents.rows[i].proposal.account_scope = scope; s.intents.rows[i].proposal.environment = environment;
      s.intents.rows[i].proposal.config_version = s.intents.config_version;
      s.intents.rows[i].proposal.context = row[0]; s.intents.rows[i].proposal.request_id = row[1];
      s.intents.rows[i].proposal.observed_msc = row[2]; s.intents.rows[i].proposal.kind = (int)row[3];
      s.intents.rows[i].proposal.instrument_index = (int)row[4]; s.intents.rows[i].proposal.reference_id = row[5];
      s.intents.rows[i].state = (int)row[6]; s.intents.rows[i].simulated_outcome = (int)row[7];
     }
   long audit[5];
   for(int i = 0; i < 5; i++)
      if(!UstsS2SnapshotReadNumber(text, cursor, USTS_S2_CHECKPOINT_LONG_MAX, audit[i])) return(false);
   if(audit[3] > USTS_S2_EVENT_CAPACITY || audit[4] > 1) return(false);
   s.events.context = audit[0]; s.events.next_sequence = audit[1]; s.events.last_msc = audit[2];
   s.events.count = (int)audit[3]; s.events.audit_fault = (audit[4] == 1);
   for(int i = 0; i < s.events.count; i++)
     {
      long row[5];
      for(int j = 0; j < 5; j++)
         if(!UstsS2SnapshotReadNumber(text, cursor, USTS_S2_CHECKPOINT_LONG_MAX, row[j])) return(false);
      if(row[2] > USTS_S2_EVENT_AUDIT_FAULT || row[3] > 2147483647 || row[4] > 10) return(false);
      s.events.events[i].sequence = row[0]; s.events.events[i].observed_msc = row[1]; s.events.events[i].kind = (int)row[2];
      s.events.events[i].reason_code = (int)row[3]; s.events.events[i].instrument_index = (int)row[4] - 1;
     }
   long checksum = 0;
   if(!UstsS2ReadCheckpointNumber(StringSubstr(text, cursor, n - cursor - 1), 4294967295, checksum)
      || checksum != UstsS2CheckpointChecksum(StringSubstr(text, 0, cursor)) || !UstsS2SnapshotStateValid(s)) return(false);
   candidate.state = s; snapshot = candidate;
   return(true);
  }

bool UstsS2SnapshotSupersedes(const UstsS2LifecycleSnapshot &previous, const UstsS2LifecycleSnapshot &next)
  {
   if(!next.valid || !UstsS2SnapshotStateValid(next.state)) return(false);
   if(!previous.valid) return(true); // first snapshot still needs external floors/provenance
   if(previous.generation < 1 || previous.generation > USTS_S2_RECOVERY_MAX_COUNTER
      || !UstsS2SnapshotStateValid(previous.state) || next.generation <= previous.generation
      || next.state.recovery.account_scope != previous.state.recovery.account_scope
      || next.state.recovery.environment != previous.state.recovery.environment
      || next.state.intents.config_version != previous.state.intents.config_version
      || next.state.recovery.context < previous.state.recovery.context
      || next.state.recovery.minimum_generation < previous.state.recovery.minimum_generation
      || next.state.intents.count < previous.state.intents.count
      || next.state.intents.last_request_id < previous.state.intents.last_request_id
      || next.state.intents.last_msc < previous.state.intents.last_msc
      || next.state.events.last_msc < previous.state.events.last_msc
      || next.state.storage_attempt < previous.state.storage_attempt
      || (next.state.storage_attempt == previous.state.storage_attempt
          && next.state.storage_expected_generation != previous.state.storage_expected_generation)
      || next.state.events.context < previous.state.events.context
      || next.state.events.next_sequence < previous.state.events.next_sequence
      || next.state.events.next_sequence - next.state.events.count
         < previous.state.events.next_sequence - previous.state.events.count
      || (previous.state.lifecycle_fault && !next.state.lifecycle_fault)
      || (previous.state.storage_fault && !next.state.storage_fault)
      || (previous.state.events.audit_fault && !next.state.events.audit_fault)) return(false);
   if(previous.state.recovery.has_retained)
     {
      if(!next.state.recovery.has_retained
         || next.state.recovery.retained.generation < previous.state.recovery.retained.generation
         || next.state.recovery.retained.server_day != previous.state.recovery.retained.server_day
         || next.state.recovery.retained.day_start_cents != previous.state.recovery.retained.day_start_cents
         || next.state.recovery.retained.peak_cents < previous.state.recovery.retained.peak_cents
         || (previous.state.recovery.retained.target_latched && !next.state.recovery.retained.target_latched)
         || (previous.state.recovery.retained.drawdown_latched && !next.state.recovery.retained.drawdown_latched)) return(false);
     }
   // An overlapping retained FIFO sequence must never be rewritten. An omitted
   // prefix still requires an independently verified acknowledgement by caller.
   for(int i = 0; i < previous.state.events.count; i++)
     {
      UstsS2Event a = previous.state.events.events[(previous.state.events.head + i) % USTS_S2_EVENT_CAPACITY];
      long offset = a.sequence - (next.state.events.next_sequence - next.state.events.count);
      if(offset < 0 || offset >= next.state.events.count) continue;
      UstsS2Event b = next.state.events.events[(next.state.events.head + (int)offset) % USTS_S2_EVENT_CAPACITY];
      if(a.observed_msc != b.observed_msc || a.kind != b.kind || a.reason_code != b.reason_code
         || a.instrument_index != b.instrument_index || previous.state.events.context != next.state.events.context) return(false);
     }
   for(int i = 0; i < previous.state.intents.count; i++)
     {
      UstsS2IntentRow a = previous.state.intents.rows[i], b = next.state.intents.rows[i];
      if(a.proposal.context != b.proposal.context || a.proposal.request_id != b.proposal.request_id
         || a.proposal.observed_msc != b.proposal.observed_msc || a.proposal.kind != b.proposal.kind
         || a.proposal.instrument_index != b.proposal.instrument_index || a.proposal.reference_id != b.proposal.reference_id
         || (a.simulated_outcome != 0 && a.simulated_outcome != b.simulated_outcome)) return(false);
     }
   return(true);
  }

void UstsS2InitColdTarget(UstsS2FoundationLifecycle &s)
  {
   UstsS2InitLifecycle(s, "", "", 0, 0, 0, 0);
   s.lifecycle_fault = true;
  }
bool UstsS2ColdRestoreSnapshot(const UstsS2LifecycleSnapshot &snapshot,
      const string scope, const string environment, const long config_version,
      const long snapshot_floor, const long context_floor, const long id_floor, const long checkpoint_floor,
      const long new_context, const bool provenance_verified, UstsS2FoundationLifecycle &out)
  {
   bool fresh = (!out.ready && out.recovery.context == 0 && out.intents.count == 0);
   // Refusal withdraws ephemeral proof but never erases retained target facts.
   out.mode = USTS_S2_LOCAL_OFF; out.storage_verified = false; out.recovery.connected = false;
   out.recovery.reconciled = false; out.recovery.checkpoint_ok = false;
   UstsS2ClearActive(out.instruments); out.lifecycle_fault = true;
   if(!fresh || !provenance_verified || !snapshot.valid || snapshot.generation < 1
      || snapshot.generation > USTS_S2_RECOVERY_MAX_COUNTER || !UstsS2SnapshotStateValid(snapshot.state)
      || snapshot_floor < 0 || context_floor < 0 || id_floor < 0 || checkpoint_floor < 0
      || snapshot.generation < snapshot_floor || snapshot.state.recovery.context < context_floor
      || snapshot.state.intents.last_request_id < id_floor || snapshot.state.recovery.minimum_generation < checkpoint_floor
      || scope != snapshot.state.recovery.account_scope || environment != snapshot.state.recovery.environment
      || config_version != snapshot.state.intents.config_version || new_context <= snapshot.state.recovery.context
      || new_context > USTS_S2_RECOVERY_MAX_COUNTER) return(false);
   UstsS2FoundationLifecycle candidate = snapshot.state;
   candidate.mode = USTS_S2_LOCAL_OFF; candidate.storage_verified = false; candidate.storage_verified_generation = 0;
   candidate.recovery.connected = false; candidate.recovery.reconciled = false; candidate.recovery.checkpoint_ok = false;
   UstsS2InitInstrumentBook(candidate.instruments);
   candidate.recovery.context = new_context;
   if(!UstsS2RestartIntents(candidate.intents, new_context)) return(false);
   if(candidate.storage_pending) candidate.storage_fault = true;
   if(candidate.events.count > 0 || candidate.events.audit_fault) candidate.lifecycle_fault = true;
   out = candidate;
   return(true);
  }
#endif // USTS_S2_LIFECYCLE_SNAPSHOT_MQH
