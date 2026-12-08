"""Synthetic entry-control and paper-ledger checks only. No platform adapter."""

from dataclasses import asdict, dataclass, replace
import json


SCOPE = "fixture-entry-control-usd"
DAY_SECONDS = 86_400
MAX_DRAWDOWN_PERCENT = 40
TARGET_EQUITY_MULTIPLE = 16
CHECKPOINT_BYTES = 2_048


@dataclass(frozen=True, slots=True)
class AccountMark:
    scope: str
    broker_second: int
    equity_cents: int
    clock_verified: bool
    coverage_verified: bool
    midnight_verified: bool = False


@dataclass(frozen=True, slots=True)
class Day:
    midnight_s: int
    start_cents: int
    peak_cents: int
    last_equity_cents: int
    drawdown_latched: bool
    target_latched: bool
    coverage_complete: bool


def drawdown_reached(peak: int, equity: int) -> bool:
    return (peak - equity) * 100 >= peak * MAX_DRAWDOWN_PERCENT


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate checkpoint field")
    return fields


def valid_day(day: Day, seen_s: int) -> bool:
    return (
        all(type(n) is int for n in (day.midnight_s, day.start_cents, day.peak_cents, day.last_equity_cents))
        and all(type(flag) is bool for flag in (day.drawdown_latched, day.target_latched, day.coverage_complete))
        and 0 <= day.midnight_s <= seen_s and day.midnight_s % DAY_SECONDS == 0
        and (not day.coverage_complete or seen_s < day.midnight_s + DAY_SECONDS)
        and 0 < day.start_cents <= day.peak_cents and day.last_equity_cents <= day.peak_cents
        and (day.drawdown_latched or not drawdown_reached(day.peak_cents, day.last_equity_cents))
        and day.target_latched == (day.peak_cents >= day.start_cents * TARGET_EQUITY_MULTIPLE)
    )


class EntryControl:
    """In-memory fixture; consuming a mark is never an order or a broker acknowledgement."""

    def __init__(self):
        self.day: Day | None = None
        self._seen_s = -1
        self._fresh = False
        self._reconciled = False
        self._armed = False

    def turn_off(self) -> None:
        self._armed = False

    def record_gap(self) -> None:
        self.turn_off()
        self._fresh = self._reconciled = False
        if self.day is not None:
            self.day = replace(self.day, coverage_complete=False)

    def observe(self, mark: AccountMark) -> bool:
        if (not isinstance(mark, AccountMark) or mark.scope != SCOPE or mark.clock_verified is not True
                or type(mark.broker_second) is not int or mark.broker_second < 0
                or type(mark.equity_cents) is not int or mark.broker_second <= self._seen_s):
            self.record_gap()
            return False
        self._seen_s = mark.broker_second
        day = self.day
        if day is None or mark.broker_second >= day.midnight_s + DAY_SECONDS:
            # Require explicit evidence of a new start, never infer one from a date change.
            if (mark.broker_second % DAY_SECONDS or mark.midnight_verified is not True
                    or mark.coverage_verified is not True or mark.equity_cents <= 0):
                self.record_gap()
                return False
            self.turn_off()
            self._reconciled = False
            self.day = Day(mark.broker_second, mark.equity_cents, mark.equity_cents, mark.equity_cents,
                           False, False, True)
        else:
            # Conservative fixture rule: a known gap cannot be unticked by a later quote.
            if not day.coverage_complete or mark.coverage_verified is not True:
                self.record_gap()
                return False
            peak = max(day.peak_cents, mark.equity_cents)
            self.day = replace(
                day, peak_cents=peak, last_equity_cents=mark.equity_cents,
                drawdown_latched=day.drawdown_latched or drawdown_reached(peak, mark.equity_cents),
                target_latched=day.target_latched or mark.equity_cents >= day.start_cents * TARGET_EQUITY_MULTIPLE,
            )
            if self.day.drawdown_latched or self.day.target_latched:
                self.turn_off()
        self._fresh = True
        return True

    def reconcile_fixture(self, confirmed: bool) -> None:
        self._reconciled = confirmed is True and self._fresh
        if not self._reconciled:
            self.turn_off()

    def risk_vetoes(self) -> tuple[str, ...]:
        day = self.day
        return tuple(code for blocked, code in (
            (day is not None and day.drawdown_latched, "daily_drawdown"),
            (day is not None and day.target_latched, "daily_target"),
            (day is None or not day.coverage_complete or not self._fresh, "broker_day_unverified"),
            (not self._reconciled, "reconciliation_pending"),
        ) if blocked)

    def arm_auto(self) -> bool:
        self._armed = not self.risk_vetoes()
        return self._armed

    def entry_control_vetoes(self) -> tuple[str, ...]:
        # Other trading gates are deliberately outside this fixture.
        return self.risk_vetoes() + (() if self._armed else ("not_armed",))

    def checkpoint(self) -> bytes:
        # The operator's arm and reconciliation are intentionally not serialised.
        return json.dumps({"version": 1, "scope": SCOPE, "seen_s": self._seen_s,
                           "day": None if self.day is None else asdict(self.day)},
                          sort_keys=True, separators=(",", ":")).encode("ascii")

    @classmethod
    def restore(cls, payload: bytes | None):
        model = cls()
        if type(payload) is not bytes or len(payload) > CHECKPOINT_BYTES:
            return model
        try:
            data = json.loads(payload.decode("ascii"), object_pairs_hook=unique_fields)
            if (not isinstance(data, dict) or set(data) != {"version", "scope", "seen_s", "day"}
                    or type(data["version"]) is not int or data["version"] != 1 or data["scope"] != SCOPE
                    or type(data["seen_s"]) is not int or data["seen_s"] < -1):
                return model
            day = None if data["day"] is None else Day(**data["day"])
            if day is not None and not valid_day(day, data["seen_s"]):
                return model
        except (UnicodeError, ValueError, TypeError, RecursionError):
            return model
        model.day, model._seen_s = day, data["seen_s"]
        return model


@dataclass(frozen=True, slots=True)
class PaperOutcome:
    key: str
    usable_fixture_data: bool
    gross_before_costs_cents: int
    spread_cents: int
    commission_cents: int
    slippage_cents: int

    @property
    def net_cents(self) -> int:
        return self.gross_before_costs_cents - self.spread_cents - self.commission_cents - self.slippage_cents


class PaperBook:
    """A separate virtual notebook of supplied estimates; it never receives account marks."""

    provenance = "PAPER / SIMULATED"

    def __init__(self, starting_cents: int):
        if type(starting_cents) is not int or starting_cents <= 0:
            raise ValueError("invalid virtual balance")
        self._starting_cents = starting_cents
        self._items: dict[str, PaperOutcome] = {}

    def record(self, item: PaperOutcome) -> bool:
        if (not isinstance(item, PaperOutcome) or item.usable_fixture_data is not True
                or type(item.key) is not str or not 1 <= len(item.key) <= 64 or item.key in self._items
                or type(item.gross_before_costs_cents) is not int
                or any(type(cost) is not int or cost < 0 for cost in
                       (item.spread_cents, item.commission_cents, item.slippage_cents))):
            return False
        self._items[item.key] = item
        return True

    @property
    def balance_cents(self) -> int:
        return self._starting_cents + sum(item.net_cents for item in self._items.values())
