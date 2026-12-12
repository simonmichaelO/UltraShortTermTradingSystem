# Stage 2 compile-only source guard

`EA/Experts/TickframeFoundation.mq5` is a deliberately non-runnable MQL5 scaffold.
Its `OnInit` returns `INIT_FAILED`; its tick handler is empty; it contains no account,
symbol, quote, network, order or position-mutation calls.

The Python test checks only source text. It is **not** a MetaEditor compile, terminal
execution, broker test or proof of an operational EA.

The project's `OperatorEvidenceTasks.md` controls T7. Do not compile this file until
T0-T2 have been completed and T7 is issued. Never attach or execute the resulting
`.ex5`. Do not add order APIs to this scaffold as a shortcut around Stage 1 or Stage 5.

