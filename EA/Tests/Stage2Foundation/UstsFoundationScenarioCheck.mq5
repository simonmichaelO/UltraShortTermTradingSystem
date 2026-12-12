#property description "Tickframe S2 foundation joined synthetic scenario; compile only, never run in MT5."
#include <USTS\Data\UstsAccountDetector.mqh>
#include <USTS\Instruments\UstsInstrumentManager.mqh>
#include <USTS\Data\UstsTickPipeline.mqh>
#include <USTS\Recovery\UstsRecoveryState.mqh>
#include <USTS\Data\UstsEventQueue.mqh>

int g_checked = 0;
int g_failed = 0;
void UstsS2FExpect(const string name, const bool ok)
  {
   g_checked++;
   if(!ok) { g_failed++; Print("FAILED ", name); }
  }

void OnStart()
  {
   UstsS2InstrumentBook instruments;
   UstsS2TickPipeline quotes;
   UstsS2RecoveryState recovery;
   UstsS2EventQueue events;
   UstsS2Event event;
   UstsS2Checkpoint checkpoint;
   UstsS2AccountFacts facts;
   UstsS2AccountVerdict verdict;
   UstsS2InitInstrumentBook(instruments);
   UstsS2InitTickPipeline(quotes);
   UstsS2InitRecovery(recovery, "fixture-account", "demo", 1, 5);
   UstsS2InitEvents(events, "fixture-account", "demo", 1, 1);
   UstsS2InitFacts(facts);
   UstsS2FExpect("unknown account cannot pass", UstsS2ClassifyAccount(facts, verdict) == USTS_S2_FACTS_INCOMPLETE);
   UstsS2FExpect("cold recovery not ready", !UstsS2RecoveryPrerequisites(recovery));
   UstsS2RecordMapping(instruments, 0, "EURUSD.fixture");
   UstsS2SelectActive(instruments, 0);
   UstsS2FExpect("selection is candidacy only", UstsS2MayEnter(instruments, 0) && !UstsS2RecoveryPrerequisites(recovery));
   UstsS2AppendEvent(events, 1000, USTS_S2_EVENT_BOOT, 0, -1);
   UstsS2FExpect("boot event pending", !UstsS2EventsDrained(events));
   UstsS2FExpect("early acknowledgement not proof", UstsS2AcknowledgeEvent(events, "fixture-account", "demo", 1, 1, 1, false) == USTS_S2_EVENT_WRITE_UNVERIFIED);
   UstsS2FExpect("early acknowledgement keeps event", UstsS2PeekEvent(events, event) && event.sequence == 1);
   UstsS2AcknowledgeEvent(events, "fixture-account", "demo", 1, 1, 1, true);
   UstsS2FExpect("audit fault survives retry", !UstsS2EventsDrained(events));
   UstsS2FExpect("event write not checkpoint restore", !recovery.checkpoint_ok);
   UstsS2InitCheckpoint(checkpoint);
   checkpoint.account_scope = "fixture-account";
   checkpoint.environment = "demo";
   checkpoint.generation = 5;
   checkpoint.server_day = 100;
   checkpoint.day_start_cents = 10000;
   checkpoint.peak_cents = 15000;
   UstsS2FExpect("restore checkpoint", UstsS2RestoreCheckpoint(recovery, checkpoint, true) == USTS_S2_RECOVERY_OK);
   UstsS2RecoveryConnection(recovery, true);
   UstsS2FExpect("checkpoint not full readiness", !UstsS2RecoveryPrerequisites(recovery));
   UstsS2FExpect("outstanding intent remains blocking", UstsS2ReconcileRecovery(recovery, "fixture-account", "demo", 1, 5, 100, true, true, 1, 0) == USTS_S2_RECOVERY_UNVERIFIED);
   UstsS2PushQuote(quotes, 1000, 100, 102);
   UstsS2PushQuote(quotes, 2000, 101, 103);
   UstsS2FExpect("quote completion not reconciliation", quotes.windows[0].completed_now && !recovery.reconciled);
   UstsS2FExpect("current full fixture reconciliation", UstsS2ReconcileRecovery(recovery, "fixture-account", "demo", 1, 5, 100, true, true, 0, 0) == USTS_S2_RECOVERY_OK);
   UstsS2FExpect("audit remains separately blocking", UstsS2RecoveryPrerequisites(recovery) && !UstsS2EventsDrained(events));
   UstsS2RecordMapping(instruments, 7, "XAUUSD.fixture");
   UstsS2SelectActive(instruments, 7);
   UstsS2FExpect("switch revokes former candidacy", !UstsS2MayEnter(instruments, 0) && UstsS2MayEnter(instruments, 7));
   UstsS2FExpect("former instrument management eligible", UstsS2MayManage(instruments, 0));
   UstsS2RestartRecovery(recovery, 2);
   UstsS2ClearActive(instruments);
   UstsS2InitTickPipeline(quotes);
   UstsS2FExpect("restart no recovery proof", !UstsS2RecoveryPrerequisites(recovery));
   UstsS2FExpect("restart keeps high-water", recovery.retained.peak_cents == 15000);
   UstsS2FExpect("restart clears selection explicitly", !UstsS2MayEnter(instruments, 7));
   UstsS2FExpect("restart keeps management eligibility", UstsS2MayManage(instruments, 0) && UstsS2MayManage(instruments, 7));
   UstsS2FExpect("restart cold quotes", !quotes.windows[0].completed.present);
   UstsS2RestoreCheckpoint(recovery, checkpoint, true);
   UstsS2RecoveryConnection(recovery, true);
   UstsS2FExpect("old context cannot reconcile", UstsS2ReconcileRecovery(recovery, "fixture-account", "demo", 1, 5, 100, true, true, 0, 0) == USTS_S2_RECOVERY_STALE);
   UstsS2FExpect("fresh context still needs coverage", UstsS2ReconcileRecovery(recovery, "fixture-account", "demo", 2, 5, 100, true, false, 0, 0) == USTS_S2_RECOVERY_UNVERIFIED);
   checkpoint.generation = 6;
   checkpoint.target_latched = true;
   UstsS2RestoreCheckpoint(recovery, checkpoint, true);
   UstsS2ReconcileRecovery(recovery, "fixture-account", "demo", 2, 6, 100, true, true, 0, 0);
   UstsS2FExpect("target lock not cleared by fresh reconcile", recovery.reconciled && !UstsS2RecoveryPrerequisites(recovery));
   UstsS2FExpect("target management still eligible", UstsS2MayManage(instruments, 0));
   UstsS2RecoveryConnection(recovery, false);
   UstsS2FExpect("disconnect invalidates reconciliation", !recovery.reconciled);
   UstsS2FExpect("disconnect management remains eligible not guaranteed executable", UstsS2MayManage(instruments, 7));
   Print("FOUNDATION_SCENARIO_MQ5 ", g_checked, " checked; ", g_failed, " failed");
  }
