#ifndef USTS_S2_LIFECYCLE_SNAPSHOT_STORE_MQH
#define USTS_S2_LIFECYCLE_SNAPSHOT_STORE_MQH
#include <USTS\Recovery\UstsLifecycleSnapshot.mqh>
#include <USTS\Recovery\UstsCheckpointStore.mqh>

// Native file adapter SOURCE only, not attached or invoked by any EA here.
// Reuses existing close/error handling. Separate namespace and size bound.
// One writer, externally trusted floor/provenance required. Readback success
// is not a power-loss guarantee, authentication or restored runtime authority.
string UstsS2SnapshotFileName(const UstsS2LifecycleSnapshot &snapshot, const bool partial)
  {
   if(!snapshot.valid || snapshot.generation < 1 || snapshot.generation > USTS_S2_RECOVERY_MAX_COUNTER
      || !UstsS2SnapshotStateValid(snapshot.state)) return("");
   string prefix = "tickframe_ls_" + snapshot.state.recovery.account_scope + "_"
      + snapshot.state.recovery.environment + "_" + IntegerToString(snapshot.generation);
   if(partial) return(prefix + ".part");
   return(prefix + ".ls");
  }
ENUM_USTS_S2_STORE_RESULT UstsS2ReadSnapshotText(const string name, string &text)
  {
   text = ""; ResetLastError();
   int handle = FileOpen(name, FILE_READ | FILE_BIN | FILE_ANSI);
   if(handle == INVALID_HANDLE) return(USTS_S2_STORE_OPEN_FAILED);
   if(GetLastError() != 0) { UstsS2StoreClose(handle); return(USTS_S2_STORE_OPEN_FAILED); }
   ResetLastError(); ulong size = FileSize(handle);
   if(GetLastError() != 0 || size < 1 || size > USTS_S2_SNAPSHOT_TEXT_MAX)
     { UstsS2StoreClose(handle); return(USTS_S2_STORE_READ_FAILED); }
   ResetLastError(); string readback = FileReadString(handle, (int)size);
   bool read_ok = (GetLastError() == 0 && StringLen(readback) == (int)size);
   bool closed = UstsS2StoreClose(handle);
   if(!read_ok || !closed) return(USTS_S2_STORE_READ_FAILED);
   text = readback; return(USTS_S2_STORE_READBACK_OK);
  }
ENUM_USTS_S2_STORE_RESULT UstsS2SaveLifecycleSnapshot(const UstsS2LifecycleSnapshot &snapshot,
              const UstsS2LifecycleSnapshot &previous, const long trusted_floor, long &verified_generation)
  {
   verified_generation = 0;
   if(trusted_floor < 0 || snapshot.generation <= trusted_floor || !UstsS2SnapshotSupersedes(previous, snapshot))
      return(USTS_S2_STORE_RECORD_REFUSED);
   string text;
   if(!UstsS2EncodeLifecycleSnapshot(snapshot, text)) return(USTS_S2_STORE_RECORD_REFUSED);
   string partial = UstsS2SnapshotFileName(snapshot, true), final_name = UstsS2SnapshotFileName(snapshot, false);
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
   verified_generation = snapshot.generation; return(USTS_S2_STORE_READBACK_OK);
  }
ENUM_USTS_S2_STORE_RESULT UstsS2LoadLifecycleSnapshot(const string scope, const string environment,
               const long config_version, const long generation, const long trusted_floor,
               UstsS2LifecycleSnapshot &snapshot)
  {
   snapshot.valid = false;
   if(!UstsS2CheckpointScopeValid(scope) || (environment != "demo" && environment != "paper")
      || config_version < 1 || generation < 1 || generation > USTS_S2_RECOVERY_MAX_COUNTER
      || trusted_floor < 0 || generation < trusted_floor) return(USTS_S2_STORE_INVALID);
   string prefix = "tickframe_ls_" + scope + "_" + environment + "_" + IntegerToString(generation);
   if(FileIsExist(prefix + ".part", 0)) return(USTS_S2_STORE_PATH_OCCUPIED);
   string text;
   ENUM_USTS_S2_STORE_RESULT result = UstsS2ReadSnapshotText(prefix + ".ls", text);
   if(result != USTS_S2_STORE_READBACK_OK) return(result);
   UstsS2LifecycleSnapshot candidate;
   if(!UstsS2DecodeLifecycleSnapshot(text, candidate) || candidate.generation != generation
      || candidate.state.recovery.account_scope != scope || candidate.state.recovery.environment != environment
      || candidate.state.intents.config_version != config_version) return(USTS_S2_STORE_CONTENT_FAILED);
   snapshot = candidate; return(USTS_S2_STORE_READBACK_OK);
  }
#endif // USTS_S2_LIFECYCLE_SNAPSHOT_STORE_MQH
