# MetaTrader 5 Expert Advisor

There is no runnable EA code in Stage 1. `Experts/` will hold the chart-attached entry point. `Include/USTS/` namespaces the modules so they can be copied to the MT5 data folder's `MQL5/Include/USTS/` without colliding with other projects. `Tests/` will hold native fixtures and verification tools. Stage 2 starts with monitoring and a non-sending execution interface. Do not copy this scaffold into MT5 yet.

[Offline symbol and lot-size checks](../Documentation/Testing/OfflineSymbolSizingChecks.md) in `Tests/OfflineSymbolSizing/` are synthetic reference tests only. They use the Python standard library; no EA, terminal calls, real broker data, or order path are included. Their expected outcomes can later serve as fixtures for separately compiled native MQL5 tests.
