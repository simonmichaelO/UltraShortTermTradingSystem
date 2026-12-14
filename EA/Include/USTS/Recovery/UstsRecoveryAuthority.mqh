#ifndef USTS_S2_RECOVERY_AUTHORITY_MQH
#define USTS_S2_RECOVERY_AUTHORITY_MQH
#include <USTS\Recovery\UstsArchiveSegments.mqh>

// SOURCE CONTRACT, not an authenticated platform implementation. Exact expected
// bytes/floors must be retained independently of the mutable data files. A local
// checksum/self-contained root or a caller boolean cannot implement this contract.
// No production provider is installed. Every default method refuses.
enum ENUM_USTS_S2_ROOT_OPERATION
  {
   USTS_S2_ROOT_IDLE = 0,
   USTS_S2_ROOT_RESTART,
   USTS_S2_ROOT_CHANGE,
   USTS_S2_ROOT_DRAIN,
   USTS_S2_ROOT_ARCHIVE
  };
struct UstsS2RecoveryRoot
  {
   bool valid;
   long revision;
   string account_scope;
   string environment;
   long config_version;
   string snapshot_text;
   string history_text;
   string archive_text;
   bool pending;
   int operation;
   string reserved_snapshot;
   string reserved_history;
   string reserved_archive;
   long generation_floor;
   long context_floor;
   long id_floor;
   long checkpoint_floor;
   long archive_floor;
  };
void UstsS2InitRecoveryRoot(UstsS2RecoveryRoot &r)
  {
   r.valid = false; r.revision = 0; r.account_scope = ""; r.environment = ""; r.config_version = 0;
   r.snapshot_text = ""; r.history_text = ""; r.pending = false; r.operation = USTS_S2_ROOT_IDLE;
   r.reserved_snapshot = ""; r.reserved_history = ""; r.archive_text = ""; r.reserved_archive = ""; r.archive_floor = 0;
   r.generation_floor = 0; r.context_floor = 0; r.id_floor = 0; r.checkpoint_floor = 0;
  }
bool UstsS2SameRecoveryRoot(const UstsS2RecoveryRoot &a, const UstsS2RecoveryRoot &b)
  {
   return(a.valid == b.valid && a.revision == b.revision && a.account_scope == b.account_scope
      && a.environment == b.environment && a.config_version == b.config_version
      && a.snapshot_text == b.snapshot_text && a.history_text == b.history_text && a.archive_text == b.archive_text
      && a.reserved_archive == b.reserved_archive && a.archive_floor == b.archive_floor
      && a.pending == b.pending && a.operation == b.operation && a.reserved_snapshot == b.reserved_snapshot
      && a.reserved_history == b.reserved_history && a.generation_floor == b.generation_floor
      && a.context_floor == b.context_floor && a.id_floor == b.id_floor && a.checkpoint_floor == b.checkpoint_floor);
  }
bool UstsS2RootPairValid(const UstsS2RecoveryRoot &r, const string snapshot_text, const string history_text,
                        UstsS2LifecycleSnapshot &snapshot, UstsS2AuditHistory &history)
  {
   snapshot.valid = false; UstsS2InitAuditHistory(history);
   if(!UstsS2DecodeLifecycleSnapshot(snapshot_text, snapshot) || !UstsS2DecodeAuditHistory(history_text, history)) return(false);
   string s, h;
   if(!UstsS2EncodeLifecycleSnapshot(snapshot, s) || s != snapshot_text
      || !UstsS2EncodeAuditHistory(history, h) || h != history_text
      || snapshot.state.recovery.account_scope != r.account_scope || snapshot.state.recovery.environment != r.environment
      || snapshot.state.intents.config_version != r.config_version || history.account_scope != r.account_scope
      || history.environment != r.environment || history.config_version != r.config_version
      || !UstsS2OwnedStateNonAuthorising(snapshot.state)) return(false);
   UstsS2EventQueue q = snapshot.state.events;
   // A committed root covers exactly the acknowledged prefix, never unknown
   // genesis or a silently accepted one-ahead index. Pending publication is explicit.
   if(history.count != q.next_sequence - q.count - 1) return(false);
   for(int i = 0; i < history.count; i++)
      if(history.records[i].context > q.context || history.records[i].event.observed_msc > q.last_msc) return(false);
   return(true);
  }
bool UstsS2RecoveryRootValid(const UstsS2RecoveryRoot &r)
  {
   if(!r.valid || r.revision < 1 || r.revision > USTS_S2_RECOVERY_MAX_COUNTER
      || !UstsS2CheckpointScopeValid(r.account_scope) || (r.environment != "demo" && r.environment != "paper")
      || r.config_version < 1) return(false);
   UstsS2LifecycleSnapshot s; UstsS2AuditHistory h;
   UstsS2ArchiveCatalogue archive;
   string canonical;
   if(!UstsS2RootPairValid(r, r.snapshot_text, r.history_text, s, h)
      || !UstsS2DecodeArchiveCatalogue(r.archive_text, archive)
      || !UstsS2EncodeArchiveCatalogue(archive, canonical) || canonical != r.archive_text
      || !UstsS2ArchiveMatchesHistory(archive, h)) return(false);
   if(r.pending)
     {
      UstsS2LifecycleSnapshot next; UstsS2AuditHistory nh;
      if(r.operation < USTS_S2_ROOT_RESTART || r.operation > USTS_S2_ROOT_ARCHIVE
         || !UstsS2RootPairValid(r, r.reserved_snapshot, r.reserved_history, next, nh)
         || s.generation >= USTS_S2_RECOVERY_MAX_COUNTER || next.generation != s.generation + 1
         || !UstsS2SnapshotSupersedes(s, next)) return(false);
      if(r.operation == USTS_S2_ROOT_RESTART)
        {
         if(s.state.recovery.context >= USTS_S2_RECOVERY_MAX_COUNTER
            || next.state.recovery.context != s.state.recovery.context + 1 || r.reserved_history != r.history_text) return(false);
        }
      else if(next.state.recovery.context != s.state.recovery.context) return(false);
      if(r.operation == USTS_S2_ROOT_CHANGE && r.reserved_history != r.history_text) return(false);
      if(r.operation == USTS_S2_ROOT_DRAIN)
        {
         if(nh.count != h.count + 1 || nh.generation != h.generation + 1 || s.state.events.count < 1
            || next.state.events.count != s.state.events.count - 1) return(false);
         for(int i = 0; i < h.count; i++)
            if(!UstsS2SameAuditRecord(h.records[i], nh.records[i])) return(false);
         UstsS2AuditRecord head; head.valid = true; head.account_scope = s.state.events.account_scope;
         head.environment = s.state.events.environment; head.config_version = s.state.events.config_version;
         head.context = s.state.events.context;
         if(!UstsS2PeekEvent(s.state.events, head.event) || !UstsS2SameAuditRecord(head, nh.records[h.count])) return(false);
        }
      UstsS2ArchiveCatalogue reserved;
      if(!UstsS2DecodeArchiveCatalogue(r.reserved_archive, reserved)
         || !UstsS2EncodeArchiveCatalogue(reserved, canonical) || canonical != r.reserved_archive
         || !UstsS2ArchiveMatchesHistory(reserved, nh)) return(false);
      if(r.operation == USTS_S2_ROOT_ARCHIVE)
        {
         if(r.reserved_history != r.history_text || !UstsS2ArchiveExtends(archive, reserved)) return(false);
         UstsS2LifecycleSnapshot unchanged = s; unchanged.generation = next.generation;
         string expected;
         if(!UstsS2EncodeLifecycleSnapshot(unchanged, expected) || expected != r.reserved_snapshot) return(false);
        }
      else if(r.reserved_archive != r.archive_text) return(false);
      archive = reserved; s = next;
     }
   else if(r.operation != USTS_S2_ROOT_IDLE || r.reserved_snapshot != "" || r.reserved_history != "" || r.reserved_archive != "") return(false);
   return(r.generation_floor == s.generation && r.context_floor == s.state.recovery.context
      && r.id_floor == s.state.intents.last_request_id && r.checkpoint_floor == s.state.recovery.minimum_generation && r.archive_floor == archive.count + 1);
  }

// Implementations must atomically compare ALL expected fields, persist before
// success, enforce exclusive scoped writer ownership, never roll spent floors
// back, and make Read fail when their independent provenance cannot be established.
// false may mean an uncertain durable outcome, not 'nothing happened'. No API here
// resets/provisions a root or authorises a broker operation. Lease is bounded and
// opaque to the coordinator, not a secret stored in lifecycle/audit files.
class UstsS2RecoveryAuthority
  {
public:
   virtual bool Acquire(const string scope, const string environment, const long config,
                        string &lease, UstsS2RecoveryRoot &root)
     { lease = ""; UstsS2InitRecoveryRoot(root); return(false); }
   virtual bool Read(const string lease, UstsS2RecoveryRoot &root)
     { UstsS2InitRecoveryRoot(root); return(false); }
   virtual bool Reserve(const string lease, const UstsS2RecoveryRoot &expected, const UstsS2RecoveryRoot &reserved)
     { return(false); }
   virtual bool Commit(const string lease, const UstsS2RecoveryRoot &reserved, const UstsS2RecoveryRoot &committed)
     { return(false); }
   virtual bool Release(const string lease) { return(false); }
  };
// Independently retained supplied-observation contract, NOT an implementation of
// broker provenance/freshness. Production must authenticate and retain each exact
// (root, source_revision) record. No fixture is a native/account evidence source.
struct UstsS2LifecycleEvidence
  {
   bool valid;
   UstsS2RecoveryRoot root;
   long source_revision;
   long observed_msc;
   string checkpoint_text;
   string symbols[10];
   bool connected;
   bool whole_account;
   bool coverage;
   int unresolved;
   int unprotected;
  };
void UstsS2InitLifecycleEvidence(UstsS2LifecycleEvidence &e)
  {
   e.valid = false; UstsS2InitRecoveryRoot(e.root); e.source_revision = 0; e.observed_msc = 0;
   e.checkpoint_text = ""; e.connected = false; e.whole_account = false; e.coverage = false;
   e.unresolved = -1; e.unprotected = -1;
   for(int i = 0; i < 10; i++) e.symbols[i] = "";
  }
bool UstsS2SameLifecycleEvidence(const UstsS2LifecycleEvidence &a, const UstsS2LifecycleEvidence &b)
  {
   if(a.valid != b.valid || !UstsS2SameRecoveryRoot(a.root, b.root) || a.source_revision != b.source_revision
      || a.observed_msc != b.observed_msc || a.checkpoint_text != b.checkpoint_text || a.connected != b.connected
      || a.whole_account != b.whole_account || a.coverage != b.coverage || a.unresolved != b.unresolved
      || a.unprotected != b.unprotected) return(false);
   for(int i = 0; i < 10; i++) if(a.symbols[i] != b.symbols[i]) return(false);
   return(true);
  }
class UstsS2LifecycleEvidenceSource
  {
public:
   virtual bool Observe(const UstsS2RecoveryRoot &root, UstsS2LifecycleEvidence &e)
     { UstsS2InitLifecycleEvidence(e); return(false); }
  };
#endif // USTS_S2_RECOVERY_AUTHORITY_MQH
