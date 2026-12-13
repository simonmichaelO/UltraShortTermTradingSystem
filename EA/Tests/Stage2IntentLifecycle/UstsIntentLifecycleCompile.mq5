#property description "Tickframe no-send intent/lifecycle header type-check only; never execute in MT5."
#include <USTS\Recovery\UstsFoundationLifecycle.mqh>

// Type-check handoff only. No lifecycle, proposal, file or terminal operation.
void OnStart()
  {
  }
