"""Export a self-contained walkthrough generated from the fictional recovery checks."""

import argparse
from dataclasses import asdict, replace
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from EA.Tests.OfflineEntryControl.entry_control_fixture import (
    AccountMark, DAY_SECONDS, EntryControl, PaperBook, PaperOutcome, SCOPE as DAY_SCOPE,
)
from EA.Tests.OfflineRecoveryLab.recovery_ledger import (
    BookProof, Exposure, IntentProof, Ledger, RecoverySession, Reservation, write_checkpoint,
)

ROOT = Path(__file__).resolve().parents[3]
TEMPLATE = ROOT / "Frontend" / "OfflineRecoveryLab" / "recovery_lab.template.html"
SCOPE = "fixture-recovery-usd"


def expect(result, expected):
    if result != expected:
        raise RuntimeError(f"unexpected recovery result: {result!r} versus {expected!r}")


def build_frames():
    frames = []
    paper = PaperBook(1000)
    start = DAY_SECONDS - 10
    fill = Exposure(41, 901, "BTCUSD", 20_000, 48, 220, True)
    daily = EntryControl()
    expect(daily.observe(AccountMark(DAY_SCOPE, 0, 1000, True, True, True)), True)
    expect(daily.observe(AccountMark(DAY_SCOPE, start - 1, 1500, True, True)), True)
    expect(daily.observe(AccountMark(DAY_SCOPE, start, 900, True, True)), True)

    def capture(title, summary, code, request="Off / Paper"):
        ledger = session.ledger
        if ledger is None:
            raise RuntimeError("scenario unexpectedly lost its checkpoint")
        frames.append({
            "title": title, "summary": summary, "code": code, "request": request,
            "phase": session.phase, "revision": ledger.revision, "at_s": session.now_s,
            "daily_veto": session.daily_veto(), "day_peak_cents": session.day.peak_cents,
            "reservations": [asdict(item) for item in ledger.reservations],
            "exposures": [asdict(item) for item in ledger.exposures],
            "reserved": ledger.reserved, "accounted": ledger.accounted, "tracked": ledger.tracked,
            "paper_cents": paper.balance_cents,
        })

    def paper_outcome(item):
        before = path.read_bytes()
        expect(paper.record(item), True)
        expect(path.read_bytes(), before)

    with TemporaryDirectory(prefix="tickframe-recovery-scenario-") as scratch:
        path = Path(scratch) / "notebook.fixture.json"
        head = write_checkpoint(path, Ledger(SCOPE, 10, start, start, 42, daily.checkpoint().decode("ascii"), (
            Reservation(41, "BTCUSD", 30_000, 78, 340), Reservation(42, "ETHUSD", 200_000, 65, 250),
        )))
        session = RecoverySession(path, SCOPE, head, start)
        capture("Two entries unresolved", "Two earlier mock intents still reserve loss and projected margin. This walkthrough starts with those records already in the checkpoint.",
                "checkpoint_loaded")

        expect(session.advance(start + 1), True)
        expect(session.off(), "off_requested")
        proof = IntentProof(SCOPE, 11, start + 1, 41, False, 0, 20_000, 10_000, True)
        expect(session.intent_proof(proof), "receipt_not_final")
        paper_outcome(PaperOutcome("off-example", True, 90, 8, 4, 6))
        capture("Off requested, receipt only", "Off pauses new entries in the fixture. The receipt does not confirm cancellation. Both reservations stay, even as a separate paper estimate is recorded.",
                "receipt_not_final")

        session = RecoverySession(path, SCOPE, session.head, start + 2)
        expect(session.arm(), "arm_blocked_recovery")
        capture("Restart restores both intents", "The new instance opens the closed checkpoint with both IDs and amounts intact. Permission to enter is not restored.",
                "arm_blocked_recovery", "On / Auto")

        expect(session.advance(start + 3), True)
        expect(session.book_proof(BookProof(SCOPE, 12, session.now_s, (), (), True)), "book_unverified")
        capture("An empty list isn’t enough", "The reported working list is empty, but it doesn’t reconcile the two known intents. Neither reservation is removed.",
                "book_unverified")

        expect(session.advance(start + 4), True)
        terminal = replace(proof, revision=13, at_s=session.now_s, complete=True)
        expect(session.intent_proof(replace(terminal, exposure=replace(fill, protected=False))),
               "exposure_or_terminal_unconfirmed")
        paper_outcome(PaperOutcome("restart-example", True, -30, 4, 3, 3))
        capture("A fill appears after Off", "BTCUSD has a late fill, but the fixture hasn’t confirmed its protection. The full reservation stays; the fill isn’t added again on top.",
                "exposure_or_terminal_unconfirmed")

        expect(session.intent_proof(replace(terminal, exposure=fill)), "stale_revision")
        capture("Repeated evidence is ignored", "A message with a revision already seen cannot upgrade the earlier proof or release anything.",
                "stale_revision")

        expect(session.advance(start + 5), True)
        expect(session.intent_proof(replace(terminal, revision=14, at_s=session.now_s, exposure=fill)), "intent_reconciled")
        expect(session.arm(), "arm_blocked_recovery")
        capture("One reconciled, one still open", "Fresh terminal accounting moves the protected BTCUSD fill into the exposure ledger once. The unresolved ETHUSD intent still blocks Auto.",
                "intent_reconciled", "On / Auto")

        expect(session.advance(start + 6), True)
        expect(session.intent_proof(IntentProof(SCOPE, 15, session.now_s, 42, True, 0, 0, 200_000, True)), "intent_reconciled")
        expect(session.arm(), "arm_blocked_recovery")
        capture("Both intents reconciled", "Definitive evidence shows the ETHUSD remainder was withdrawn with no fill. Reservations are now zero, but a complete, fresh book proof is still required.",
                "awaiting_book_proof")

        expect(session.advance(start + 7), True)
        expect(session.observe_day(AccountMark(SCOPE, session.now_s, 1000, True, True)), "day_verified")
        expect(session.book_proof(BookProof(SCOPE, 16, session.now_s, (), (fill,), True)), "book_verified")
        capture("Off confirmed, not flat", "The matching book proof includes the protected BTCUSD position. Off is confirmed for new entries only. The earlier drawdown lock is still in force.",
                "book_verified")

        expect(session.arm(), "arm_blocked_daily_drawdown")
        capture("The daily lock refuses Auto", "A fresh arm cannot bypass the daily drawdown lock, even after equity recovers and both intents are reconciled.",
                "arm_blocked_daily_drawdown", "On / Auto")

        expect(session.advance(DAY_SECONDS), True)
        expect(session.observe_day(AccountMark(SCOPE, session.now_s, 1000, True, True, True)), "day_verified")
        expect(session.arm(), "arm_blocked_recovery")
        capture("A verified new day", "The supplied midnight mark resets the daily lock. It doesn’t remove the open position or carry yesterday’s book confirmation forward.",
                "fresh_book_required")

        expect(session.book_proof(BookProof(SCOPE, 17, session.now_s, (), (fill,), True)), "book_verified")
        capture("Fresh proof, still Off", "The new day’s complete book proof matches the remaining protected exposure. Recovery is complete, but nothing arms by itself.",
                "book_verified")

        expect(session.arm(), "auto_simulated_only")
        expect(session.candidate_veto(42), "id_already_seen")
        capture("Fresh simulated arm", "The fixture accepts an explicit arm with current evidence and a verified day. The old IDs stay retired. This walkthrough cannot send an order.",
                "auto_simulated_only", "On / Auto")

    expect([len(frame["reservations"]) for frame in frames], [2] * 6 + [1] + [0] * 6)
    expect([frame["phase"] for frame in frames], ["reconcile_pending"] * 8 + ["off_confirmed"] * 2
           + ["reconcile_pending", "off_confirmed", "simulated_auto"])
    expect([frames[i]["paper_cents"] for i in (0, 2, 4, 12)], [1000, 1072, 1032, 1032])
    expect([frames[i]["tracked"] for i in (2, 4, 6, 12)], [(143, 590), (143, 590), (113, 470), (48, 220)])
    return frames


def html_bytes():
    template = TEMPLATE.read_text(encoding="utf-8")
    if template.count("__RECOVERY_FRAMES__") != 1:
        raise RuntimeError("expected exactly one fixture-data placeholder")
    data = json.dumps(build_frames(), ensure_ascii=True, separators=(",", ":"))
    return template.replace("__RECOVERY_FRAMES__", data.replace("<", "\\u003c")).encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.suffix.lower() != ".html":
        parser.error("output must have an .html extension")
    payload = html_bytes()
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with args.output.open("xb") as handle:
        handle.write(payload)
    print(f"Offline HTML: {args.output}\nSHA-256: {sha256(payload).hexdigest()}")


if __name__ == "__main__":
    main()
