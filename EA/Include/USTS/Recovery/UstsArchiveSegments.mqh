#ifndef USTS_S2_ARCHIVE_SEGMENTS_MQH
#define USTS_S2_ARCHIVE_SEGMENTS_MQH
#include <USTS\Recovery\UstsAuditHistory.mqh>
#define USTS_S2_ARCHIVE_SEGMENT_ROWS 16
#define USTS_S2_ARCHIVE_SEGMENTS 4
#define USTS_S2_ARCHIVE_TEXT_MAX 16384

// Source-only immutable materialisation of the EXISTING 64-event prefix.
// No rollover, eviction, deletion, restore, key custody or authentication here.
// Adler links detect local corruption only; independent exact root bytes remain
// mandatory. No EA/runtime invokes these adapters. All names are scoped aliases.
struct UstsS2ArchiveSegment
  {
   bool valid;
   string account_scope;
   string environment;
   long config_version;
   int ordinal;
   long previous_checksum;
   UstsS2AuditRecord records[USTS_S2_ARCHIVE_SEGMENT_ROWS];
  };
struct UstsS2ArchiveCatalogue
  {
   bool valid;
   string account_scope;
   string environment;
   long config_version;
   int count;
   UstsS2ArchiveSegment segments[USTS_S2_ARCHIVE_SEGMENTS];
  };
void UstsS2InitArchiveSegment(UstsS2ArchiveSegment &s)
  {
   s.valid = false; s.account_scope = ""; s.environment = ""; s.config_version = 0;
   s.ordinal = 0; s.previous_checksum = 0;
   UstsS2AuditHistory empty; UstsS2InitAuditHistory(empty);
   for(int i = 0; i < USTS_S2_ARCHIVE_SEGMENT_ROWS; i++) s.records[i] = empty.records[i];
  }
void UstsS2InitArchiveCatalogue(UstsS2ArchiveCatalogue &c)
  {
   c.valid = false; c.account_scope = ""; c.environment = ""; c.config_version = 0; c.count = 0;
   for(int i = 0; i < USTS_S2_ARCHIVE_SEGMENTS; i++) UstsS2InitArchiveSegment(c.segments[i]);
  }
bool UstsS2ArchiveSegmentValid(const UstsS2ArchiveSegment &s)
  {
   if(!s.valid || !UstsS2CheckpointScopeValid(s.account_scope) || (s.environment != "demo" && s.environment != "paper")
      || s.config_version < 1 || s.ordinal < 1 || s.ordinal > USTS_S2_ARCHIVE_SEGMENTS
      || s.previous_checksum < 0 || s.previous_checksum > 4294967295
      || (s.ordinal == 1 && s.previous_checksum != 0)) return(false);
   long context = 0, observed = 0;
   for(int i = 0; i < USTS_S2_ARCHIVE_SEGMENT_ROWS; i++)
     {
      UstsS2AuditRecord r = s.records[i];
      if(!UstsS2AuditRecordValid(r) || r.account_scope != s.account_scope || r.environment != s.environment
         || r.config_version != s.config_version || r.event.sequence != (s.ordinal - 1) * USTS_S2_ARCHIVE_SEGMENT_ROWS + i + 1
         || r.context < context || r.event.observed_msc < observed) return(false);
      context = r.context; observed = r.event.observed_msc;
     }
   return(true);
  }
bool UstsS2EncodeArchiveSegment(const UstsS2ArchiveSegment &s, string &text)
  {
   text = "";
   if(!UstsS2ArchiveSegmentValid(s)) return(false);
   string prefix = "TFAS1|" + s.account_scope + "|" + s.environment + "|";
   UstsS2SnapshotNumber(prefix, s.config_version); UstsS2SnapshotNumber(prefix, s.ordinal);
   UstsS2SnapshotNumber(prefix, s.previous_checksum);
   for(int i = 0; i < USTS_S2_ARCHIVE_SEGMENT_ROWS; i++)
     {
      UstsS2AuditRecord r = s.records[i];
      UstsS2SnapshotNumber(prefix, r.context); UstsS2SnapshotNumber(prefix, r.event.sequence);
      UstsS2SnapshotNumber(prefix, r.event.observed_msc); UstsS2SnapshotNumber(prefix, r.event.kind);
      UstsS2SnapshotNumber(prefix, r.event.reason_code); UstsS2SnapshotNumber(prefix, r.event.instrument_index + 1);
     }
   text = prefix + IntegerToString(UstsS2CheckpointChecksum(prefix)) + "\n";
   if(StringLen(text) > USTS_S2_ARCHIVE_TEXT_MAX) { text = ""; return(false); }
   return(true);
  }
bool UstsS2DecodeArchiveSegment(const string text, UstsS2ArchiveSegment &segment)
  {
   UstsS2InitArchiveSegment(segment);
   int n = StringLen(text), cursor = 0;
   if(n < 1 || n > USTS_S2_ARCHIVE_TEXT_MAX || StringGetCharacter(text, n - 1) != 10) return(false);
   UstsS2ArchiveSegment s; UstsS2InitArchiveSegment(s); s.valid = true;
   string version; long ordinal = 0;
   if(!UstsS2ReadCheckpointToken(text, cursor, version) || version != "TFAS1"
      || !UstsS2ReadCheckpointToken(text, cursor, s.account_scope) || !UstsS2ReadCheckpointToken(text, cursor, s.environment)
      || !UstsS2SnapshotReadNumber(text, cursor, USTS_S2_CHECKPOINT_LONG_MAX, s.config_version)
      || !UstsS2SnapshotReadNumber(text, cursor, USTS_S2_ARCHIVE_SEGMENTS, ordinal)
      || !UstsS2SnapshotReadNumber(text, cursor, 4294967295, s.previous_checksum)) return(false);
   s.ordinal = (int)ordinal;
   for(int i = 0; i < USTS_S2_ARCHIVE_SEGMENT_ROWS; i++)
     {
      long row[6];
      for(int j = 0; j < 6; j++)
         if(!UstsS2SnapshotReadNumber(text, cursor, USTS_S2_CHECKPOINT_LONG_MAX, row[j])) return(false);
      if(row[3] > USTS_S2_EVENT_AUDIT_FAULT || row[4] > 2147483647 || row[5] > 10) return(false);
      UstsS2AuditRecord r; r.valid = true; r.account_scope = s.account_scope; r.environment = s.environment;
      r.config_version = s.config_version; r.context = row[0]; r.event.sequence = row[1]; r.event.observed_msc = row[2];
      r.event.kind = (int)row[3]; r.event.reason_code = (int)row[4]; r.event.instrument_index = (int)row[5] - 1;
      s.records[i] = r;
     }
   long checksum = 0;
   if(!UstsS2ReadCheckpointNumber(StringSubstr(text, cursor, n - cursor - 1), 4294967295, checksum)
      || checksum != UstsS2CheckpointChecksum(StringSubstr(text, 0, cursor)) || !UstsS2ArchiveSegmentValid(s)) return(false);
   segment = s; return(true);
  }
bool UstsS2ArchiveCatalogueValid(const UstsS2ArchiveCatalogue &c)
  {
   if(!c.valid || !UstsS2CheckpointScopeValid(c.account_scope) || (c.environment != "demo" && c.environment != "paper")
      || c.config_version < 1 || c.count < 0 || c.count > USTS_S2_ARCHIVE_SEGMENTS) return(false);
   string previous = ""; long context = 0, observed = 0;
   for(int i = 0; i < c.count; i++)
     {
      UstsS2ArchiveSegment s = c.segments[i];
      if(!UstsS2ArchiveSegmentValid(s) || s.ordinal != i + 1 || s.account_scope != c.account_scope
         || s.environment != c.environment || s.config_version != c.config_version
         || s.previous_checksum != (i == 0 ? 0 : UstsS2CheckpointChecksum(previous))
         || s.records[0].context < context || s.records[0].event.observed_msc < observed
         || !UstsS2EncodeArchiveSegment(s, previous)) return(false);
      context = s.records[USTS_S2_ARCHIVE_SEGMENT_ROWS - 1].context;
      observed = s.records[USTS_S2_ARCHIVE_SEGMENT_ROWS - 1].event.observed_msc;
     }
   return(true);
  }
bool UstsS2EncodeArchiveCatalogue(const UstsS2ArchiveCatalogue &c, string &text)
  {
   text = "";
   if(!UstsS2ArchiveCatalogueValid(c)) return(false);
   string prefix = "TFAC1|" + c.account_scope + "|" + c.environment + "|";
   UstsS2SnapshotNumber(prefix, c.config_version); UstsS2SnapshotNumber(prefix, c.count);
   for(int i = 0; i < c.count; i++)
     {
      string segment;
      if(!UstsS2EncodeArchiveSegment(c.segments[i], segment)) return(false);
      UstsS2SnapshotNumber(prefix, StringLen(segment)); prefix += segment;
     }
   text = prefix + IntegerToString(UstsS2CheckpointChecksum(prefix)) + "\n";
   if(StringLen(text) > USTS_S2_ARCHIVE_TEXT_MAX) { text = ""; return(false); }
   return(true);
  }
bool UstsS2DecodeArchiveCatalogue(const string text, UstsS2ArchiveCatalogue &catalogue)
  {
   UstsS2InitArchiveCatalogue(catalogue);
   int n = StringLen(text), cursor = 0;
   if(n < 1 || n > USTS_S2_ARCHIVE_TEXT_MAX || StringGetCharacter(text, n - 1) != 10) return(false);
   UstsS2ArchiveCatalogue c; UstsS2InitArchiveCatalogue(c); c.valid = true;
   string version; long count = 0;
   if(!UstsS2ReadCheckpointToken(text, cursor, version) || version != "TFAC1"
      || !UstsS2ReadCheckpointToken(text, cursor, c.account_scope) || !UstsS2ReadCheckpointToken(text, cursor, c.environment)
      || !UstsS2SnapshotReadNumber(text, cursor, USTS_S2_CHECKPOINT_LONG_MAX, c.config_version)
      || !UstsS2SnapshotReadNumber(text, cursor, USTS_S2_ARCHIVE_SEGMENTS, count)) return(false);
   c.count = (int)count;
   for(int i = 0; i < c.count; i++)
     {
      long length = 0;
      if(!UstsS2SnapshotReadNumber(text, cursor, USTS_S2_ARCHIVE_TEXT_MAX, length) || length < 1
         || length > n - cursor - 1 || !UstsS2DecodeArchiveSegment(StringSubstr(text, cursor, (int)length), c.segments[i])) return(false);
      cursor += (int)length;
     }
   long checksum = 0;
   if(!UstsS2ReadCheckpointNumber(StringSubstr(text, cursor, n - cursor - 1), 4294967295, checksum)
      || checksum != UstsS2CheckpointChecksum(StringSubstr(text, 0, cursor)) || !UstsS2ArchiveCatalogueValid(c)) return(false);
   catalogue = c; return(true);
  }
bool UstsS2ArchiveExtends(const UstsS2ArchiveCatalogue &previous, const UstsS2ArchiveCatalogue &next)
  {
   if(!UstsS2ArchiveCatalogueValid(previous) || !UstsS2ArchiveCatalogueValid(next) || next.count != previous.count + 1
      || previous.account_scope != next.account_scope || previous.environment != next.environment
      || previous.config_version != next.config_version) return(false);
   for(int i = 0; i < previous.count; i++)
     {
      string a, b;
      if(!UstsS2EncodeArchiveSegment(previous.segments[i], a) || !UstsS2EncodeArchiveSegment(next.segments[i], b) || a != b) return(false);
     }
   return(true);
  }
bool UstsS2ArchiveMatchesHistory(const UstsS2ArchiveCatalogue &c, const UstsS2AuditHistory &h)
  {
   if(!UstsS2ArchiveCatalogueValid(c) || !UstsS2AuditHistoryValid(h) || c.account_scope != h.account_scope
      || c.environment != h.environment || c.config_version != h.config_version
      || c.count * USTS_S2_ARCHIVE_SEGMENT_ROWS > h.count) return(false);
   for(int i = 0; i < c.count; i++)
      for(int j = 0; j < USTS_S2_ARCHIVE_SEGMENT_ROWS; j++)
         if(!UstsS2SameAuditRecord(c.segments[i].records[j], h.records[i * USTS_S2_ARCHIVE_SEGMENT_ROWS + j])) return(false);
   return(true);
  }
string UstsS2ArchiveFileName(const UstsS2ArchiveCatalogue &c, const int index, const bool partial)
  {
   if(!UstsS2ArchiveCatalogueValid(c) || index < -1 || index >= c.count) return("");
   string name = (index < 0 ? "tickframe_ac_" : "tickframe_as_") + c.account_scope + "_" + c.environment + "_"
      + IntegerToString(c.config_version) + "_" + IntegerToString(index < 0 ? c.count + 1 : index + 1);
   if(partial) return(name + ".part");
   return(name + (index < 0 ? ".cat" : ".seg"));
  }
bool UstsS2VerifyArchiveFiles(const UstsS2ArchiveCatalogue &c)
  {
   string expected;
   if(!UstsS2EncodeArchiveCatalogue(c, expected)) return(false);
   for(int i = -1; i < c.count; i++)
     {
      if(i >= 0 && !UstsS2EncodeArchiveSegment(c.segments[i], expected)) return(false);
      string actual;
      if(FileIsExist(UstsS2ArchiveFileName(c, i, true), 0)
         || UstsS2ReadSnapshotText(UstsS2ArchiveFileName(c, i, false), actual) != USTS_S2_STORE_READBACK_OK
         || actual != expected) return(false);
     }
   // Every earlier catalogue is derivable from the independently retained exact
   // segment prefix and remains immutable/required, including explicit genesis.
   for(int j = 0; j < c.count; j++)
     {
      UstsS2ArchiveCatalogue prefix = c; prefix.count = j;
      string prefix_text, actual;
      if(!UstsS2EncodeArchiveCatalogue(prefix, prefix_text)
         || FileIsExist(UstsS2ArchiveFileName(prefix, -1, true), 0)
         || UstsS2ReadSnapshotText(UstsS2ArchiveFileName(prefix, -1, false), actual) != USTS_S2_STORE_READBACK_OK
         || actual != prefix_text) return(false);
     }
   return(true);
  }
ENUM_USTS_S2_STORE_RESULT UstsS2WriteArchiveObject(const UstsS2ArchiveCatalogue &c, const int index)
  {
   string text;
   if(!UstsS2ArchiveCatalogueValid(c) || index < -1 || index >= c.count) return(USTS_S2_STORE_RECORD_REFUSED);
   if(index < 0) { if(!UstsS2EncodeArchiveCatalogue(c, text)) return(USTS_S2_STORE_RECORD_REFUSED); }
   else if(!UstsS2EncodeArchiveSegment(c.segments[index], text)) return(USTS_S2_STORE_RECORD_REFUSED);
   string partial = UstsS2ArchiveFileName(c, index, true), final_name = UstsS2ArchiveFileName(c, index, false);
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
   return(USTS_S2_STORE_READBACK_OK);
  }
ENUM_USTS_S2_STORE_RESULT UstsS2SaveArchiveCatalogue(const UstsS2ArchiveCatalogue &c,
                             const UstsS2ArchiveCatalogue &previous, const long floor, long &verified)
  {
   verified = 0;
   if(!UstsS2ArchiveCatalogueValid(c) || floor < 0 || c.count + 1 <= floor) return(USTS_S2_STORE_RECORD_REFUSED);
   if(previous.valid)
     {
      if(!UstsS2ArchiveExtends(previous, c) || floor != previous.count + 1 || !UstsS2VerifyArchiveFiles(previous))
         return(USTS_S2_STORE_RECORD_REFUSED);
      ENUM_USTS_S2_STORE_RESULT segment = UstsS2WriteArchiveObject(c, c.count - 1);
      if(segment != USTS_S2_STORE_READBACK_OK) return(segment);
     }
   else if(c.count != 0 || floor != 0) return(USTS_S2_STORE_RECORD_REFUSED);
   ENUM_USTS_S2_STORE_RESULT result = UstsS2WriteArchiveObject(c, -1);
   if(result != USTS_S2_STORE_READBACK_OK) return(result);
   if(!UstsS2VerifyArchiveFiles(c)) return(USTS_S2_STORE_CONTENT_FAILED);
   verified = c.count + 1; return(USTS_S2_STORE_READBACK_OK);
  }
#endif // USTS_S2_ARCHIVE_SEGMENTS_MQH
