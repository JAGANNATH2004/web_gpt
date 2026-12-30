import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.alert import AlertPreference, WeatherAlert
from app.models.user import SavedLocation, User
from app.schemas.weather import ForecastResponse
from app.services.weather_client import WeatherClient, WeatherServiceError

logger = logging.getLogger(__name__)

WEATHERAPI_FORECAST_URL = "https://api.weatherapi.com/v1/forecast.json"
DEDUP_WINDOW_HOURS = 12


def get_or_create_preference(db: Session, user: User) -> AlertPreference:
    """Return a user's alert preferences, creating defaults if missing."""
    pref = db.scalar(select(AlertPreference).where(AlertPreference.user_id == user.id))
    if pref is None:
        pref = AlertPreference(user_id=user.id)
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return pref


def evaluate_forecast_alerts(
    city_name: str,
    forecast: ForecastResponse,
    preference: AlertPreference,
) -> list[dict[str, Any]]:
    """Evaluate the next 3 forecast days against user-defined severe weather thresholds."""
    candidates: list[dict[str, Any]] = []

    for day in forecast.daily[:3]:
        day_label = day.date.isoformat()

        if day.temp_max_c is not None and day.temp_max_c >= preference.heatwave_temp_c:
            severity = "severe" if day.temp_max_c >= preference.heatwave_temp_c + 4 else "high"
            candidates.append(
                {
                    "alert_type": "heatwave",
                    "severity": severity,
                    "title": f"Heatwave Risk on {day_label}",
                    "description": (
                        f"Forecast maximum temperature for {city_name} reaches {day.temp_max_c}°C "
                        f"(your threshold: {preference.heatwave_temp_c}°C). Stay hydrated and avoid midday sun."
                    ),
                    "threshold_value": day.temp_max_c,
                }
            )

        if day.precipitation_mm is not None and day.precipitation_mm >= preference.heavy_rain_mm:
            severity = "severe" if day.precipitation_mm >= preference.heavy_rain_mm * 2 else "high"
            prob_text = f" ({day.rain_probability_pct}% probability)" if day.rain_probability_pct is not None else ""
            candidates.append(
                {
                    "alert_type": "heavy_rain",
                    "severity": severity,
                    "title": f"Heavy Rainfall Warning on {day_label}",
                    "description": (
                        f"Expected rainfall in {city_name} is {day.precipitation_mm} mm{prob_text}, "
                        f"exceeding your {preference.heavy_rain_mm} mm threshold. Plan travel carefully."
                    ),
                    "threshold_value": day.precipitation_mm,
                }
            )

        if day.weather_code in (95, 96, 99):
            severity = "severe" if day.weather_code == 99 else "high"
            candidates.append(
                {
                    "alert_type": "storm",
                    "severity": severity,
                    "title": f"{day.condition} Expected on {day_label}",
                    "description": (
                        f"{day.condition} is forecast for {city_name} on {day_label}. "
                        f"Avoid open areas and unplug sensitive electronics."
                    ),
                    "threshold_value": float(day.weather_code),
                }
            )

        if day.wind_speed_max_kmh is not None and day.wind_speed_max_kmh >= preference.high_wind_kmh:
            severity = "severe" if day.wind_speed_max_kmh >= 75 else "moderate"
            candidates.append(
                {
                    "alert_type": "high_wind",
                    "severity": severity,
                    "title": f"High Wind Advisory on {day_label}",
                    "description": (
                        f"Peak winds in {city_name} may reach {day.wind_speed_max_kmh} km/h "
                        f"(your threshold: {preference.high_wind_kmh} km/h). Secure loose outdoor items."
                    ),
                    "threshold_value": day.wind_speed_max_kmh,
                }
            )

    return candidates


def _normalize_severity(raw: str | None) -> str:
    value = (raw or "").strip().lower()
    if value in ("extreme", "severe"):
        return "severe"
    if value in ("high", "warning"):
        return "high"
    if value in ("moderate", "watch"):
        return "moderate"
    return "low"


async def fetch_weatherapi_alerts(
    latitude: float,
    longitude: float,
    api_key: str,
    timeout: float = 8.0,
    transport: httpx.AsyncBaseTransport | None = None,
) -> list[dict[str, Any]]:
    """Fetch official severe weather advisories from WeatherAPI.com if a key is configured."""
    if not api_key:
        return []

    try:
        async with httpx.AsyncClient(timeout=timeout, transport=transport) as client:
            response = await client.get(
                WEATHERAPI_FORECAST_URL,
                params={"key": api_key, "q": f"{latitude},{longitude}", "days": 1, "alerts": "yes"},
            )
            response.raise_for_status()
            payload = response.json()
    except Exception as exc:
        # Never include request URLs containing the API key in logs
        logger.warning("WeatherAPI advisory lookup failed: %s", type(exc).__name__)
        return []

    raw_alerts = (payload.get("alerts") or {}).get("alert") or []
    results: list[dict[str, Any]] = []
    for item in raw_alerts:
        title = (item.get("headline") or item.get("event") or "Official Weather Advisory").strip()[:200]
        description = (item.get("desc") or item.get("instruction") or title).strip()
        results.append(
            {
                "alert_type": "advisory",
                "severity": _normalize_severity(item.get("severity")),
                "title": title,
                "description": description,
                "threshold_value": None,
            }
        )
    return results


async def check_alerts_for_user(
    db: Session,
    user: User,
    weather_client: WeatherClient,
    weatherapi_key: str | None = None,
    weatherapi_transport: httpx.AsyncBaseTransport | None = None,
) -> tuple[int, bool, list[WeatherAlert]]:
    """Evaluate alerts for all saved locations of a user and persist deduplicated alerts."""
    preference = get_or_create_preference(db, user)
    if not preference.alerts_enabled:
        return 0, False, []

    locations = list(
        db.scalars(select(SavedLocation).where(SavedLocation.user_id == user.id))
    )
    if not locations:
        return 0, False, []

    active_key = settings.WEATHERAPI_KEY if weatherapi_key is None else weatherapi_key
    cutoff = datetime.now(timezone.utc) - timedelta(hours=DEDUP_WINDOW_HOURS)
    existing_keys = {
        (row.location_id, row.alert_type, row.title)
        for row in db.scalars(
            select(WeatherAlert).where(
                WeatherAlert.user_id == user.id,
                WeatherAlert.triggered_at >= cutoff,
            )
        )
    }

    created_alerts: list[WeatherAlert] = []
    for loc in locations:
        candidates: list[dict[str, Any]] = []
        try:
            forecast = await weather_client.get_forecast(
                lat=loc.latitude,
                lon=loc.longitude,
                days=3,
            )
            candidates.extend(evaluate_forecast_alerts(loc.city_name, forecast, preference))
        except (WeatherServiceError, ValueError) as exc:
            logger.warning("Forecast alert check failed for %s: %s", loc.city_name, exc)

        if active_key:
            candidates.extend(
                await fetch_weatherapi_alerts(
                    loc.latitude,
                    loc.longitude,
                    api_key=active_key,
                    transport=weatherapi_transport,
                )
            )

        for cand in candidates:
            dedup_key = (loc.id, cand["alert_type"], cand["title"])
            if dedup_key in existing_keys:
                continue
            alert = WeatherAlert(
                user_id=user.id,
                location_id=loc.id,
                city_name=loc.city_name,
                alert_type=cand["alert_type"],
                severity=cand["severity"],
                title=cand["title"],
                description=cand["description"],
                threshold_value=cand["threshold_value"],
            )
            db.add(alert)
            created_alerts.append(alert)
            existing_keys.add(dedup_key)

    if created_alerts:
        db.commit()
        for alert in created_alerts:
            db.refresh(alert)

    return len(locations), bool(active_key), created_alerts
