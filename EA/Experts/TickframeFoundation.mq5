#property strict
#property version   "0.1.0"
#property description "Tickframe Stage 2 compile-only foundation; intentionally cannot run."

// IMPORTANT PROJECT GATE:
// This file is a compile-only scaffold. It is not the trading EA.
// Stage 1 operator evidence T0-T2 must be completed before the T7 MetaEditor
// compile task is issued. Never attach or execute this file.
//
// This scaffold intentionally contains no terminal/account/symbol/quote reads,
// no network calls, no order APIs, no position modifications and no timer.
// OnInit returns INIT_FAILED so an accidental attach cannot start an EA instance.

int OnInit()
  {
   Print("Tickframe compile-only foundation: execution disabled; do not attach.");
   return(INIT_FAILED);
  }

void OnDeinit(const int reason)
  {
   // No runtime state exists in this compile-only scaffold.
  }

void OnTick()
  {
  }

