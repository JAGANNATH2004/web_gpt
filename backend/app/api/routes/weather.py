from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.schemas.weather import (
    CurrentWeatherResponse,
    ForecastResponse,
    HistoricalWeatherResponse,
    LocationResult,
)
from app.services.weather_client import (
    LocationNotFoundError,
    WeatherClient,
    WeatherServiceError,
    get_weather_client,
)

router = APIRouter(prefix="/api/weather", tags=["Weather"])


def _handle_weather_error(exc: Exception) -> HTTPException:
    if isinstance(exc, ValueError):
        return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    if isinstance(exc, LocationNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, WeatherServiceError):
        return HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))
    return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Unexpected error.")


@router.get("/search", response_model=list[LocationResult])
async def search_locations(
    q: str = Query(..., min_length=2, description="City or location name"),
    limit: int = Query(5, ge=1, le=10),
    client: WeatherClient = Depends(get_weather_client),
) -> list[LocationResult]:
    """Search for matching cities and return their geographic coordinates."""
    try:
        return await client.geocode_city(q, count=limit)
    except (ValueError, LocationNotFoundError, WeatherServiceError) as exc:
        raise _handle_weather_error(exc)


@router.get("/current", response_model=CurrentWeatherResponse)
async def get_current_weather(
    city: str | None = Query(None, description="City name (e.g., Tirupati)"),
    lat: float | None = Query(None, ge=-90, le=90, description="Latitude"),
    lon: float | None = Query(None, ge=-180, le=180, description="Longitude"),
    client: WeatherClient = Depends(get_weather_client),
) -> CurrentWeatherResponse:
    """Return current temperature, humidity, wind speed, rainfall probability, and condition."""
    try:
        return await client.get_current_weather(city=city, lat=lat, lon=lon)
    except (ValueError, LocationNotFoundError, WeatherServiceError) as exc:
        raise _handle_weather_error(exc)


@router.get("/forecast", response_model=ForecastResponse)
async def get_forecast(
    city: str | None = Query(None, description="City name"),
    lat: float | None = Query(None, ge=-90, le=90),
    lon: float | None = Query(None, ge=-180, le=180),
    days: int = Query(7, ge=1, le=16, description="Number of daily forecast days"),
    client: WeatherClient = Depends(get_weather_client),
) -> ForecastResponse:
    """Return daily (1–16 days) and next-24h hourly weather forecasts."""
    try:
        return await client.get_forecast(city=city, lat=lat, lon=lon, days=days)
    except (ValueError, LocationNotFoundError, WeatherServiceError) as exc:
        raise _handle_weather_error(exc)


@router.get("/historical", response_model=HistoricalWeatherResponse)
async def get_historical_weather(
    city: str | None = Query(None, description="City name"),
    lat: float | None = Query(None, ge=-90, le=90),
    lon: float | None = Query(None, ge=-180, le=180),
    start_date: date | None = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: date | None = Query(None, description="End date (YYYY-MM-DD)"),
    days: int = Query(30, ge=1, le=366, description="Past N days if dates omitted"),
    client: WeatherClient = Depends(get_weather_client),
) -> HistoricalWeatherResponse:
    """Return historical daily weather records and summary climate statistics for trend charts."""
    try:
        return await client.get_historical_weather(
            city=city,
            lat=lat,
            lon=lon,
            start_date=start_date,
            end_date=end_date,
            days=days,
        )
    except (ValueError, LocationNotFoundError, WeatherServiceError) as exc:
        raise _handle_weather_error(exc)
