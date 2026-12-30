# WeatherGPT — Cloud Deployment Guide (No Docker)

## Deployment Architecture
- **Database:** Supabase PostgreSQL 17 *(already connected & migrated)*
- **Backend:** Render (Python Web Service using [render.yaml](../render.yaml))
- **Frontend:** Vercel (Vite React SPA using [frontend/vercel.json](../frontend/vercel.json))

---

## 1. Push Code to GitHub
Make sure `.env` files are **never** committed (already excluded by `.gitignore`).
```powershell
git init
git add .
git commit -m "Complete WeatherGPT Modules 1-7"
git branch -M main
git remote add origin https://github.com/<your-username>/<your-repo>.git
git push -u origin main
```

## 2. Deploy Backend on Render
1. Go to [render.com](https://render.com) → **New → Blueprint** (or **New → Web Service** pointing to `backend/`).
2. Connect your GitHub repository. `render.yaml` automatically configures:
   - **Root Directory:** `backend`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Health Check:** `/api/health`
3. Fill in the prompted secret environment variables:
   - `DATABASE_URL`: Your Supabase **Session pooler** or **Transaction pooler** URI (`*.pooler.supabase.com` — IPv4 compatible, recommended for Render). Remember to URL-encode special characters in your password (`@` → `%40`).
   - `GEMINI_API_KEY`: Your Google AI Studio key.
   - `WEATHERAPI_KEY`: Your WeatherAPI.com key.
   - `CORS_ORIGINS`: Your deployed Vercel URL (e.g., `https://weathergpt.vercel.app`) — you can update this after Step 3.
4. Once deployed, verify `https://<your-render-service>.onrender.com/api/health` returns `{"status": "ok", "service": "WeatherGPT API"}` and Swagger docs load at `/docs`.

## 3. Deploy Frontend on Vercel
1. Go to [vercel.com](https://vercel.com) → **Add New → Project** → import your GitHub repository.
2. Configure:
   - **Root Directory:** `frontend`
   - **Framework Preset:** `Vite`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
3. Add Environment Variable:
   - `VITE_API_BASE_URL` = `https://<your-render-service>.onrender.com/api`
4. Click **Deploy**.
5. Copy your live Vercel URL and add it to `CORS_ORIGINS` on Render (then trigger a manual redeploy/save on Render).

## 4. Post-Deployment Smoke Test
1. Open your Vercel URL → **Create Account** → confirm the new row appears in Supabase **Table Editor → `users`**.
2. Sign out and sign back in to confirm DB password validation works end to end.
3. Ask WeatherGPT: *"What's the current weather in Tirupati?"*
4. Open **Dashboard & Charts** and test `7d` / `30d` historical charts.
5. Open **Alerts & Locations**, save a city, and click **Run Alert Check Now**.
