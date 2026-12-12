#property description "Tickframe S2-04 recovery fixtures; compile only, never execute in MT5."
#include <USTS\Recovery\UstsRecoveryState.mqh>

int g_checked = 0;
int g_failed = 0;
void UstsS2RExpect(const string name, const bool ok)
  {
   g_checked++;
   if(!ok) { g_failed++; Print("FAILED ", name); }
  }

UstsS2Checkpoint UstsS2RFixture()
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

void OnStart()
  {
   UstsS2RecoveryState s;
   UstsS2Checkpoint c;
   UstsS2RExpect("real environment refused", UstsS2InitRecovery(s, "a", "real", 1, 0) == USTS_S2_RECOVERY_INVALID);
   UstsS2RExpect("invalid init blocked", !UstsS2RecoveryPrerequisites(s));
   UstsS2RExpect("empty scope refused", UstsS2InitRecovery(s, "", "demo", 1, 0) == USTS_S2_RECOVERY_INVALID);
   UstsS2RExpect("zero context refused", UstsS2InitRecovery(s, "a", "demo", 0, 0) == USTS_S2_RECOVERY_INVALID);
   UstsS2RExpect("negative floor refused", UstsS2InitRecovery(s, "a", "demo", 1, -1) == USTS_S2_RECOVERY_INVALID);
   UstsS2RExpect("paper accepted", UstsS2InitRecovery(s, "a", "paper", 1, 0) == USTS_S2_RECOVERY_OK);
   UstsS2RExpect("init", UstsS2InitRecovery(s, "fixture-account", "demo", 2, 7) == USTS_S2_RECOVERY_OK);
   UstsS2RExpect("cold blocked", !UstsS2RecoveryPrerequisites(s));
   c = UstsS2RFixture();
   UstsS2RExpect("integrity mandatory", UstsS2RestoreCheckpoint(s, c, false) == USTS_S2_RECOVERY_INTEGRITY);
   UstsS2RExpect("no partial restore", !s.has_retained);
   c.version = 2;
   UstsS2RExpect("schema refused", UstsS2RestoreCheckpoint(s, c, true) == USTS_S2_RECOVERY_INVALID);
   c = UstsS2RFixture(); c.account_scope = "other";
   UstsS2RExpect("cross account refused", UstsS2RestoreCheckpoint(s, c, true) == USTS_S2_RECOVERY_SCOPE);
   c = UstsS2RFixture(); c.environment = "paper";
   UstsS2RExpect("cross environment refused", UstsS2RestoreCheckpoint(s, c, true) == USTS_S2_RECOVERY_SCOPE);
   c = UstsS2RFixture(); c.generation = 6;
   UstsS2RExpect("below trusted floor", UstsS2RestoreCheckpoint(s, c, true) == USTS_S2_RECOVERY_STALE);
   c = UstsS2RFixture(); c.generation = 0;
   UstsS2RExpect("zero generation", UstsS2RestoreCheckpoint(s, c, true) == USTS_S2_RECOVERY_INVALID);
   c = UstsS2RFixture(); c.server_day = 0;
   UstsS2RExpect("unknown day", UstsS2RestoreCheckpoint(s, c, true) == USTS_S2_RECOVERY_INVALID);
   c = UstsS2RFixture(); c.day_start_cents = 0;
   UstsS2RExpect("unknown baseline", UstsS2RestoreCheckpoint(s, c, true) == USTS_S2_RECOVERY_INVALID);
   c = UstsS2RFixture(); c.peak_cents = 9999;
   UstsS2RExpect("peak below baseline", UstsS2RestoreCheckpoint(s, c, true) == USTS_S2_RECOVERY_INVALID);
   c = UstsS2RFixture();
   UstsS2RExpect("at floor accepted", UstsS2RestoreCheckpoint(s, c, true) == USTS_S2_RECOVERY_OK);
   UstsS2RExpect("peak retained", s.retained.peak_cents == 15000);
   UstsS2RExpect("restore never reconciles", !s.reconciled && !UstsS2RecoveryPrerequisites(s));
   UstsS2RExpect("disconnected refused", UstsS2ReconcileRecovery(s, "fixture-account", "demo", 2, 7, 100, true, true, 0, 0) == USTS_S2_RECOVERY_UNVERIFIED);
   UstsS2RecoveryConnection(s, true);
   UstsS2RExpect("connect not reconciliation", !s.reconciled);
   UstsS2RExpect("reconcile old context", UstsS2ReconcileRecovery(s, "fixture-account", "demo", 1, 7, 100, true, true, 0, 0) == USTS_S2_RECOVERY_STALE);
   UstsS2RExpect("reconcile wrong generation", UstsS2ReconcileRecovery(s, "fixture-account", "demo", 2, 8, 100, true, true, 0, 0) == USTS_S2_RECOVERY_STALE);
   UstsS2RExpect("reconcile wrong day", UstsS2ReconcileRecovery(s, "fixture-account", "demo", 2, 7, 101, true, true, 0, 0) == USTS_S2_RECOVERY_STALE);
   UstsS2RExpect("whole account required", UstsS2ReconcileRecovery(s, "fixture-account", "demo", 2, 7, 100, false, true, 0, 0) == USTS_S2_RECOVERY_UNVERIFIED);
   UstsS2RExpect("missing coverage", UstsS2ReconcileRecovery(s, "fixture-account", "demo", 2, 7, 100, true, false, 0, 0) == USTS_S2_RECOVERY_UNVERIFIED);
   UstsS2RExpect("unresolved ack", UstsS2ReconcileRecovery(s, "fixture-account", "demo", 2, 7, 100, true, true, 1, 0) == USTS_S2_RECOVERY_UNVERIFIED);
   UstsS2RExpect("unprotected position", UstsS2ReconcileRecovery(s, "fixture-account", "demo", 2, 7, 100, true, true, 0, 1) == USTS_S2_RECOVERY_UNVERIFIED);
   UstsS2RExpect("negative count", UstsS2ReconcileRecovery(s, "fixture-account", "demo", 2, 7, 100, true, true, -1, 0) == USTS_S2_RECOVERY_INVALID);
   UstsS2RExpect("reconciled", UstsS2ReconcileRecovery(s, "fixture-account", "demo", 2, 7, 100, true, true, 0, 0) == USTS_S2_RECOVERY_OK);
   UstsS2RExpect("prerequisites only", UstsS2RecoveryPrerequisites(s));
   UstsS2RecoveryConnection(s, false);
   UstsS2RecoveryConnection(s, true);
   UstsS2RExpect("reconnect spends proof", !s.reconciled && !UstsS2RecoveryPrerequisites(s));
   UstsS2ReconcileRecovery(s, "fixture-account", "demo", 2, 7, 100, true, true, 0, 0);
   UstsS2RExpect("rejected reconcile invalidates proof", UstsS2ReconcileRecovery(s, "other", "demo", 2, 7, 100, true, true, 0, 0) == USTS_S2_RECOVERY_SCOPE && !s.reconciled);
   UstsS2ReconcileRecovery(s, "fixture-account", "demo", 2, 7, 100, true, true, 0, 0);
   UstsS2RExpect("stale restart", UstsS2RestartRecovery(s, 2) == USTS_S2_RECOVERY_STALE);
   UstsS2RExpect("even stale restart spends proof", !s.checkpoint_ok && !s.reconciled && !s.connected);
   UstsS2RExpect("restart advances context", UstsS2RestartRecovery(s, 3) == USTS_S2_RECOVERY_OK && s.context == 3);
   UstsS2RExpect("restart retains peak", s.has_retained && s.retained.peak_cents == 15000);
   UstsS2RExpect("restart retains floor", s.minimum_generation == 7);
   UstsS2RExpect("identical generation restorable", UstsS2RestoreCheckpoint(s, c, true) == USTS_S2_RECOVERY_OK);
   c.peak_cents = 16000;
   UstsS2RExpect("same generation different payload", UstsS2RestoreCheckpoint(s, c, true) == USTS_S2_RECOVERY_CONFLICT);
   c.generation = 8;
   UstsS2RExpect("next generation", UstsS2RestoreCheckpoint(s, c, true) == USTS_S2_RECOVERY_OK);
   UstsS2RExpect("floor advanced", s.minimum_generation == 8);
   c = UstsS2RFixture();
   UstsS2RExpect("rollback generation", UstsS2RestoreCheckpoint(s, c, true) == USTS_S2_RECOVERY_STALE);
   c.generation = 9;
   UstsS2RExpect("newer generation cannot lower peak", UstsS2RestoreCheckpoint(s, c, true) == USTS_S2_RECOVERY_CONFLICT);
   c.peak_cents = 16000; c.server_day = 101;
   UstsS2RExpect("no inferred day reset", UstsS2RestoreCheckpoint(s, c, true) == USTS_S2_RECOVERY_CONFLICT);
   c.server_day = 100; c.day_start_cents = 11000;
   UstsS2RExpect("no inferred cashflow", UstsS2RestoreCheckpoint(s, c, true) == USTS_S2_RECOVERY_CONFLICT);
   c.day_start_cents = 10000; c.target_latched = true; c.drawdown_latched = true;
   UstsS2RExpect("retain latches", UstsS2RestoreCheckpoint(s, c, true) == USTS_S2_RECOVERY_OK);
   UstsS2RecoveryConnection(s, true);
   UstsS2ReconcileRecovery(s, "fixture-account", "demo", 3, 9, 100, true, true, 0, 0);
   UstsS2RExpect("latches block despite reconciliation", !UstsS2RecoveryPrerequisites(s));
   UstsS2RestartRecovery(s, 4);
   UstsS2RExpect("restart preserves latches", s.retained.target_latched && s.retained.drawdown_latched);
   c.generation = 10; c.target_latched = false;
   UstsS2RExpect("cannot clear target", UstsS2RestoreCheckpoint(s, c, true) == USTS_S2_RECOVERY_CONFLICT);
   c.target_latched = true; c.drawdown_latched = false;
   UstsS2RExpect("cannot clear drawdown", UstsS2RestoreCheckpoint(s, c, true) == USTS_S2_RECOVERY_CONFLICT);
   UstsS2RExpect("refused restore retains latches", s.retained.target_latched && s.retained.drawdown_latched);
   UstsS2RExpect("counter max permitted", UstsS2RestartRecovery(s, USTS_S2_RECOVERY_MAX_COUNTER) == USTS_S2_RECOVERY_OK);
   UstsS2RExpect("counter overflow refused", UstsS2RestartRecovery(s, (long)USTS_S2_RECOVERY_MAX_COUNTER + 1) == USTS_S2_RECOVERY_STALE);
   UstsS2RExpect("counter never wraps", s.context == USTS_S2_RECOVERY_MAX_COUNTER);
   // Isolate each latch so either readiness predicate being weakened is caught.
   UstsS2InitRecovery(s, "fixture-account", "demo", 10, 0);
   c = UstsS2RFixture(); c.target_latched = true;
   UstsS2RestoreCheckpoint(s, c, true);
   UstsS2RecoveryConnection(s, true);
   UstsS2ReconcileRecovery(s, "fixture-account", "demo", 10, 7, 100, true, true, 0, 0);
   UstsS2RExpect("target alone blocks", s.reconciled && !UstsS2RecoveryPrerequisites(s));
   UstsS2InitRecovery(s, "fixture-account", "demo", 11, 0);
   c = UstsS2RFixture(); c.drawdown_latched = true;
   UstsS2RestoreCheckpoint(s, c, true);
   UstsS2RecoveryConnection(s, true);
   UstsS2ReconcileRecovery(s, "fixture-account", "demo", 11, 7, 100, true, true, 0, 0);
   UstsS2RExpect("drawdown alone blocks", s.reconciled && !UstsS2RecoveryPrerequisites(s));
   UstsS2InitRecovery(s, "fixture-account", "demo", 12, 0);
   c = UstsS2RFixture(); c.peak_cents = c.day_start_cents;
   UstsS2RExpect("peak at baseline", UstsS2RestoreCheckpoint(s, c, true) == USTS_S2_RECOVERY_OK);
   c.peak_cents++; c.generation++;
   UstsS2RExpect("peak above baseline", UstsS2RestoreCheckpoint(s, c, true) == USTS_S2_RECOVERY_OK);
   UstsS2RecoveryConnection(s, true);
   UstsS2ReconcileRecovery(s, "fixture-account", "demo", 12, 8, 100, true, true, 0, 0);
   UstsS2RExpect("recovery ready before disputed restore", UstsS2RecoveryPrerequisites(s));
   UstsS2RExpect("bad integrity spends readiness", UstsS2RestoreCheckpoint(s, c, false) == USTS_S2_RECOVERY_INTEGRITY && !UstsS2RecoveryPrerequisites(s) && !s.reconciled);
   UstsS2RExpect("bad integrity retains durable peak", s.retained.peak_cents == 10001 && s.minimum_generation == 8);
   c.generation = USTS_S2_RECOVERY_MAX_COUNTER;
   UstsS2RExpect("maximum generation", UstsS2RestoreCheckpoint(s, c, true) == USTS_S2_RECOVERY_OK);
   c.generation++;
   UstsS2RExpect("generation overflow", UstsS2RestoreCheckpoint(s, c, true) == USTS_S2_RECOVERY_INVALID);
   UstsS2RExpect("generation never wraps", s.minimum_generation == USTS_S2_RECOVERY_MAX_COUNTER);
   Print("RECOVERY_STATE_MQ5 ", g_checked, " checked; ", g_failed, " failed");
  }
