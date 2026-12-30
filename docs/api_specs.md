# WeatherGPT — REST API Specifications

Interactive OpenAPI / Swagger documentation is auto-served by FastAPI at `/docs` (and ReDoc at `/redoc`).

Base URL (local): `http://localhost:8000`

---

## Health

| Method | Endpoint | Auth | Description |
| :--- | :--- | :---: | :--- |
| `GET` | `/api/health` | No | Service health check (`{"status": "ok", "service": "WeatherGPT API"}`). |

## Authentication (`/api/auth`)

| Method | Endpoint | Auth | Description |
| :--- | :--- | :---: | :--- |
| `POST` | `/api/auth/register` | No | Register a new user (`full_name`, `email`, `password`). Hashes password with `bcrypt` and initializes default `alert_preferences`. Returns `201`. |
| `POST` | `/api/auth/login` | No | Validate credentials against Supabase `users` table and return signed JWT `access_token` + user profile. Returns `401` on invalid credentials. |
| `GET` | `/api/auth/me` | JWT | Return authenticated user profile. |
| `PATCH` | `/api/auth/me` | JWT | Update the authenticated user's display name (`full_name`). |
| `POST` | `/api/auth/change-password` | JWT | Verify `current_password`, reject reusing it, hash & save `new_password` with `bcrypt`. |

## Weather & Climate Data (`/api/weather`)

| Method | Endpoint | Auth | Description |
| :--- | :--- | :---: | :--- |
| `GET` | `/api/weather/search?q=<city>&limit=5` | No | Geocode city names to coordinates via Open-Meteo (TTL cached 1h). |
| `GET` | `/api/weather/current?city=<city>` | No | Current temperature, feels-like, humidity, wind speed, precipitation, rain probability, and condition (cached 5m). Also accepts `lat` & `lon`. |
| `GET` | `/api/weather/forecast?city=<city>&days=7` | No | Daily forecast (1–16 days) plus next-24h hourly breakdown (cached 15m). |
| `GET` | `/api/weather/historical?city=<city>&days=30` | No | Historical daily weather archive + aggregated climate summary (avg/min/max temp, total rainfall, max wind, avg humidity; cached 1h). Also accepts `start_date` & `end_date`. |

## Conversational AI Chat (`/api/chat`)

| Method | Endpoint | Auth | Description |
| :--- | :--- | :---: | :--- |
| `POST` | `/api/chat/ask` | JWT | Run NLP parsing, Open-Meteo grounding, and Gemini reply generation; persist both messages in DB and return inline `weather_data`. |
| `GET` | `/api/chat/sessions` | JWT | List authenticated user's chat sessions ordered by most recently updated. |
| `GET` | `/api/chat/sessions/{session_id}` | JWT | Retrieve full ordered message history for a specific session (`404` if not owner). |
| `DELETE` | `/api/chat/sessions/{session_id}` | JWT | Delete a chat session and cascade delete its messages. |

## Saved Locations (`/api/locations`)

| Method | Endpoint | Auth | Description |
| :--- | :--- | :---: | :--- |
| `GET` | `/api/locations` | JWT | List saved locations for the authenticated user. |
| `POST` | `/api/locations` | JWT | Geocode and save a city (`city_name`, `is_default`). First saved city becomes default automatically; duplicates return `409`. |
| `PATCH` | `/api/locations/{location_id}/default` | JWT | Mark a saved location as default. |
| `DELETE` | `/api/locations/{location_id}` | JWT | Remove a saved location and its associated alerts. |

## Severe Weather Alerts (`/api/alerts`)

| Method | Endpoint | Auth | Description |
| :--- | :--- | :---: | :--- |
| `GET` | `/api/alerts/preferences` | JWT | Fetch user's custom thresholds (`alerts_enabled`, `heatwave_temp_c`, `heavy_rain_mm`, `high_wind_kmh`). |
| `PUT` | `/api/alerts/preferences` | JWT | Update user's alert thresholds. |
| `GET` | `/api/alerts/active?unread_only=false&limit=50` | JWT | List triggered severe weather alerts for the user. |
| `POST` | `/api/alerts/check` | JWT | Immediately evaluate saved locations against threshold rules + WeatherAPI advisories (deduplicated within 12h). |
| `PATCH` | `/api/alerts/{alert_id}/read` | JWT | Mark a single alert as read. |
| `POST` | `/api/alerts/read-all` | JWT | Mark all unread alerts as read. |
