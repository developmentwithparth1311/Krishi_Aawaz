from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, model_validator


class Coordinates(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class FarmListing(BaseModel):
    """Fields align with the Edesy confirmed-listing/Bolna handoff contract."""

    listing_id: str = ""
    crop: str
    crop_local_name: str = ""
    variety: str = ""
    quantity_quintal: Decimal = Field(gt=0)
    quality_grade: str
    harvest_date: date | None = None
    village: str
    district: str
    state: str
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    pickup_preferred: bool | None = None
    pickup_arrangement: str | None = None
    minimum_price_per_quintal: Decimal | None = Field(default=None, gt=0)
    preferred_language: str | None = None

    @model_validator(mode="after")
    def coordinates_are_paired(self) -> FarmListing:
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("latitude and longitude must be supplied together")
        return self


class MarketCandidate(BaseModel):
    market_id: str
    market_name: str
    district: str = ""
    state: str = ""
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    distance_km: Decimal | None = Field(default=None, ge=0)
    modal_price_per_quintal: Decimal | None = Field(default=None, gt=0)
    fees_total_inr: Decimal = Field(default=Decimal(0), ge=0)
    price_observed_on: date | None = None

    @model_validator(mode="after")
    def coordinates_are_paired(self) -> MarketCandidate:
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("market latitude and longitude must be supplied together")
        return self


class TraderOffer(BaseModel):
    """Normalized Bolna fields plus optional explicit quantity/grade fields."""

    trader_id: str
    trader_name: str
    business_name: str = ""
    market_id: str
    offered_price_per_quintal: Decimal = Field(
        gt=0, validation_alias=AliasChoices("offered_price_per_quintal", "price_per_quintal")
    )
    quantity_quintal: Decimal | None = Field(default=None, gt=0)
    quality_grade: str | None = None
    pickup_available: bool
    farmer_transport_cost_total_inr: Decimal | None = Field(
        default=None,
        ge=0,
        validation_alias=AliasChoices(
            "farmer_transport_cost_total_inr", "farmer_transport_cost_total"
        ),
    )
    handling_cost_total_inr: Decimal = Field(
        default=Decimal(0),
        ge=0,
        validation_alias=AliasChoices("handling_cost_total_inr", "handling_cost_total"),
    )
    deductions_total_inr: Decimal = Field(default=Decimal(0), ge=0)
    other_farmer_costs_total_inr: Decimal = Field(default=Decimal(0), ge=0)
    payment_delay_days: int = Field(default=0, ge=0)
    reliability_score: Decimal | None = Field(default=None, ge=1, le=5)
    firm: bool | None = None
    confirmed: bool | None = None
    firm_quote: bool | None = None
    confirms_quantity_and_grade: bool | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)
    intent: str | None = None
    valid_until: date | None = None


class TransportPolicy(BaseModel):
    """Transparent approximate freight assumptions, all configurable per region."""

    rate_per_km_inr: Decimal = Field(gt=0)
    minimum_trip_fare_inr: Decimal = Field(default=Decimal(0), ge=0)
    round_trip_multiplier: Decimal = Field(default=Decimal(1), gt=0, le=3)
    loading_cost_inr: Decimal = Field(default=Decimal(0), ge=0)
    vehicle_class: str = "local goods vehicle"


class WeatherDay(BaseModel):
    date: date
    precipitation_probability_max: int = Field(default=0, ge=0, le=100)
    precipitation_sum_mm: Decimal = Field(default=Decimal(0), ge=0)
    weather_code: int | None = None


class DecisionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    listing: FarmListing
    markets: list[MarketCandidate] = Field(min_length=1)
    trader_offers: list[TraderOffer] = Field(default_factory=list)
    transport: TransportPolicy
    weather_forecast: list[WeatherDay] = Field(default_factory=list)
    storage_days_available: int = Field(default=0, ge=0, le=7)
    recommendation_count: int = Field(default=3, ge=1, le=3)
    market_price_max_age_days: int = Field(default=3, ge=0, le=90)


class RankedOption(BaseModel):
    rank: int
    option_type: str
    trader_id: str | None = None
    trader_name: str | None = None
    market_id: str
    market_name: str
    offered_price_per_quintal_inr: Decimal
    gross_total_inr: Decimal
    transport_cost_estimate_inr: Decimal
    transport_cost_basis: str
    deductions_total_inr: Decimal
    other_costs_total_inr: Decimal
    estimated_net_total_inr: Decimal
    estimated_net_per_quintal_inr: Decimal
    recommended_sale_date: date | None = None
    weather_risk: str | None = None
    firm: bool | None = None
    reasons: list[str]


class MarketBenchmark(BaseModel):
    market_id: str
    market_name: str
    distance_km: Decimal | None
    modal_price_per_quintal_inr: Decimal | None
    estimated_transport_cost_inr: Decimal | None
    estimated_net_total_inr: Decimal | None
    price_observed_on: date | None
    freshness: str
    notes: list[str]


class WeatherAssessment(BaseModel):
    selected_date: date | None
    risk: str | None
    precipitation_probability_max: int | None
    precipitation_sum_mm: Decimal | None
    reason: str


class DecisionOutput(BaseModel):
    listing_id: str
    currency: str = "INR"
    recommendations: list[RankedOption]
    market_benchmarks: list[MarketBenchmark]
    weather_assessment: WeatherAssessment
    warnings: list[str]
    assumptions: list[str]
