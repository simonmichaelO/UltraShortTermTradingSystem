#ifndef USTS_S2_DURABLE_LIFECYCLE_MQH
#define USTS_S2_DURABLE_LIFECYCLE_MQH
#include <USTS\Recovery\UstsLifecycleSnapshotStore.mqh>

// SOURCE ONLY. Single trusted owner, no EA integration or authorisation. New
// construction is not fault repair. Floors/context allocation stay external.
// COMMITTED means exact-source adapter readback, never broker/audit-log ack,
// power-loss durability or a successful trading action. No mode/arming API.
enum ENUM_USTS_S2_DURABLE_RESULT
  {
   USTS_S2_DURABLE_COMMITTED = 0,
   USTS_S2_DURABLE_REFUSED,
   USTS_S2_DURABLE_BLOCKED,
   USTS_S2_DURABLE_IO_FAULT
  };
struct UstsS2DurableLifecycle
  {
   bool ready;
   bool fault;
   long attempted_generation;
   int last_store_result;
   UstsS2LifecycleSnapshot committed;
   UstsS2LifecycleSnapshot pending;
  };
void UstsS2InitDurableLifecycle(UstsS2DurableLifecycle &owner)
  {
   owner.ready = false; owner.fault = false; owner.attempted_generation = 0;
   owner.last_store_result = USTS_S2_STORE_INVALID;
   owner.committed.valid = false; owner.committed.generation = 0;
   owner.pending.valid = false; owner.pending.generation = 0;
   UstsS2InitColdTarget(owner.committed.state); UstsS2InitColdTarget(owner.pending.state);
  }

bool UstsS2OwnedStateNonAuthorising(const UstsS2FoundationLifecycle &s)
  {
   if(!UstsS2SnapshotStateValid(s) || s.mode != USTS_S2_LOCAL_OFF || s.storage_verified
      || s.storage_verified_generation != 0 || s.recovery.connected || s.recovery.reconciled
      || s.recovery.checkpoint_ok || s.instruments.active_index != -1) return(false);
   for(int i = 0; i < 10; i++)
      if(s.instruments.rows[i].mapping != USTS_S2_MAPPING_UNKNOWN) return(false);
   return(true);
  }

// Internal commit primitive for trusted wrappers below; not an untrusted command
// interface. No candidate publication before a successful closed-file readback.
// Any failed attempt freezes the owner, even if no file was created. The spent
// generation/context must be reconciled externally; never retry or fall back.
ENUM_USTS_S2_DURABLE_RESULT UstsS2CommitOwnedState(UstsS2DurableLifecycle &owner,
                                                const UstsS2FoundationLifecycle &candidate)
  {
   if(!owner.ready || owner.fault || !owner.committed.valid) return(USTS_S2_DURABLE_BLOCKED);
   if(!UstsS2OwnedStateNonAuthorising(candidate)
      || owner.committed.generation >= USTS_S2_RECOVERY_MAX_COUNTER
      || owner.attempted_generation != owner.committed.generation)
     { owner.ready = false; owner.fault = true; return(USTS_S2_DURABLE_BLOCKED); }
   owner.pending.valid = true;
   owner.pending.generation = owner.committed.generation + 1;
   owner.pending.state = candidate;
   owner.attempted_generation = owner.pending.generation;
   long verified = 0;
   owner.last_store_result = UstsS2SaveLifecycleSnapshot(owner.pending, owner.committed,
                                                       owner.committed.generation, verified);
   if(owner.last_store_result != USTS_S2_STORE_READBACK_OK || verified != owner.pending.generation)
     { owner.ready = false; owner.fault = true; return(USTS_S2_DURABLE_IO_FAULT); }
   owner.committed = owner.pending;
   owner.pending.valid = false;
   return(USTS_S2_DURABLE_COMMITTED);
  }

// Exact load -> cold restore -> save the advanced-context snapshot -> ready.
// No blank-account bootstrap, scan, fallback, floor derivation or context allocator.
ENUM_USTS_S2_DURABLE_RESULT UstsS2OpenDurableLifecycle(const string scope, const string environment,
      const long config_version, const long generation, const long snapshot_floor,
      const long context_floor, const long id_floor, const long checkpoint_floor,
      const long new_context, const bool provenance_verified, UstsS2DurableLifecycle &owner)
  {
   if(owner.ready || owner.fault || owner.committed.valid || owner.pending.valid || owner.attempted_generation != 0)
     { owner.ready = false; owner.fault = true; return(USTS_S2_DURABLE_BLOCKED); }
   if(!provenance_verified || generation >= USTS_S2_RECOVERY_MAX_COUNTER)
     { owner.fault = true; return(USTS_S2_DURABLE_REFUSED); }
   UstsS2LifecycleSnapshot loaded;
   owner.last_store_result = UstsS2LoadLifecycleSnapshot(scope, environment, config_version,
                                                        generation, snapshot_floor, loaded);
   if(owner.last_store_result != USTS_S2_STORE_READBACK_OK)
     { owner.fault = true; return(USTS_S2_DURABLE_IO_FAULT); }
   UstsS2FoundationLifecycle cold; UstsS2InitColdTarget(cold);
   if(!UstsS2ColdRestoreSnapshot(loaded, scope, environment, config_version, snapshot_floor,
                               context_floor, id_floor, checkpoint_floor, new_context, provenance_verified, cold))
     { owner.fault = true; return(USTS_S2_DURABLE_REFUSED); }
   owner.committed = loaded;
   owner.attempted_generation = loaded.generation;
   // ready is local to this synchronous call until CommitOwnedState returns.
   owner.ready = true;
   return(UstsS2CommitOwnedState(owner, cold));
  }

// Diagnostic copy only. Withdraw output validity on every refusal. A copy is
// not a capability and may become stale after the next owner operation.
bool UstsS2ReadOwnedSnapshot(const UstsS2DurableLifecycle &owner, UstsS2LifecycleSnapshot &snapshot)
  {
   snapshot.valid = false;
   if(!owner.ready || owner.fault || !owner.committed.valid
      || !UstsS2OwnedStateNonAuthorising(owner.committed.state)) return(false);
   snapshot = owner.committed; return(true);
  }

// Management proposal bookkeeping only. ENTRY is deliberately refused: this
// Off-only owner has no way to obtain fresh Paper prerequisites or live authority.
ENUM_USTS_S2_DURABLE_RESULT UstsS2CommitManagementProposal(UstsS2DurableLifecycle &owner,
                                 const UstsS2IntentProposal &proposal, int &decision)
  {
   decision = USTS_S2_INTENT_INVALID;
   if(!owner.ready || owner.fault) return(USTS_S2_DURABLE_BLOCKED);
   if(proposal.kind == USTS_S2_INTENT_ENTRY) return(USTS_S2_DURABLE_REFUSED);
   UstsS2FoundationLifecycle next = owner.committed.state;
   int result = (int)UstsS2RecordManagementProposal(next, proposal);
   if(result != USTS_S2_INTENT_OK) { decision = result; return(USTS_S2_DURABLE_REFUSED); }
   ENUM_USTS_S2_DURABLE_RESULT saved = UstsS2CommitOwnedState(owner, next);
   if(saved == USTS_S2_DURABLE_COMMITTED) decision = result;
   return(saved);
  }
ENUM_USTS_S2_DURABLE_RESULT UstsS2CommitIntentReceipt(UstsS2DurableLifecycle &owner,
      const string scope, const string environment, const long config_version,
      const long context, const long request_id, int &decision)
  {
   decision = USTS_S2_INTENT_INVALID;
   if(!owner.ready || owner.fault) return(USTS_S2_DURABLE_BLOCKED);
   UstsS2FoundationLifecycle next = owner.committed.state;
   int result = (int)UstsS2IntentReceipt(next.intents, scope, environment, config_version, context, request_id);
   if(result != USTS_S2_INTENT_OK) { decision = result; return(USTS_S2_DURABLE_REFUSED); }
   ENUM_USTS_S2_DURABLE_RESULT saved = UstsS2CommitOwnedState(owner, next);
   if(saved == USTS_S2_DURABLE_COMMITTED) decision = result;
   return(saved);
  }
ENUM_USTS_S2_DURABLE_RESULT UstsS2CommitSimulatedOutcome(UstsS2DurableLifecycle &owner,
      const string scope, const string environment, const long config_version, const long context,
      const long request_id, const int outcome, const bool evidence_verified, int &decision)
  {
   decision = USTS_S2_INTENT_INVALID;
   if(!owner.ready || owner.fault) return(USTS_S2_DURABLE_BLOCKED);
   UstsS2FoundationLifecycle next = owner.committed.state;
   int result = (int)UstsS2ReconcileSimulatedIntent(next.intents, scope, environment, config_version,
                                                context, request_id, outcome, evidence_verified);
   if(result != USTS_S2_INTENT_OK && result != USTS_S2_INTENT_UNVERIFIED && result != USTS_S2_INTENT_CONFLICT)
     { decision = result; return(USTS_S2_DURABLE_REFUSED); }
   // Unverified/conflicting evidence can change state to unresolved. That refusal
   // state is committed too; COMMITTED never means the simulated action succeeded.
   ENUM_USTS_S2_DURABLE_RESULT saved = UstsS2CommitOwnedState(owner, next);
   if(saved == USTS_S2_DURABLE_COMMITTED) decision = result;
   return(saved);
  }
ENUM_USTS_S2_DURABLE_RESULT UstsS2CommitQueuedEvent(UstsS2DurableLifecycle &owner,
                 const long observed_msc, const int kind, const int reason, const int index, int &decision)
  {
   decision = USTS_S2_EVENT_INVALID;
   if(!owner.ready || owner.fault) return(USTS_S2_DURABLE_BLOCKED);
   UstsS2FoundationLifecycle next = owner.committed.state;
   if(next.events.context != next.recovery.context) return(USTS_S2_DURABLE_REFUSED);
   int result = (int)UstsS2AppendEvent(next.events, observed_msc, kind, reason, index);
   // Invalid/overflow/exhaustion faults are durable state changes, not success.
   ENUM_USTS_S2_DURABLE_RESULT saved = UstsS2CommitOwnedState(owner, next);
   if(saved == USTS_S2_DURABLE_COMMITTED) decision = result;
   return(saved);
  }
ENUM_USTS_S2_DURABLE_RESULT UstsS2CommitAuditRebind(UstsS2DurableLifecycle &owner,
                                                  const long observed_msc)
  {
   if(!owner.ready || owner.fault) return(USTS_S2_DURABLE_BLOCKED);
   UstsS2FoundationLifecycle next = owner.committed.state;
   // Never acknowledge/drop the old queue. Only an independently drained,
   // healthy queue may append a pending new-context restart event.
   if(!UstsS2RebindDrainedAudit(next, observed_msc)) return(USTS_S2_DURABLE_REFUSED);
   return(UstsS2CommitOwnedState(owner, next));
  }

#endif // USTS_S2_DURABLE_LIFECYCLE_MQH
