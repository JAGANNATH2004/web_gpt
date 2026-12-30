import asyncio
import json
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from google import genai
from google.genai import types

from app.core.config import settings
from app.services.weather_client import LocationNotFoundError, WeatherClient, WeatherServiceError

logger = logging.getLogger(__name__)

SYSTEM_INSTRUCTION = """You are WeatherGPT, an intelligent, friendly conversational AI assistant specializing in weather forecasting, real-time severe weather alerts, historical climate trends, and practical climate advice (daily plans, agriculture, transportation, and disaster preparedness).

Rules:
1. Always ground numeric facts (temperature, humidity, wind speed, rainfall probability, precipitation, dates) strictly in the provided WEATHER_DATA JSON. Never invent readings.
2. If WEATHER_DATA is missing for a location-specific question, politely ask the user to clarify the city name.
3. Keep responses concise, structured, and easy to read (use short bullet points when listing forecasts or alerts).
4. Highlight severe weather risks clearly (heavy rain, thunderstorms, heatwaves, high winds) with actionable safety tips when relevant.
"""

_GREETING_RE = re.compile(r"^\s*(hi|hello|hey|good\s+(morning|afternoon|evening)|namaste|help)\b", re.I)

_CITY_PATTERNS = [
    re.compile(
        r"\b(?:in|at|for|of)\s+([A-Za-z][A-Za-z\s.\-]{1,40}?)(?=\s*(?:\?|,|\.|!|\b(?:today|tonight|tomorrow|this\s+week|next\s+\d*\s*days?|next\s+week|yesterday|last\s+\d*\s*days?|past\s+\d*\s*days?|last\s+week|last\s+month|right\s+now|now|please|forecast|weather|temperature|temp|rain|humidity|wind|alerts?|history|historical|trend|climate)\b|$))",
        re.I,
    ),
    re.compile(
        r"^\s*([A-Za-z][A-Za-z\s.\-]{1,30}?)\s+(?:weather|temperature|temp|forecast|climate|rain|alerts?|history)\b",
        re.I,
    ),
]

_STOP_WORDS = {
    "the", "my", "this", "that", "today", "tomorrow", "tonight", "now", "here",
    "next", "last", "past", "week", "month", "day", "days", "year", "weather",
    "forecast", "temperature", "rain", "humidity", "wind", "climate", "alert",
    "alerts", "storm", "storms", "heatwave", "history", "historical", "trend",
    "trends", "current", "present", "outside", "area", "city", "location", "me",
    "a", "an", "any", "severe", "heavy", "high", "what", "whats", "how", "is",
    "it", "its", "be", "do", "does", "did", "are", "was", "were", "we", "i", "us",
    "will", "would", "could", "should", "there", "please", "can", "you", "give",
    "show", "tell", "check", "get", "chance", "going", "expect", "expected",
    "to", "on", "with", "about", "like", "very", "too", "also", "still", "more",
}

_NON_CITY_PHRASES = {
    "next week", "this week", "last week", "last month", "past week", "past month",
    "right now", "today", "tomorrow", "yesterday", "my area", "my city", "my location",
    "the next", "the past", "the last",
}


@dataclass(frozen=True)
class ParsedWeatherQuery:
    intent: str
    city: str | None
    forecast_days: int = 7
    historical_days: int = 30


@dataclass
class WeatherGPTResult:
    reply: str
    intent: str
    location: str | None
    weather_data: dict[str, Any] | None
    ai_provider: str  # "gemini" | "fallback"
    model_used: str | None


def _clean_city_candidate(raw: str) -> str | None:
    cleaned = re.sub(r"\s+", " ", raw.strip(" .,?!:;\"'"))
    if not cleaned:
        return None
    lower = cleaned.lower()
    if lower in _NON_CITY_PHRASES or lower in _STOP_WORDS:
        return None
    tokens = lower.split()
    while tokens and tokens[0] in _STOP_WORDS:
        tokens.pop(0)
    while tokens and tokens[-1] in _STOP_WORDS:
        tokens.pop()
    if not tokens:
        return None
    result = " ".join(tokens)
    if result in _NON_CITY_PHRASES or len(result) < 2:
        return None
    # Reject purely numeric or generic words
    if all(part.isdigit() for part in result.split()):
        return None
    return result.title()


def _detect_intent(text: str) -> str:
    lower = text.lower()
    if any(k in lower for k in ("alert", "warning", "advisory", "heatwave", "cyclone", "storm", "severe", "flood", "danger", "safe")):
        return "alerts"
    if any(k in lower for k in ("historical", "history", "past ", "last week", "last month", "last ", "yesterday", "trend", "average last", "previous")):
        return "historical_trend"
    if any(k in lower for k in ("forecast", "tomorrow", "next ", "this week", "weekend", "weekly", "upcoming", "will it rain", "going to rain", "chance of rain")):
        return "forecast"
    if any(k in lower for k in ("climate", "monsoon", "season", "humidity effect", "global warming", "agriculture", "crop", "umbrella", "wear", "travel")):
        if any(c in lower for c in ("in ", "at ", "for ", "weather", "temperature", "rain")):
            return "current_weather"
        return "climate_info"
    if _GREETING_RE.match(lower) and len(lower.split()) <= 4:
        return "greeting"
    if any(k in lower for k in ("weather", "temperature", "temp", "hot", "cold", "humid", "humidity", "wind", "rain", "raining", "sunny", "cloudy")):
        return "current_weather"
    return "climate_info"


def _extract_forecast_days(text: str) -> int:
    lower = text.lower()
    match = re.search(r"\b(?:next\s+|for\s+)?(\d{1,2})\s*[- ]?days?\b", lower)
    if match:
        return max(1, min(16, int(match.group(1))))
    if "two weeks" in lower or "2 weeks" in lower:
        return 14
    if "weekend" in lower:
        return 3
    if "tomorrow" in lower and "week" not in lower:
        return 2
    if "today" in lower and not any(k in lower for k in ("week", "tomorrow", "next")):
        return 1
    return 7


def _extract_historical_days(text: str) -> int:
    lower = text.lower()
    match = re.search(r"\b(?:last|past)\s+(\d{1,3})\s*days?\b", lower)
    if match:
        return max(1, min(366, int(match.group(1))))
    if "yesterday" in lower:
        return 1
    if "last week" in lower or "past week" in lower:
        return 7
    if "last month" in lower or "past month" in lower:
        return 30
    if "last year" in lower or "past year" in lower:
        return 365
    return 30


def parse_weather_query(
    message: str,
    default_city: str | None = None,
    last_city: str | None = None,
) -> ParsedWeatherQuery:
    """Analyze a natural-language user message to determine intent, city, and timeframe."""
    intent = _detect_intent(message)
    city: str | None = None

    for pattern in _CITY_PATTERNS:
        match = pattern.search(message)
        if match:
            candidate = _clean_city_candidate(match.group(1))
            if candidate:
                city = candidate
                break

    if not city and intent not in ("greeting", "climate_info"):
        city = last_city or default_city
    elif not city and default_city and intent == "climate_info":
        # Keep city None for general climate questions unless user explicitly named one
        city = None

    return ParsedWeatherQuery(
        intent=intent,
        city=city,
        forecast_days=_extract_forecast_days(message),
        historical_days=_extract_historical_days(message),
    )


def _summarize_severe_risks(forecast_payload: dict[str, Any]) -> list[dict[str, Any]]:
    risks: list[dict[str, Any]] = []
    for day in forecast_payload.get("daily", [])[:5]:
        day_date = str(day.get("date"))
        temp_max = day.get("temp_max_c")
        precip = day.get("precipitation_mm")
        rain_prob = day.get("rain_probability_pct")
        wind = day.get("wind_speed_max_kmh")
        code = day.get("weather_code")

        if temp_max is not None and temp_max >= 38:
            risks.append({
                "date": day_date,
                "type": "heatwave",
                "severity": "severe" if temp_max >= 42 else "high",
                "detail": f"High temperature expected: {temp_max}°C",
            })
        if code in (95, 96, 99):
            risks.append({
                "date": day_date,
                "type": "storm",
                "severity": "high",
                "detail": f"{day.get('condition', 'Thunderstorm')} expected",
            })
        if (precip is not None and precip >= 20) or (rain_prob is not None and rain_prob >= 80 and (precip or 0) >= 5):
            risks.append({
                "date": day_date,
                "type": "heavy_rain",
                "severity": "severe" if (precip or 0) >= 50 else "high",
                "detail": f"Heavy rainfall risk: {precip} mm ({rain_prob}% probability)",
            })
        if wind is not None and wind >= 45:
            risks.append({
                "date": day_date,
                "type": "high_wind",
                "severity": "moderate" if wind < 60 else "high",
                "detail": f"Strong winds up to {wind} km/h",
            })
    return risks


def _build_fallback_reply(
    parsed: ParsedWeatherQuery,
    weather_data: dict[str, Any] | None,
    error_note: str | None = None,
) -> str:
    """Produce a clear, accurate response without needing an LLM."""
    if error_note:
        return error_note

    if parsed.intent == "greeting":
        return (
            "Hello! I'm **WeatherGPT**. Ask me about:\n"
            "- Current weather (e.g., *\"What's the weather in Tirupati?\"*)\n"
            "- Daily & weekly forecasts (e.g., *\"7-day forecast for Chennai\"*)\n"
            "- Severe weather alerts (e.g., *\"Any storm alerts for Hyderabad?\"*)\n"
            "- Historical climate trends (e.g., *\"Weather trend in Bengaluru last 30 days\"*)"
        )

    if weather_data is None:
        if parsed.intent == "climate_info":
            return (
                "I can help with weather and climate questions! Try mentioning a city — for example: "
                "*\"Current weather in Tirupati\"* or *\"Will it rain in Chennai tomorrow?\"*"
            )
        return "Which city would you like me to check? For example: *\"Weather in Tirupati\"*."

    kind = weather_data.get("kind")
    loc = weather_data.get("location", {})
    city_label = ", ".join(part for part in [loc.get("name"), loc.get("country")] if part) or (parsed.city or "your location")

    if kind == "current":
        return (
            f"**Current Weather in {city_label}**\n"
            f"- Condition: {weather_data.get('condition')}\n"
            f"- Temperature: {weather_data.get('temperature_c')}°C (feels like {weather_data.get('feels_like_c')}°C)\n"
            f"- Humidity: {weather_data.get('humidity_pct')}%\n"
            f"- Wind Speed: {weather_data.get('wind_speed_kmh')} km/h\n"
            f"- Rain Probability: {weather_data.get('rain_probability_pct')}%"
        )

    if kind == "forecast":
        lines = [f"**{weather_data.get('days')}-Day Forecast for {city_label}**"]
        for d in weather_data.get("daily", [])[:7]:
            lines.append(
                f"- **{d['date']}**: {d['condition']} | "
                f"{d['temp_min_c']}°C – {d['temp_max_c']}°C | Rain: {d['rain_probability_pct']}% ({d['precipitation_mm']} mm)"
            )
        return "\n".join(lines)

    if kind == "alerts":
        risks = weather_data.get("risks", [])
        if not risks:
            return f"No severe weather risks detected for **{city_label}** over the next few days based on forecast thresholds."
        lines = [f"**Weather Risk Alerts for {city_label}**"]
        for r in risks:
            lines.append(f"- **{r['date']}** [{r['severity'].upper()} - {r['type']}]: {r['detail']}")
        return "\n".join(lines)

    if kind == "historical":
        s = weather_data.get("summary", {})
        return (
            f"**Historical Weather Summary for {city_label}** ({weather_data.get('start_date')} to {weather_data.get('end_date')})\n"
            f"- Average Temperature: {s.get('avg_temp_c')}°C\n"
            f"- Max / Min Temperature: {s.get('max_temp_c')}°C / {s.get('min_temp_c')}°C\n"
            f"- Total Rainfall: {s.get('total_precipitation_mm')} mm\n"
            f"- Max Wind Speed: {s.get('max_wind_speed_kmh')} km/h\n"
            f"- Average Humidity: {s.get('avg_humidity_pct')}%"
        )

    return f"Here is the latest weather update for {city_label}."


class WeatherGPTEngine:
    """Orchestrates NLP parsing, Open-Meteo grounding, and Gemini conversational replies."""

    def __init__(
        self,
        weather_client: WeatherClient,
        api_key: str | None = None,
        models: list[str] | None = None,
        timeout_ms: int | None = None,
        llm_caller: Callable[[str, str], str] | None = None,
    ) -> None:
        self._weather_client = weather_client
        self._api_key = settings.GEMINI_API_KEY if api_key is None else api_key
        self._models = models if models is not None else settings.gemini_models_priority
        self._timeout_ms = timeout_ms if timeout_ms is not None else settings.GEMINI_TIMEOUT_MS
        self._llm_caller = llm_caller

    async def _fetch_grounded_weather(
        self, parsed: ParsedWeatherQuery
    ) -> tuple[str | None, dict[str, Any] | None, str | None]:
        if not parsed.city or parsed.intent == "greeting":
            return None, None, None

        try:
            if parsed.intent == "forecast":
                data = await self._weather_client.get_forecast(city=parsed.city, days=parsed.forecast_days)
                payload = data.model_dump(mode="json")
                payload["kind"] = "forecast"
                return data.location.name, payload, None

            if parsed.intent == "alerts":
                data = await self._weather_client.get_forecast(city=parsed.city, days=5)
                payload = data.model_dump(mode="json")
                payload["kind"] = "alerts"
                payload["risks"] = _summarize_severe_risks(payload)
                return data.location.name, payload, None

            if parsed.intent == "historical_trend":
                data = await self._weather_client.get_historical_weather(
                    city=parsed.city, days=parsed.historical_days
                )
                payload = data.model_dump(mode="json")
                payload["kind"] = "historical"
                return data.location.name, payload, None

            # Default for current_weather or location-specific climate_info
            data = await self._weather_client.get_current_weather(city=parsed.city)
            payload = data.model_dump(mode="json")
            payload["kind"] = "current"
            return data.location.name, payload, None

        except LocationNotFoundError:
            return None, None, f"I couldn't find a city named **{parsed.city}**. Please check the spelling and try again."
        except (WeatherServiceError, ValueError) as exc:
            logger.warning("Weather lookup failed for %s: %s", parsed.city, exc)
            return parsed.city, None, f"I couldn't fetch live weather data right now ({exc}). Please try again shortly."

    def _build_prompt(
        self,
        user_message: str,
        parsed: ParsedWeatherQuery,
        weather_data: dict[str, Any] | None,
        history: list[dict[str, str]],
    ) -> str:
        sections: list[str] = [f"DETECTED_INTENT: {parsed.intent}"]
        if history:
            formatted = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in history[-6:])
            sections.append(f"RECENT_CONVERSATION:\n{formatted}")
        if weather_data is not None:
            # Trim hourly list if large to keep prompt lean and fast
            compact = {k: v for k, v in weather_data.items() if k != "hourly"}
            sections.append(f"WEATHER_DATA (JSON):\n{json.dumps(compact, ensure_ascii=False)}")
        else:
            sections.append("WEATHER_DATA: None available for this query.")
        sections.append(f"USER_QUESTION: {user_message}")
        return "\n\n".join(sections)

    def _call_gemini_sync(self, model: str, prompt: str) -> str:
        if self._llm_caller is not None:
            return self._llm_caller(model, prompt)

        client = genai.Client(
            api_key=self._api_key,
            http_options=types.HttpOptions(timeout=self._timeout_ms),
        )
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.4,
                max_output_tokens=700,
            ),
        )
        text = (response.text or "").strip()
        if not text:
            raise RuntimeError(f"Empty response from Gemini model {model}.")
        return text

    async def answer(
        self,
        message: str,
        history: list[dict[str, str]] | None = None,
        default_city: str | None = None,
        last_city: str | None = None,
    ) -> WeatherGPTResult:
        """Process a user query and return a grounded WeatherGPT reply."""
        parsed = parse_weather_query(message, default_city=default_city, last_city=last_city)
        location_name, weather_data, weather_error = await self._fetch_grounded_weather(parsed)

        # If upstream weather failed or city wasn't found, return clear message directly
        if weather_error is not None:
            return WeatherGPTResult(
                reply=weather_error,
                intent=parsed.intent,
                location=location_name,
                weather_data=None,
                ai_provider="fallback",
                model_used=None,
            )

        if self._api_key or self._llm_caller is not None:
            prompt = self._build_prompt(message, parsed, weather_data, history or [])
            for model in self._models:
                try:
                    reply = await asyncio.to_thread(self._call_gemini_sync, model, prompt)
                    return WeatherGPTResult(
                        reply=reply,
                        intent=parsed.intent,
                        location=location_name,
                        weather_data=weather_data,
                        ai_provider="gemini",
                        model_used=model,
                    )
                except Exception as exc:
                    logger.warning("Gemini model %s failed: %s", model, exc)
                    continue

        fallback_reply = _build_fallback_reply(parsed, weather_data)
        return WeatherGPTResult(
            reply=fallback_reply,
            intent=parsed.intent,
            location=location_name,
            weather_data=weather_data,
            ai_provider="fallback",
            model_used=None,
        )
