#ifndef USTS_S2_BACKUP_EXPORT_MQH
#define USTS_S2_BACKUP_EXPORT_MQH
#include <USTS\Recovery\UstsRecoveryAuthority.mqh>
#define USTS_S2_BACKUP_OBJECTS 75
#define USTS_S2_BACKUP_MANIFEST_MAX 65536

// Bounded derived export, not an authority, independent medium or restore API.
// No EA invokes this source. A backup's own root/checksum never establishes trust.
// Verification requires the independently retained exact committed root instead.
struct UstsS2BackupSet
  {
   bool valid;
   int count;
   string manifest;
   string keys[USTS_S2_BACKUP_OBJECTS];
   string payloads[USTS_S2_BACKUP_OBJECTS];
  };
bool UstsS2EncodeBackupRoot(const UstsS2RecoveryRoot &r, string &text)
  {
   text = "";
   if(!UstsS2RecoveryRootValid(r) || r.pending) return(false);
   string prefix = "TFBR1|" + r.account_scope + "|" + r.environment + "|";
   UstsS2SnapshotNumber(prefix, r.config_version); UstsS2SnapshotNumber(prefix, r.revision);
   UstsS2SnapshotNumber(prefix, r.generation_floor); UstsS2SnapshotNumber(prefix, r.context_floor);
   UstsS2SnapshotNumber(prefix, r.id_floor); UstsS2SnapshotNumber(prefix, r.checkpoint_floor);
   UstsS2SnapshotNumber(prefix, r.archive_floor);
   UstsS2SnapshotNumber(prefix, StringLen(r.snapshot_text)); prefix += r.snapshot_text;
   UstsS2SnapshotNumber(prefix, StringLen(r.history_text)); prefix += r.history_text;
   UstsS2SnapshotNumber(prefix, StringLen(r.archive_text)); prefix += r.archive_text;
   text = prefix + IntegerToString(UstsS2CheckpointChecksum(prefix)) + "\n";
   if(StringLen(text) > USTS_S2_BACKUP_MANIFEST_MAX) { text = ""; return(false); }
   return(true);
  }
bool UstsS2BackupFramedText(const string text, int &cursor, string &payload)
  {
   payload = ""; long length = 0;
   if(!UstsS2SnapshotReadNumber(text, cursor, 16384, length) || length < 1
      || length > StringLen(text) - cursor - 1) return(false);
   payload = StringSubstr(text, cursor, (int)length); cursor += (int)length;
   return(true);
  }
bool UstsS2DecodeBackupRoot(const string text, UstsS2RecoveryRoot &root)
  {
   UstsS2InitRecoveryRoot(root);
   int n = StringLen(text), cursor = 0;
   if(n < 1 || n > USTS_S2_BACKUP_MANIFEST_MAX || StringGetCharacter(text, n - 1) != 10) return(false);
   UstsS2RecoveryRoot r; UstsS2InitRecoveryRoot(r); r.valid = true;
   string version;
   if(!UstsS2ReadCheckpointToken(text, cursor, version) || version != "TFBR1"
      || !UstsS2ReadCheckpointToken(text, cursor, r.account_scope) || !UstsS2ReadCheckpointToken(text, cursor, r.environment)
      || !UstsS2SnapshotReadNumber(text, cursor, USTS_S2_CHECKPOINT_LONG_MAX, r.config_version)
      || !UstsS2SnapshotReadNumber(text, cursor, USTS_S2_RECOVERY_MAX_COUNTER, r.revision)
      || !UstsS2SnapshotReadNumber(text, cursor, USTS_S2_RECOVERY_MAX_COUNTER, r.generation_floor)
      || !UstsS2SnapshotReadNumber(text, cursor, USTS_S2_RECOVERY_MAX_COUNTER, r.context_floor)
      || !UstsS2SnapshotReadNumber(text, cursor, USTS_S2_RECOVERY_MAX_COUNTER, r.id_floor)
      || !UstsS2SnapshotReadNumber(text, cursor, USTS_S2_RECOVERY_MAX_COUNTER, r.checkpoint_floor)
      || !UstsS2SnapshotReadNumber(text, cursor, USTS_S2_ARCHIVE_SEGMENTS + 1, r.archive_floor)
      || !UstsS2BackupFramedText(text, cursor, r.snapshot_text)
      || !UstsS2BackupFramedText(text, cursor, r.history_text)
      || !UstsS2BackupFramedText(text, cursor, r.archive_text)) return(false);
   long sum = 0;
   if(!UstsS2ReadCheckpointNumber(StringSubstr(text, cursor, n - cursor - 1), 4294967295, sum)
      || sum != UstsS2CheckpointChecksum(StringSubstr(text, 0, cursor)) || !UstsS2RecoveryRootValid(r)) return(false);
   root = r; return(true);
  }
void UstsS2InitBackupSet(UstsS2BackupSet &set)
  {
   set.valid = false; set.count = 0; set.manifest = "";
   for(int i = 0; i < USTS_S2_BACKUP_OBJECTS; i++) { set.keys[i] = ""; set.payloads[i] = ""; }
  }
bool UstsS2BackupAdd(UstsS2BackupSet &set, const string key, const string payload)
  {
   if(set.count < 0 || set.count >= USTS_S2_BACKUP_OBJECTS || !UstsS2CheckpointScopeValid(key)
      || StringLen(payload) < 1 || StringLen(payload) > 16384) return(false);
   for(int i = 0; i < set.count; i++) if(set.keys[i] == key) return(false);
   set.keys[set.count] = key; set.payloads[set.count] = payload; set.count++;
   return(true);
  }
bool UstsS2BuildBackupSet(const UstsS2RecoveryRoot &r, UstsS2BackupSet &set)
  {
   UstsS2InitBackupSet(set);
   if(!UstsS2EncodeBackupRoot(r, set.manifest)) return(false);
   UstsS2AuditHistory h; UstsS2ArchiveCatalogue archive;
   if(!UstsS2DecodeAuditHistory(r.history_text, h) || !UstsS2DecodeArchiveCatalogue(r.archive_text, archive)
      || !UstsS2BackupAdd(set, "snapshot", r.snapshot_text) || !UstsS2BackupAdd(set, "history", r.history_text)) return(false);
   for(int i = 0; i < h.count; i++)
     {
      string event;
      if(!UstsS2EncodeAuditRecord(h.records[i], event)
         || !UstsS2BackupAdd(set, "event_" + IntegerToString(i + 1), event)) return(false);
     }
   for(int j = 0; j <= archive.count; j++)
     {
      UstsS2ArchiveCatalogue prefix = archive; prefix.count = j;
      string catalogue;
      if(!UstsS2EncodeArchiveCatalogue(prefix, catalogue)
         || !UstsS2BackupAdd(set, "catalogue_" + IntegerToString(j + 1), catalogue)) return(false);
     }
   for(int k = 0; k < archive.count; k++)
     {
      string segment;
      if(!UstsS2EncodeArchiveSegment(archive.segments[k], segment)
         || !UstsS2BackupAdd(set, "segment_" + IntegerToString(k + 1), segment)) return(false);
     }
   set.valid = true; return(true);
  }
string UstsS2BackupFileName(const UstsS2RecoveryRoot &r, const string key, const bool partial)
  {
   if(!r.valid || r.pending || !UstsS2CheckpointScopeValid(r.account_scope)
      || (r.environment != "demo" && r.environment != "paper") || r.config_version < 1
      || r.generation_floor < 1 || r.generation_floor > USTS_S2_RECOVERY_MAX_COUNTER
      || !UstsS2CheckpointScopeValid(key)) return("");
   string name = "tickframe_bk_" + r.account_scope + "_" + r.environment + "_"
      + IntegerToString(r.config_version) + "_" + IntegerToString(r.generation_floor) + "_" + key;
   if(partial) return(name + ".part");
   return(name + (key == "manifest" ? ".bkp" : ".obj"));
  }
ENUM_USTS_S2_STORE_RESULT UstsS2BackupRead(const string name, const int maximum, string &text)
  {
   text = "";
   if(name == "" || maximum < 1 || maximum > USTS_S2_BACKUP_MANIFEST_MAX) return(USTS_S2_STORE_INVALID);
   ResetLastError(); int h = FileOpen(name, FILE_READ | FILE_BIN | FILE_ANSI);
   if(h == INVALID_HANDLE) return(USTS_S2_STORE_OPEN_FAILED);
   if(GetLastError() != 0) { UstsS2StoreClose(h); return(USTS_S2_STORE_OPEN_FAILED); }
   ResetLastError(); ulong n = FileSize(h);
   if(GetLastError() != 0 || n < 1 || n > (ulong)maximum)
     { UstsS2StoreClose(h); return(USTS_S2_STORE_READ_FAILED); }
   ResetLastError(); string bytes = FileReadString(h, (int)n);
   bool read_ok = (GetLastError() == 0 && StringLen(bytes) == (int)n);
   bool close_ok = UstsS2StoreClose(h);
   if(!read_ok || !close_ok) return(USTS_S2_STORE_READ_FAILED);
   text = bytes; return(USTS_S2_STORE_READBACK_OK);
  }
bool UstsS2BackupPathFree(const UstsS2RecoveryRoot &r, const string key)
  {
   string part_name = UstsS2BackupFileName(r, key, true), published_name = UstsS2BackupFileName(r, key, false);
   if(part_name == "" || published_name == "") return(false);
   ResetLastError(); bool part_exists = FileIsExist(part_name, 0);
   if(part_exists || GetLastError() != 0) return(false);
   ResetLastError(); bool final_exists = FileIsExist(published_name, 0);
   return(!final_exists && GetLastError() == 0);
  }
bool UstsS2BackupObjectMatches(const UstsS2RecoveryRoot &r, const string key, const string payload)
  {
   string part_name = UstsS2BackupFileName(r, key, true), published_name = UstsS2BackupFileName(r, key, false);
   if(part_name == "" || published_name == "") return(false);
   ResetLastError(); bool partial = FileIsExist(part_name, 0);
   if(partial || GetLastError() != 0) return(false);
   string data;
   int maximum = (key == "manifest" ? USTS_S2_BACKUP_MANIFEST_MAX : 16384);
   return(UstsS2BackupRead(published_name, maximum, data) == USTS_S2_STORE_READBACK_OK && data == payload);
  }
bool UstsS2VerifyBackupPayloads(const UstsS2RecoveryRoot &r)
  {
   UstsS2BackupSet set;
   if(!UstsS2BuildBackupSet(r, set)) return(false);
   for(int i = 0; i < set.count; i++)
      if(!UstsS2BackupObjectMatches(r, set.keys[i], set.payloads[i])) return(false);
   return(true);
  }
bool UstsS2VerifyBackupExport(const UstsS2RecoveryRoot &expected)
  {
   string manifest;
   if(!UstsS2EncodeBackupRoot(expected, manifest) || !UstsS2BackupObjectMatches(expected, "manifest", manifest)) return(false);
   // Exact manifest equality is against independently supplied expected root, not
   // against a root read out of the backup itself. Every original event is copied.
   return(UstsS2VerifyBackupPayloads(expected));
  }
ENUM_USTS_S2_STORE_RESULT UstsS2WriteBackupPayload(const UstsS2RecoveryRoot &r, const string key, const string payload)
  {
   int maximum = (key == "manifest" ? USTS_S2_BACKUP_MANIFEST_MAX : 16384);
   if(StringLen(payload) < 1 || StringLen(payload) > maximum) return(USTS_S2_STORE_RECORD_REFUSED);
   if(!UstsS2BackupPathFree(r, key)) return(USTS_S2_STORE_PATH_OCCUPIED);
   string part_name = UstsS2BackupFileName(r, key, true), published_name = UstsS2BackupFileName(r, key, false);
   ResetLastError(); int h = FileOpen(part_name, FILE_WRITE | FILE_BIN | FILE_ANSI);
   if(h == INVALID_HANDLE) return(USTS_S2_STORE_OPEN_FAILED);
   if(GetLastError() != 0) { UstsS2StoreClose(h); return(USTS_S2_STORE_OPEN_FAILED); }
   ResetLastError(); long n = (long)FileWriteString(h, payload, StringLen(payload));
   bool write_ok = (GetLastError() == 0 && n == StringLen(payload));
   ResetLastError(); FileFlush(h); bool flush_ok = (GetLastError() == 0);
   bool close_ok = UstsS2StoreClose(h);
   if(!write_ok || !flush_ok || !close_ok) return(USTS_S2_STORE_WRITE_FAILED);
   string closed_bytes;
   ENUM_USTS_S2_STORE_RESULT readback = UstsS2BackupRead(part_name, maximum, closed_bytes);
   if(readback != USTS_S2_STORE_READBACK_OK) return(readback);
   if(closed_bytes != payload) return(USTS_S2_STORE_CONTENT_FAILED);
   ResetLastError(); bool published = FileMove(part_name, 0, published_name, 0);
   if(!published || GetLastError() != 0) return(USTS_S2_STORE_PUBLISH_FAILED);
   readback = UstsS2BackupRead(published_name, maximum, closed_bytes);
   if(readback != USTS_S2_STORE_READBACK_OK) return(readback);
   if(closed_bytes != payload) return(USTS_S2_STORE_CONTENT_FAILED);
   return(USTS_S2_STORE_READBACK_OK);
  }
ENUM_USTS_S2_STORE_RESULT UstsS2WriteBackupExport(const UstsS2RecoveryRoot &r)
  {
   UstsS2BackupSet set;
   if(!UstsS2BuildBackupSet(r, set)) return(USTS_S2_STORE_RECORD_REFUSED);
   // No adoption or completion of pre-existing payloads, even exact bytes.
   if(!UstsS2BackupPathFree(r, "manifest")) return(USTS_S2_STORE_PATH_OCCUPIED);
   for(int i = 0; i < set.count; i++)
      if(!UstsS2BackupPathFree(r, set.keys[i])) return(USTS_S2_STORE_PATH_OCCUPIED);
   for(int i = 0; i < set.count; i++)
     {
      ENUM_USTS_S2_STORE_RESULT wrote = UstsS2WriteBackupPayload(r, set.keys[i], set.payloads[i]);
      if(wrote != USTS_S2_STORE_READBACK_OK) return(wrote);
     }
   if(!UstsS2VerifyBackupPayloads(r)) return(USTS_S2_STORE_CONTENT_FAILED);
   // Completion marker LAST. Its presence alone never proves a complete export.
   ENUM_USTS_S2_STORE_RESULT marker = UstsS2WriteBackupPayload(r, "manifest", set.manifest);
   if(marker != USTS_S2_STORE_READBACK_OK) return(marker);
   if(!UstsS2VerifyBackupExport(r)) return(USTS_S2_STORE_CONTENT_FAILED);
   return(USTS_S2_STORE_READBACK_OK);
  }
#endif // USTS_S2_BACKUP_EXPORT_MQH
