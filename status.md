# WeatherGPT — Project Status & Module Tracker

**Project Title:** WeatherGPT: An Intelligent Conversational AI-Based System for Weather Forecasting, Real-Time Alerts, and Climate Information  
**Student:** M. Geethika (Roll No: 25102D020005)  
**Guide / Mentor:** S. Girinath Sir / Y. Ramesh Sir  
**Academic Year:** 2026–2027  

---

## Finalized Tech & Deployment Stack (No Docker)

- **Frontend:** React + Vite + TypeScript, Tailwind CSS, Recharts, Lucide Icons
- **Backend:** Python (FastAPI), SQLAlchemy, Alembic, APScheduler, Pytest
- **AI / NLP:** Google Gemini API (`google-genai`) + NLP intent/entity extractor fallback
- **Weather APIs:** Open-Meteo (Current, Forecast, Historical, Geocoding) + WeatherAPI.com (Severe Alerts)
- **Database:** Supabase PostgreSQL 17 (connected & migrated via Alembic; SQLite fallback supported for isolated tests)
- **Deployment:** Vercel (Frontend) + Render (Backend) + Neon/Supabase (PostgreSQL)

---

## Module Roadmap & Progress

| Module | Title | Status | Key Deliverables |
| :--- | :--- | :---: | :--- |
| **Module 1** | Project Foundation & Setup | `COMPLETED` | Repo structure, `.gitignore`, `README.md`, `.env.example`, FastAPI `/api/health`, React/Vite starter |
| **Module 2** | Database Models & Authentication | `COMPLETED` | SQLAlchemy models (`User`, `SavedLocation`, `ChatSession`, `ChatMessage`, `WeatherAlert`, `AlertPreference`), Alembic migration, JWT auth (`/register`, `/login`, `/me`) |
| **Module 3** | Weather, Forecast & Historical APIs | `COMPLETED` | Open-Meteo client, TTL caching, geocoding, current/daily/weekly forecasts, historical archive & summary endpoints |
| **Module 4** | WeatherGPT Conversational AI & NLP | `COMPLETED` | NLP intent/entity parser, Gemini (`gemini-3.5-flash-lite` + fallback chain) grounded on live weather data, chat history APIs |
| **Module 5** | Real-Time Severe Weather Alerts | `COMPLETED` | Threshold alert engine, WeatherAPI advisory sync, APScheduler background checks, saved locations & preferences APIs |
| **Module 6** | Responsive Frontend & Visual Charts | `COMPLETED` | React + Tailwind v4 UI, Auth screens, WeatherGPT chat + inline cards, Recharts charts, Alerts & Locations manager |
| **Module 7** | Testing, MCA Docs & Deployment | `COMPLETED` | 23 passing pytest tests, clean Vite build, architecture/ER/API/deployment docs, Vercel + Render + Supabase configs |

---

## Module Checklist

### Module 1: Project Foundation & Setup
- [x] Define tech stack, deployment stack, and module plan (`status.md`)
- [x] Create base repository structure (`backend/`, `frontend/`, `docs/`)
- [x] Add `.gitignore`, `README.md`, and `.env.example` templates
- [x] Set up Python virtual environment & verify FastAPI `/api/health` endpoint
- [x] Initialize React + Vite + TypeScript frontend skeleton

### Module 2: Database Models & Authentication
- [x] Configure `core/config.py` and `core/database.py` (SQLite local / Postgres prod)
- [x] Implement SQLAlchemy models and Alembic migrations
- [x] Implement password hashing & JWT utilities (`core/security.py`)
- [x] Create `/api/auth/register`, `/api/auth/login`, `/api/auth/me`
- [x] Write `pytest` tests for auth & database models

### Module 3: Weather, Forecast & Historical APIs
- [x] Implement geocoding & Open-Meteo client with TTL cache
- [x] Create `/api/weather/current`, `/api/weather/forecast`, `/api/weather/historical`
- [x] Write `pytest` tests with mocked API responses

### Module 4: WeatherGPT Conversational AI & NLP
- [x] Implement NLP query parser (intent + location + timeframe extraction)
- [x] Integrate Google Gemini API (`gemini-3.5-flash-lite` primary + `gemini-3.1-flash-lite` fallback) with rule-based fallback
- [x] Persist chat sessions & messages in DB
- [x] Create `/api/chat/ask`, `/api/chat/sessions`, `/api/chat/sessions/{id}`
- [x] Write `pytest` tests for NLP & chat endpoints

### Module 5: Real-Time Severe Weather Alerts
- [x] Implement severe weather rule engine (heavy rainfall, storms, heatwaves, high wind) + WeatherAPI alerts
- [x] Add saved locations & alert preference endpoints
- [x] Configure APScheduler periodic background check
- [x] Write `pytest` tests for alert rules & endpoints

### Module 6: Responsive Frontend & Visual Charts
- [x] Configure Tailwind CSS, routing, and `AuthContext`
- [x] Build Login / Register pages
- [x] Build Chatbot UI + chat history sidebar + quick prompt suggestions
- [x] Build Current Weather, Daily/Weekly Forecast cards & Severe Alert banners
- [x] Build Historical & Forecast Charts (Recharts)
- [x] Verify responsive layout & production build (`npm run build`)

### Module 7: Testing, MCA Docs & Deployment
- [x] Run end-to-end backend + frontend verification
- [x] Complete `docs/` (System Architecture, ER Diagram, API Specs)
- [x] Add deployment configs for Vercel, Render, and Supabase
