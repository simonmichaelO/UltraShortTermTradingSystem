#ifndef USTS_S2_AUDIT_HISTORY_MQH
#define USTS_S2_AUDIT_HISTORY_MQH
#include <USTS\Recovery\UstsDurableAudit.mqh>
#define USTS_S2_AUDIT_HISTORY_CAPACITY 64
#define USTS_S2_AUDIT_HISTORY_TEXT_MAX 16384

// SOURCE ONLY. Bounded genesis-to-prefix catalogue, not authenticated provenance.
// No eviction/reset/fallback; one external writer and exact trusted floors required.
struct UstsS2AuditHistory
  {
   bool valid;
   long generation;
   string account_scope;
   string environment;
   long config_version;
   int count;
   UstsS2AuditRecord records[USTS_S2_AUDIT_HISTORY_CAPACITY];
  };
// Fresh construction only; never use this to repair or erase active history.
void UstsS2InitAuditHistory(UstsS2AuditHistory &h)
  {
   h.valid = false; h.generation = 0; h.account_scope = ""; h.environment = ""; h.config_version = 0; h.count = 0;
   for(int i = 0; i < USTS_S2_AUDIT_HISTORY_CAPACITY; i++)
     {
      h.records[i].valid = false; h.records[i].account_scope = ""; h.records[i].environment = "";
      h.records[i].config_version = 0; h.records[i].context = 0;
      h.records[i].event.sequence = 0; h.records[i].event.observed_msc = 0; h.records[i].event.kind = 0;
      h.records[i].event.reason_code = 0; h.records[i].event.instrument_index = -1;
     }
  }

bool UstsS2AuditHistoryValid(const UstsS2AuditHistory &h)
  {
   if(!h.valid || h.generation < 1 || h.generation > USTS_S2_RECOVERY_MAX_COUNTER
      || !UstsS2CheckpointScopeValid(h.account_scope) || (h.environment != "demo" && h.environment != "paper")
      || h.config_version < 1 || h.count < 0 || h.count > USTS_S2_AUDIT_HISTORY_CAPACITY
      || h.generation != h.count + 1) return(false);
   long context = 0, observed = 0;
   for(int i = 0; i < h.count; i++)
     {
      UstsS2AuditRecord r = h.records[i];
      if(!UstsS2AuditRecordValid(r) || r.account_scope != h.account_scope || r.environment != h.environment
         || r.config_version != h.config_version || r.event.sequence != i + 1
         || r.context < context || r.event.observed_msc < observed) return(false);
      context = r.context; observed = r.event.observed_msc;
     }
   return(true);
  }
bool UstsS2SameAuditRecord(const UstsS2AuditRecord &a, const UstsS2AuditRecord &b)
  {
   string x, y;
   return(UstsS2EncodeAuditRecord(a, x) && UstsS2EncodeAuditRecord(b, y) && x == y);
  }
bool UstsS2EncodeAuditHistory(const UstsS2AuditHistory &h, string &text)
  {
   text = "";
   if(!UstsS2AuditHistoryValid(h)) return(false);
   string prefix = "TFAH1|"; UstsS2SnapshotNumber(prefix, h.generation);
   prefix += h.account_scope + "|" + h.environment + "|";
   UstsS2SnapshotNumber(prefix, h.config_version); UstsS2SnapshotNumber(prefix, h.count);
   for(int i = 0; i < h.count; i++)
     {
      UstsS2AuditRecord r = h.records[i];
      UstsS2SnapshotNumber(prefix, r.context); UstsS2SnapshotNumber(prefix, r.event.sequence);
      UstsS2SnapshotNumber(prefix, r.event.observed_msc); UstsS2SnapshotNumber(prefix, r.event.kind);
      UstsS2SnapshotNumber(prefix, r.event.reason_code); UstsS2SnapshotNumber(prefix, r.event.instrument_index + 1);
     }
   text = prefix + IntegerToString(UstsS2CheckpointChecksum(prefix)) + "\n";
   if(StringLen(text) > USTS_S2_AUDIT_HISTORY_TEXT_MAX) { text = ""; return(false); }
   return(true);
  }
bool UstsS2DecodeAuditHistory(const string text, UstsS2AuditHistory &history)
  {
   history.valid = false;
   int n = StringLen(text), cursor = 0;
   if(n < 1 || n > USTS_S2_AUDIT_HISTORY_TEXT_MAX || StringGetCharacter(text, n - 1) != 10) return(false);
   UstsS2AuditHistory h; UstsS2InitAuditHistory(h); h.valid = true;
   string version;
   if(!UstsS2ReadCheckpointToken(text, cursor, version) || version != "TFAH1"
      || !UstsS2SnapshotReadNumber(text, cursor, USTS_S2_RECOVERY_MAX_COUNTER, h.generation)
      || !UstsS2ReadCheckpointToken(text, cursor, h.account_scope)
      || !UstsS2ReadCheckpointToken(text, cursor, h.environment)
      || !UstsS2SnapshotReadNumber(text, cursor, USTS_S2_CHECKPOINT_LONG_MAX, h.config_version)) return(false);
   long count = 0;
   if(!UstsS2SnapshotReadNumber(text, cursor, USTS_S2_AUDIT_HISTORY_CAPACITY, count)) return(false);
   h.count = (int)count;
   for(int i = 0; i < h.count; i++)
     {
      long row[6];
      for(int j = 0; j < 6; j++)
         if(!UstsS2SnapshotReadNumber(text, cursor, USTS_S2_CHECKPOINT_LONG_MAX, row[j])) return(false);
      if(row[3] > USTS_S2_EVENT_AUDIT_FAULT || row[4] > 2147483647 || row[5] > 10) return(false);
      h.records[i].valid = true; h.records[i].account_scope = h.account_scope;
      h.records[i].environment = h.environment; h.records[i].config_version = h.config_version;
      h.records[i].context = row[0]; h.records[i].event.sequence = row[1];
      h.records[i].event.observed_msc = row[2]; h.records[i].event.kind = (int)row[3];
      h.records[i].event.reason_code = (int)row[4]; h.records[i].event.instrument_index = (int)row[5] - 1;
     }
   long checksum = 0;
   if(!UstsS2ReadCheckpointNumber(StringSubstr(text, cursor, n - cursor - 1), 4294967295, checksum)
      || checksum != UstsS2CheckpointChecksum(StringSubstr(text, 0, cursor)) || !UstsS2AuditHistoryValid(h)) return(false);
   history = h; return(true);
  }
string UstsS2AuditHistoryFileName(const UstsS2AuditHistory &h, const bool partial)
  {
   if(!UstsS2AuditHistoryValid(h)) return("");
   string name = "tickframe_ah_" + h.account_scope + "_" + h.environment + "_"
      + IntegerToString(h.config_version) + "_" + IntegerToString(h.generation);
   if(partial) return(name + ".part");
   return(name + ".idx");
  }
ENUM_USTS_S2_STORE_RESULT UstsS2SaveAuditHistory(const UstsS2AuditHistory &h,
                              const UstsS2AuditHistory &previous, const long floor, long &verified)
  {
   verified = 0; string text;
   if(floor < 0 || h.generation <= floor || !UstsS2EncodeAuditHistory(h, text)) return(USTS_S2_STORE_RECORD_REFUSED);
   if(previous.valid)
     {
      if(!UstsS2AuditHistoryValid(previous) || h.generation != previous.generation + 1
         || h.account_scope != previous.account_scope || h.environment != previous.environment
         || h.config_version != previous.config_version || h.count != previous.count + 1) return(USTS_S2_STORE_RECORD_REFUSED);
      for(int i = 0; i < previous.count; i++)
         if(!UstsS2SameAuditRecord(h.records[i], previous.records[i])) return(USTS_S2_STORE_RECORD_REFUSED);
     }
   else if(h.count != 0 || h.generation != 1) return(USTS_S2_STORE_RECORD_REFUSED);
   string partial = UstsS2AuditHistoryFileName(h, true), final_name = UstsS2AuditHistoryFileName(h, false);
   if(FileIsExist(partial, 0) || FileIsExist(final_name, 0)) return(USTS_S2_STORE_PATH_OCCUPIED);
   ResetLastError(); int handle = FileOpen(partial, FILE_WRITE | FILE_BIN | FILE_ANSI);
   if(handle == INVALID_HANDLE) return(USTS_S2_STORE_OPEN_FAILED);
   if(GetLastError() != 0) { UstsS2StoreClose(handle); return(USTS_S2_STORE_OPEN_FAILED); }
   ResetLastError(); long count = (long)FileWriteString(handle, text, StringLen(text));
   bool wrote = (GetLastError() == 0 && count == StringLen(text));
   ResetLastError(); FileFlush(handle); bool flushed = (GetLastError() == 0);
   bool closed = UstsS2StoreClose(handle);
   if(!wrote || !flushed || !closed) return(USTS_S2_STORE_WRITE_FAILED);
   string readback;
   ENUM_USTS_S2_STORE_RESULT result = UstsS2ReadSnapshotText(partial, readback);
   if(result != USTS_S2_STORE_READBACK_OK) return(result);
   if(readback != text) return(USTS_S2_STORE_CONTENT_FAILED);
   ResetLastError(); bool moved = FileMove(partial, 0, final_name, 0);
   if(!moved || GetLastError() != 0) return(USTS_S2_STORE_PUBLISH_FAILED);
   result = UstsS2ReadSnapshotText(final_name, readback);
   if(result != USTS_S2_STORE_READBACK_OK) return(result);
   if(readback != text) return(USTS_S2_STORE_CONTENT_FAILED);
   verified = h.generation; return(USTS_S2_STORE_READBACK_OK);
  }
ENUM_USTS_S2_STORE_RESULT UstsS2LoadAuditHistory(const string scope, const string environment,
      const long config, const long generation, const long floor, const bool provenance_verified, UstsS2AuditHistory &history)
  {
   history.valid = false;
   if(!provenance_verified || !UstsS2CheckpointScopeValid(scope) || (environment != "demo" && environment != "paper")
      || config < 1 || generation < 1 || generation > USTS_S2_RECOVERY_MAX_COUNTER || floor < 0 || generation < floor)
      return(USTS_S2_STORE_INVALID);
   string name = "tickframe_ah_" + scope + "_" + environment + "_" + IntegerToString(config) + "_" + IntegerToString(generation);
   if(FileIsExist(name + ".part", 0)) return(USTS_S2_STORE_PATH_OCCUPIED);
   string text;
   ENUM_USTS_S2_STORE_RESULT result = UstsS2ReadSnapshotText(name + ".idx", text);
   if(result != USTS_S2_STORE_READBACK_OK) return(result);
   UstsS2AuditHistory h;
   if(!UstsS2DecodeAuditHistory(text, h) || h.account_scope != scope || h.environment != environment
      || h.config_version != config || h.generation != generation) return(USTS_S2_STORE_CONTENT_FAILED);
   history = h; return(USTS_S2_STORE_READBACK_OK);
  }
bool UstsS2VerifyOwnedAuditHistory(const UstsS2DurableLifecycle &owner, const UstsS2AuditHistory &h,
                                 const bool provenance_verified)
  {
   if(!provenance_verified || !owner.ready || owner.fault || !owner.committed.valid
      || !UstsS2OwnedStateNonAuthorising(owner.committed.state) || !UstsS2AuditHistoryValid(h)) return(false);
   UstsS2EventQueue q = owner.committed.state.events;
   long acknowledged = q.next_sequence - q.count - 1;
   if(h.account_scope != q.account_scope || h.environment != q.environment || h.config_version != q.config_version
      || h.count < acknowledged || h.count > acknowledged + (q.count > 0 ? 1 : 0)) return(false);
   for(int i = 0; i < h.count; i++)
     {
      UstsS2AuditRecord r = h.records[i];
      if(r.context > q.context || r.event.observed_msc > q.last_msc) return(false);
      if(r.event.sequence > acknowledged)
        {
         UstsS2AuditRecord head; head.valid = true; head.account_scope = q.account_scope;
         head.environment = q.environment; head.config_version = q.config_version; head.context = q.context;
         if(!UstsS2PeekEvent(q, head.event) || !UstsS2SameAuditRecord(r, head)) return(false);
        }
      if(FileIsExist(UstsS2AuditFileName(r, true), 0)) return(false);
      string expected, actual;
      if(!UstsS2EncodeAuditRecord(r, expected)
         || UstsS2ReadAuditText(UstsS2AuditFileName(r, false), actual) != USTS_S2_STORE_READBACK_OK
         || actual != expected) return(false);
     }
   return(true);
  }
enum ENUM_USTS_S2_HISTORY_DRAIN_RESULT
  {
   USTS_S2_HISTORY_DRAIN_COMMITTED = 0,
   USTS_S2_HISTORY_DRAIN_EMPTY,
   USTS_S2_HISTORY_DRAIN_BLOCKED,
   USTS_S2_HISTORY_DRAIN_INVALID,
   USTS_S2_HISTORY_DRAIN_LOG_FAILED,
   USTS_S2_HISTORY_DRAIN_INDEX_FAILED,
   USTS_S2_HISTORY_DRAIN_STATE_FAILED,
   USTS_S2_HISTORY_DRAIN_FULL
  };
ENUM_USTS_S2_HISTORY_DRAIN_RESULT UstsS2DrainWithAuditHistory(UstsS2DurableLifecycle &owner,
      UstsS2AuditHistory &history, const bool provenance_verified, long &attempted_generation, long &acknowledged_sequence)
  {
   attempted_generation = 0; acknowledged_sequence = 0;
   if(!owner.ready || owner.fault) return(USTS_S2_HISTORY_DRAIN_BLOCKED);
   if(!UstsS2VerifyOwnedAuditHistory(owner, history, provenance_verified))
     { owner.ready = false; owner.fault = true; return(USTS_S2_HISTORY_DRAIN_INVALID); }
   UstsS2AuditRecord record;
   UstsS2EventQueue q = owner.committed.state.events;
   if(!UstsS2PeekEvent(q, record.event)) return(USTS_S2_HISTORY_DRAIN_EMPTY);
   record.valid = true; record.account_scope = q.account_scope; record.environment = q.environment;
   record.config_version = q.config_version; record.context = q.context;
   if(history.count < record.event.sequence)
     {
      if(history.count >= USTS_S2_AUDIT_HISTORY_CAPACITY || history.generation >= USTS_S2_RECOVERY_MAX_COUNTER)
        { owner.ready = false; owner.fault = true; return(USTS_S2_HISTORY_DRAIN_FULL); }
      bool verified = false; owner.last_store_result = UstsS2SaveAuditRecord(record, verified);
      if(owner.last_store_result != USTS_S2_STORE_READBACK_OK || !verified)
        { owner.ready = false; owner.fault = true; return(USTS_S2_HISTORY_DRAIN_LOG_FAILED); }
      UstsS2AuditHistory next = history;
      next.generation++; next.records[next.count] = record; next.count++;
      attempted_generation = next.generation;
      long saved = 0; owner.last_store_result = UstsS2SaveAuditHistory(next, history, history.generation, saved);
      if(owner.last_store_result != USTS_S2_STORE_READBACK_OK || saved != next.generation)
        { owner.ready = false; owner.fault = true; return(USTS_S2_HISTORY_DRAIN_INDEX_FAILED); }
      history = next;
     }
   // Reverify exact log through the earlier wrapper, then commit queue removal.
   if(UstsS2DrainOwnedAudit(owner, acknowledged_sequence) != USTS_S2_AUDIT_DRAIN_COMMITTED)
      return(USTS_S2_HISTORY_DRAIN_STATE_FAILED);
   return(USTS_S2_HISTORY_DRAIN_COMMITTED);
  }
#endif // USTS_S2_AUDIT_HISTORY_MQH
