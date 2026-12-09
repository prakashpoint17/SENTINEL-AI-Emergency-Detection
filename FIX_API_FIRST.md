# SENTINEL AI — Fix API Connection First

## Critical: Backend API Must Work Before Simulation Can Test

Your screenshot shows: "API down Failed to fetch"

This must be fixed FIRST. The simulation server is useless if the basic API doesn't work.

## Checklist to Fix API Connection

### 1. Is FastAPI Running?
- Run: `cd backend && .venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000`
- Visit: `http://localhost:8000/docs`
- Should see FastAPI interactive docs

### 2. Check Frontend API Base URL
In `frontend/src/api/client.ts`:
```typescript
const API_BASE = "/api/v1";
```
This uses relative path, which works if both frontend and backend are on same origin.

### 3. CORS Settings
Check `backend/app/main.py` for CORS configuration:
```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # Vite dev server
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### 3. Database Connection
- Ensure PostgreSQL is running
- Check `backend/app/db/session.py` connection
- Verify `backend/app/db/seed.py` has been run

### 4. Test Basic Endpoints
Visit these URLs:
- `http://localhost:8000/docs` — FastAPI docs
- `http://localhost:8000/health` — Health check
- `http://localhost:8000/cameras` — Camera list
- `http://localhost:8000/analytics/overview` — Analytics overview

### 5. Frontend Test
Visit `http://localhost:5173` and check:
- No "API down" error
- Cameras load from backend
- Incidents load from backend

### 5. Common Issues & Fixes

| Issue | Fix |
|-------|-----|
| FastAPI not running | Start it: `cd backend && .venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000` |
| CORS error | Add `http://localhost:5173` to `ALLOWED_HOSTS`/`allow_origins` in main.py |
| Database error | Check PostgreSQL is running and `MIGRATIONS_ENABLED` is set correctly |
| Port already in use | Kill existing process on port 8000: `taskkill /F /IM python.exe` |
| Frontend can't reach backend | Check firewall, network, and that both dev servers are running |

### 6. Verification Steps

Complete this checklist:
- [ ] `http://localhost:8000/docs` loads without error
- [ ] `http://localhost:8000/cameras` returns camera data
- [ ] `http://localhost:8000/analytics/overview` returns data
- [ ] Frontend `http://localhost:5173` loads without "API down" error
- [ ] Cameras appear in Inventory page
- [ ] Incidents appear in Incidents page

### 7. If API Is Still Down

1. Open two terminals
2. Terminal 1: Start backend
   ```
   cd E:\projects\emergency_detector_cctv\backend
   .venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
3. Terminal 2: Start frontend
   ```
   cd E:\projects\emergency_detector_cctv\frontend
   npm.cmd run dev
   ```
4. Visit `http://localhost:5173` and verify API works

### 7. Once API Is Working

Then proceed with:
1. Simulation server setup
2. MediaMTX installation
3. Video file streaming
4. Camera registration from simulation
5. Full end-to-end testing

---
**Priority: Fix API connection BEFORE proceeding with simulation server implementation.**