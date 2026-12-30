from typing import Any

# WMO Weather interpretation codes used by Open-Meteo
_WMO_CODES: dict[int, tuple[str, str]] = {
    0: ("Clear sky", "clear"),
    1: ("Mainly clear", "clear"),
    2: ("Partly cloudy", "partly_cloudy"),
    3: ("Overcast", "cloudy"),
    45: ("Fog", "fog"),
    48: ("Depositing rime fog", "fog"),
    51: ("Light drizzle", "rain"),
    53: ("Moderate drizzle", "rain"),
    55: ("Dense drizzle", "rain"),
    56: ("Light freezing drizzle", "rain"),
    57: ("Dense freezing drizzle", "rain"),
    61: ("Slight rain", "rain"),
    63: ("Moderate rain", "rain"),
    65: ("Heavy rain", "rain"),
    66: ("Light freezing rain", "rain"),
    67: ("Heavy freezing rain", "rain"),
    71: ("Slight snowfall", "snow"),
    73: ("Moderate snowfall", "snow"),
    75: ("Heavy snowfall", "snow"),
    77: ("Snow grains", "snow"),
    80: ("Slight rain showers", "rain"),
    81: ("Moderate rain showers", "rain"),
    82: ("Violent rain showers", "rain"),
    85: ("Slight snow showers", "snow"),
    86: ("Heavy snow showers", "snow"),
    95: ("Thunderstorm", "thunderstorm"),
    96: ("Thunderstorm with slight hail", "thunderstorm"),
    99: ("Thunderstorm with heavy hail", "thunderstorm"),
}


def interpret_wmo_code(code: int | None) -> tuple[str, str]:
    """Return (description, icon_key) for an Open-Meteo WMO weather code."""
    if code is None:
        return ("Unknown", "cloudy")
    return _WMO_CODES.get(code, (f"Weather code {code}", "cloudy"))


def safe_round(value: float | int | None, digits: int = 1) -> float | None:
    if value is None:
        return None
    return round(float(value), digits)


def compute_historical_summary(daily_items: list[dict[str, Any]]) -> dict[str, float | None]:
    """Aggregate daily historical records into summary climate metrics."""
    means = [d["temp_mean_c"] for d in daily_items if d.get("temp_mean_c") is not None]
    maxes = [d["temp_max_c"] for d in daily_items if d.get("temp_max_c") is not None]
    mins = [d["temp_min_c"] for d in daily_items if d.get("temp_min_c") is not None]
    precips = [d["precipitation_mm"] for d in daily_items if d.get("precipitation_mm") is not None]
    winds = [d["wind_speed_max_kmh"] for d in daily_items if d.get("wind_speed_max_kmh") is not None]
    humidities = [d["humidity_mean_pct"] for d in daily_items if d.get("humidity_mean_pct") is not None]

    return {
        "avg_temp_c": round(sum(means) / len(means), 1) if means else None,
        "max_temp_c": round(max(maxes), 1) if maxes else None,
        "min_temp_c": round(min(mins), 1) if mins else None,
        "total_precipitation_mm": round(sum(precips), 1) if precips else None,
        "max_wind_speed_kmh": round(max(winds), 1) if winds else None,
        "avg_humidity_pct": round(sum(humidities) / len(humidities), 1) if humidities else None,
    }
