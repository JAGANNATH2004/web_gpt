# WeatherGPT

**WeatherGPT: An Intelligent Conversational AI-Based System for Weather Forecasting, Real-Time Alerts, and Climate Information**

> **MCA Project (2026–2027)** — Mohan Babu University, Department of Computer Applications  
> **Student:** M. Geethika (`25102D020005`) | **Guide:** S. Girinath Sir | **Mentor:** Y. Ramesh Sir

---

## Key Features
- **Conversational AI Chatbot (`WeatherGPT`)**: Natural-language query understanding (intent, city, timeframe extraction) grounded on live weather APIs via Google Gemini (`gemini-3.5-flash-lite` with `gemini-3.1-flash-lite` fallback chain + deterministic NLP fallback).
- **Live Weather, Forecasts & Historical Trends**: Geocoding, current conditions (temperature, humidity, wind speed, rainfall probability), 1–16 day daily + 24h hourly forecasts, and Open-Meteo historical archive charts with Recharts.
- **Real-Time Severe Weather Alerts**: Threshold-based alerts (heatwave, heavy rain, thunderstorm/hail, high wind) + official WeatherAPI.com advisories, 12h deduplication, APScheduler background polling, and browser push notifications.
- **User Auth & Persistence**: Salted `bcrypt` password hashing, JWT authentication, and isolated per-user chat history, saved locations, and alert preferences stored in **Supabase PostgreSQL 17**.

## Tech & Deployment Stack (No Docker)
- **Frontend:** React 19, Vite 6, TypeScript, Tailwind CSS v4, Recharts, Lucide Icons → **Vercel**
- **Backend:** Python, FastAPI, SQLAlchemy 2, Alembic, `psycopg3`, APScheduler, Pytest → **Render**
- **Database:** **Supabase PostgreSQL 17** (with SQLite support for isolated tests)
- **AI & Weather APIs:** Google Gemini API, Open-Meteo, WeatherAPI.com

## Documentation & Status
- Project Tracker: [status.md](./status.md)
- System Architecture: [docs/architecture.md](./docs/architecture.md)
- Database ER Diagram: [docs/er_diagram.md](./docs/er_diagram.md)
- REST API Specifications: [docs/api_specs.md](./docs/api_specs.md)
- Deployment Guide: [docs/deployment_guide.md](./docs/deployment_guide.md)

## Running Locally

### 1. Backend (FastAPI)
```powershell
cd backend
.\venv\Scripts\Activate.ps1
alembic upgrade head
uvicorn app.main:app --reload
```
- API Health: `http://localhost:8000/api/health`
- Interactive Swagger Docs: `http://localhost:8000/docs`

### 2. Frontend (React + Vite)
```powershell
cd frontend
npm run dev
```
- Web App: `http://localhost:5173`

## Running Tests & Production Build
```powershell
# Backend tests
cd backend
.\venv\Scripts\python.exe -m pytest -v

# Frontend TypeScript check & production build
cd frontend
npm run build
```
