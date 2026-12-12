#ifndef USTS_S2_CHECKPOINT_CODEC_MQH
#define USTS_S2_CHECKPOINT_CODEC_MQH

#define USTS_S2_CHECKPOINT_TEXT_MAX 256
#define USTS_S2_CHECKPOINT_SCOPE_MAX 64
#define USTS_S2_CHECKPOINT_LONG_MAX 9223372036854775807
#include <USTS\Recovery\UstsRecoveryState.mqh>

// S2-04 continuation: bounded canonical ASCII checkpoint codec, memory only.
// Wire: TFCP1|scope|demo-or-paper|generation|day|start|peak|target|drawdown|adler32\n
// Scope: 1..64 ASCII letters, digits, underscore or hyphen; local alias ONLY.
// Numbers: canonical unsigned decimal (no signs/whitespace/leading zeroes).
// Adler-32 detects accidental corruption, NOT malicious tampering/authenticity.
// Decoder success NEVER suffices to assert the recovery adapter's integrity flag:
// filesystem identity, provenance, generation floor and write durability remain
// separate trust requirements. No context, live authorisation or proof is encoded.
// No disk, terminal, network, clock or order calls. Cannot make the EA runnable.

bool UstsS2CheckpointScopeValid(const string scope)
  {
   int n = StringLen(scope);
   if(n < 1 || n > USTS_S2_CHECKPOINT_SCOPE_MAX) return(false);
   for(int i = 0; i < n; i++)
     {
      int ch = StringGetCharacter(scope, i);
      if(!((ch >= 65 && ch <= 90) || (ch >= 97 && ch <= 122)
           || (ch >= 48 && ch <= 57) || ch == 95 || ch == 45)) return(false);
     }
   return(true);
  }

bool UstsS2CheckpointShapeValid(const UstsS2Checkpoint &c)
  {
   return(c.version == USTS_S2_CHECKPOINT_VERSION
          && UstsS2CheckpointScopeValid(c.account_scope)
          && (c.environment == "demo" || c.environment == "paper")
          && c.generation >= 1 && c.generation <= USTS_S2_RECOVERY_MAX_COUNTER
          && c.server_day >= 1 && c.day_start_cents >= 1
          && c.peak_cents >= c.day_start_cents);
  }

long UstsS2CheckpointChecksum(const string text)
  {
   long a = 1;
   long b = 0;
   for(int i = 0; i < StringLen(text); i++)
     {
      a = (a + StringGetCharacter(text, i)) % 65521;
      b = (b + a) % 65521;
     }
   return(b * 65536 + a);
  }

bool UstsS2ReadCheckpointNumber(const string text, const long maximum, long &value)
  {
   value = 0;
   int n = StringLen(text);
   if(n < 1 || n > 19 || maximum < 0) return(false);
   if(n > 1 && StringGetCharacter(text, 0) == 48) return(false);
   long parsed = 0;
   for(int i = 0; i < n; i++)
     {
      int digit = StringGetCharacter(text, i) - 48;
      if(digit < 0 || digit > 9) return(false);
      if(digit > maximum || parsed > (maximum - digit) / 10) return(false);
      parsed = parsed * 10 + digit;
     }
   value = parsed;
   return(true);
  }

bool UstsS2ReadCheckpointToken(const string text, int &cursor, string &token)
  {
   token = "";
   if(cursor < 0 || cursor >= StringLen(text)) return(false);
   int start = cursor;
   while(cursor < StringLen(text))
     {
      int ch = StringGetCharacter(text, cursor);
      if(ch == 124)
        {
         token = StringSubstr(text, start, cursor - start);
         cursor++;
         return(true);
        }
      if(ch < 32 || ch > 126) return(false);
      cursor++;
     }
   return(false);
  }

bool UstsS2EncodeCheckpoint(const UstsS2Checkpoint &c, string &text)
  {
   text = "";
   if(!UstsS2CheckpointShapeValid(c)) return(false);
   string prefix = "TFCP1|" + c.account_scope + "|" + c.environment + "|"
      + IntegerToString(c.generation) + "|" + IntegerToString(c.server_day) + "|"
      + IntegerToString(c.day_start_cents) + "|" + IntegerToString(c.peak_cents) + "|"
      + (c.target_latched ? "1" : "0") + "|" + (c.drawdown_latched ? "1" : "0") + "|";
   text = prefix + IntegerToString(UstsS2CheckpointChecksum(prefix)) + "\n";
   return(true);
  }

bool UstsS2DecodeCheckpoint(const string text, UstsS2Checkpoint &c)
  {
   // Failed decode must never leave a previous valid checkpoint in the output.
   UstsS2InitCheckpoint(c);
   int n = StringLen(text);
   if(n < 1 || n > USTS_S2_CHECKPOINT_TEXT_MAX) return(false);
   if(StringGetCharacter(text, n - 1) != 10) return(false);
   string tokens[9];
   int cursor = 0;
   for(int i = 0; i < 9; i++)
      if(!UstsS2ReadCheckpointToken(text, cursor, tokens[i])) return(false);
   if(tokens[0] != "TFCP1") return(false);
   UstsS2Checkpoint candidate;
   UstsS2InitCheckpoint(candidate);
   candidate.account_scope = tokens[1];
   candidate.environment = tokens[2];
   if(!UstsS2ReadCheckpointNumber(tokens[3], USTS_S2_RECOVERY_MAX_COUNTER, candidate.generation)
      || !UstsS2ReadCheckpointNumber(tokens[4], USTS_S2_CHECKPOINT_LONG_MAX, candidate.server_day)
      || !UstsS2ReadCheckpointNumber(tokens[5], USTS_S2_CHECKPOINT_LONG_MAX, candidate.day_start_cents)
      || !UstsS2ReadCheckpointNumber(tokens[6], USTS_S2_CHECKPOINT_LONG_MAX, candidate.peak_cents))
      return(false);
   if((tokens[7] != "0" && tokens[7] != "1") || (tokens[8] != "0" && tokens[8] != "1"))
      return(false);
   candidate.target_latched = (tokens[7] == "1");
   candidate.drawdown_latched = (tokens[8] == "1");
   if(!UstsS2CheckpointShapeValid(candidate)) return(false);
   long supplied_checksum = 0;
   if(!UstsS2ReadCheckpointNumber(StringSubstr(text, cursor, n - cursor - 1), 4294967295, supplied_checksum))
      return(false);
   if(supplied_checksum != UstsS2CheckpointChecksum(StringSubstr(text, 0, cursor))) return(false);
   c = candidate;
   return(true);
  }

#endif // USTS_S2_CHECKPOINT_CODEC_MQH
