#property description "Tickframe checkpoint codec synthetic fixtures; compile only, never execute in MT5."
#include <USTS\Recovery\UstsCheckpointCodec.mqh>

int g_checked = 0;
int g_failed = 0;
void UstsS2CExpect(const string name, const bool ok)
  {
   g_checked++;
   if(!ok) { g_failed++; Print("FAILED ", name); }
  }

UstsS2Checkpoint UstsS2CFixture()
  {
   UstsS2Checkpoint c;
   UstsS2InitCheckpoint(c);
   c.account_scope = "fixture-account";
   c.environment = "demo";
   c.generation = 7;
   c.server_day = 100;
   c.day_start_cents = 10000;
   c.peak_cents = 15000;
   return(c);
  }

string UstsS2CSeal(const string prefix)
  {
   return(prefix + IntegerToString(UstsS2CheckpointChecksum(prefix)) + "\n");
  }

bool UstsS2CReject(const string prefix)
  {
   UstsS2Checkpoint c;
   return(!UstsS2DecodeCheckpoint(UstsS2CSeal(prefix), c) && c.generation == 0);
  }

void OnStart()
  {
   UstsS2Checkpoint c = UstsS2CFixture();
   UstsS2Checkpoint decoded;
   string text = "old-output";
   string golden = "TFCP1|fixture-account|demo|7|100|10000|15000|0|0|3067678864\n";
   UstsS2CExpect("encode", UstsS2EncodeCheckpoint(c, text));
   UstsS2CExpect("independent zlib golden bytes", text == golden);
   UstsS2CExpect("decode golden", UstsS2DecodeCheckpoint(golden, decoded));
   UstsS2CExpect("scope roundtrip", decoded.account_scope == c.account_scope && decoded.environment == c.environment);
   UstsS2CExpect("numbers roundtrip", decoded.generation == 7 && decoded.server_day == 100 && decoded.day_start_cents == 10000 && decoded.peak_cents == 15000);
   UstsS2CExpect("flags roundtrip", !decoded.target_latched && !decoded.drawdown_latched);
   UstsS2CExpect("adler empty vector", UstsS2CheckpointChecksum("") == 1);
   UstsS2CExpect("adler Wikipedia vector", UstsS2CheckpointChecksum("Wikipedia") == 300286872);
   UstsS2CExpect("decode independent paper vector", UstsS2DecodeCheckpoint("TFCP1|a|paper|1|1|1|1|1|1|2102921562\n", decoded) && decoded.target_latched && decoded.drawdown_latched);
   for(int mask = 0; mask < 4; mask++)
     {
      c = UstsS2CFixture();
      c.target_latched = (mask % 2 == 1);
      c.drawdown_latched = (mask / 2 == 1);
      UstsS2CExpect("all latch combinations encode", UstsS2EncodeCheckpoint(c, text));
      UstsS2CExpect("all latch combinations decode", UstsS2DecodeCheckpoint(text, decoded));
      UstsS2CExpect("latches preserved", c.target_latched == decoded.target_latched && c.drawdown_latched == decoded.drawdown_latched);
     }
   for(int i = 0; i < StringLen(golden); i++)
     {
      decoded = UstsS2CFixture();
      UstsS2CExpect("every torn prefix refused", !UstsS2DecodeCheckpoint(StringSubstr(golden, 0, i), decoded));
      UstsS2CExpect("torn decode clears stale output", decoded.generation == 0 && decoded.account_scope == "" && decoded.peak_cents == 0);
      string corrupt = StringSubstr(golden, 0, i) + "X" + StringSubstr(golden, i + 1, StringLen(golden) - i - 1);
      UstsS2CExpect("each changed character refused", !UstsS2DecodeCheckpoint(corrupt, decoded));
     }
   UstsS2CExpect("extra byte refused", !UstsS2DecodeCheckpoint(golden + "X", decoded));
   UstsS2CExpect("extra newline refused", !UstsS2DecodeCheckpoint(golden + "\n", decoded));
   UstsS2CExpect("two records refused", !UstsS2DecodeCheckpoint(golden + golden, decoded));
   UstsS2CExpect("crlf not silently normalised", !UstsS2DecodeCheckpoint(StringSubstr(golden, 0, StringLen(golden) - 1) + "\r\n", decoded));
   UstsS2CExpect("unknown schema", UstsS2CReject("TFCP2|fixture-account|demo|7|100|10000|15000|0|0|"));
   UstsS2CExpect("wrong token count", UstsS2CReject("TFCP1|fixture-account|demo|7|100|10000|15000|0|0|extra|"));
   UstsS2CExpect("empty scope", UstsS2CReject("TFCP1||demo|7|100|10000|15000|0|0|"));
   UstsS2CExpect("scope whitespace", UstsS2CReject("TFCP1|fixture account|demo|7|100|10000|15000|0|0|"));
   UstsS2CExpect("path scope refused", UstsS2CReject("TFCP1|../a|demo|7|100|10000|15000|0|0|"));
   UstsS2CExpect("real refused", UstsS2CReject("TFCP1|fixture-account|real|7|100|10000|15000|0|0|"));
   UstsS2CExpect("case not normalised", UstsS2CReject("TFCP1|fixture-account|Demo|7|100|10000|15000|0|0|"));
   UstsS2CExpect("zero generation", UstsS2CReject("TFCP1|fixture-account|demo|0|100|10000|15000|0|0|"));
   UstsS2CExpect("generation overflow", UstsS2CReject("TFCP1|fixture-account|demo|2147483648|100|10000|15000|0|0|"));
   UstsS2CExpect("zero day", UstsS2CReject("TFCP1|fixture-account|demo|7|0|10000|15000|0|0|"));
   UstsS2CExpect("zero baseline", UstsS2CReject("TFCP1|fixture-account|demo|7|100|0|15000|0|0|"));
   UstsS2CExpect("peak below baseline", UstsS2CReject("TFCP1|fixture-account|demo|7|100|10000|9999|0|0|"));
   UstsS2CExpect("leading zero", UstsS2CReject("TFCP1|fixture-account|demo|07|100|10000|15000|0|0|"));
   UstsS2CExpect("negative amount", UstsS2CReject("TFCP1|fixture-account|demo|7|100|-1|15000|0|0|"));
   UstsS2CExpect("explicit plus", UstsS2CReject("TFCP1|fixture-account|demo|+7|100|10000|15000|0|0|"));
   UstsS2CExpect("float", UstsS2CReject("TFCP1|fixture-account|demo|7|100|10000.0|15000|0|0|"));
   UstsS2CExpect("empty number", UstsS2CReject("TFCP1|fixture-account|demo|7|100||15000|0|0|"));
   UstsS2CExpect("long overflow", UstsS2CReject("TFCP1|fixture-account|demo|7|100|10000|9223372036854775808|0|0|"));
   UstsS2CExpect("long excessive digits", UstsS2CReject("TFCP1|fixture-account|demo|7|100|10000|999999999999999999999|0|0|"));
   UstsS2CExpect("unknown boolean", UstsS2CReject("TFCP1|fixture-account|demo|7|100|10000|15000|2|0|"));
   UstsS2CExpect("spelled boolean", UstsS2CReject("TFCP1|fixture-account|demo|7|100|10000|15000|true|0|"));
   UstsS2CExpect("padded boolean", UstsS2CReject("TFCP1|fixture-account|demo|7|100|10000|15000|0|00|"));
   UstsS2CExpect("checksum leading zero", !UstsS2DecodeCheckpoint("TFCP1|fixture-account|demo|7|100|10000|15000|0|0|03067678864\n", decoded));
   UstsS2CExpect("checksum overflow", !UstsS2DecodeCheckpoint("TFCP1|fixture-account|demo|7|100|10000|15000|0|0|4294967296\n", decoded));
   UstsS2CExpect("checksum missing", !UstsS2DecodeCheckpoint("TFCP1|fixture-account|demo|7|100|10000|15000|0|0|\n", decoded));
   c = UstsS2CFixture();
   c.account_scope = "";
   for(int i = 0; i < 64; i++) c.account_scope += "a";
   UstsS2CExpect("maximum alias encodes", UstsS2EncodeCheckpoint(c, text));
   UstsS2CExpect("maximum alias decodes", UstsS2DecodeCheckpoint(text, decoded) && StringLen(decoded.account_scope) == 64);
   c.account_scope += "a";
   UstsS2CExpect("overlong alias refuses encode", !UstsS2EncodeCheckpoint(c, text) && text == "");
   UstsS2CExpect("overlong alias refuses decode", UstsS2CReject("TFCP1|" + c.account_scope + "|demo|7|100|10000|15000|0|0|"));
   text = "";
   for(int i = 0; i < 257; i++) text += "a";
   UstsS2CExpect("bounded decode input", !UstsS2DecodeCheckpoint(text, decoded));
   c = UstsS2CFixture(); c.peak_cents = USTS_S2_CHECKPOINT_LONG_MAX;
   UstsS2CExpect("maximum long encodes", UstsS2EncodeCheckpoint(c, text));
   UstsS2CExpect("maximum long decodes without overflow", UstsS2DecodeCheckpoint(text, decoded) && decoded.peak_cents == USTS_S2_CHECKPOINT_LONG_MAX);
   c.account_scope = "";
   for(int i = 0; i < 64; i++) c.account_scope += "a";
   c.environment = "paper";
   c.generation = USTS_S2_RECOVERY_MAX_COUNTER;
   c.server_day = USTS_S2_CHECKPOINT_LONG_MAX;
   c.day_start_cents = USTS_S2_CHECKPOINT_LONG_MAX;
   c.peak_cents = USTS_S2_CHECKPOINT_LONG_MAX;
   c.target_latched = true;
   c.drawdown_latched = true;
   UstsS2CExpect("largest shape encodes within bound", UstsS2EncodeCheckpoint(c, text) && StringLen(text) <= USTS_S2_CHECKPOINT_TEXT_MAX);
   UstsS2CExpect("largest shape roundtrip", UstsS2DecodeCheckpoint(text, decoded) && decoded.day_start_cents == USTS_S2_CHECKPOINT_LONG_MAX && decoded.generation == USTS_S2_RECOVERY_MAX_COUNTER && decoded.drawdown_latched);
   UstsS2CExpect("scope control character", UstsS2CReject("TFCP1|a\tb|demo|7|100|10000|15000|0|0|"));
   UstsS2CExpect("scope delimiter injection", UstsS2CReject("TFCP1|a|b|demo|7|100|10000|15000|0|0|"));
   UstsS2CExpect("schema whitespace", UstsS2CReject(" TFCP1|fixture-account|demo|7|100|10000|15000|0|0|"));
   int cursor = -1;
   string token = "old-token";
   UstsS2CExpect("token negative cursor refused safely", !UstsS2ReadCheckpointToken(golden, cursor, token) && token == "");
   cursor = StringLen(golden);
   UstsS2CExpect("token end cursor refused safely", !UstsS2ReadCheckpointToken(golden, cursor, token) && token == "");
   long value = 99;
   UstsS2CExpect("number preflight overflow", !UstsS2ReadCheckpointNumber("9223372036854775808", USTS_S2_CHECKPOINT_LONG_MAX, value) && value == 0);
   UstsS2CExpect("number zero allowed by primitive", UstsS2ReadCheckpointNumber("0", 0, value) && value == 0);
   UstsS2CExpect("number over zero bound refused", !UstsS2ReadCheckpointNumber("1", 0, value) && value == 0);
   c = UstsS2CFixture(); c.version = 2;
   UstsS2CExpect("invalid encode clears output", !UstsS2EncodeCheckpoint(c, text) && text == "");
   // A valid checksum is not authentication and cannot by itself prove a safe
   // generation or current account history to the recovery state machine.
   UstsS2RecoveryState recovery;
   UstsS2InitRecovery(recovery, "fixture-account", "demo", 2, 8);
   UstsS2DecodeCheckpoint(golden, decoded);
   UstsS2CExpect("decode is not integrity authorisation", UstsS2RestoreCheckpoint(recovery, decoded, false) == USTS_S2_RECOVERY_INTEGRITY);
   UstsS2CExpect("checksum cannot bypass trusted floor", UstsS2RestoreCheckpoint(recovery, decoded, true) == USTS_S2_RECOVERY_STALE);
   UstsS2CExpect("codec never restores readiness", !UstsS2RecoveryPrerequisites(recovery));
   Print("CHECKPOINT_CODEC_MQ5 ", g_checked, " checked; ", g_failed, " failed");
  }
