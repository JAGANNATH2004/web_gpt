from datetime import date

from pydantic import BaseModel, Field


class LocationResult(BaseModel):
    name: str
    region: str | None = None
    country: str | None = None
    latitude: float
    longitude: float
    timezone: str | None = None


class CurrentWeatherResponse(BaseModel):
    location: LocationResult
    observed_at: str
    temperature_c: float | None = None
    feels_like_c: float | None = None
    humidity_pct: float | None = None
    wind_speed_kmh: float | None = None
    precipitation_mm: float | None = None
    rain_probability_pct: float | None = None
    weather_code: int | None = None
    condition: str
    icon_key: str
    source: str = "open-meteo"


class DailyForecastItem(BaseModel):
    date: date
    temp_max_c: float | None = None
    temp_min_c: float | None = None
    rain_probability_pct: float | None = None
    precipitation_mm: float | None = None
    wind_speed_max_kmh: float | None = None
    weather_code: int | None = None
    condition: str
    icon_key: str


class HourlyForecastItem(BaseModel):
    time: str
    temperature_c: float | None = None
    humidity_pct: float | None = None
    rain_probability_pct: float | None = None
    wind_speed_kmh: float | None = None
    weather_code: int | None = None
    condition: str


class ForecastResponse(BaseModel):
    location: LocationResult
    days: int = Field(..., ge=1, le=16)
    daily: list[DailyForecastItem]
    hourly: list[HourlyForecastItem]
    source: str = "open-meteo"


class HistoricalDayItem(BaseModel):
    date: date
    temp_max_c: float | None = None
    temp_min_c: float | None = None
    temp_mean_c: float | None = None
    precipitation_mm: float | None = None
    wind_speed_max_kmh: float | None = None
    humidity_mean_pct: float | None = None


class HistoricalSummary(BaseModel):
    avg_temp_c: float | None = None
    max_temp_c: float | None = None
    min_temp_c: float | None = None
    total_precipitation_mm: float | None = None
    max_wind_speed_kmh: float | None = None
    avg_humidity_pct: float | None = None


class HistoricalWeatherResponse(BaseModel):
    location: LocationResult
    start_date: date
    end_date: date
    days_count: int
    summary: HistoricalSummary
    daily: list[HistoricalDayItem]
    source: str = "open-meteo-archive"
