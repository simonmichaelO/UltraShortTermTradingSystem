#property strict
// Source-only offline compile fixture. No terminal/account reads and no sending.
#include <USTS\Execution\UstsPaperExecution.mqh>
int OnInit() { return(INIT_FAILED); }
void OnDeinit(const int reason) { }
void OnTick() { }
