#ifndef USTS_S2_FOUNDATION_LIFECYCLE_MQH
#define USTS_S2_FOUNDATION_LIFECYCLE_MQH
#include <USTS\Recovery\UstsRecoveryState.mqh>
#include <USTS\Data\UstsEventQueue.mqh>
#include <USTS\Instruments\UstsInstrumentManager.mqh>
#include <USTS\Execution\UstsNoSendIntents.mqh>

// S2-05 source-only coordinator. No file, terminal, network, trading or timer API.
// No live authorisation or order sender exists. PAPER_CANDIDATE means permission
// to RECORD a no-send proposal only, not simulated fill or real entry authority.
enum ENUM_USTS_S2_LOCAL_MODE
  {
   USTS_S2_LOCAL_OFF = 0,
   USTS_S2_LOCAL_PAPER,
   USTS_S2_LOCAL_ON,
   USTS_S2_LOCAL_AUTO
  };
enum ENUM_USTS_S2_LOCAL_GATE
  {
   USTS_S2_LOCAL_PAPER_CANDIDATE = 0,
   USTS_S2_LOCAL_INVALID,
   USTS_S2_LOCAL_OFF_BLOCKED,
   USTS_S2_LOCAL_LIVE_DISABLED,
   USTS_S2_LOCAL_STORAGE_FAULT,
   USTS_S2_LOCAL_STORAGE_PENDING,
   USTS_S2_LOCAL_STORAGE_UNVERIFIED,
   USTS_S2_LOCAL_AUDIT_BLOCKED,
   USTS_S2_LOCAL_RECOVERY_BLOCKED,
   USTS_S2_LOCAL_INTENT_UNRESOLVED,
   USTS_S2_LOCAL_NOT_SELECTED,
   USTS_S2_LOCAL_INTENT_REFUSED
  };
struct UstsS2FoundationLifecycle
  {
   UstsS2RecoveryState recovery;
   UstsS2EventQueue events;
   UstsS2InstrumentBook instruments;
   UstsS2IntentLedger intents;
   int mode;
   bool ready;
   bool lifecycle_fault;
   bool storage_fault;
   bool storage_pending;
   bool storage_verified;
   long storage_attempt;
   long storage_expected_generation;
   long storage_verified_generation;
  };

bool UstsS2InitLifecycle(UstsS2FoundationLifecycle &s, const string scope,
            const string environment, const long context, const long config_version,
            const long checkpoint_floor, const long intent_id_floor)
  {
   s.ready = false;
   s.mode = USTS_S2_LOCAL_OFF;
   s.lifecycle_fault = false;
   s.storage_fault = false;
   s.storage_pending = false;
   s.storage_verified = false;
   s.storage_attempt = 0;
   s.storage_expected_generation = 0;
   s.storage_verified_generation = 0;
   UstsS2InitInstrumentBook(s.instruments);
   bool recovery_ok = (UstsS2InitRecovery(s.recovery, scope, environment, context, checkpoint_floor) == USTS_S2_RECOVERY_OK);
   bool events_ok = (UstsS2InitEvents(s.events, scope, environment, context, config_version) == USTS_S2_EVENT_OK);
   bool intents_ok = UstsS2InitIntents(s.intents, scope, environment, context, config_version, intent_id_floor);
   s.ready = recovery_ok && events_ok && intents_ok;
   return(s.ready);
  }

// Records a local mode request only. true never means live arming or an EA/
// dashboard effective-state acknowledgement; On and Auto remain unusable below.
bool UstsS2SetLocalMode(UstsS2FoundationLifecycle &s, const int mode)
  {
   if(mode < USTS_S2_LOCAL_OFF || mode > USTS_S2_LOCAL_AUTO)
     {
      s.mode = USTS_S2_LOCAL_OFF;
      return(false);
     }
   s.mode = mode;
   return(true);
  }

bool UstsS2BeginStorageProof(UstsS2FoundationLifecycle &s, const long generation)
  {
   if(!s.ready || s.storage_pending || generation < 1
      || generation > USTS_S2_RECOVERY_MAX_COUNTER
      || generation < s.recovery.minimum_generation
      || s.storage_attempt >= USTS_S2_RECOVERY_MAX_COUNTER)
     {
      s.storage_fault = true;
      s.storage_verified = false;
      return(false);
     }
   s.storage_attempt++;
   s.storage_expected_generation = generation;
   s.storage_pending = true;
   s.storage_verified = false;
   return(true);
  }

bool UstsS2FinishStorageProof(UstsS2FoundationLifecycle &s,
             const string scope, const string environment, const long config_version, const long context,
             const long attempt, const long generation, const bool readback_verified)
  {
   // Unsolicited, mis-scoped, stale and ambiguous results latch a fault. A good
   // later result cannot heal that fault. This is NOT a durable callback channel.
   if(!s.ready || !s.storage_pending || scope != s.recovery.account_scope
      || environment != s.recovery.environment || context != s.recovery.context
      || config_version != s.intents.config_version || attempt != s.storage_attempt || generation != s.storage_expected_generation)
     {
      s.storage_fault = true;
      s.storage_verified = false;
      return(false);
     }
   s.storage_pending = false;
   s.storage_verified = readback_verified;
   if(!readback_verified) s.storage_fault = true;
   if(readback_verified) s.storage_verified_generation = generation;
   return(readback_verified);
  }

ENUM_USTS_S2_LOCAL_GATE UstsS2PaperProposalGate(const UstsS2FoundationLifecycle &s, const int index)
  {
   if(!s.ready || s.lifecycle_fault) return(USTS_S2_LOCAL_INVALID);
   if(s.mode == USTS_S2_LOCAL_OFF) return(USTS_S2_LOCAL_OFF_BLOCKED);
   if(s.mode != USTS_S2_LOCAL_PAPER) return(USTS_S2_LOCAL_LIVE_DISABLED);
   if(s.storage_fault) return(USTS_S2_LOCAL_STORAGE_FAULT);
   if(s.storage_pending) return(USTS_S2_LOCAL_STORAGE_PENDING);
   if(!s.storage_verified || !s.recovery.has_retained
      || s.storage_verified_generation != s.recovery.retained.generation) return(USTS_S2_LOCAL_STORAGE_UNVERIFIED);
   if(s.events.account_scope != s.recovery.account_scope
      || s.events.environment != s.recovery.environment || s.events.context != s.recovery.context
      || s.events.config_version != s.intents.config_version
      || !UstsS2EventsDrained(s.events)) return(USTS_S2_LOCAL_AUDIT_BLOCKED);
   if(!UstsS2RecoveryPrerequisites(s.recovery)) return(USTS_S2_LOCAL_RECOVERY_BLOCKED);
   if(s.intents.account_scope != s.recovery.account_scope
      || s.intents.environment != s.recovery.environment || s.intents.context != s.recovery.context
      || !s.intents.ready) return(USTS_S2_LOCAL_INVALID);
   if(UstsS2UnresolvedIntents(s.intents) != 0) return(USTS_S2_LOCAL_INTENT_UNRESOLVED);
   if(!UstsS2MayEnter(s.instruments, index)) return(USTS_S2_LOCAL_NOT_SELECTED);
   return(USTS_S2_LOCAL_PAPER_CANDIDATE);
  }

ENUM_USTS_S2_LOCAL_GATE UstsS2ProposePaperEntry(UstsS2FoundationLifecycle &s,
                                               const UstsS2IntentProposal &proposal)
  {
   ENUM_USTS_S2_LOCAL_GATE gate = UstsS2PaperProposalGate(s, proposal.instrument_index);
   if(gate != USTS_S2_LOCAL_PAPER_CANDIDATE) return(gate);
   if(proposal.kind != USTS_S2_INTENT_ENTRY
      || UstsS2RecordIntent(s.intents, proposal) != USTS_S2_INTENT_OK) return(USTS_S2_LOCAL_INTENT_REFUSED);
   return(USTS_S2_LOCAL_PAPER_CANDIDATE);
  }

ENUM_USTS_S2_INTENT_RESULT UstsS2RecordManagementProposal(UstsS2FoundationLifecycle &s,
                                                         const UstsS2IntentProposal &p)
  {
   // Proposal recording only, never execution or automatic emergency policy.
   if(p.kind == USTS_S2_INTENT_ENTRY) return(USTS_S2_INTENT_INVALID);
   return(UstsS2RecordIntent(s.intents, p));
  }

bool UstsS2RebindDrainedAudit(UstsS2FoundationLifecycle &s, const long observed_msc)
  {
   if(!s.ready || s.lifecycle_fault || !UstsS2EventsDrained(s.events)
      || s.recovery.context != s.intents.context || s.recovery.context <= s.events.context
      || s.events.account_scope != s.recovery.account_scope
      || s.events.environment != s.recovery.environment
      || s.events.config_version != s.intents.config_version) return(false);
   // Preserve sequence, timestamps and all fault state. Record the transition;
   // queued transition must itself be separately acknowledged before candidacy.
   s.events.context = s.recovery.context;
   if(UstsS2AppendEvent(s.events, observed_msc, USTS_S2_EVENT_RESTART, 0, -1) != USTS_S2_EVENT_OK)
     {
      s.lifecycle_fault = true;
      return(false);
     }
   return(true);
  }

bool UstsS2LifecycleMayManage(const UstsS2FoundationLifecycle &s, const int index)
  {
   // Eligibility only. Never checks mode/storage/audit/recovery; not a native
   // management loop or permission to touch an unrelated account/position.
   return(UstsS2MayManage(s.instruments, index));
  }

bool UstsS2RestartLifecycle(UstsS2FoundationLifecycle &s, const long new_context)
  {
   s.mode = USTS_S2_LOCAL_OFF;
   s.storage_verified = false;
   UstsS2ClearActive(s.instruments);
   if(s.storage_pending) s.storage_fault = true; // unresolved I/O stays pending
   if(s.events.count != 0 || s.events.audit_fault) s.lifecycle_fault = true;
   bool recovery_ok = (UstsS2RestartRecovery(s.recovery, new_context) == USTS_S2_RECOVERY_OK);
   bool intents_ok = UstsS2RestartIntents(s.intents, new_context);
   if(!recovery_ok || !intents_ok) s.lifecycle_fault = true;
   // The audit queue retains its old scope/context and unacknowledged records.
   // RebindDrainedAudit is the separate no-loss transition for a healthy queue.
   return(recovery_ok && intents_ok);
  }
#endif // USTS_S2_FOUNDATION_LIFECYCLE_MQH
