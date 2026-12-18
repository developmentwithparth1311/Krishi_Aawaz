from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .models import Coordinates, DecisionInput, MarketCandidate, WeatherDay

HEIGIT_BASE_URL = "https://api.heigit.org"
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


class DataSourceError(RuntimeError):
    pass


@dataclass(frozen=True)
class EnrichmentResult:
    decision_input: DecisionInput
    warnings: list[str]
    sources: list[str]


def _request_json(
    url: str, *, method: str = "GET", body: dict | None = None, api_key: str | None = None
) -> dict:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    if api_key:
        headers["Authorization"] = api_key
    request = Request(url, data=data, headers=headers, method=method)
    try:
        with urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        raise DataSourceError(f"Request failed for {url.split('?')[0]}: {exc}") from exc


def _geocode(query: str, api_key: str) -> tuple[Coordinates, str, float | None]:
    url = f"{HEIGIT_BASE_URL}/pelias/v1/search?{urlencode({'text': query, 'size': 1})}"
    payload = _request_json(url, api_key=api_key)
    features = payload.get("features") or []
    if not features:
        raise DataSourceError(f"Could not geocode location: {query}")
    feature = features[0]
    coords = feature.get("geometry", {}).get("coordinates", [])
    if len(coords) < 2:
        raise DataSourceError(f"Geocoder returned no coordinates for: {query}")
    props = feature.get("properties", {})
    confidence = props.get("confidence")
    label = props.get("label") or query
    return (
        Coordinates(longitude=float(coords[0]), latitude=float(coords[1])),
        label,
        (float(confidence) if confidence is not None else None),
    )


def _route_distance(origin: Coordinates, destination: Coordinates, api_key: str) -> float:
    url = f"{HEIGIT_BASE_URL}/openrouteservice/v2/directions/driving-car"
    payload = _request_json(
        url,
        method="POST",
        api_key=api_key,
        body={
            "coordinates": [
                [origin.longitude, origin.latitude],
                [destination.longitude, destination.latitude],
            ],
            "instructions": False,
        },
    )
    routes = payload.get("routes") or []
    if not routes:
        raise DataSourceError("Routing API returned no route")
    return float(routes[0]["summary"]["distance"]) / 1000


def _forecast(location: Coordinates) -> list[WeatherDay]:
    query = urlencode(
        {
            "latitude": location.latitude,
            "longitude": location.longitude,
            "daily": "precipitation_probability_max,precipitation_sum,weather_code",
            "forecast_days": 3,
            "timezone": "Asia/Kolkata",
        }
    )
    payload = _request_json(f"{OPEN_METEO_URL}?{query}")
    daily = payload.get("daily") or {}
    dates = daily.get("time") or []
    return [
        WeatherDay(
            date=dates[index],
            precipitation_probability_max=(
                daily.get("precipitation_probability_max") or [0] * len(dates)
            )[index]
            or 0,
            precipitation_sum_mm=(daily.get("precipitation_sum") or [0] * len(dates))[index] or 0,
            weather_code=(daily.get("weather_code") or [None] * len(dates))[index],
        )
        for index in range(len(dates))
    ]


def enrich_with_live_apis(data: DecisionInput, api_key: str | None) -> EnrichmentResult:
    warnings: list[str] = []
    sources: list[str] = []
    listing = data.listing

    farm_coords = (
        Coordinates(latitude=listing.latitude, longitude=listing.longitude)
        if listing.latitude is not None and listing.longitude is not None
        else None
    )
    if farm_coords is None and api_key:
        place = f"{listing.village}, {listing.district}, {listing.state}, India"
        try:
            farm_coords, resolved, confidence = _geocode(place, api_key)
            sources.append("HeiGIT Pelias geocoder")
            warnings.append(
                f"Farm location geocoded as {resolved}; confirm this is the correct village/farm area."
            )
            if confidence is not None and confidence < 0.6:
                warnings.append(
                    "Farm geocoding confidence is low; use a verified map pin for a better distance estimate."
                )
        except DataSourceError as exc:
            warnings.append(f"Farm geocoding unavailable: {exc}")

    if farm_coords is not None and api_key:
        updated_markets: list[MarketCandidate] = []
        for market in data.markets:
            candidate = market
            market_coords = (
                Coordinates(latitude=market.latitude, longitude=market.longitude)
                if market.latitude is not None and market.longitude is not None
                else None
            )
            if market_coords is None:
                place = f"{market.market_name}, {market.district}, {market.state}, India"
                try:
                    market_coords, resolved, confidence = _geocode(place, api_key)
                    candidate = market.model_copy(
                        update={
                            "latitude": market_coords.latitude,
                            "longitude": market_coords.longitude,
                        }
                    )
                    warnings.append(
                        f"Market {market.market_name} geocoded as {resolved}; verify its trading gate."
                    )
                    if confidence is not None and confidence < 0.6:
                        warnings.append(f"Geocoding confidence is low for {market.market_name}.")
                    if "HeiGIT Pelias geocoder" not in sources:
                        sources.append("HeiGIT Pelias geocoder")
                except DataSourceError as exc:
                    warnings.append(
                        f"No coordinates for {market.market_name}; using supplied distance if available ({exc})."
                    )
            if market_coords is not None:
                try:
                    km = _route_distance(farm_coords, market_coords, api_key)
                    # ``model_copy(update=...)`` does not validate/coerce updates.
                    # Keep this as Decimal because the engine multiplies route
                    # distances by Decimal-valued transport rates.
                    candidate = candidate.model_copy(
                        update={"distance_km": Decimal(str(round(km, 2)))}
                    )
                    if "HeiGIT OpenRouteService routing" not in sources:
                        sources.append("HeiGIT OpenRouteService routing")
                except (DataSourceError, KeyError, TypeError, ValueError) as exc:
                    warnings.append(
                        f"Route lookup failed for {market.market_name}; using supplied distance if available ({exc})."
                    )
            if candidate.distance_km is None:
                warnings.append(
                    f"No route distance available for {market.market_name}; it will not be cost-ranked."
                )
            updated_markets.append(candidate)
        data = data.model_copy(update={"markets": updated_markets})

    if farm_coords is not None and not data.weather_forecast:
        try:
            forecast = _forecast(farm_coords)
            data = data.model_copy(update={"weather_forecast": forecast})
            sources.append("Open-Meteo 3-day forecast")
        except DataSourceError as exc:
            warnings.append(f"Weather lookup unavailable: {exc}")
    elif farm_coords is None:
        warnings.append(
            "Weather forecast not fetched: add farm latitude/longitude or configure ROUTING_API_KEY for geocoding."
        )

    return EnrichmentResult(data, warnings, sources)
