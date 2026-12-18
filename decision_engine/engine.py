from __future__ import annotations

from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from .models import (
    DecisionInput,
    DecisionOutput,
    MarketBenchmark,
    RankedOption,
    WeatherAssessment,
    WeatherDay,
)

PAISE = Decimal("0.01")


def _money(amount: Decimal) -> Decimal:
    return amount.quantize(PAISE, rounding=ROUND_HALF_UP)


def _weather_risk(day: WeatherDay) -> tuple[int, str, str]:
    # This is a transparent operational heuristic for field/road conditions,
    # not a crop-loss or market-price prediction.
    code = day.weather_code
    thunderstorm = code in {95, 96, 99}
    probability = day.precipitation_probability_max
    rain_mm = day.precipitation_sum_mm
    if thunderstorm or rain_mm >= Decimal(20) or (probability >= 70 and rain_mm >= Decimal(10)):
        return (
            2,
            "high",
            "Forecast indicates heavy rain or thunderstorm risk for field/road operations.",
        )
    if rain_mm >= Decimal(3) or (probability >= 50 and rain_mm >= Decimal(1)):
        return (
            1,
            "moderate",
            "Forecast indicates some rain; check field access and loading conditions.",
        )
    return 0, "low", "Forecast is relatively favorable for field access and transport."


def _choose_sale_date(data: DecisionInput) -> tuple[WeatherDay | None, str | None, str]:
    if not data.weather_forecast:
        return None, None, "No forecast supplied; date suitability cannot be assessed."
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    earliest = max(today, data.listing.harvest_date or today)
    last_allowed = min(
        today + timedelta(days=2), earliest + timedelta(days=data.storage_days_available)
    )
    eligible = [day for day in data.weather_forecast if earliest <= day.date <= last_allowed]
    if not eligible:
        return None, None, "No forecast date fits harvest readiness and the stated storage window."
    chosen = min(eligible, key=lambda day: (_weather_risk(day)[0], day.date))
    _, risk, reason = _weather_risk(chosen)
    return chosen, risk, reason


def _transport_cost(distance_km: Decimal | None, data: DecisionInput) -> Decimal | None:
    if distance_km is None:
        return None
    distance_cost = distance_km * data.transport.rate_per_km_inr
    trip = max(distance_cost, data.transport.minimum_trip_fare_inr)
    return _money(trip * data.transport.round_trip_multiplier + data.transport.loading_cost_inr)


def _same_grade(left: str, right: str) -> bool:
    return " ".join(left.casefold().split()) == " ".join(right.casefold().split())


def analyze_listing(
    data: DecisionInput, source_warnings: list[str] | None = None, sources: list[str] | None = None
) -> DecisionOutput:
    warnings = list(source_warnings or [])
    assumptions = [
        "Only firm, explicitly confirmed offers that cover the full lot and match its grade are ranked.",
        "Transport is estimated as max(route distance × local rate, minimum trip fare), then round-trip multiplier and loading cost are applied.",
        "Buyer-pickup offers carry zero farmer-paid route transport unless the offer separately reports farmer costs.",
        "Weather affects only the suggested operating date; no future market-price increase or decrease is predicted.",
        "Market modal prices are indicative benchmarks, not confirmed trader offers or guaranteed sale prices.",
    ]
    if sources:
        assumptions.append("Live data sources: " + ", ".join(sources) + ".")
    if not data.weather_forecast:
        warnings.append("No weather data is available; trader ranking uses offer economics only.")

    selected_weather, weather_risk, weather_reason = _choose_sale_date(data)
    weather_assessment = WeatherAssessment(
        selected_date=selected_weather.date if selected_weather else None,
        risk=weather_risk,
        precipitation_probability_max=(
            selected_weather.precipitation_probability_max if selected_weather else None
        ),
        precipitation_sum_mm=selected_weather.precipitation_sum_mm if selected_weather else None,
        reason=weather_reason,
    )
    if data.weather_forecast and selected_weather is None:
        warnings.append(weather_reason)

    markets_by_id = {market.market_id: market for market in data.markets}
    ranked: list[tuple[Decimal, Decimal, int, RankedOption]] = []
    skipped: dict[str, int] = {}
    for offer in data.trader_offers:
        reason = None
        market = markets_by_id.get(offer.market_id)
        firm = offer.firm if offer.firm is not None else bool(offer.firm_quote)
        confirmed = (
            offer.confirmed if offer.confirmed is not None else offer.confirms_quantity_and_grade
        )
        accepted_quantity = offer.quantity_quintal
        accepted_grade = offer.quality_grade
        if offer.confirms_quantity_and_grade is True:
            accepted_quantity = accepted_quantity or data.listing.quantity_quintal
            accepted_grade = accepted_grade or data.listing.quality_grade
        if market is None:
            reason = "unknown_market"
        elif not confirmed or not firm:
            reason = "not_firm_and_confirmed"
        elif offer.intent and offer.intent != "offer_terms":
            reason = "not_an_offer_terms_event"
        elif offer.confidence is not None and offer.confidence < 0.65:
            reason = "low_extraction_confidence"
        elif accepted_quantity is None or accepted_quantity < data.listing.quantity_quintal:
            reason = "insufficient_quantity"
        elif accepted_grade is None or not _same_grade(accepted_grade, data.listing.quality_grade):
            reason = "grade_mismatch"
        elif offer.valid_until and selected_weather and offer.valid_until < selected_weather.date:
            reason = "offer_expires_before_recommended_date"
        if reason:
            skipped[reason] = skipped.get(reason, 0) + 1
            continue
        assert market is not None
        if offer.farmer_transport_cost_total_inr is not None:
            transport_cost = _money(offer.farmer_transport_cost_total_inr)
            transport_basis = (
                "buyer pickup"
                if offer.pickup_available and transport_cost == 0
                else "trader-stated farmer transport cost"
            )
        elif offer.pickup_available:
            transport_cost = Decimal(0)
            transport_basis = "buyer pickup"
        else:
            transport_cost = _transport_cost(market.distance_km, data)
            transport_basis = "configured route-rate estimate"
        if transport_cost is None:
            skipped["missing_route_distance"] = skipped.get("missing_route_distance", 0) + 1
            continue
        gross = offer.offered_price_per_quintal * data.listing.quantity_quintal
        handling_and_deductions = offer.handling_cost_total_inr + offer.deductions_total_inr
        other_costs = handling_and_deductions + offer.other_farmer_costs_total_inr
        net = gross - transport_cost - other_costs
        net_per_quintal = net / data.listing.quantity_quintal
        if (
            data.listing.minimum_price_per_quintal is not None
            and net_per_quintal < data.listing.minimum_price_per_quintal
        ):
            skipped["below_farmer_minimum_after_costs"] = (
                skipped.get("below_farmer_minimum_after_costs", 0) + 1
            )
            continue
        reasons = [
            f"Firm price ₹{_money(offer.offered_price_per_quintal)}/quintal for the full lot.",
            f"Farmer-paid transport is ₹{transport_cost} ({transport_basis}).",
        ]
        if handling_and_deductions or offer.other_farmer_costs_total_inr:
            reasons.append(
                f"Includes stated deductions and other farmer costs of ₹{_money(other_costs)} for the lot."
            )
        if offer.payment_delay_days:
            reasons.append(f"Payment delay stated as {offer.payment_delay_days} day(s).")
        if weather_reason and selected_weather:
            reasons.append(weather_reason)
        option = RankedOption(
            rank=0,
            option_type="trader_offer",
            trader_id=offer.trader_id,
            trader_name=offer.business_name or offer.trader_name,
            market_id=market.market_id,
            market_name=market.market_name,
            offered_price_per_quintal_inr=_money(offer.offered_price_per_quintal),
            gross_total_inr=_money(gross),
            transport_cost_estimate_inr=transport_cost,
            transport_cost_basis=transport_basis,
            deductions_total_inr=_money(handling_and_deductions),
            other_costs_total_inr=_money(offer.other_farmer_costs_total_inr),
            estimated_net_total_inr=_money(net),
            estimated_net_per_quintal_inr=_money(net_per_quintal),
            recommended_sale_date=selected_weather.date if selected_weather else None,
            weather_risk=weather_risk,
            firm=firm,
            reasons=reasons,
        )
        reliability_tiebreak = offer.reliability_score or Decimal(0)
        ranked.append((net, reliability_tiebreak, -offer.payment_delay_days, option))

    ranked.sort(key=lambda row: (row[0], row[1], row[2]), reverse=True)
    recommendations = [
        row[3].model_copy(update={"rank": rank})
        for rank, row in enumerate(ranked[: data.recommendation_count], 1)
    ]
    if skipped:
        warnings.append(
            "Some offers were excluded from recommendations: "
            + ", ".join(
                f"{count} {reason.replace('_', ' ')}" for reason, count in sorted(skipped.items())
            )
            + "."
        )
    if not recommendations:
        warnings.append(
            "No offer met all ranking requirements; do not infer that the listing has no buyers."
        )

    benchmarks: list[MarketBenchmark] = []
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    for market in data.markets:
        notes: list[str] = []
        transport_cost = _transport_cost(market.distance_km, data)
        freshness = "missing"
        age_days = None
        if market.price_observed_on:
            age_days = max(0, (today - market.price_observed_on).days)
            freshness = "fresh" if age_days <= data.market_price_max_age_days else "stale"
        if market.modal_price_per_quintal is None:
            notes.append("No market price provided.")
        if market.distance_km is None:
            notes.append("No route distance; transport-adjusted value unavailable.")
        net_benchmark = None
        if market.modal_price_per_quintal is not None and transport_cost is not None:
            if freshness == "stale":
                notes.append(f"Price is {age_days} days old; excluded from net benchmark.")
            elif freshness == "missing":
                notes.append(
                    "Observation date missing; excluded from net benchmark until freshness is verified."
                )
            else:
                net_benchmark = _money(
                    market.modal_price_per_quintal * data.listing.quantity_quintal
                    - transport_cost
                    - market.fees_total_inr
                )
                notes.append("Indicative market benchmark; not a firm buyer offer.")
        benchmarks.append(
            MarketBenchmark(
                market_id=market.market_id,
                market_name=market.market_name,
                distance_km=market.distance_km,
                modal_price_per_quintal_inr=market.modal_price_per_quintal,
                estimated_transport_cost_inr=transport_cost,
                estimated_net_total_inr=net_benchmark,
                price_observed_on=market.price_observed_on,
                freshness=freshness,
                notes=notes,
            )
        )

    if data.listing.minimum_price_per_quintal is not None:
        assumptions.append(
            "The private farmer minimum is used only to exclude offers whose estimated net per-quintal value is lower."
        )
    return DecisionOutput(
        listing_id=data.listing.listing_id,
        recommendations=recommendations,
        market_benchmarks=benchmarks,
        weather_assessment=weather_assessment,
        warnings=warnings,
        assumptions=assumptions,
    )
