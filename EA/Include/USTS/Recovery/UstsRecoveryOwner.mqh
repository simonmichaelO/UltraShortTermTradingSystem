#ifndef USTS_S2_RECOVERY_OWNER_MQH
#define USTS_S2_RECOVERY_OWNER_MQH
#include <USTS\Recovery\UstsBackupExport.mqh>
#include <USTS\Risk\UstsAccountSafetyReview.mqh>
#include <USTS\Recovery\UstsDailyEvidence.mqh>

// Bounded native-source integration. No EA invokes this owner. No market/account/
// terminal/network/order API, authority provider, genesis bootstrap or fault repair.
#define USTS_S2_RECOVERY_BUNDLE_CAPACITY 64
struct UstsS2RecoveryBundle
  {
   string snapshot_text;
   string history_text;
   string archive_text;
   int segment_count;
   string segments[USTS_S2_ARCHIVE_SEGMENTS];
   int count;
   string records[USTS_S2_RECOVERY_BUNDLE_CAPACITY];
  };
enum ENUM_USTS_S2_RECOVERY_OWNER_RESULT
  {
   USTS_S2_OWNER_COMMITTED = 0,
   USTS_S2_OWNER_REFUSED,
   USTS_S2_OWNER_BLOCKED,
   USTS_S2_OWNER_FAULT,
   USTS_S2_OWNER_EMPTY,
   USTS_S2_OWNER_SEALED_ONLY,
   USTS_S2_OWNER_BACKUP_EXPORTED,
   USTS_S2_OWNER_BACKUP_VERIFIED
  };

bool UstsS2LoadRootPair(const UstsS2RecoveryRoot &r, const bool reserved,
                       UstsS2DurableLifecycle &loaded, UstsS2AuditHistory &history)
  {
   UstsS2InitDurableLifecycle(loaded); UstsS2InitAuditHistory(history);
   UstsS2LifecycleSnapshot expected; UstsS2AuditHistory expected_history;
   string st = reserved ? r.reserved_snapshot : r.snapshot_text;
   string ht = reserved ? r.reserved_history : r.history_text;
   if(!UstsS2RecoveryRootValid(r) || (reserved && !r.pending)
      || !UstsS2RootPairValid(r, st, ht, expected, expected_history)) return(false);
   UstsS2LifecycleSnapshot snapshot;
   if(UstsS2LoadLifecycleSnapshot(r.account_scope, r.environment, r.config_version,
           expected.generation, expected.generation, snapshot) != USTS_S2_STORE_READBACK_OK
      || UstsS2LoadAuditHistory(r.account_scope, r.environment, r.config_version,
           expected_history.generation, expected_history.generation, true, history) != USTS_S2_STORE_READBACK_OK) return(false);
   string actual, index;
   if(!UstsS2EncodeLifecycleSnapshot(snapshot, actual) || actual != st
      || !UstsS2EncodeAuditHistory(history, index) || index != ht) return(false);
   loaded.committed = snapshot; loaded.attempted_generation = snapshot.generation; loaded.ready = true;
   // Local checksums do not establish provenance. These exact expected bytes came
   // from the mandatory independent authority, and every historical file is read.
   UstsS2ArchiveCatalogue catalogue;
   string archive = reserved ? r.reserved_archive : r.archive_text;
   if(!UstsS2VerifyOwnedAuditHistory(loaded, history, true))
     { loaded.ready = false; loaded.fault = true; return(false); }
   if(!UstsS2DecodeArchiveCatalogue(archive, catalogue) || !UstsS2ArchiveMatchesHistory(catalogue, history)
      || !UstsS2VerifyArchiveFiles(catalogue))
     { loaded.ready = false; loaded.fault = true; return(false); }
   return(true);
  }

class UstsS2RecoveryOwner
  {
private:
   int m_requested_mode;
   int m_selected;
   bool m_used;
   bool m_ready;
   bool m_fault;
   string m_lease;
   long m_attempted_generation;
   UstsS2RecoveryRoot m_head;
   UstsS2DurableLifecycle m_owner;
   UstsS2AuditHistory m_history;

   void RevokePaper(void) { m_requested_mode = USTS_S2_LOCAL_OFF; m_selected = -1; }
   ENUM_USTS_S2_RECOVERY_OWNER_RESULT Freeze(void)
     { RevokePaper(); m_ready = false; m_fault = true; return(USTS_S2_OWNER_FAULT); }
   bool AcquireRoot(UstsS2RecoveryAuthority &authority, const string scope, const string environment,
                    const long config, const bool pending)
     {
      if(m_used || m_fault) { Freeze(); return(false); }
      m_used = true;
      if(!authority.Acquire(scope, environment, config, m_lease, m_head)
         || !UstsS2CheckpointScopeValid(m_lease) || !UstsS2RecoveryRootValid(m_head)
         || m_head.account_scope != scope || m_head.environment != environment || m_head.config_version != config
         || m_head.pending != pending) { Freeze(); return(false); }
      UstsS2RecoveryRoot readback; UstsS2InitRecoveryRoot(readback);
      if(!authority.Read(m_lease, readback) || !UstsS2SameRecoveryRoot(m_head, readback))
        { Freeze(); return(false); }
      return(true);
     }
   bool Gate(UstsS2RecoveryAuthority &authority)
     {
      if(!m_ready || m_fault) return(false);
      UstsS2RecoveryRoot current; UstsS2InitRecoveryRoot(current);
      if(!authority.Read(m_lease, current) || !UstsS2SameRecoveryRoot(current, m_head)
         || !UstsS2LoadRootPair(current, false, m_owner, m_history))
        { Freeze(); return(false); }
      return(true);
     }
   bool ReserveCandidate(UstsS2RecoveryAuthority &authority, const UstsS2FoundationLifecycle &candidate,
                         const UstsS2AuditHistory &history, const string archive_text, const int operation, UstsS2RecoveryRoot &reserved)
     {
      RevokePaper();
      if(m_head.revision > USTS_S2_RECOVERY_MAX_COUNTER - 2
         || m_owner.committed.generation >= USTS_S2_RECOVERY_MAX_COUNTER) { Freeze(); return(false); }
      UstsS2LifecycleSnapshot snapshot;
      snapshot.valid = true; snapshot.generation = m_owner.committed.generation + 1; snapshot.state = candidate;
      reserved = m_head; reserved.revision++; reserved.pending = true; reserved.operation = operation;
      UstsS2ArchiveCatalogue archive;
      if(!UstsS2DecodeArchiveCatalogue(archive_text, archive)) { Freeze(); return(false); }
      reserved.reserved_archive = archive_text; reserved.archive_floor = archive.count + 1;
      if(!UstsS2EncodeLifecycleSnapshot(snapshot, reserved.reserved_snapshot)
         || !UstsS2EncodeAuditHistory(history, reserved.reserved_history)) { Freeze(); return(false); }
      reserved.generation_floor = snapshot.generation; reserved.context_floor = candidate.recovery.context;
      reserved.id_floor = candidate.intents.last_request_id; reserved.checkpoint_floor = candidate.recovery.minimum_generation;
      m_attempted_generation = snapshot.generation;
      if(!UstsS2RecoveryRootValid(reserved)) { Freeze(); return(false); }
      // Reserve/read back BEFORE any local record is written. Failed provider
      // calls may already have persisted their result; never retry this instance.
      if(!authority.Reserve(m_lease, m_head, reserved)) { Freeze(); return(false); }
      UstsS2RecoveryRoot readback; UstsS2InitRecoveryRoot(readback);
      if(!authority.Read(m_lease, readback) || !UstsS2SameRecoveryRoot(readback, reserved))
        { Freeze(); return(false); }
      return(true);
     }
   bool Seal(UstsS2RecoveryAuthority &authority, const UstsS2RecoveryRoot &reserved,
             UstsS2DurableLifecycle &published, UstsS2AuditHistory &history)
     {
      UstsS2RecoveryRoot before; UstsS2InitRecoveryRoot(before);
      if(!authority.Read(m_lease, before) || !UstsS2SameRecoveryRoot(before, reserved)
         || !UstsS2LoadRootPair(reserved, true, published, history)) { Freeze(); return(false); }
      UstsS2RecoveryRoot closed = reserved;
      closed.revision++; closed.snapshot_text = reserved.reserved_snapshot; closed.history_text = reserved.reserved_history;
      closed.archive_text = reserved.reserved_archive; closed.reserved_archive = "";
      closed.pending = false; closed.operation = USTS_S2_ROOT_IDLE; closed.reserved_snapshot = ""; closed.reserved_history = "";
      if(!UstsS2RecoveryRootValid(closed) || !authority.Commit(m_lease, reserved, closed)) { Freeze(); return(false); }
      UstsS2RecoveryRoot readback; UstsS2InitRecoveryRoot(readback);
      if(!authority.Read(m_lease, readback) || !UstsS2SameRecoveryRoot(readback, closed)) { Freeze(); return(false); }
      m_head = closed;
      return(true);
     }
   ENUM_USTS_S2_RECOVERY_OWNER_RESULT CommitCandidate(UstsS2RecoveryAuthority &authority,
                                                       const UstsS2FoundationLifecycle &candidate, const int operation)
     {
      UstsS2RecoveryRoot reserved; UstsS2InitRecoveryRoot(reserved);
      if(!ReserveCandidate(authority, candidate, m_history, m_head.archive_text, operation, reserved)) return(USTS_S2_OWNER_FAULT);
      UstsS2DurableLifecycle work = m_owner;
      if(UstsS2CommitOwnedState(work, candidate) != USTS_S2_DURABLE_COMMITTED) return(Freeze());
      UstsS2AuditHistory history;
      if(!Seal(authority, reserved, work, history)) return(USTS_S2_OWNER_FAULT);
      m_owner = work; m_history = history; m_ready = true;
      return(USTS_S2_OWNER_COMMITTED);
     }


   bool ObserveEvidence(UstsS2LifecycleEvidenceSource &source, UstsS2LifecycleEvidence &e, UstsS2Checkpoint &checkpoint)
     {
      UstsS2InitLifecycleEvidence(e); UstsS2InitCheckpoint(checkpoint);
      string canonical;
      if(!source.Observe(m_head, e) || !e.valid || !UstsS2SameRecoveryRoot(e.root, m_head)
         || e.source_revision < 1 || e.source_revision > USTS_S2_RECOVERY_MAX_COUNTER || e.observed_msc < 1
         || e.observed_msc < m_owner.committed.state.events.last_msc
         || e.observed_msc < m_owner.committed.state.intents.last_msc
         || e.unresolved < 0 || e.unprotected < 0 || !e.connected || !e.whole_account || !e.coverage
         || !UstsS2DecodeCheckpoint(e.checkpoint_text, checkpoint)
         || !UstsS2EncodeCheckpoint(checkpoint, canonical) || canonical != e.checkpoint_text
         || checkpoint.account_scope != m_head.account_scope || checkpoint.environment != m_head.environment)
        { RevokePaper(); return(false); }
      return(true);
     }
   bool ConfirmEvidence(UstsS2RecoveryAuthority &authority, UstsS2LifecycleEvidenceSource &source,
                        const UstsS2LifecycleEvidence &expected)
     {
      UstsS2LifecycleEvidence current; UstsS2Checkpoint checkpoint;
      if(!ObserveEvidence(source, current, checkpoint) || !UstsS2SameLifecycleEvidence(current, expected)
         || !Gate(authority)) { RevokePaper(); return(false); }
      return(true);
     }
   bool ProofView(UstsS2LifecycleEvidenceSource &source, UstsS2FoundationLifecycle &view,
                  UstsS2LifecycleEvidence &e, int &gate)
     {
      gate = USTS_S2_LOCAL_INVALID;
      view = m_owner.committed.state;
      if(m_requested_mode != USTS_S2_LOCAL_PAPER) { gate = USTS_S2_LOCAL_OFF_BLOCKED; return(false); }
      UstsS2Checkpoint checkpoint; string retained;
      if(!ObserveEvidence(source, e, checkpoint)) return(false);
      if(!view.recovery.has_retained || !UstsS2EncodeCheckpoint(view.recovery.retained, retained)
         || retained != e.checkpoint_text || e.unresolved != UstsS2UnresolvedIntents(view.intents))
        { RevokePaper(); return(false); }
      // No ready proof is persisted. The real rooted load verified this retained
      // checkpoint as part of the exact TFLS snapshot; it is not a guessed callback.
      if(UstsS2RestoreCheckpoint(view.recovery, checkpoint, true) != USTS_S2_RECOVERY_OK)
        { RevokePaper(); return(false); }
      UstsS2RecoveryConnection(view.recovery, e.connected);
      if(UstsS2ReconcileRecovery(view.recovery, m_head.account_scope, m_head.environment,
           m_head.context_floor, checkpoint.generation, checkpoint.server_day, e.whole_account, e.coverage,
           e.unresolved, e.unprotected) != USTS_S2_RECOVERY_OK)
        { gate = USTS_S2_LOCAL_RECOVERY_BLOCKED; RevokePaper(); return(false); }
      for(int i = 0; i < 10; i++)
         if(UstsS2RecordMapping(view.instruments, i, e.symbols[i]) != USTS_S2_INSTRUMENT_OK)
           { RevokePaper(); return(false); }
      if(UstsS2SelectActive(view.instruments, m_selected) != USTS_S2_INSTRUMENT_OK)
        { gate = USTS_S2_LOCAL_NOT_SELECTED; RevokePaper(); return(false); }
      view.mode = m_requested_mode;
      view.storage_verified = true;
      view.storage_verified_generation = checkpoint.generation;
      gate = (int)UstsS2PaperProposalGate(view, m_selected);
      if(gate != USTS_S2_LOCAL_PAPER_CANDIDATE) { RevokePaper(); return(false); }
      return(true);
     }

public:
   UstsS2RecoveryOwner(void)
     {
      RevokePaper();
      m_used = false; m_ready = false; m_fault = false; m_lease = ""; m_attempted_generation = 0;
      UstsS2InitRecoveryRoot(m_head); UstsS2InitDurableLifecycle(m_owner); UstsS2InitAuditHistory(m_history);
     }
   ENUM_USTS_S2_RECOVERY_OWNER_RESULT Open(UstsS2RecoveryAuthority &authority, const string scope,
                                         const string environment, const long config)
     {
      if(!AcquireRoot(authority, scope, environment, config, false)) return(USTS_S2_OWNER_FAULT);
      // History validation precedes any cold-restore publication, not just drain.
      if(!UstsS2LoadRootPair(m_head, false, m_owner, m_history)
         || m_head.context_floor >= USTS_S2_RECOVERY_MAX_COUNTER) return(Freeze());
      UstsS2FoundationLifecycle cold; UstsS2InitColdTarget(cold);
      if(!UstsS2ColdRestoreSnapshot(m_owner.committed, scope, environment, config,
             m_head.generation_floor, m_head.context_floor, m_head.id_floor, m_head.checkpoint_floor,
             m_head.context_floor + 1, true, cold)) return(Freeze());
      return(CommitCandidate(authority, cold, USTS_S2_ROOT_RESTART));
     }
   // Explicit resolution only: no missing file is reconstructed and no old ack is
   // reissued. This instance remains non-ready. Close and cold-open a NEW owner to
   // spend another context before further operations, even after a successful seal.
   ENUM_USTS_S2_RECOVERY_OWNER_RESULT RecoverPublished(UstsS2RecoveryAuthority &authority,
                                      const string scope, const string environment, const long config)
     {
      if(!AcquireRoot(authority, scope, environment, config, true)) return(USTS_S2_OWNER_FAULT);
      m_attempted_generation = m_head.generation_floor;
      UstsS2DurableLifecycle published; UstsS2AuditHistory history;
      UstsS2RecoveryRoot reserved = m_head;
      if(!Seal(authority, reserved, published, history)) return(USTS_S2_OWNER_FAULT);
      m_owner = published; m_history = history;
      return(USTS_S2_OWNER_SEALED_ONLY);
     }
   bool Read(UstsS2RecoveryAuthority &authority, UstsS2LifecycleSnapshot &snapshot)
     {
      snapshot.valid = false;
      if(!Gate(authority)) return(false);
      snapshot = m_owner.committed; return(true);
     }
   ENUM_USTS_S2_RECOVERY_OWNER_RESULT Management(UstsS2RecoveryAuthority &authority,
                                                 const UstsS2IntentProposal &proposal, int &decision)
     {
      RevokePaper();
      decision = USTS_S2_INTENT_INVALID;
      if(!Gate(authority)) return(USTS_S2_OWNER_BLOCKED);
      if(proposal.kind == USTS_S2_INTENT_ENTRY) return(USTS_S2_OWNER_REFUSED);
      UstsS2FoundationLifecycle next = m_owner.committed.state;
      int result = (int)UstsS2RecordManagementProposal(next, proposal);
      if(result != USTS_S2_INTENT_OK) { decision = result; return(USTS_S2_OWNER_REFUSED); }
      ENUM_USTS_S2_RECOVERY_OWNER_RESULT saved = CommitCandidate(authority, next, USTS_S2_ROOT_CHANGE);
      if(saved == USTS_S2_OWNER_COMMITTED) decision = result;
      return(saved);
     }
   ENUM_USTS_S2_RECOVERY_OWNER_RESULT Receipt(UstsS2RecoveryAuthority &authority, const string scope,
                 const string environment, const long config, const long context, const long request_id, int &decision)
     {
      RevokePaper();
      decision = USTS_S2_INTENT_INVALID;
      if(!Gate(authority)) return(USTS_S2_OWNER_BLOCKED);
      UstsS2FoundationLifecycle next = m_owner.committed.state;
      int result = (int)UstsS2IntentReceipt(next.intents, scope, environment, config, context, request_id);
      if(result != USTS_S2_INTENT_OK) { decision = result; return(USTS_S2_OWNER_REFUSED); }
      ENUM_USTS_S2_RECOVERY_OWNER_RESULT saved = CommitCandidate(authority, next, USTS_S2_ROOT_CHANGE);
      if(saved == USTS_S2_OWNER_COMMITTED) decision = result;
      return(saved);
     }
   ENUM_USTS_S2_RECOVERY_OWNER_RESULT SimulatedOutcome(UstsS2RecoveryAuthority &authority, const string scope,
                 const string environment, const long config, const long context, const long request_id,
                 const int outcome, const bool evidence_verified, int &decision)
     {
      RevokePaper();
      decision = USTS_S2_INTENT_INVALID;
      if(!Gate(authority)) return(USTS_S2_OWNER_BLOCKED);
      UstsS2FoundationLifecycle next = m_owner.committed.state;
      int result = (int)UstsS2ReconcileSimulatedIntent(next.intents, scope, environment, config, context,
                                                   request_id, outcome, evidence_verified);
      if(result != USTS_S2_INTENT_OK && result != USTS_S2_INTENT_UNVERIFIED && result != USTS_S2_INTENT_CONFLICT)
        { decision = result; return(USTS_S2_OWNER_REFUSED); }
      ENUM_USTS_S2_RECOVERY_OWNER_RESULT saved = CommitCandidate(authority, next, USTS_S2_ROOT_CHANGE);
      if(saved == USTS_S2_OWNER_COMMITTED) decision = result;
      return(saved);
     }
   ENUM_USTS_S2_RECOVERY_OWNER_RESULT AppendEvent(UstsS2RecoveryAuthority &authority, const long observed_msc,
                                                 const int kind, const int reason, const int index, int &decision)
     {
      RevokePaper();
      decision = USTS_S2_EVENT_INVALID;
      if(!Gate(authority)) return(USTS_S2_OWNER_BLOCKED);
      UstsS2FoundationLifecycle next = m_owner.committed.state;
      if(next.events.context != next.recovery.context) return(USTS_S2_OWNER_REFUSED);
      int result = (int)UstsS2AppendEvent(next.events, observed_msc, kind, reason, index);
      ENUM_USTS_S2_RECOVERY_OWNER_RESULT saved = CommitCandidate(authority, next, USTS_S2_ROOT_CHANGE);
      if(saved == USTS_S2_OWNER_COMMITTED) decision = result;
      return(saved);
     }
   ENUM_USTS_S2_RECOVERY_OWNER_RESULT RebindAudit(UstsS2RecoveryAuthority &authority, const long observed_msc)
     {
      RevokePaper();
      if(!Gate(authority)) return(USTS_S2_OWNER_BLOCKED);
      UstsS2FoundationLifecycle next = m_owner.committed.state;
      if(!UstsS2RebindDrainedAudit(next, observed_msc)) return(USTS_S2_OWNER_REFUSED);
      return(CommitCandidate(authority, next, USTS_S2_ROOT_CHANGE));
     }
   ENUM_USTS_S2_RECOVERY_OWNER_RESULT Drain(UstsS2RecoveryAuthority &authority, long &acknowledged_sequence)
     {
      RevokePaper();
      acknowledged_sequence = 0;
      if(!Gate(authority)) return(USTS_S2_OWNER_BLOCKED);
      UstsS2FoundationLifecycle next = m_owner.committed.state;
      UstsS2Event event;
      if(!UstsS2PeekEvent(next.events, event)) return(USTS_S2_OWNER_EMPTY);
      UstsS2AuditHistory history = m_history;
      if(history.count >= USTS_S2_AUDIT_HISTORY_CAPACITY) return(Freeze());
      UstsS2AuditRecord record; record.valid = true; record.account_scope = next.events.account_scope;
      record.environment = next.events.environment; record.config_version = next.events.config_version;
      record.context = next.events.context; record.event = event;
      history.records[history.count] = record; history.count++; history.generation++;
      if(UstsS2AcknowledgeEvent(next.events, record.account_scope, record.environment, record.context,
             record.config_version, event.sequence, true) != USTS_S2_EVENT_OK) return(Freeze());
      UstsS2RecoveryRoot reserved; UstsS2InitRecoveryRoot(reserved);
      if(!ReserveCandidate(authority, next, history, m_head.archive_text, USTS_S2_ROOT_DRAIN, reserved)) return(USTS_S2_OWNER_FAULT);
      UstsS2DurableLifecycle work = m_owner;
      UstsS2AuditHistory indexed = m_history;
      long attempted = 0, ack = 0;
      if(UstsS2DrainWithAuditHistory(work, indexed, true, attempted, ack) != USTS_S2_HISTORY_DRAIN_COMMITTED
         || ack != event.sequence) return(Freeze());
      if(!Seal(authority, reserved, work, indexed)) return(USTS_S2_OWNER_FAULT);
      m_owner = work; m_history = indexed;
      acknowledged_sequence = ack;
      return(USTS_S2_OWNER_COMMITTED);
     }
   // Non-mutating application contract, not a file-copy/restore procedure. A good
   // backup never grants deletion, advances a floor, repairs a fault or arms entries.
   bool VerifyBackup(UstsS2RecoveryAuthority &authority, const UstsS2RecoveryBundle &bundle)
     {
      if(!Gate(authority) || bundle.snapshot_text != m_head.snapshot_text || bundle.history_text != m_head.history_text
         || bundle.count != m_history.count || bundle.count < 0 || bundle.count > USTS_S2_RECOVERY_BUNDLE_CAPACITY) return(false);
      for(int i = 0; i < bundle.count; i++)
        {
         string expected;
         if(!UstsS2EncodeAuditRecord(m_history.records[i], expected) || bundle.records[i] != expected) return(false);
        }
      UstsS2ArchiveCatalogue catalogue;
      if(bundle.archive_text != m_head.archive_text || !UstsS2DecodeArchiveCatalogue(m_head.archive_text, catalogue)
         || bundle.segment_count != catalogue.count) return(false);
      for(int i = 0; i < catalogue.count; i++)
        {
         string expected;
         if(!UstsS2EncodeArchiveSegment(catalogue.segments[i], expected) || bundle.segments[i] != expected) return(false);
        }
      return(true);
     }
   // Local request only, not an effective-state/entry acknowledgement. Off must
   // remain available without a healthy file/root/evidence plane. On/Auto refuse.
   bool RequestMode(UstsS2RecoveryAuthority &authority, const int mode)
     {
      RevokePaper();
      if(mode == USTS_S2_LOCAL_OFF) return(true);
      if(mode != USTS_S2_LOCAL_PAPER || !Gate(authority)) return(false);
      m_requested_mode = mode; return(true);
     }
   bool SelectInstrument(UstsS2RecoveryAuthority &authority, const int index)
     {
      if(!Gate(authority) || m_requested_mode != USTS_S2_LOCAL_PAPER || index < 0 || index >= 10)
        { RevokePaper(); return(false); }
      m_selected = index; return(true);
     }
   int RequestedMode(void) { return(m_requested_mode); }
   int SelectedInstrument(void) { return(m_selected); }
   bool PaperReadiness(UstsS2RecoveryAuthority &authority, UstsS2LifecycleEvidenceSource &source, int &gate)
     {
      gate = USTS_S2_LOCAL_INVALID;
      if(!Gate(authority)) return(false);
      UstsS2FoundationLifecycle view; UstsS2LifecycleEvidence e;
      if(!ProofView(source, view, e, gate)) return(false);
      if(!ConfirmEvidence(authority, source, e)) { gate = USTS_S2_LOCAL_INVALID; return(false); }
      return(true);
     }
   ENUM_USTS_S2_RECOVERY_OWNER_RESULT AdvanceCheckpoint(UstsS2RecoveryAuthority &authority,
                                                        UstsS2LifecycleEvidenceSource &source)
     {
      RevokePaper();
      if(!Gate(authority)) return(USTS_S2_OWNER_BLOCKED);
      UstsS2LifecycleEvidence e; UstsS2Checkpoint checkpoint;
      if(!ObserveEvidence(source, e, checkpoint) || checkpoint.generation <= m_head.checkpoint_floor)
         return(USTS_S2_OWNER_REFUSED);
      UstsS2FoundationLifecycle next = m_owner.committed.state;
      if(!next.recovery.has_retained
         || UstsS2RestoreCheckpoint(next.recovery, checkpoint, true) != USTS_S2_RECOVERY_OK
         || !ConfirmEvidence(authority, source, e)) return(USTS_S2_OWNER_REFUSED);
      next.recovery.checkpoint_ok = false; next.recovery.reconciled = false; next.recovery.connected = false;
      return(CommitCandidate(authority, next, USTS_S2_ROOT_CHANGE));
     }
   // Durable same-day policy update. A report is accepted only after root sealing.
   ENUM_USTS_S2_RECOVERY_OWNER_RESULT ObserveDaily(UstsS2RecoveryAuthority &authority,
                                      UstsS2DailyEvidenceSource &source,UstsS2DailyReport &report)
     {
      RevokePaper(); UstsS2RefuseDailyReport(report);
      if(!Gate(authority)) return(USTS_S2_OWNER_BLOCKED);
      UstsS2FoundationLifecycle next = m_owner.committed.state;
      UstsS2DailyState daily; UstsS2InitDailyState(daily);
      daily.known=next.recovery.has_retained; daily.scope=m_head.account_scope; daily.config=m_head.config_version;
      daily.day=next.recovery.retained.server_day; daily.start_cents=next.recovery.retained.day_start_cents;
      daily.peak_cents=next.recovery.retained.peak_cents; daily.last_msc=next.events.last_msc;
      daily.target=next.recovery.retained.target_latched; daily.drawdown=next.recovery.retained.drawdown_latched;
      daily.hold=next.lifecycle_fault;
      UstsS2DailyObservation first,second; UstsS2InitDailyObservation(first); UstsS2InitDailyObservation(second);
      UstsS2DailyReport candidate; UstsS2RefuseDailyReport(candidate);
      bool stable=source.Observe(m_head,first) && source.Observe(m_head,second)
                  && UstsS2SameDailyObservation(first,second);
      if(!Gate(authority)) return(USTS_S2_OWNER_FAULT);
      if(stable) UstsS2EvaluateDaily(daily,first,candidate);
      if(candidate.accepted)
        {
         if(next.recovery.minimum_generation>=USTS_S2_RECOVERY_MAX_COUNTER) return(Freeze());
         UstsS2Checkpoint checkpoint=next.recovery.retained;
         checkpoint.generation=next.recovery.minimum_generation+1;
         checkpoint.peak_cents=daily.peak_cents; checkpoint.target_latched=daily.target;
         checkpoint.drawdown_latched=daily.drawdown;
         if(UstsS2RestoreCheckpoint(next.recovery,checkpoint,true)!=USTS_S2_RECOVERY_OK) return(Freeze());
        }
      else next.lifecycle_fault=true;
      next.recovery.checkpoint_ok=false; next.recovery.reconciled=false; next.recovery.connected=false;
      long timestamp=candidate.accepted ? first.observed_msc : next.events.last_msc;
      int kind=candidate.accepted ? USTS_S2_EVENT_CHECKPOINT : USTS_S2_EVENT_REFUSAL;
      if(UstsS2AppendEvent(next.events,timestamp,kind,0,-1)!=USTS_S2_EVENT_OK) return(Freeze());
      ENUM_USTS_S2_RECOVERY_OWNER_RESULT result=CommitCandidate(authority,next,USTS_S2_ROOT_CHANGE);
      if(result==USTS_S2_OWNER_COMMITTED) report=candidate;
      return(result);
     }
   ENUM_USTS_S2_RECOVERY_OWNER_RESULT PaperEntry(UstsS2RecoveryAuthority &authority,
                     UstsS2LifecycleEvidenceSource &source, const UstsS2IntentProposal &proposal, int &decision)
     {
      decision = USTS_S2_LOCAL_INVALID;
      if(!Gate(authority)) return(USTS_S2_OWNER_BLOCKED);
      UstsS2FoundationLifecycle view; UstsS2LifecycleEvidence e; int gate = USTS_S2_LOCAL_INVALID;
      if(!ProofView(source, view, e, gate)) { decision = gate; return(USTS_S2_OWNER_REFUSED); }
      if(proposal.observed_msc != e.observed_msc || !ConfirmEvidence(authority, source, e))
        { RevokePaper(); return(USTS_S2_OWNER_REFUSED); }
      int result = (int)UstsS2ProposePaperEntry(view, proposal);
      if(result != USTS_S2_LOCAL_PAPER_CANDIDATE) { RevokePaper(); decision = result; return(USTS_S2_OWNER_REFUSED); }
      UstsS2FoundationLifecycle next = m_owner.committed.state;
      next.intents = view.intents;
      // Provider retains this exact (pre-root, revision) evidence independently.
      // The durable root contains both the proposal and its queued receipt event.
      if(UstsS2AppendEvent(next.events, e.observed_msc, USTS_S2_EVENT_RECONCILIATION,
                          (int)e.source_revision, proposal.instrument_index) != USTS_S2_EVENT_OK)
        { RevokePaper(); return(USTS_S2_OWNER_REFUSED); }
      ENUM_USTS_S2_RECOVERY_OWNER_RESULT saved = CommitCandidate(authority, next, USTS_S2_ROOT_CHANGE);
      if(saved == USTS_S2_OWNER_COMMITTED) decision = result;
      return(saved);
     }
   ENUM_USTS_S2_RECOVERY_OWNER_RESULT ArchiveNextSegment(UstsS2RecoveryAuthority &authority)
     {
      RevokePaper();
      if(!Gate(authority)) return(USTS_S2_OWNER_BLOCKED);
      UstsS2ArchiveCatalogue previous;
      if(!UstsS2DecodeArchiveCatalogue(m_head.archive_text, previous)) return(Freeze());
      if(previous.count >= USTS_S2_ARCHIVE_SEGMENTS
         || m_history.count < (previous.count + 1) * USTS_S2_ARCHIVE_SEGMENT_ROWS) return(USTS_S2_OWNER_REFUSED);
      UstsS2ArchiveCatalogue next = previous;
      UstsS2ArchiveSegment segment; UstsS2InitArchiveSegment(segment);
      segment.valid = true; segment.account_scope = next.account_scope; segment.environment = next.environment;
      segment.config_version = next.config_version; segment.ordinal = next.count + 1;
      if(next.count > 0)
        {
         string prior;
         if(!UstsS2EncodeArchiveSegment(next.segments[next.count - 1], prior)) return(Freeze());
         segment.previous_checksum = UstsS2CheckpointChecksum(prior);
        }
      for(int i = 0; i < USTS_S2_ARCHIVE_SEGMENT_ROWS; i++)
         segment.records[i] = m_history.records[next.count * USTS_S2_ARCHIVE_SEGMENT_ROWS + i];
      next.segments[next.count] = segment; next.count++;
      string text;
      if(!UstsS2EncodeArchiveCatalogue(next, text) || !UstsS2ArchiveMatchesHistory(next, m_history)) return(Freeze());
      UstsS2RecoveryRoot reserved; UstsS2InitRecoveryRoot(reserved);
      if(!ReserveCandidate(authority, m_owner.committed.state, m_history, text, USTS_S2_ROOT_ARCHIVE, reserved)) return(USTS_S2_OWNER_FAULT);
      long verified = 0;
      if(UstsS2SaveArchiveCatalogue(next, previous, m_head.archive_floor, verified) != USTS_S2_STORE_READBACK_OK
         || verified != reserved.archive_floor) return(Freeze());
      UstsS2DurableLifecycle work = m_owner;
      if(UstsS2CommitOwnedState(work, m_owner.committed.state) != USTS_S2_DURABLE_COMMITTED) return(Freeze());
      UstsS2AuditHistory history;
      if(!Seal(authority, reserved, work, history)) return(USTS_S2_OWNER_FAULT);
      m_owner = work; m_history = history;
      return(USTS_S2_OWNER_COMMITTED);
     }
   // Derived output only: no authority/lifecycle generation advances, and no
   // lifecycle acknowledgement. The existing exclusive root lease spans the copy.
   ENUM_USTS_S2_RECOVERY_OWNER_RESULT ExportBackup(UstsS2RecoveryAuthority &authority)
     {
      RevokePaper();
      if(!Gate(authority)) return(USTS_S2_OWNER_BLOCKED);
      if(UstsS2WriteBackupExport(m_head) != USTS_S2_STORE_READBACK_OK) return(Freeze());
      if(!Gate(authority) || !UstsS2VerifyBackupExport(m_head)) return(Freeze());
      return(USTS_S2_OWNER_BACKUP_EXPORTED);
     }
   // Fresh instance only, including after primary data loss. Expected bytes come
   // from the retained independent authority, NEVER from the manifest being read.
   // Verify only: no state loading, repairs, proof restoration or ready lifecycle.
   ENUM_USTS_S2_RECOVERY_OWNER_RESULT VerifyRetainedBackupOnly(UstsS2RecoveryAuthority &authority,
                                      const string scope, const string environment, const long config)
     {
      if(!AcquireRoot(authority, scope, environment, config, false)) return(USTS_S2_OWNER_FAULT);
      if(!UstsS2VerifyBackupExport(m_head)) return(Freeze());
      UstsS2RecoveryRoot confirmed; UstsS2InitRecoveryRoot(confirmed);
      if(!authority.Read(m_lease, confirmed) || !UstsS2SameRecoveryRoot(confirmed, m_head)) return(Freeze());
      return(USTS_S2_OWNER_BACKUP_VERIFIED);
     }
   // Independent advisory management plane: no root Gate, file call or ready test.
   // Review always cancels local Paper intent; it never publishes a broker action.
   void ReviewProtectionOnly(UstsS2ProtectionSource &source, const string scope, const string environment,
                             const long config, const long now, const long age, UstsS2ProtectionReport &report)
     {
      RevokePaper();
      UstsS2ReviewProtection(source, scope, environment, config, now, age, report);
     }
   // Joined advisory account view; independent of persistence and entry state.
   void ReviewAccountSafetyOnly(UstsS2AccountSafetySource &source, const string scope, const string environment,
                                const long config, const long now, const long age, UstsS2AccountSafetyReport &report)
     {
      RevokePaper();
      UstsS2ReviewAccountSafety(source, scope, environment, config, now, age, report);
     }
   bool MayDeleteHistory(void) { return(false); }
   bool MayManage(const int index) { return(UstsS2LifecycleMayManage(m_owner.committed.state, index)); }
   bool Faulted(void) { return(m_fault); }
   long AttemptedGeneration(void) { return(m_attempted_generation); }
   bool Close(UstsS2RecoveryAuthority &authority)
     {
      RevokePaper(); m_ready = false;
      if(m_lease == "") return(!m_fault);
      bool released = authority.Release(m_lease); m_lease = "";
      if(!released) { Freeze(); return(false); }
      return(true);
     }
  };
#endif // USTS_S2_RECOVERY_OWNER_MQH
