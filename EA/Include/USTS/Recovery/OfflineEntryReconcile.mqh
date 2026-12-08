#ifndef USTS_OFFLINE_ENTRY_RECONCILE_MQH
#define USTS_OFFLINE_ENTRY_RECONCILE_MQH

#include <USTS\Instruments\OfflineSymbolMapV2.mqh>

// A deliberately bounded fixture: one outstanding synthetic intent, no execution adapter.
#define USTS_V3_LIMIT 1000000000
#define USTS_V3_MAX_AGE 3

enum ENUM_USTS_V3_PHASE
  {
   USTS_V3_RECOVERY_PENDING = 0,
   USTS_V3_OFF_CONFIRMED,
   USTS_V3_AUTO_FIXTURE
  };

struct UstsV3Book
  {
   UstsOfflineScope scope;
   string selected;
   bool valid;
   bool armed;
   bool current;
   long revision;
   long proof_s;
   long last_id;
   long active_id;
   long original_e6;
   long filled_floor_e6;
   long withdrawn_floor_e6;
   long reserved_loss_cents;
   long reserved_projected_margin_cents;
  };

struct UstsV3BookProof
  {
   UstsOfflineScope scope;
   long revision;
   long at_s;
   bool complete;
   bool exposure_accounted;
   bool protection_known_good;
   long intent_id;
   long working_e6;
   long filled_e6;
   long withdrawn_e6;
   bool definitive_terminal;
  };

bool UstsV3Bounded(const long value)
  {
   return value >= 0 && value <= USTS_V3_LIMIT;
  }

bool UstsV3SameScope(const UstsOfflineScope &left, const UstsOfflineScope &right)
  {
   return UstsOfflineExact(left.fixture_id, right.fixture_id) && UstsOfflineExact(left.currency, right.currency);
  }

void UstsV3InitBook(UstsV3Book &book, const UstsOfflineScope &scope, const string selected)
  {
   book.scope.fixture_id = scope.fixture_id;
   book.scope.currency = scope.currency;
   book.selected = selected;
   book.valid = UstsOfflineScopeValid(scope) && UstsOfflineV2Canonical(selected);
   book.armed = false;
   book.current = false;
   book.revision = -1;
   book.proof_s = -1;
   book.last_id = 0;
   book.active_id = 0;
   book.original_e6 = 0;
   book.filled_floor_e6 = 0;
   book.withdrawn_floor_e6 = 0;
   book.reserved_loss_cents = 0;
   book.reserved_projected_margin_cents = 0;
  }

void UstsV3Off(UstsV3Book &book)
  {
   book.armed = false;
  }

void UstsV3LoseBook(UstsV3Book &book)
  {
   UstsV3Off(book);
   book.current = false;
  }

bool UstsV3AtCurrentProof(const UstsV3Book &book, const long at_s)
  {
   return book.valid && book.current && book.active_id == 0 && UstsV3Bounded(at_s)
          && book.proof_s >= 0 && book.proof_s <= at_s && at_s - book.proof_s <= USTS_V3_MAX_AGE;
  }

ENUM_USTS_V3_PHASE UstsV3Phase(const UstsV3Book &book, const long at_s)
  {
   if(!UstsV3AtCurrentProof(book, at_s))
      return USTS_V3_RECOVERY_PENDING;
   return book.armed ? USTS_V3_AUTO_FIXTURE : USTS_V3_OFF_CONFIRMED;
  }

bool UstsV3ReconcileMock(UstsV3Book &book, const UstsV3BookProof &proof)
  {
   if(!book.valid || !UstsV3SameScope(book.scope, proof.scope) || !UstsV3Bounded(proof.revision)
      || proof.revision <= book.revision)
      return false;
   book.revision = proof.revision;  // New but incomplete evidence cannot make an older proof current.
   if(!proof.complete || !UstsV3Bounded(proof.at_s) || proof.at_s < book.proof_s
      || !UstsV3Bounded(proof.working_e6) || !UstsV3Bounded(proof.filled_e6) || !UstsV3Bounded(proof.withdrawn_e6)
      || proof.intent_id != book.active_id)
     {
      UstsV3LoseBook(book);
      return false;
     }
   const long accounted = proof.working_e6 + proof.filled_e6 + proof.withdrawn_e6;
   if((book.active_id == 0 && (accounted != 0 || proof.definitive_terminal))
      || (book.active_id != 0 && (accounted != book.original_e6 || proof.filled_e6 < book.filled_floor_e6
                                || proof.withdrawn_e6 < book.withdrawn_floor_e6
                                || (proof.definitive_terminal && proof.working_e6 != 0))))
     {
      UstsV3LoseBook(book);
      return false;
     }
   book.proof_s = proof.at_s;
   book.current = proof.exposure_accounted && proof.protection_known_good;
   if(!book.current)
      UstsV3Off(book);
   if(book.active_id != 0)
     {
      book.filled_floor_e6 = proof.filled_e6;
      book.withdrawn_floor_e6 = proof.withdrawn_e6;
      // A missing/empty working list or a transport receipt is not definitive resolution.
      if(proof.definitive_terminal && book.current)
        {
         book.active_id = 0;
         book.original_e6 = 0;
         book.filled_floor_e6 = 0;
         book.withdrawn_floor_e6 = 0;
         // Filled exposure is already included in the supplied book proof.
         book.reserved_loss_cents = 0;
         book.reserved_projected_margin_cents = 0;
        }
     }
   return true;
  }

bool UstsV3RecordMockIntent(UstsV3Book &book, const long at_s, const long id, const long volume_e6,
                            const long loss_cents, const long projected_margin_cents)
  {
   // Records an already-constructed test fact only. It cannot submit, retry or cancel.
   if(UstsV3Phase(book, at_s) != USTS_V3_AUTO_FIXTURE || !UstsV3Bounded(id) || id <= book.last_id
      || !UstsV3Bounded(volume_e6) || volume_e6 <= 0 || !UstsV3Bounded(loss_cents) || loss_cents <= 0
      || !UstsV3Bounded(projected_margin_cents))
      return false;
   book.last_id = id;
   book.active_id = id;
   book.original_e6 = volume_e6;
   book.reserved_loss_cents = loss_cents;
   book.reserved_projected_margin_cents = projected_margin_cents;
   book.current = false;
   return true;
  }
#endif
