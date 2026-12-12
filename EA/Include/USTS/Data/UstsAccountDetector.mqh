#ifndef USTS_S2_ACCOUNT_DETECTOR_MQH
#define USTS_S2_ACCOUNT_DETECTOR_MQH

// Stage 2 foundation, increment 1: account detection and mode classification.
//
// NON-SENDING BY CONSTRUCTION. This header contains no order, trade, terminal,
// network or file function of any kind. It classifies SUPPLIED account facts —
// in tests they are fixture values; in the later instrumented build the caller
// (and only the caller) fills the facts struct from terminal reads and passes
// it in. The classification never fetches anything itself, so the same decision
// table is testable portably before any MetaEditor compile exists.
//
// Authoritative sources for the rules encoded here:
//   Documentation/MasterSpecification.md — hedging account required; the EA must
//     detect the account's margin/position mode; retail hedging WITH opposite
//     position permission is the only approved mode (ProjectRecord D-039 restates
//     it); the project is non-live by default, so a real-money account is refused
//     rather than adapted to.
//   Documentation/Installation/OperatorEvidenceTasks.md — T5: the mode and the
//     opposite-position permission must be OBSERVED on the actual account; this
//     detector classifies what it is given and records which fields the caller
//     claimed as observed versus unknown. It never assumes hedging.
//
// Fixed refusal order (each refusal names its own gate; the first mismatch wins):
//   1 facts_incomplete  — an unknown field is never treated as a pass
//   2 margin_mode       — only retail hedging continues
//   3 trade_mode        — only demo continues (contest and real are refused)
//   4 opposite_position — hedging mode without the permission is refused
//   5 figures           — leverage, balance/equity/free-margin sanity
// Anything else is USTS_S2_ACCOUNT_APPROVED, which approves the CLASSIFICATION
// only: it is not arming, not authorisation and not permission to trade.

#define USTS_S2_MODE_UNKNOWN      (-1)
// ACCOUNT_TRADE_MODE_* values, restated so this header has no terminal dependency.
#define USTS_S2_TRADE_DEMO        0
#define USTS_S2_TRADE_CONTEST     1
#define USTS_S2_TRADE_REAL        2
// ACCOUNT_MARGIN_MODE_* values.
#define USTS_S2_MARGIN_RETAIL_NETTING   0
#define USTS_S2_MARGIN_EXCHANGE         1
#define USTS_S2_MARGIN_RETAIL_HEDGING   2

#define USTS_S2_MAX_LEVERAGE      3000
#define USTS_S2_CURRENCY_LEN      16

enum ENUM_USTS_S2_ACCOUNT_VERDICT
  {
   USTS_S2_ACCOUNT_APPROVED = 0,      // classification only; arms nothing
   USTS_S2_FACTS_INCOMPLETE,          // an input fact is unknown/unset
   USTS_S2_MARGIN_MODE_REFUSED,       // netting or exchange margin mode
   USTS_S2_TRADE_MODE_REFUSED,        // contest or real money
   USTS_S2_OPPOSITE_NOT_PERMITTED,    // hedging mode, opposite positions not permitted
   USTS_S2_FIGURES_REFUSED            // leverage/equity/margin figures unusable
  };

struct UstsS2AccountFacts
  {
   int               trade_mode;        // USTS_S2_TRADE_* or USTS_S2_MODE_UNKNOWN
   int               margin_mode;       // USTS_S2_MARGIN_* or USTS_S2_MODE_UNKNOWN
   int               opposite_allowed;  // 1 permitted, 0 not permitted, -1 unknown
   long              leverage;          // account leverage, e.g. 500
   long              balance_cents;     // whole cents
   long              equity_cents;      // whole cents
   long              free_margin_cents; // whole cents
   string            currency;          // account currency as observed
   bool              currency_observed; // false => currency is assumed, not read
  };

struct UstsS2AccountVerdict
  {
   ENUM_USTS_S2_ACCOUNT_VERDICT verdict;
   int               observed_margin_mode;  // echoed for the record
   int               observed_trade_mode;   // echoed for the record
   bool              hedging_with_opposite; // the only approved combination
   bool              currency_is_observed;  // unknown currency stays a recorded gap
  };

void UstsS2InitFacts(UstsS2AccountFacts &f)
  {
   f.trade_mode        = USTS_S2_MODE_UNKNOWN;
   f.margin_mode       = USTS_S2_MODE_UNKNOWN;
   f.opposite_allowed  = USTS_S2_MODE_UNKNOWN;
   f.leverage          = 0;
   f.balance_cents     = 0;
   f.equity_cents      = 0;
   f.free_margin_cents = 0;
   f.currency          = "";
   f.currency_observed = false;
  }

void UstsS2InitVerdict(UstsS2AccountVerdict &v)
  {
   v.verdict               = USTS_S2_FACTS_INCOMPLETE;
   v.observed_margin_mode  = USTS_S2_MODE_UNKNOWN;
   v.observed_trade_mode   = USTS_S2_MODE_UNKNOWN;
   v.hedging_with_opposite = false;
   v.currency_is_observed  = false;
  }

// Pure classification. Reads only the supplied struct; calls nothing.
ENUM_USTS_S2_ACCOUNT_VERDICT UstsS2ClassifyAccount(const UstsS2AccountFacts &f,
                                                   UstsS2AccountVerdict &v)
  {
   UstsS2InitVerdict(v);
   v.observed_margin_mode = f.margin_mode;
   v.observed_trade_mode  = f.trade_mode;
   v.currency_is_observed = f.currency_observed;

   // 1. An unknown fact is never a pass. trade_mode, margin_mode and the
   //    opposite-position permission are all mandatory observations (T5).
   if(f.trade_mode == USTS_S2_MODE_UNKNOWN
      || f.margin_mode == USTS_S2_MODE_UNKNOWN
      || f.opposite_allowed == USTS_S2_MODE_UNKNOWN)
     {
      v.verdict = USTS_S2_FACTS_INCOMPLETE;
      return(v.verdict);
     }
   if(f.trade_mode != USTS_S2_TRADE_DEMO
      && f.trade_mode != USTS_S2_TRADE_CONTEST
      && f.trade_mode != USTS_S2_TRADE_REAL)
     {
      v.verdict = USTS_S2_FACTS_INCOMPLETE;
      return(v.verdict);
     }
   if(f.margin_mode != USTS_S2_MARGIN_RETAIL_NETTING
      && f.margin_mode != USTS_S2_MARGIN_EXCHANGE
      && f.margin_mode != USTS_S2_MARGIN_RETAIL_HEDGING)
     {
      v.verdict = USTS_S2_FACTS_INCOMPLETE;
      return(v.verdict);
     }
   if(f.opposite_allowed != 0 && f.opposite_allowed != 1)
     {
      v.verdict = USTS_S2_FACTS_INCOMPLETE;
      return(v.verdict);
     }

   // 2. Margin mode: only retail hedging continues. Netting cannot hold the
   //    simultaneous independent BUY and SELL positions the specification
   //    requires; exchange mode is out of scope.
   if(f.margin_mode != USTS_S2_MARGIN_RETAIL_HEDGING)
     {
      v.verdict = USTS_S2_MARGIN_MODE_REFUSED;
      return(v.verdict);
     }

   // 3. Trade mode: non-live by default. Real money is refused here and stays
   //    refused until a separate live authorisation exists; contest accounts
   //    have their own rules and are refused as unverified scope.
   if(f.trade_mode != USTS_S2_TRADE_DEMO)
     {
      v.verdict = USTS_S2_TRADE_MODE_REFUSED;
      return(v.verdict);
     }

   // 4. Hedging mode WITHOUT the opposite-position permission is not the
   //    approved combination (D-039): refuse rather than adapt.
   if(f.opposite_allowed != 1)
     {
      v.verdict = USTS_S2_OPPOSITE_NOT_PERMITTED;
      return(v.verdict);
     }

   // 5. Figures. Leverage must be a sane positive integer; equity and free
   //    margin must be non-negative; equity above balance is normal (floating
   //    profit) and is NOT refused here — floating figures belong to the
   //    floating-target semantics, not to account classification.
   if(f.leverage < 1 || f.leverage > USTS_S2_MAX_LEVERAGE)
     {
      v.verdict = USTS_S2_FIGURES_REFUSED;
      return(v.verdict);
     }
   if(f.balance_cents < 0 || f.equity_cents < 0 || f.free_margin_cents < 0)
     {
      v.verdict = USTS_S2_FIGURES_REFUSED;
      return(v.verdict);
     }
   if(f.free_margin_cents > f.equity_cents)
     {
      // Free margin exceeding equity means either an unsettled credit or a
      // mis-read; classification refuses rather than interpreting it.
      v.verdict = USTS_S2_FIGURES_REFUSED;
      return(v.verdict);
     }

   // An unobserved currency does not refuse the classification — the account
   // can be demo+hedging+permitted with the currency still to be recorded —
   // but the gap travels with the verdict so nothing downstream can mistake
   // an assumed currency for an observed one.
   v.hedging_with_opposite = true;
   v.verdict               = USTS_S2_ACCOUNT_APPROVED;
   return(v.verdict);
  }

#endif // USTS_S2_ACCOUNT_DETECTOR_MQH
