#property description "Tickframe S2-04 event outbox fixtures; compile only, never execute in MT5."
#include <USTS\Data\UstsEventQueue.mqh>

int g_checked = 0;
int g_failed = 0;
void UstsS2EExpect(const string name, const bool ok)
  {
   g_checked++;
   if(!ok) { g_failed++; Print("FAILED ", name); }
  }

void OnStart()
  {
   UstsS2EventQueue q;
   UstsS2Event e;
   UstsS2EExpect("real refused", UstsS2InitEvents(q, "a", "real", 1, 1) == USTS_S2_EVENT_INVALID);
   UstsS2EExpect("invalid init fault", q.audit_fault && !q.ready);
   UstsS2EExpect("missing scope", UstsS2InitEvents(q, "", "demo", 1, 1) == USTS_S2_EVENT_INVALID);
   UstsS2EExpect("missing context", UstsS2InitEvents(q, "a", "demo", 0, 1) == USTS_S2_EVENT_INVALID);
   UstsS2EExpect("missing config", UstsS2InitEvents(q, "a", "demo", 1, 0) == USTS_S2_EVENT_INVALID);
   UstsS2EExpect("paper supported", UstsS2InitEvents(q, "a", "paper", 1, 1) == USTS_S2_EVENT_OK);
   UstsS2EExpect("init", UstsS2InitEvents(q, "fixture-account", "demo", 3, 4) == USTS_S2_EVENT_OK);
   UstsS2EExpect("empty drained not persisted proof", UstsS2EventsDrained(q));
   UstsS2EExpect("empty peek", !UstsS2PeekEvent(q, e));
   UstsS2EExpect("empty output cleared", e.sequence == 0 && e.kind == 0);
   UstsS2EExpect("append boot", UstsS2AppendEvent(q, 1000, USTS_S2_EVENT_BOOT, 0, -1) == USTS_S2_EVENT_OK);
   UstsS2EExpect("queued not drained", !UstsS2EventsDrained(q));
   UstsS2EExpect("peek", UstsS2PeekEvent(q, e));
   UstsS2EExpect("structured values", e.sequence == 1 && e.observed_msc == 1000 && e.kind == USTS_S2_EVENT_BOOT && e.instrument_index == -1);
   UstsS2EExpect("peek non destructive", q.count == 1 && q.next_sequence == 2);
   UstsS2EExpect("verified ack", UstsS2AcknowledgeEvent(q, "fixture-account", "demo", 3, 4, 1, true) == USTS_S2_EVENT_OK);
   UstsS2EExpect("verified drain", UstsS2EventsDrained(q));
   UstsS2EExpect("duplicate ack refused", UstsS2AcknowledgeEvent(q, "fixture-account", "demo", 3, 4, 1, true) == USTS_S2_EVENT_ACK_REFUSED);
   UstsS2EExpect("duplicate raises fault", q.audit_fault);
   UstsS2InitEvents(q, "fixture-account", "demo", 3, 4);
   UstsS2AppendEvent(q, 1000, USTS_S2_EVENT_BOOT, 0, -1);
   UstsS2EExpect("wrong account ack", UstsS2AcknowledgeEvent(q, "other", "demo", 3, 4, 1, true) == USTS_S2_EVENT_ACK_REFUSED && q.count == 1);
   UstsS2EExpect("wrong environment ack", UstsS2AcknowledgeEvent(q, "fixture-account", "paper", 3, 4, 1, true) == USTS_S2_EVENT_ACK_REFUSED && q.count == 1);
   UstsS2EExpect("wrong config ack", UstsS2AcknowledgeEvent(q, "fixture-account", "demo", 3, 5, 1, true) == USTS_S2_EVENT_ACK_REFUSED && q.count == 1);
   // New fixtures below use fresh construction, not a production fault reset.
   UstsS2InitEvents(q, "fixture-account", "demo", 3, 4);
   for(int i = 0; i < USTS_S2_EVENT_CAPACITY; i++)
      UstsS2EExpect("queue capacity boundary", UstsS2AppendEvent(q, 1000 + i, USTS_S2_EVENT_REFUSAL, i, i % 10) == USTS_S2_EVENT_OK);
   UstsS2EExpect("at capacity", q.count == 32 && q.next_sequence == 33);
   UstsS2EExpect("overflow refuses overwrite", UstsS2AppendEvent(q, 1032, USTS_S2_EVENT_REFUSAL, 32, 0) == USTS_S2_EVENT_FULL);
   UstsS2PeekEvent(q, e);
   UstsS2EExpect("oldest retained", e.sequence == 1 && q.count == 32 && q.next_sequence == 33);
   UstsS2EExpect("overflow fault", q.audit_fault);
   UstsS2EExpect("ack wrong context", UstsS2AcknowledgeEvent(q, "fixture-account", "demo", 2, 4, 1, true) == USTS_S2_EVENT_ACK_REFUSED);
   UstsS2EExpect("ack out of order", UstsS2AcknowledgeEvent(q, "fixture-account", "demo", 3, 4, 2, true) == USTS_S2_EVENT_ACK_REFUSED);
   UstsS2EExpect("unverified write", UstsS2AcknowledgeEvent(q, "fixture-account", "demo", 3, 4, 1, false) == USTS_S2_EVENT_WRITE_UNVERIFIED);
   UstsS2EExpect("failed acks retain data", q.count == 32 && q.head == 0);
   for(int i = 1; i <= 32; i++)
     {
      UstsS2EExpect("fifo peek", UstsS2PeekEvent(q, e) && e.sequence == i);
      UstsS2EExpect("fifo acknowledge", UstsS2AcknowledgeEvent(q, "fixture-account", "demo", 3, 4, i, true) == USTS_S2_EVENT_OK);
     }
   UstsS2EExpect("draining cannot heal fault", q.count == 0 && !UstsS2EventsDrained(q));
   UstsS2EExpect("wraparound append", UstsS2AppendEvent(q, 1032, USTS_S2_EVENT_CHECKPOINT, 1, 9) == USTS_S2_EVENT_OK);
   UstsS2EExpect("wraparound sequence", UstsS2PeekEvent(q, e) && e.sequence == 33);
   UstsS2InitEvents(q, "fixture-account", "demo", 4, 4);
   UstsS2AppendEvent(q, 1000, USTS_S2_EVENT_RESTART, 0, -1);
   UstsS2EExpect("old context ack cannot consume new sequence one", UstsS2AcknowledgeEvent(q, "fixture-account", "demo", 3, 4, 1, true) == USTS_S2_EVENT_ACK_REFUSED && q.count == 1);
   UstsS2EExpect("timestamp rollback", UstsS2AppendEvent(q, 999, USTS_S2_EVENT_CONNECTION, 1, -1) == USTS_S2_EVENT_INVALID);
   UstsS2EExpect("equal timestamp allowed", UstsS2AppendEvent(q, 1000, USTS_S2_EVENT_CONNECTION, 0, -1) == USTS_S2_EVENT_OK);
   UstsS2EExpect("zero timestamp", UstsS2AppendEvent(q, 0, USTS_S2_EVENT_CONNECTION, 0, -1) == USTS_S2_EVENT_INVALID);
   UstsS2EExpect("bad kind below", UstsS2AppendEvent(q, 1001, 0, 0, -1) == USTS_S2_EVENT_INVALID);
   UstsS2EExpect("bad kind above", UstsS2AppendEvent(q, 1001, 8, 0, -1) == USTS_S2_EVENT_INVALID);
   UstsS2EExpect("bad reason", UstsS2AppendEvent(q, 1001, 1, -1, -1) == USTS_S2_EVENT_INVALID);
   UstsS2EExpect("bad instrument below", UstsS2AppendEvent(q, 1001, 1, 0, -2) == USTS_S2_EVENT_INVALID);
   UstsS2EExpect("bad instrument above", UstsS2AppendEvent(q, 1001, 1, 0, 10) == USTS_S2_EVENT_INVALID);
   UstsS2EExpect("refused append consumes nothing", q.count == 2 && q.next_sequence == 3 && q.last_msc == 1000);
   UstsS2InitEvents(q, "fixture-account", "demo", 5, 4);
   q.next_sequence = USTS_S2_EVENT_MAX_SEQUENCE;
   UstsS2EExpect("last legal sequence", UstsS2AppendEvent(q, 1000, 1, 0, -1) == USTS_S2_EVENT_OK);
   UstsS2EExpect("sequence exhausted", UstsS2AppendEvent(q, 1001, 1, 0, -1) == USTS_S2_EVENT_SEQUENCE_EXHAUSTED);
   UstsS2EExpect("sequence never wraps", q.next_sequence == (long)USTS_S2_EVENT_MAX_SEQUENCE + 1 && q.count == 1);
   UstsS2EExpect("exhaustion faults", q.audit_fault);
   // Healthy FIFO wraparound across several complete rings, without an
   // overflow or rejected ack contaminating the clean-path assertions.
   UstsS2InitEvents(q, "fixture-account", "demo", 6, 4);
   for(int i = 1; i <= 100; i++)
     {
      UstsS2EExpect("healthy wrap append", UstsS2AppendEvent(q, 2000 + i, USTS_S2_EVENT_CHECKPOINT, 0, -1) == USTS_S2_EVENT_OK);
      UstsS2EExpect("healthy wrap read", UstsS2PeekEvent(q, e) && e.sequence == i);
      UstsS2EExpect("healthy wrap ack", UstsS2AcknowledgeEvent(q, "fixture-account", "demo", 6, 4, i, true) == USTS_S2_EVENT_OK);
      UstsS2EExpect("healthy wrap drained", UstsS2EventsDrained(q));
     }
   UstsS2EExpect("healthy wrap monotonic sequence", q.next_sequence == 101 && q.count == 0 && !q.audit_fault);
   Print("EVENT_QUEUE_MQ5 ", g_checked, " checked; ", g_failed, " failed");
  }
