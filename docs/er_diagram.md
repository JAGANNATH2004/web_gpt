# WeatherGPT — Database ER Diagram

```mermaid
erDiagram
    USERS ||--o{ SAVED_LOCATIONS : saves
    USERS ||--o{ CHAT_SESSIONS : owns
    USERS ||--o{ WEATHER_ALERTS : receives
    USERS ||--|| ALERT_PREFERENCES : configures
    CHAT_SESSIONS ||--o{ CHAT_MESSAGES : contains
    SAVED_LOCATIONS ||--o{ WEATHER_ALERTS : triggers

    USERS {
        int id PK
        string full_name
        string email UK
        string hashed_password
        bool is_active
        datetime created_at
    }

    SAVED_LOCATIONS {
        int id PK
        int user_id FK
        string city_name
        string region
        string country
        float latitude
        float longitude
        bool is_default
        datetime created_at
    }

    CHAT_SESSIONS {
        int id PK
        int user_id FK
        string title
        datetime created_at
        datetime updated_at
    }

    CHAT_MESSAGES {
        int id PK
        int session_id FK
        string role
        text content
        string intent
        text metadata_json
        datetime created_at
    }

    ALERT_PREFERENCES {
        int id PK
        int user_id FK UK
        bool alerts_enabled
        float heatwave_temp_c
        float heavy_rain_mm
        float high_wind_kmh
        datetime updated_at
    }

    WEATHER_ALERTS {
        int id PK
        int user_id FK
        int location_id FK
        string city_name
        string alert_type
        string severity
        string title
        text description
        float threshold_value
        bool is_read
        datetime triggered_at
    }
```
