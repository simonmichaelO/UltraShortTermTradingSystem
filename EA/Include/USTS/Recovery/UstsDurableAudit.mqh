#ifndef USTS_S2_DURABLE_AUDIT_MQH
#define USTS_S2_DURABLE_AUDIT_MQH
#include <USTS\Recovery\UstsDurableLifecycle.mqh>
#define USTS_S2_AUDIT_TEXT_MAX 512

// SOURCE ONLY. One immutable structured record per context/sequence, independent
// of TFLS1. No free text/secrets, clock, terminal, broker, network or order API.
// Single private-directory writer and trusted owner/floors remain prerequisites.
struct UstsS2AuditRecord
  {
   bool valid;
   string account_scope;
   string environment;
   long config_version;
   long context;
   UstsS2Event event;
  };
bool UstsS2AuditRecordValid(const UstsS2AuditRecord &r)
  {
   return(r.valid && UstsS2CheckpointScopeValid(r.account_scope)
      && (r.environment == "demo" || r.environment == "paper") && r.config_version > 0
      && r.context > 0 && r.context <= USTS_S2_RECOVERY_MAX_COUNTER
      && r.event.sequence > 0 && r.event.sequence <= USTS_S2_EVENT_MAX_SEQUENCE
      && r.event.observed_msc > 0 && r.event.kind >= USTS_S2_EVENT_BOOT
      && r.event.kind <= USTS_S2_EVENT_AUDIT_FAULT && r.event.reason_code >= 0
      && r.event.instrument_index >= -1 && r.event.instrument_index <= 9);
  }
bool UstsS2EncodeAuditRecord(const UstsS2AuditRecord &r, string &text)
  {
   text = "";
   if(!UstsS2AuditRecordValid(r)) return(false);
   string prefix = "TFAL1|" + r.account_scope + "|" + r.environment + "|";
   UstsS2SnapshotNumber(prefix, r.config_version); UstsS2SnapshotNumber(prefix, r.context);
   UstsS2SnapshotNumber(prefix, r.event.sequence); UstsS2SnapshotNumber(prefix, r.event.observed_msc);
   UstsS2SnapshotNumber(prefix, r.event.kind); UstsS2SnapshotNumber(prefix, r.event.reason_code);
   UstsS2SnapshotNumber(prefix, r.event.instrument_index + 1);
   text = prefix + IntegerToString(UstsS2CheckpointChecksum(prefix)) + "\n";
   if(StringLen(text) > USTS_S2_AUDIT_TEXT_MAX) { text = ""; return(false); }
   return(true);
  }
bool UstsS2DecodeAuditRecord(const string text, UstsS2AuditRecord &record)
  {
   record.valid = false;
   int n = StringLen(text), cursor = 0;
   if(n < 1 || n > USTS_S2_AUDIT_TEXT_MAX || StringGetCharacter(text, n - 1) != 10) return(false);
   UstsS2AuditRecord candidate; candidate.valid = true;
   string version;
   if(!UstsS2ReadCheckpointToken(text, cursor, version) || version != "TFAL1"
      || !UstsS2ReadCheckpointToken(text, cursor, candidate.account_scope)
      || !UstsS2ReadCheckpointToken(text, cursor, candidate.environment)) return(false);
   long fields[7];
   for(int i = 0; i < 7; i++)
      if(!UstsS2SnapshotReadNumber(text, cursor, USTS_S2_CHECKPOINT_LONG_MAX, fields[i])) return(false);
   if(fields[4] > USTS_S2_EVENT_AUDIT_FAULT || fields[5] > 2147483647 || fields[6] > 10) return(false);
   candidate.config_version = fields[0]; candidate.context = fields[1];
   candidate.event.sequence = fields[2]; candidate.event.observed_msc = fields[3];
   candidate.event.kind = (int)fields[4]; candidate.event.reason_code = (int)fields[5];
   candidate.event.instrument_index = (int)fields[6] - 1;
   long checksum = 0;
   if(!UstsS2ReadCheckpointNumber(StringSubstr(text, cursor, n - cursor - 1), 4294967295, checksum)
      || checksum != UstsS2CheckpointChecksum(StringSubstr(text, 0, cursor))
      || !UstsS2AuditRecordValid(candidate)) return(false);
   record = candidate; return(true);
  }
string UstsS2AuditFileName(const UstsS2AuditRecord &r, const bool partial)
  {
   if(!UstsS2AuditRecordValid(r)) return("");
   string name = "tickframe_audit_" + r.account_scope + "_" + r.environment + "_"
      + IntegerToString(r.config_version) + "_" + IntegerToString(r.context) + "_" + IntegerToString(r.event.sequence);
   if(partial) return(name + ".part");
   return(name + ".evt");
  }
ENUM_USTS_S2_STORE_RESULT UstsS2ReadAuditText(const string name, string &text)
  {
   text = ""; ResetLastError();
   int handle = FileOpen(name, FILE_READ | FILE_BIN | FILE_ANSI);
   if(handle == INVALID_HANDLE) return(USTS_S2_STORE_OPEN_FAILED);
   if(GetLastError() != 0) { UstsS2StoreClose(handle); return(USTS_S2_STORE_OPEN_FAILED); }
   ResetLastError(); ulong size = FileSize(handle);
   if(GetLastError() != 0 || size < 1 || size > USTS_S2_AUDIT_TEXT_MAX)
     { UstsS2StoreClose(handle); return(USTS_S2_STORE_READ_FAILED); }
   ResetLastError(); string data = FileReadString(handle, (int)size);
   bool read_ok = (GetLastError() == 0 && StringLen(data) == (int)size);
   bool closed = UstsS2StoreClose(handle);
   if(!read_ok || !closed) return(USTS_S2_STORE_READ_FAILED);
   text = data; return(USTS_S2_STORE_READBACK_OK);
  }
ENUM_USTS_S2_STORE_RESULT UstsS2SaveAuditRecord(const UstsS2AuditRecord &r, bool &verified)
  {
   verified = false;
   string text;
   if(!UstsS2EncodeAuditRecord(r, text)) return(USTS_S2_STORE_RECORD_REFUSED);
   string partial = UstsS2AuditFileName(r, true), final_name = UstsS2AuditFileName(r, false);
   if(FileIsExist(partial, 0)) return(USTS_S2_STORE_PATH_OCCUPIED);
   string readback;
   // Idempotent only for an exact existing immutable record, never mere existence.
   // This is needed after a log save succeeded but its queue-ack snapshot did not.
   if(FileIsExist(final_name, 0))
     {
      ENUM_USTS_S2_STORE_RESULT existing = UstsS2ReadAuditText(final_name, readback);
      if(existing != USTS_S2_STORE_READBACK_OK) return(existing);
      if(readback != text) return(USTS_S2_STORE_CONTENT_FAILED);
      verified = true; return(USTS_S2_STORE_READBACK_OK);
     }
   ResetLastError(); int handle = FileOpen(partial, FILE_WRITE | FILE_BIN | FILE_ANSI);
   if(handle == INVALID_HANDLE) return(USTS_S2_STORE_OPEN_FAILED);
   if(GetLastError() != 0) { UstsS2StoreClose(handle); return(USTS_S2_STORE_OPEN_FAILED); }
   ResetLastError(); long count = (long)FileWriteString(handle, text, StringLen(text));
   bool wrote = (GetLastError() == 0 && count == StringLen(text));
   ResetLastError(); FileFlush(handle); bool flushed = (GetLastError() == 0);
   bool closed = UstsS2StoreClose(handle);
   if(!wrote || !flushed || !closed) return(USTS_S2_STORE_WRITE_FAILED);
   ENUM_USTS_S2_STORE_RESULT result = UstsS2ReadAuditText(partial, readback);
   if(result != USTS_S2_STORE_READBACK_OK) return(result);
   if(readback != text) return(USTS_S2_STORE_CONTENT_FAILED);
   ResetLastError(); bool moved = FileMove(partial, 0, final_name, 0);
   if(!moved || GetLastError() != 0) return(USTS_S2_STORE_PUBLISH_FAILED);
   result = UstsS2ReadAuditText(final_name, readback);
   if(result != USTS_S2_STORE_READBACK_OK) return(result);
   if(readback != text) return(USTS_S2_STORE_CONTENT_FAILED);
   verified = true; return(USTS_S2_STORE_READBACK_OK);
  }

enum ENUM_USTS_S2_AUDIT_DRAIN_RESULT
  {
   USTS_S2_AUDIT_DRAIN_COMMITTED = 0,
   USTS_S2_AUDIT_DRAIN_EMPTY,
   USTS_S2_AUDIT_DRAIN_BLOCKED,
   USTS_S2_AUDIT_DRAIN_LOG_FAILED,
   USTS_S2_AUDIT_DRAIN_STATE_FAILED
  };
ENUM_USTS_S2_AUDIT_DRAIN_RESULT UstsS2DrainOwnedAudit(UstsS2DurableLifecycle &owner, long &acknowledged_sequence)
  {
   acknowledged_sequence = 0;
   if(!owner.ready || owner.fault || !owner.committed.valid
      || !UstsS2OwnedStateNonAuthorising(owner.committed.state)) return(USTS_S2_AUDIT_DRAIN_BLOCKED);
   UstsS2FoundationLifecycle next = owner.committed.state;
   UstsS2AuditRecord record;
   if(!UstsS2PeekEvent(next.events, record.event)) return(USTS_S2_AUDIT_DRAIN_EMPTY);
   record.valid = true; record.account_scope = next.events.account_scope;
   record.environment = next.events.environment; record.config_version = next.events.config_version;
   record.context = next.events.context;
   bool verified = false;
   owner.last_store_result = UstsS2SaveAuditRecord(record, verified);
   if(owner.last_store_result != USTS_S2_STORE_READBACK_OK || !verified)
     { owner.ready = false; owner.fault = true; return(USTS_S2_AUDIT_DRAIN_LOG_FAILED); }
   if(UstsS2AcknowledgeEvent(next.events, record.account_scope, record.environment, record.context,
                           record.config_version, record.event.sequence, verified) != USTS_S2_EVENT_OK)
     { owner.ready = false; owner.fault = true; return(USTS_S2_AUDIT_DRAIN_STATE_FAILED); }
   if(UstsS2CommitOwnedState(owner, next) != USTS_S2_DURABLE_COMMITTED)
      return(USTS_S2_AUDIT_DRAIN_STATE_FAILED);
   // Neither log success nor in-memory dequeue alone is an acknowledgement.
   acknowledged_sequence = record.event.sequence;
   return(USTS_S2_AUDIT_DRAIN_COMMITTED);
  }
#endif // USTS_S2_DURABLE_AUDIT_MQH
