"""Single-writer recovery fixture. No terminal adapter, orders or market inputs."""

from dataclasses import asdict, dataclass, replace
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from EA.Tests.OfflineEntryControl.entry_control_fixture import (
    AccountMark, DAY_SECONDS, EntryControl, SCOPE as DAY_SCOPE, unique_fields,
)
from EA.Tests.OfflineWeekendEligibility.weekend_fixture import CANONICAL


FORMAT = "tickframe-offline-recovery-v1"
MAX_FILE = 16_384
MAX_VALUE = 1_000_000_000
MAX_INTENTS = 8
MAX_AGE_S = 3  # Fictional seconds; neither a timeout policy nor a clock reading.


class InvalidCheckpoint(ValueError):
    pass


def whole(value, minimum=0, maximum=MAX_VALUE):
    return type(value) is int and minimum <= value <= maximum


@dataclass(frozen=True, slots=True)
class Reservation:
    intent_id: int
    instrument: str
    volume_e6: int
    loss_cents: int
    margin_cents: int
    filled_e6: int = 0
    withdrawn_e6: int = 0


@dataclass(frozen=True, slots=True)
class Exposure:
    # The bounded fixture uses at most one distinct open position per settled intent.
    intent_id: int
    position_id: int
    instrument: str
    volume_e6: int
    loss_cents: int
    margin_cents: int
    protected: bool


@dataclass(frozen=True, slots=True)
class Ledger:
    scope: str
    revision: int
    as_of_s: int
    proof_s: int
    max_intent_id: int
    day_state: str
    reservations: tuple[Reservation, ...]
    exposures: tuple[Exposure, ...] = ()

    @property
    def reserved(self) -> tuple[int, int]:
        return (sum(row.loss_cents for row in self.reservations), sum(row.margin_cents for row in self.reservations))

    @property
    def accounted(self) -> tuple[int, int]:
        return (sum(row.loss_cents for row in self.exposures), sum(row.margin_cents for row in self.exposures))

    @property
    def tracked(self) -> tuple[int, int]:
        return (self.reserved[0] + self.accounted[0], self.reserved[1] + self.accounted[1])


@dataclass(frozen=True, slots=True)
class Head:
    # Passed from the fixture writer independently of the file being recovered.
    revision: int
    digest: str


@dataclass(frozen=True, slots=True)
class IntentProof:
    scope: str
    revision: int
    at_s: int
    intent_id: int
    complete: bool
    working_e6: int
    filled_e6: int
    withdrawn_e6: int
    terminal: bool
    exposure: Exposure | None = None


@dataclass(frozen=True, slots=True)
class BookProof:
    scope: str
    revision: int
    at_s: int
    pending_ids: tuple[int, ...]
    exposures: tuple[Exposure, ...]
    complete: bool


def valid_exposure(row) -> bool:
    return (type(row) is Exposure and row.instrument in CANONICAL
            and whole(row.intent_id, 1) and whole(row.position_id, 1) and whole(row.volume_e6, 1)
            and whole(row.loss_cents) and whole(row.margin_cents) and row.protected is True)


def validate(ledger: Ledger) -> None:
    if (type(ledger) is not Ledger or type(ledger.scope) is not str
            or re.fullmatch(r"fixture-[a-z0-9-]{1,32}", ledger.scope) is None
            or not whole(ledger.revision) or not whole(ledger.max_intent_id)
            or not whole(ledger.as_of_s) or not whole(ledger.proof_s, maximum=ledger.as_of_s)
            or type(ledger.day_state) is not str or len(ledger.day_state) > 2048
            or type(ledger.reservations) is not tuple or type(ledger.exposures) is not tuple
            or len(ledger.reservations) + len(ledger.exposures) > MAX_INTENTS):
        raise InvalidCheckpoint("invalid recovery ledger")
    try:
        day_state = ledger.day_state.encode("ascii")
        day = EntryControl.restore(day_state)
        if day.checkpoint() != day_state or json.loads(day_state)["seen_s"] > ledger.as_of_s:
            raise InvalidCheckpoint("invalid day checkpoint")
    except (UnicodeError, ValueError, TypeError, RecursionError) as exc:
        raise InvalidCheckpoint("invalid day checkpoint") from exc

    ids = set()
    previous = 0
    for row in ledger.reservations:
        if (type(row) is not Reservation or row.instrument not in CANONICAL or not whole(row.intent_id, 1)
                or not previous < row.intent_id <= ledger.max_intent_id
                or not whole(row.volume_e6, 1) or not whole(row.loss_cents, 1) or not whole(row.margin_cents)
                or not whole(row.filled_e6) or not whole(row.withdrawn_e6)
                or row.filled_e6 + row.withdrawn_e6 > row.volume_e6):
            raise InvalidCheckpoint("invalid reserved intent")
        previous = row.intent_id
        ids.add(row.intent_id)
    previous = 0
    positions = set()
    for row in ledger.exposures:
        if (not valid_exposure(row) or not previous < row.intent_id <= ledger.max_intent_id
                or row.intent_id in ids or row.position_id in positions):
            raise InvalidCheckpoint("invalid or double-counted exposure")
        previous = row.intent_id
        positions.add(row.position_id)


def canonical_json(value) -> bytes:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def read_checkpoint(path: Path, scope: str, expected: Head | None) -> Ledger:
    if (type(expected) is not Head or not whole(expected.revision) or type(expected.digest) is not str
            or re.fullmatch(r"[0-9a-f]{64}", expected.digest) is None):
        raise InvalidCheckpoint("missing independent checkpoint head")
    with path.open("rb") as handle:
        payload = handle.read(MAX_FILE + 1)
    if len(payload) > MAX_FILE:
        raise InvalidCheckpoint("checkpoint too large")
    try:
        envelope = json.loads(payload.decode("ascii"), object_pairs_hook=unique_fields)
        if type(envelope) is not dict or set(envelope) != {"format", "data", "digest"} or envelope["format"] != FORMAT:
            raise InvalidCheckpoint("wrong checkpoint envelope")
        data = envelope["data"]
        if sha256(canonical_json(data)).hexdigest() != envelope["digest"] or envelope["digest"] != expected.digest:
            raise InvalidCheckpoint("checkpoint changed or does not match expected head")
        if (type(data) is not dict or set(data) != set(Ledger.__dataclass_fields__) or data["scope"] != scope
                or data["revision"] != expected.revision or type(data["reservations"]) is not list
                or type(data["exposures"]) is not list):
            raise InvalidCheckpoint("wrong checkpoint fields, scope or revision")
        data["reservations"] = tuple(Reservation(**row) for row in data["reservations"])
        data["exposures"] = tuple(Exposure(**row) for row in data["exposures"])
        ledger = Ledger(**data)
        validate(ledger)
        return ledger
    except (ValueError, TypeError, RecursionError) as exc:
        raise InvalidCheckpoint("unusable recovery checkpoint") from exc


def replace_scratch_file(path: Path, payload: bytes) -> None:
    """Publish validated fixture bytes through one same-directory replacement."""
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix=path.name + ".", delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def write_checkpoint(path: Path, ledger: Ledger) -> Head:
    """Replace one scratch file; does not implement native or power-loss durability."""
    validate(ledger)
    data = asdict(ledger)
    digest = sha256(canonical_json(data)).hexdigest()
    payload = canonical_json({"format": FORMAT, "data": data, "digest": digest})
    if len(payload) > MAX_FILE:
        raise InvalidCheckpoint("checkpoint too large")
    replace_scratch_file(path, payload)
    return Head(ledger.revision, digest)


class RecoverySession:
    """Consume bounded simulated facts. There is no submit, retry, close or cancel method."""

    def __init__(self, path: Path, scope: str, expected: Head | None, at_s: int):
        self.path = path
        self.scope = scope
        self.head = expected
        self.opened_s = self.now_s = at_s
        self.armed = False
        self._book_s: int | None = None
        self._day_s: int | None = None
        self.fault: str | None = None
        self.ledger: Ledger | None = None
        try:
            remembered = read_checkpoint(path, scope, expected)
            if not whole(at_s, remembered.as_of_s):
                raise InvalidCheckpoint("restart clock precedes checkpoint")
            self.ledger = remembered
        except (InvalidCheckpoint, OSError):
            self.fault = "checkpoint_unavailable"

    def off(self):
        self.armed = False
        return "off_requested"

    def _lose_book(self):
        self.armed = False
        self._book_s = None

    def _fresh(self, observed_s):
        return (observed_s is not None and self.opened_s < observed_s <= self.now_s <= observed_s + MAX_AGE_S
                and self.now_s // DAY_SECONDS == observed_s // DAY_SECONDS)

    def advance(self, at_s: int) -> bool:
        if self.fault:
            return False
        if not whole(at_s, self.now_s):
            self.fault = "fixture_clock_unverified"
            self._lose_book()
            return False
        self.now_s = at_s
        if not self._fresh(self._book_s):
            self._lose_book()
        if not self._fresh(self._day_s):
            self._day_s = None
            self.armed = False
        return True

    @property
    def phase(self):
        if self.fault or self.ledger is None:
            return "restore_blocked"
        if self.ledger.reservations or not self._fresh(self._book_s):
            return "reconcile_pending"
        return "simulated_auto" if self.armed else "off_confirmed"

    @property
    def day(self):
        return None if self.ledger is None else EntryControl.restore(self.ledger.day_state.encode("ascii")).day

    def daily_veto(self):
        day = self.day
        if day is not None and day.drawdown_latched:
            return "daily_drawdown"
        if day is not None and day.target_latched:
            return "daily_target"
        if day is None or not day.coverage_complete or not self._fresh(self._day_s):
            return "broker_day_unverified"
        return None

    def _commit(self, result, **changes):
        candidate = replace(self.ledger, as_of_s=self.now_s, **changes)
        try:
            head = write_checkpoint(self.path, candidate)
        except (OSError, InvalidCheckpoint):
            self.fault = "checkpoint_write_failed"
            self._lose_book()
            return self.fault
        self.ledger, self.head = candidate, head
        return result

    def observe_day(self, mark: AccountMark):
        if self.ledger is None or self.fault:
            return "recovery_blocked"
        model = EntryControl.restore(self.ledger.day_state.encode("ascii"))
        old_day = model.day
        valid = (type(mark) is AccountMark and mark.scope == self.scope and whole(mark.broker_second)
                 and self.opened_s < mark.broker_second == self.now_s and whole(mark.equity_cents, -MAX_VALUE)
                 and model.observe(replace(mark, scope=DAY_SCOPE)))
        if not valid:
            model.record_gap()
        if not valid or old_day is None or model.day.midnight_s != old_day.midnight_s:
            self._lose_book()
        result = self._commit("day_verified" if valid else "broker_day_unverified",
                              day_state=model.checkpoint().decode("ascii"))
        self._day_s = self.now_s if result == "day_verified" else None
        if self.daily_veto():
            self.armed = False
        return result

    def _take(self, proof, proof_type):
        if self.ledger is None or self.fault:
            return "recovery_blocked"
        if type(proof) is not proof_type:
            self._lose_book()
            return "invalid_proof"
        if proof.scope != self.scope:
            return "foreign_proof"
        if not whole(proof.revision):
            self._lose_book()
            return "invalid_proof"
        if proof.revision <= self.ledger.revision:
            return "stale_revision"
        self._lose_book()  # New evidence cannot prolong an older licence to enter.
        if not whole(proof.at_s, self.ledger.proof_s) or not self._fresh(proof.at_s):
            return self._commit("stale_or_future_proof", revision=proof.revision)
        return None

    def intent_proof(self, proof: IntentProof):
        veto = self._take(proof, IntentProof)
        if veto:
            return veto
        changes = {"revision": proof.revision, "proof_s": proof.at_s}
        row = next((item for item in self.ledger.reservations if item.intent_id == proof.intent_id), None)
        if not whole(proof.intent_id, 1) or row is None:
            return self._commit("unknown_intent", **changes)
        if proof.complete is not True:
            return self._commit("receipt_not_final", **changes)
        if (not all(whole(n) for n in (proof.working_e6, proof.filled_e6, proof.withdrawn_e6))
                or proof.working_e6 + proof.filled_e6 + proof.withdrawn_e6 != row.volume_e6
                or proof.filled_e6 < row.filled_e6 or proof.withdrawn_e6 < row.withdrawn_e6
                or type(proof.terminal) is not bool or (proof.terminal and proof.working_e6 != 0)):
            return self._commit("inconsistent_intent_proof", **changes)
        fill = proof.exposure
        accounted = (valid_exposure(fill) and fill.intent_id == row.intent_id and fill.instrument == row.instrument
                     and fill.volume_e6 == proof.filled_e6
                     and all(item.position_id != fill.position_id for item in self.ledger.exposures)
                     if proof.filled_e6 else fill is None)
        if proof.terminal and accounted:
            exposures = self.ledger.exposures if fill is None else tuple(
                sorted((*self.ledger.exposures, fill), key=lambda item: item.intent_id))
            return self._commit("intent_reconciled", **changes, exposures=exposures,
                                reservations=tuple(item for item in self.ledger.reservations if item != row))
        uncertain = replace(row, filled_e6=proof.filled_e6, withdrawn_e6=proof.withdrawn_e6)
        return self._commit("exposure_or_terminal_unconfirmed", **changes,
                            reservations=tuple(uncertain if item == row else item for item in self.ledger.reservations))

    def book_proof(self, proof: BookProof):
        veto = self._take(proof, BookProof)
        if veto:
            return veto
        pending = tuple(row.intent_id for row in self.ledger.reservations)
        verified = (proof.complete is True and type(proof.pending_ids) is tuple
                    and len(pending) == len(proof.pending_ids) and pending == proof.pending_ids
                    and all(whole(n, 1) for n in proof.pending_ids) and type(proof.exposures) is tuple
                    and len(self.ledger.exposures) == len(proof.exposures)
                    and all(valid_exposure(row) for row in proof.exposures)
                    and self.ledger.exposures == proof.exposures)
        result = self._commit("book_verified" if verified else "book_unverified",
                              revision=proof.revision, proof_s=proof.at_s)
        if result == "book_verified":
            self._book_s = proof.at_s
        return result

    def arm(self):
        self.armed = False
        if self.phase in ("restore_blocked", "reconcile_pending"):
            return "arm_blocked_recovery"
        veto = self.daily_veto()
        if veto:
            return f"arm_blocked_{veto}"
        self.armed = True
        return "auto_simulated_only"

    def candidate_veto(self, intent_id):
        """Checks the fixture's recovery/ID gate only, not market eligibility or size."""
        if self.ledger is None or self.fault:
            return "recovery_blocked"
        if not whole(intent_id, 1) or intent_id <= self.ledger.max_intent_id:
            return "id_already_seen"
        return None if self.phase == "simulated_auto" and not self.daily_veto() else "not_armed_or_reconciled"
