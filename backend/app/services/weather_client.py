from datetime import date, timedelta
from typing import Any

import httpx
from cachetools import TTLCache

from app.schemas.weather import (
    CurrentWeatherResponse,
    DailyForecastItem,
    ForecastResponse,
    HistoricalDayItem,
    HistoricalSummary,
    HistoricalWeatherResponse,
    HourlyForecastItem,
    LocationResult,
)
from app.utils.formatters import compute_historical_summary, interpret_wmo_code, safe_round

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"


class LocationNotFoundError(Exception):
    """Raised when a city name cannot be resolved to coordinates."""


class WeatherServiceError(Exception):
    """Raised when the upstream weather service fails or returns invalid data."""


class WeatherClient:
    """Async Open-Meteo API client with TTL caching."""

    def __init__(
        self,
        timeout: float = 10.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._timeout = timeout
        self._transport = transport
        self._geocode_cache: TTLCache[str, list[LocationResult]] = TTLCache(maxsize=256, ttl=3600)
        self._current_cache: TTLCache[str, CurrentWeatherResponse] = TTLCache(maxsize=256, ttl=300)
        self._forecast_cache: TTLCache[str, ForecastResponse] = TTLCache(maxsize=128, ttl=900)
        self._historical_cache: TTLCache[str, HistoricalWeatherResponse] = TTLCache(maxsize=128, ttl=3600)

    def clear_cache(self) -> None:
        self._geocode_cache.clear()
        self._current_cache.clear()
        self._forecast_cache.clear()
        self._historical_cache.clear()

    async def _get_json(self, url: str, params: dict[str, Any]) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(timeout=self._timeout, transport=self._transport) as client:
                response = await client.get(url, params=params)
                response.raise_for_status()
                return response.json()
        except httpx.TimeoutException as exc:
            raise WeatherServiceError("Weather service timed out. Please try again.") from exc
        except httpx.HTTPStatusError as exc:
            raise WeatherServiceError(
                f"Weather service returned HTTP {exc.response.status_code}."
            ) from exc
        except httpx.RequestError as exc:
            raise WeatherServiceError("Unable to reach weather service.") from exc
        except ValueError as exc:
            raise WeatherServiceError("Weather service returned invalid JSON.") from exc

    async def geocode_city(self, query: str, count: int = 5) -> list[LocationResult]:
        """Resolve a city search string into matching geographic locations."""
        normalized = query.strip().lower()
        if not normalized:
            raise ValueError("City query must not be empty.")

        cache_key = f"{normalized}:{count}"
        if cache_key in self._geocode_cache:
            return self._geocode_cache[cache_key]

        data = await self._get_json(
            GEOCODING_URL,
            {"name": query.strip(), "count": count, "language": "en", "format": "json"},
        )
        raw_results = data.get("results") or []
        locations = [
            LocationResult(
                name=item["name"],
                region=item.get("admin1"),
                country=item.get("country"),
                latitude=item["latitude"],
                longitude=item["longitude"],
                timezone=item.get("timezone"),
            )
            for item in raw_results
        ]
        self._geocode_cache[cache_key] = locations
        return locations

    async def resolve_location(
        self,
        city: str | None = None,
        lat: float | None = None,
        lon: float | None = None,
    ) -> LocationResult:
        """Resolve either a city name or an explicit lat/lon coordinate pair."""
        if city and city.strip():
            matches = await self.geocode_city(city.strip(), count=1)
            if not matches:
                raise LocationNotFoundError(f"Location '{city.strip()}' was not found.")
            return matches[0]
        if lat is not None and lon is not None:
            return LocationResult(
                name=f"{lat:.3f}, {lon:.3f}",
                latitude=lat,
                longitude=lon,
                timezone="auto",
            )
        raise ValueError("Provide either 'city' or both 'lat' and 'lon'.")

    @staticmethod
    def _coord_key(location: LocationResult, extra: str = "") -> str:
        base = f"{location.latitude:.3f}:{location.longitude:.3f}"
        return f"{base}:{extra}" if extra else base

    async def get_current_weather(
        self,
        city: str | None = None,
        lat: float | None = None,
        lon: float | None = None,
    ) -> CurrentWeatherResponse:
        """Fetch current weather conditions including rain probability."""
        location = await self.resolve_location(city=city, lat=lat, lon=lon)
        cache_key = self._coord_key(location)
        if cache_key in self._current_cache:
            return self._current_cache[cache_key]

        data = await self._get_json(
            FORECAST_URL,
            {
                "latitude": location.latitude,
                "longitude": location.longitude,
                "current": (
                    "temperature_2m,relative_humidity_2m,apparent_temperature,"
                    "precipitation,weather_code,wind_speed_10m"
                ),
                "hourly": "precipitation_probability",
                "forecast_days": 1,
                "timezone": "auto",
            },
        )

        current = data.get("current") or {}
        if not current:
            raise WeatherServiceError("Missing current weather data in upstream response.")

        rain_prob = self._extract_current_rain_probability(current.get("time"), data.get("hourly") or {})
        code = current.get("weather_code")
        condition, icon_key = interpret_wmo_code(code)

        if not location.timezone and data.get("timezone"):
            location = location.model_copy(update={"timezone": data["timezone"]})

        result = CurrentWeatherResponse(
            location=location,
            observed_at=current.get("time", ""),
            temperature_c=safe_round(current.get("temperature_2m")),
            feels_like_c=safe_round(current.get("apparent_temperature")),
            humidity_pct=safe_round(current.get("relative_humidity_2m")),
            wind_speed_kmh=safe_round(current.get("wind_speed_10m")),
            precipitation_mm=safe_round(current.get("precipitation")),
            rain_probability_pct=safe_round(rain_prob),
            weather_code=code,
            condition=condition,
            icon_key=icon_key,
        )
        self._current_cache[cache_key] = result
        return result

    @staticmethod
    def _extract_current_rain_probability(
        current_time: str | None, hourly: dict[str, Any]
    ) -> float | None:
        times = hourly.get("time") or []
        probs = hourly.get("precipitation_probability") or []
        if not times or not probs:
            return None
        if current_time:
            hour_prefix = current_time[:13]
            for idx, ts in enumerate(times):
                if str(ts).startswith(hour_prefix) and idx < len(probs):
                    return probs[idx]
        return probs[0]

    async def get_forecast(
        self,
        city: str | None = None,
        lat: float | None = None,
        lon: float | None = None,
        days: int = 7,
    ) -> ForecastResponse:
        """Fetch daily (1–16 days) and next-24h hourly forecasts."""
        if not 1 <= days <= 16:
            raise ValueError("Forecast 'days' must be between 1 and 16.")

        location = await self.resolve_location(city=city, lat=lat, lon=lon)
        cache_key = self._coord_key(location, f"days={days}")
        if cache_key in self._forecast_cache:
            return self._forecast_cache[cache_key]

        data = await self._get_json(
            FORECAST_URL,
            {
                "latitude": location.latitude,
                "longitude": location.longitude,
                "daily": (
                    "weather_code,temperature_2m_max,temperature_2m_min,"
                    "precipitation_sum,precipitation_probability_max,wind_speed_10m_max"
                ),
                "hourly": (
                    "temperature_2m,relative_humidity_2m,precipitation_probability,"
                    "wind_speed_10m,weather_code"
                ),
                "forecast_days": days,
                "timezone": "auto",
            },
        )

        daily_raw = data.get("daily") or {}
        daily_dates = daily_raw.get("time") or []
        daily_items: list[DailyForecastItem] = []
        for idx, day_str in enumerate(daily_dates):
            code = _safe_index(daily_raw.get("weather_code"), idx)
            condition, icon_key = interpret_wmo_code(code)
            daily_items.append(
                DailyForecastItem(
                    date=date.fromisoformat(day_str),
                    temp_max_c=safe_round(_safe_index(daily_raw.get("temperature_2m_max"), idx)),
                    temp_min_c=safe_round(_safe_index(daily_raw.get("temperature_2m_min"), idx)),
                    rain_probability_pct=safe_round(
                        _safe_index(daily_raw.get("precipitation_probability_max"), idx)
                    ),
                    precipitation_mm=safe_round(_safe_index(daily_raw.get("precipitation_sum"), idx)),
                    wind_speed_max_kmh=safe_round(_safe_index(daily_raw.get("wind_speed_10m_max"), idx)),
                    weather_code=code,
                    condition=condition,
                    icon_key=icon_key,
                )
            )

        hourly_raw = data.get("hourly") or {}
        hourly_times = (hourly_raw.get("time") or [])[:24]
        hourly_items: list[HourlyForecastItem] = []
        for idx, ts in enumerate(hourly_times):
            code = _safe_index(hourly_raw.get("weather_code"), idx)
            condition, _ = interpret_wmo_code(code)
            hourly_items.append(
                HourlyForecastItem(
                    time=ts,
                    temperature_c=safe_round(_safe_index(hourly_raw.get("temperature_2m"), idx)),
                    humidity_pct=safe_round(_safe_index(hourly_raw.get("relative_humidity_2m"), idx)),
                    rain_probability_pct=safe_round(
                        _safe_index(hourly_raw.get("precipitation_probability"), idx)
                    ),
                    wind_speed_kmh=safe_round(_safe_index(hourly_raw.get("wind_speed_10m"), idx)),
                    weather_code=code,
                    condition=condition,
                )
            )

        if not location.timezone and data.get("timezone"):
            location = location.model_copy(update={"timezone": data["timezone"]})

        result = ForecastResponse(
            location=location,
            days=len(daily_items) or days,
            daily=daily_items,
            hourly=hourly_items,
        )
        self._forecast_cache[cache_key] = result
        return result

    async def get_historical_weather(
        self,
        city: str | None = None,
        lat: float | None = None,
        lon: float | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        days: int = 30,
    ) -> HistoricalWeatherResponse:
        """Fetch historical daily weather data and climate summary metrics."""
        if not 1 <= days <= 366:
            raise ValueError("Historical 'days' must be between 1 and 366.")

        today = date.today()
        if end_date is None:
            end_date = today - timedelta(days=1)
        if start_date is None:
            start_date = end_date - timedelta(days=days - 1)

        if start_date > end_date:
            raise ValueError("'start_date' must be on or before 'end_date'.")
        if end_date >= today:
            raise ValueError("'end_date' must be before today for historical archive data.")
        if (end_date - start_date).days > 366:
            raise ValueError("Historical date range cannot exceed 366 days per request.")

        location = await self.resolve_location(city=city, lat=lat, lon=lon)
        cache_key = self._coord_key(location, f"{start_date.isoformat()}:{end_date.isoformat()}")
        if cache_key in self._historical_cache:
            return self._historical_cache[cache_key]

        data = await self._get_json(
            ARCHIVE_URL,
            {
                "latitude": location.latitude,
                "longitude": location.longitude,
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "daily": (
                    "temperature_2m_max,temperature_2m_min,temperature_2m_mean,"
                    "precipitation_sum,wind_speed_10m_max,relative_humidity_2m_mean"
                ),
                "timezone": "auto",
            },
        )

        daily_raw = data.get("daily") or {}
        daily_dates = daily_raw.get("time") or []
        daily_dicts: list[dict[str, Any]] = []
        daily_items: list[HistoricalDayItem] = []

        for idx, day_str in enumerate(daily_dates):
            entry = {
                "date": date.fromisoformat(day_str),
                "temp_max_c": safe_round(_safe_index(daily_raw.get("temperature_2m_max"), idx)),
                "temp_min_c": safe_round(_safe_index(daily_raw.get("temperature_2m_min"), idx)),
                "temp_mean_c": safe_round(_safe_index(daily_raw.get("temperature_2m_mean"), idx)),
                "precipitation_mm": safe_round(_safe_index(daily_raw.get("precipitation_sum"), idx)),
                "wind_speed_max_kmh": safe_round(_safe_index(daily_raw.get("wind_speed_10m_max"), idx)),
                "humidity_mean_pct": safe_round(
                    _safe_index(daily_raw.get("relative_humidity_2m_mean"), idx)
                ),
            }
            daily_dicts.append(entry)
            daily_items.append(HistoricalDayItem(**entry))

        summary = HistoricalSummary(**compute_historical_summary(daily_dicts))
        result = HistoricalWeatherResponse(
            location=location,
            start_date=start_date,
            end_date=end_date,
            days_count=len(daily_items),
            summary=summary,
            daily=daily_items,
        )
        self._historical_cache[cache_key] = result
        return result


def _safe_index(values: list[Any] | None, index: int) -> Any:
    if not values or index >= len(values):
        return None
    return values[index]


weather_client = WeatherClient()


def get_weather_client() -> WeatherClient:
    """FastAPI dependency returning the shared WeatherClient instance."""
    return weather_client
