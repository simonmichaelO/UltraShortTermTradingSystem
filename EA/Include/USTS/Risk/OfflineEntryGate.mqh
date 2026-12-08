#ifndef USTS_OFFLINE_ENTRY_GATE_MQH
#define USTS_OFFLINE_ENTRY_GATE_MQH

#include <USTS\Recovery\OfflineEntryReconcile.mqh>

// All times, amounts, windows and flags here are supplied test facts, not terminal data.
#define USTS_V3_DAY_SECONDS 86400
#define USTS_V3_MAX_SPREAD 8

enum ENUM_USTS_V3_VETO
  {
   USTS_V3_FITS_FIXTURE = 0,
   USTS_V3_WRONG_SCOPE,
   USTS_V3_NOT_SELECTED,
   USTS_V3_DAY_LOCKED,
   USTS_V3_DAY_UNVERIFIED,
   USTS_V3_BOOK_UNVERIFIED,
   USTS_V3_NOT_ARMED,
   USTS_V3_MAPPING_REJECTED,
   USTS_V3_SESSION_BLOCKED,
   USTS_V3_QUOTE_UNUSABLE,
   USTS_V3_SPREAD_WIDE,
   USTS_V3_CALENDAR_UNVERIFIED,
   USTS_V3_VOLUME_REFUSED,
   USTS_V3_COST_UNVERIFIED,
   USTS_V3_SINGLE_RISK,
   USTS_V3_AGGREGATE_RISK,
   USTS_V3_MARGIN_RISK
  };

enum ENUM_USTS_V3_SESSION
  {
   USTS_V3_SESSION_UNKNOWN = 0,
   USTS_V3_SESSION_OPEN,
   USTS_V3_SESSION_CLOSED,
   USTS_V3_SESSION_CLOSE_ONLY,
   USTS_V3_SESSION_QUOTE_ONLY,
   USTS_V3_SESSION_MAINTENANCE
  };

struct UstsV3Day
  {
   UstsOfflineScope scope;
   long boundary_s;
   long latest_s;
   long start_cents;
   long peak_cents;
   long equity_cents;
   bool known;
   bool coverage;
   bool drawdown;
   bool target;
  };

struct UstsV3Mark
  {
   UstsOfflineScope scope;
   long at_s;
   long equity_cents;
   bool clock_verified;
   bool coverage_verified;
   bool midnight_verified;
  };

struct UstsV3QuoteWindow
  {
   UstsOfflineScope scope;
   string exact_name;
   long at_s;
   long quote_s;
   long starts_s;
   long ends_s;
   ENUM_USTS_V3_SESSION mode;
   bool session_verified;
   bool calendar_healthy;
   long spread_ticks;
  };

struct UstsV3Cost
  {
   UstsOfflineScope scope;
   string exact_name;
   long at_s;
   long min_e6;
   long step_e6;
   long candidate_e6;
   long stop_loss_before_costs_cents;
   long spread_cents;
   long slippage_cents;
   long fees_and_funding_cents;
   long existing_risk_cents;
   long projected_used_margin_cents;
   long extra_margin_stress_cents;
  };

void UstsV3InitDay(UstsV3Day &day, const UstsOfflineScope &scope)
  {
   day.scope.fixture_id = scope.fixture_id;
   day.scope.currency = scope.currency;
   day.boundary_s = -1;
   day.latest_s = -1;
   day.start_cents = 0;
   day.peak_cents = 0;
   day.equity_cents = 0;
   day.known = false;
   day.coverage = false;
   day.drawdown = false;
   day.target = false;
  }

void UstsV3LoseCoverage(UstsV3Day &day, UstsV3Book &book)
  {
   day.coverage = false;
   UstsV3LoseBook(book);
  }

bool UstsV3ObserveMark(UstsV3Day &day, UstsV3Book &book, const UstsV3Mark &mark)
  {
   if(!book.valid || !UstsV3SameScope(book.scope, day.scope) || !UstsV3SameScope(day.scope, mark.scope)
      || !mark.clock_verified || !UstsV3Bounded(mark.at_s) || mark.at_s <= day.latest_s
      || mark.equity_cents < -USTS_V3_LIMIT || mark.equity_cents > USTS_V3_LIMIT)
     {
      UstsV3LoseCoverage(day, book);
      return false;
     }
   day.latest_s = mark.at_s;
   if(!day.known || mark.at_s >= day.boundary_s + USTS_V3_DAY_SECONDS)
     {
      if(!mark.midnight_verified || !mark.coverage_verified || mark.at_s % USTS_V3_DAY_SECONDS != 0 || mark.equity_cents <= 0)
        {
         UstsV3LoseCoverage(day, book);
         return false;
        }
      day.known = true;
      day.coverage = true;
      day.boundary_s = mark.at_s;
      day.start_cents = mark.equity_cents;
      day.peak_cents = mark.equity_cents;
      day.equity_cents = mark.equity_cents;
      day.drawdown = false;
      day.target = false;
      UstsV3LoseBook(book);  // A verified new broker day is not arming or pending-entry reconciliation.
      return true;
     }
   if(!day.coverage || !mark.coverage_verified)
     {
      UstsV3LoseCoverage(day, book);
      return false;
     }
   day.equity_cents = mark.equity_cents;
   if(day.equity_cents > day.peak_cents)
      day.peak_cents = day.equity_cents;
   day.drawdown = day.drawdown || (day.peak_cents - day.equity_cents) * 100 >= day.peak_cents * 40;
   day.target = day.target || day.equity_cents >= day.start_cents * 16;
   if(day.drawdown || day.target)
      UstsV3Off(book);
   return true;
  }

ENUM_USTS_V3_VETO UstsV3ControlVeto(const UstsV3Book &book, const UstsV3Day &day, const long at_s)
  {
   if(!UstsV3SameScope(book.scope, day.scope))
      return USTS_V3_WRONG_SCOPE;
   if(day.drawdown || day.target)
      return USTS_V3_DAY_LOCKED;
   if(!day.known || !day.coverage || !UstsV3Bounded(at_s) || at_s < day.latest_s
      || at_s >= day.boundary_s + USTS_V3_DAY_SECONDS || at_s - day.latest_s > USTS_V3_MAX_AGE)
      return USTS_V3_DAY_UNVERIFIED;
   if(!UstsV3AtCurrentProof(book, at_s) || book.proof_s < day.boundary_s)
      return USTS_V3_BOOK_UNVERIFIED;
   return USTS_V3_FITS_FIXTURE;
  }

bool UstsV3ArmFixture(UstsV3Book &book, const UstsV3Day &day, const long at_s)
  {
   book.armed = UstsV3ControlVeto(book, day, at_s) == USTS_V3_FITS_FIXTURE;
   return book.armed;
  }

bool UstsV3VolumeOnGrid(const long volume_e6, const long min_e6, const long step_e6)
  {
   return UstsV3Bounded(volume_e6) && UstsV3Bounded(min_e6) && UstsV3Bounded(step_e6)
          && step_e6 > 0 && min_e6 > 0 && min_e6 % step_e6 == 0
          && volume_e6 >= min_e6 && volume_e6 % step_e6 == 0;
  }

bool UstsV3CloseFitsGrid(const long held_e6, const long close_e6, const long min_e6, const long step_e6)
  {
   if(!UstsV3VolumeOnGrid(held_e6, min_e6, step_e6) || !UstsV3VolumeOnGrid(close_e6, min_e6, step_e6) || close_e6 > held_e6)
      return false;
   return close_e6 == held_e6 || UstsV3VolumeOnGrid(held_e6 - close_e6, min_e6, step_e6);
  }

ENUM_USTS_V3_VETO UstsV3Evaluate(const string requested, const UstsV3Book &book, const UstsV3Day &day,
                                 const UstsOfflineProfileV2 &profile, const UstsOfflineCatalog &catalog,
                                 const UstsV3QuoteWindow &market, const UstsV3Cost &cost)
  {
   if(!UstsV3SameScope(book.scope, profile.scope) || !UstsV3SameScope(book.scope, market.scope)
      || !UstsV3SameScope(book.scope, cost.scope))
      return USTS_V3_WRONG_SCOPE;
   if(!UstsOfflineExact(requested, book.selected))
      return USTS_V3_NOT_SELECTED;
   const ENUM_USTS_V3_VETO control = UstsV3ControlVeto(book, day, market.at_s);
   if(control != USTS_V3_FITS_FIXTURE)
      return control;
   if(!book.armed)
      return USTS_V3_NOT_ARMED;
   const UstsOfflineMapResult match = UstsResolveOfflineSymbolV2(requested, profile, catalog);
   if(match.status != USTS_OFFLINE_MAPPED || !UstsOfflineExact(market.exact_name, catalog.rows[match.catalog_index].exact_name))
      return USTS_V3_MAPPING_REJECTED;
   if(!market.session_verified || market.mode != USTS_V3_SESSION_OPEN || !UstsV3Bounded(market.starts_s)
      || !UstsV3Bounded(market.ends_s) || market.at_s < market.starts_s || market.at_s >= market.ends_s)
      return USTS_V3_SESSION_BLOCKED;
   if(!UstsV3Bounded(market.quote_s) || market.quote_s < market.starts_s || market.quote_s > market.at_s
      || market.at_s - market.quote_s > USTS_V3_MAX_AGE || !UstsV3Bounded(market.spread_ticks))
      return USTS_V3_QUOTE_UNUSABLE;
   if(market.spread_ticks > USTS_V3_MAX_SPREAD)
      return USTS_V3_SPREAD_WIDE;
   if(!market.calendar_healthy)
      return USTS_V3_CALENDAR_UNVERIFIED;
   // Test precisely this hypothetical minimum: no rounding up or resizing a stop.
   if(!UstsV3VolumeOnGrid(cost.candidate_e6, cost.min_e6, cost.step_e6) || cost.candidate_e6 != cost.min_e6)
      return USTS_V3_VOLUME_REFUSED;
   if(!UstsOfflineExact(cost.exact_name, market.exact_name) || cost.at_s != market.at_s
      || !UstsV3Bounded(cost.stop_loss_before_costs_cents) || cost.stop_loss_before_costs_cents == 0
      || !UstsV3Bounded(cost.spread_cents) || !UstsV3Bounded(cost.slippage_cents) || !UstsV3Bounded(cost.fees_and_funding_cents)
      || !UstsV3Bounded(cost.existing_risk_cents) || !UstsV3Bounded(cost.projected_used_margin_cents)
      || !UstsV3Bounded(cost.extra_margin_stress_cents) || day.equity_cents <= 0)
      return USTS_V3_COST_UNVERIFIED;
   const long loss = cost.stop_loss_before_costs_cents + cost.spread_cents + cost.slippage_cents + cost.fees_and_funding_cents;
   if(loss * 100 > day.equity_cents * 10)
      return USTS_V3_SINGLE_RISK;
   if((cost.existing_risk_cents + loss) * 100 > day.equity_cents * 40)
      return USTS_V3_AGGREGATE_RISK;
   if((cost.projected_used_margin_cents + cost.extra_margin_stress_cents) * 100 > day.equity_cents * 70)
      return USTS_V3_MARGIN_RISK;
   return USTS_V3_FITS_FIXTURE;
  }
#endif
