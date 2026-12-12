#ifndef USTS_S2_CHECKPOINT_STORE_MQH
#define USTS_S2_CHECKPOINT_STORE_MQH
#include <USTS\Recovery\UstsCheckpointCodec.mqh>

// Native local-file adapter SOURCE, not wired into any EA. Single writer only.
// Uses the terminal-local MQL5/Files namespace, never FILE_COMMON or a caller
// path. No account, quote, network, clock, timer, trading or position APIs.
// Save publishes a new immutable generation via .part -> .cp WITHOUT overwrite.
// Old generations and ambiguous partial files are NEVER deleted automatically.
// READBACK_OK means API-level write/flush/close/reopen/readback verified, NOT
// power-loss durability, authenticated provenance or restored trading authority.
// The caller must provide a trusted generation floor and lifecycle ownership.

enum ENUM_USTS_S2_STORE_RESULT
  {
   USTS_S2_STORE_READBACK_OK = 0,
   USTS_S2_STORE_INVALID,
   USTS_S2_STORE_RECORD_REFUSED,
   USTS_S2_STORE_PATH_OCCUPIED,
   USTS_S2_STORE_OPEN_FAILED,
   USTS_S2_STORE_WRITE_FAILED,
   USTS_S2_STORE_READ_FAILED,
   USTS_S2_STORE_CONTENT_FAILED,
   USTS_S2_STORE_PUBLISH_FAILED
  };

bool UstsS2StoreScopeValid(const UstsS2RecoveryState &known)
  {
   return(UstsS2CheckpointScopeValid(known.account_scope)
          && (known.environment == "demo" || known.environment == "paper")
          && known.context >= 1 && known.context <= USTS_S2_RECOVERY_MAX_COUNTER
          && known.minimum_generation >= 0
          && known.minimum_generation <= USTS_S2_RECOVERY_MAX_COUNTER);
  }

string UstsS2StoreName(const UstsS2RecoveryState &known, const long generation,
                       const bool partial)
  {
   if(!UstsS2StoreScopeValid(known) || generation < 1
      || generation > USTS_S2_RECOVERY_MAX_COUNTER) return("");
   string name = "tickframe_cp_" + known.account_scope + "_" + known.environment
      + "_" + IntegerToString(generation);
   if(partial) return(name + ".part");
   return(name + ".cp");
  }

bool UstsS2StoreRecordFits(const UstsS2RecoveryState &known, const UstsS2Checkpoint &c)
  {
   if(!UstsS2StoreScopeValid(known) || !UstsS2CheckpointShapeValid(c)) return(false);
   // Reuse the existing semantic conflict checks on a PRIVATE copy only.
   // true bypasses that copy's caller-assertion gate for validation; it is NOT
   // exported as integrity evidence and does not change the actual runtime.
   UstsS2RecoveryState trial = known;
   return(UstsS2RestoreCheckpoint(trial, c, true) == USTS_S2_RECOVERY_OK);
  }

bool UstsS2StoreClose(const int handle)
  {
   ResetLastError();
   FileClose(handle);
   return(GetLastError() == 0);
  }

ENUM_USTS_S2_STORE_RESULT UstsS2StoreReadText(const string name, string &text)
  {
   // Internal helper: callers use Save/Load with derived, validated names.
   text = "";
   ResetLastError();
   int handle = FileOpen(name, FILE_READ | FILE_BIN | FILE_ANSI);
   if(handle == INVALID_HANDLE) return(USTS_S2_STORE_OPEN_FAILED);
   if(GetLastError() != 0)
     {
      UstsS2StoreClose(handle);
      return(USTS_S2_STORE_OPEN_FAILED);
     }
   ResetLastError();
   ulong size = FileSize(handle);
   bool size_ok = (GetLastError() == 0 && size > 0 && size <= USTS_S2_CHECKPOINT_TEXT_MAX);
   if(!size_ok)
     {
      UstsS2StoreClose(handle);
      return(USTS_S2_STORE_READ_FAILED);
     }
   ResetLastError();
   string candidate = FileReadString(handle, (int)size);
   bool read_ok = (GetLastError() == 0 && StringLen(candidate) == (int)size);
   bool closed = UstsS2StoreClose(handle);
   if(!read_ok || !closed) return(USTS_S2_STORE_READ_FAILED);
   text = candidate;
   return(USTS_S2_STORE_READBACK_OK);
  }

ENUM_USTS_S2_STORE_RESULT UstsS2SaveCheckpoint(const UstsS2RecoveryState &known,
                                const UstsS2Checkpoint &c, long &verified_generation)
  {
   verified_generation = 0;
   if(!UstsS2StoreScopeValid(known)) return(USTS_S2_STORE_INVALID);
   if(c.generation <= known.minimum_generation || !UstsS2StoreRecordFits(known, c))
      return(USTS_S2_STORE_RECORD_REFUSED);
   string text;
   if(!UstsS2EncodeCheckpoint(c, text)) return(USTS_S2_STORE_RECORD_REFUSED);
   string partial = UstsS2StoreName(known, c.generation, true);
   string final_name = UstsS2StoreName(known, c.generation, false);
   // Single-writer prerequisite: this existence check is NOT an OS lock.
   // Final publication separately refuses replacement even if this check races.
   if(FileIsExist(partial, 0) || FileIsExist(final_name, 0))
      return(USTS_S2_STORE_PATH_OCCUPIED);
   ResetLastError();
   int handle = FileOpen(partial, FILE_WRITE | FILE_BIN | FILE_ANSI);
   if(handle == INVALID_HANDLE) return(USTS_S2_STORE_OPEN_FAILED);
   if(GetLastError() != 0)
     {
      UstsS2StoreClose(handle);
      return(USTS_S2_STORE_OPEN_FAILED);
     }
   ResetLastError();
   long written = (long)FileWriteString(handle, text, StringLen(text));
   bool wrote = (GetLastError() == 0 && written == StringLen(text));
   ResetLastError();
   FileFlush(handle);
   bool flushed = (GetLastError() == 0);
   bool closed = UstsS2StoreClose(handle);
   if(!wrote || !flushed || !closed) return(USTS_S2_STORE_WRITE_FAILED);
   string readback;
   ENUM_USTS_S2_STORE_RESULT result = UstsS2StoreReadText(partial, readback);
   if(result != USTS_S2_STORE_READBACK_OK) return(result);
   if(readback != text) return(USTS_S2_STORE_CONTENT_FAILED);
   ResetLastError();
   bool moved = FileMove(partial, 0, final_name, 0);
   if(!moved || GetLastError() != 0) return(USTS_S2_STORE_PUBLISH_FAILED);
   result = UstsS2StoreReadText(final_name, readback);
   if(result != USTS_S2_STORE_READBACK_OK) return(result);
   if(readback != text) return(USTS_S2_STORE_CONTENT_FAILED);
   verified_generation = c.generation;
   return(USTS_S2_STORE_READBACK_OK);
  }

ENUM_USTS_S2_STORE_RESULT UstsS2LoadCheckpoint(const UstsS2RecoveryState &known,
                           const long generation, UstsS2Checkpoint &c)
  {
   UstsS2InitCheckpoint(c);
   if(!UstsS2StoreScopeValid(known) || generation < 1
      || generation > USTS_S2_RECOVERY_MAX_COUNTER) return(USTS_S2_STORE_INVALID);
   if(generation < known.minimum_generation) return(USTS_S2_STORE_RECORD_REFUSED);
   string partial = UstsS2StoreName(known, generation, true);
   string final_name = UstsS2StoreName(known, generation, false);
   // Never guess "latest", use a .part file, or silently fall back to older data.
   if(FileIsExist(partial, 0)) return(USTS_S2_STORE_PATH_OCCUPIED);
   string text;
   ENUM_USTS_S2_STORE_RESULT result = UstsS2StoreReadText(final_name, text);
   if(result != USTS_S2_STORE_READBACK_OK) return(result);
   UstsS2Checkpoint candidate;
   if(!UstsS2DecodeCheckpoint(text, candidate) || candidate.generation != generation
      || !UstsS2StoreRecordFits(known, candidate)) return(USTS_S2_STORE_CONTENT_FAILED);
   c = candidate;
   return(USTS_S2_STORE_READBACK_OK);
  }

#endif // USTS_S2_CHECKPOINT_STORE_MQH
