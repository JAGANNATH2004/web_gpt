# WeatherGPT — System Architecture & Data Flow

## High-Level Architecture

```mermaid
flowchart TB
    User["User (Mobile / Desktop Browser)"] --> FE["React + Vite + TypeScript\n(Tailwind CSS & Recharts)\nHosted on Vercel"]
    FE -->|"REST API + JWT Bearer"| BE["FastAPI Backend (Python)\nHosted on Render"]

    subgraph Services["Backend Services"]
        Auth["Auth & Security\n(bcrypt + PyJWT)"]
        NLP["WeatherGPT NLP Engine\n(Intent/Entity Parser + Context)"]
        WC["Weather Client\n(TTLCache)"]
        AS["Alert Engine\n(Thresholds + Deduplication)"]
        SCH["APScheduler\n(30-min Background Poll)"]
    end

    BE --> Auth
    BE --> NLP
    BE --> WC
    BE --> AS
    SCH --> AS

    Auth --> DB[("Supabase PostgreSQL 17\n(users, locations, chats, alerts)")]
    NLP --> DB
    AS --> DB
    NLP --> WC
    AS --> WC

    WC --> OM["Open-Meteo APIs\n(Geocoding, Forecast, Archive)"]
    AS --> WA["WeatherAPI.com\n(Official Severe Advisories)"]
    NLP --> GM["Google Gemini API\n(gemini-3.5-flash-lite + fallback chain)"]
```

## Conversational AI Grounding Flow

```mermaid
sequenceDiagram
    participant U as User
    participant F as React Chat UI
    participant B as FastAPI (/api/chat/ask)
    participant N as NLP Parser
    participant W as Open-Meteo (Cached)
    participant G as Gemini API (Fallback Chain)
    participant D as Supabase PostgreSQL

    U->>F: "Will it rain in Tirupati tomorrow?"
    F->>B: POST /api/chat/ask (JWT)
    B->>D: Load session history & default city
    B->>N: Parse intent, city, timeframe
    N-->>B: intent=forecast, city=Tirupati, days=2
    B->>W: Fetch forecast JSON
    W-->>B: Verified metrics (temp, humidity, rain %, wind)
    B->>G: Prompt + WEATHER_DATA JSON + recent history
    G-->>B: Grounded conversational answer
    B->>D: Persist user & assistant ChatMessage rows
    B-->>F: Reply + inline weather_data + model metadata
    F-->>U: Formatted chat bubble + inline forecast card
```

## Security & Reliability Design
- **Password Storage:** Passwords are salted and hashed with `bcrypt` before persisting to `public.users`.
- **Stateless Auth:** Signed `HS256` JWT tokens authenticate requests; chat sessions, saved locations, and alerts are strictly scoped by `current_user.id`.
- **AI Resilience:** Primary model `gemini-3.5-flash-lite` falls back to `gemini-3.1-flash-lite` and `gemini-3.5-flash`, and finally to a deterministic rule-based NLP formatter if all LLM calls fail.
- **Alert Reliability:** Background checks combine Open-Meteo threshold rules with WeatherAPI.com official advisories, deduplicated over a 12-hour window.
