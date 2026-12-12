#ifndef USTS_S2_EVENT_QUEUE_MQH
#define USTS_S2_EVENT_QUEUE_MQH

// S2-04: bounded structured event outbox. Memory only, NOT durable logging.
// Caller owns opaque account/config aliases, time provenance and disk adapter.
// No free text, credentials, terminal reads, network or file calls. A successful
// append is QUEUED, never persisted. Only a separate durable-write verification
// may acknowledge the exact oldest sequence in this queue's context.
// Overflow/write failure latches an audit fault; draining cannot heal it.

#define USTS_S2_EVENT_CAPACITY 32
#define USTS_S2_EVENT_MAX_SEQUENCE 2147483647

enum ENUM_USTS_S2_EVENT_KIND
  {
   USTS_S2_EVENT_BOOT = 1,
   USTS_S2_EVENT_RESTART,
   USTS_S2_EVENT_REFUSAL,
   USTS_S2_EVENT_CHECKPOINT,
   USTS_S2_EVENT_RECONCILIATION,
   USTS_S2_EVENT_CONNECTION,
   USTS_S2_EVENT_AUDIT_FAULT
  };

enum ENUM_USTS_S2_EVENT_RESULT
  {
   USTS_S2_EVENT_OK = 0,
   USTS_S2_EVENT_INVALID,
   USTS_S2_EVENT_FULL,
   USTS_S2_EVENT_SEQUENCE_EXHAUSTED,
   USTS_S2_EVENT_ACK_REFUSED,
   USTS_S2_EVENT_WRITE_UNVERIFIED
  };

struct UstsS2Event
  {
   long sequence;
   long observed_msc;       // supplied; source provenance belongs to caller
   int kind;
   int reason_code;         // nonnegative versioned local code, never a secret
   int instrument_index;    // -1 account-wide, otherwise 0..9
  };

struct UstsS2EventQueue
  {
   UstsS2Event events[USTS_S2_EVENT_CAPACITY];
   string account_scope;
   string environment;
   long context;
   long config_version;
   long next_sequence;
   long last_msc;
   int head;
   int count;
   bool ready;
   bool audit_fault;
  };

// Fresh-instance construction. May NOT be used to erase a fault or drop a
// nonempty active outbox; lifecycle ownership is enforced by the future caller.
ENUM_USTS_S2_EVENT_RESULT UstsS2InitEvents(UstsS2EventQueue &q,
                   const string account_scope, const string environment,
                   const long context, const long config_version)
  {
   q.ready = false;
   q.audit_fault = true;
   q.account_scope = "";
   q.environment = "";
   q.context = 0;
   q.config_version = 0;
   q.next_sequence = 1;
   q.last_msc = 0;
   q.head = 0;
   q.count = 0;
   for(int i = 0; i < USTS_S2_EVENT_CAPACITY; i++)
     {
      q.events[i].sequence = 0;
      q.events[i].observed_msc = 0;
      q.events[i].kind = 0;
      q.events[i].reason_code = 0;
      q.events[i].instrument_index = -1;
     }
   if(account_scope == "" || (environment != "demo" && environment != "paper")
      || context < 1 || config_version < 1)
      return(USTS_S2_EVENT_INVALID);
   q.account_scope = account_scope;
   q.environment = environment;
   q.context = context;
   q.config_version = config_version;
   q.ready = true;
   q.audit_fault = false;
   return(USTS_S2_EVENT_OK);
  }

ENUM_USTS_S2_EVENT_RESULT UstsS2AppendEvent(UstsS2EventQueue &q,
             const long observed_msc, const int kind, const int reason_code,
             const int instrument_index)
  {
   if(!q.ready || observed_msc < 1 || observed_msc < q.last_msc
      || kind < USTS_S2_EVENT_BOOT || kind > USTS_S2_EVENT_AUDIT_FAULT
      || reason_code < 0 || instrument_index < -1 || instrument_index > 9)
     {
      q.audit_fault = true;
      return(USTS_S2_EVENT_INVALID);
     }
   if(q.count >= USTS_S2_EVENT_CAPACITY)
     {
      q.audit_fault = true;
      return(USTS_S2_EVENT_FULL);
     }
   if(q.next_sequence > USTS_S2_EVENT_MAX_SEQUENCE)
     {
      q.audit_fault = true;
      return(USTS_S2_EVENT_SEQUENCE_EXHAUSTED);
     }
   int tail = (q.head + q.count) % USTS_S2_EVENT_CAPACITY;
   q.events[tail].sequence = q.next_sequence;
   q.events[tail].observed_msc = observed_msc;
   q.events[tail].kind = kind;
   q.events[tail].reason_code = reason_code;
   q.events[tail].instrument_index = instrument_index;
   q.count++;
   q.next_sequence++;
   q.last_msc = observed_msc;
   return(USTS_S2_EVENT_OK);
  }

// Clears output even on refusal so a caller cannot reuse a stale event.
bool UstsS2PeekEvent(const UstsS2EventQueue &q, UstsS2Event &e)
  {
   e.sequence = 0;
   e.observed_msc = 0;
   e.kind = 0;
   e.reason_code = 0;
   e.instrument_index = -1;
   if(!q.ready || q.count == 0)
      return(false);
   e = q.events[q.head];
   return(true);
  }

ENUM_USTS_S2_EVENT_RESULT UstsS2AcknowledgeEvent(UstsS2EventQueue &q,
                        const string account_scope, const string environment,
                        const long context, const long config_version, const long sequence,
                        const bool durable_write_verified)
  {
   if(!q.ready || q.count == 0 || account_scope != q.account_scope
      || environment != q.environment || config_version != q.config_version
      || context != q.context
      || sequence != q.events[q.head].sequence)
     {
      q.audit_fault = true;
      return(USTS_S2_EVENT_ACK_REFUSED);
     }
   if(!durable_write_verified)
     {
      q.audit_fault = true;
      return(USTS_S2_EVENT_WRITE_UNVERIFIED);
     }
   q.head = (q.head + 1) % USTS_S2_EVENT_CAPACITY;
   q.count--;
   return(USTS_S2_EVENT_OK);
  }

// Drained with no detected losses. NOT proof that any filesystem is healthy,
// not an entry gate by itself, and never allowed to inhibit position management.
bool UstsS2EventsDrained(const UstsS2EventQueue &q)
  {
   return(q.ready && !q.audit_fault && q.count == 0);
  }

#endif // USTS_S2_EVENT_QUEUE_MQH
