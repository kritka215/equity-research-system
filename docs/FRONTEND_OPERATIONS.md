# Frontend Operations Guide (Local Execution)

## 1. Prerequisites
- Python `.venv` (already configured in repository root)
- Node.js LTS (`v26.14.0` installed under `C:\Program Files\nodejs`)

## 2. Install & Build Frontend
```powershell
$env:PATH = "C:\Program Files\nodejs;" + $env:PATH
cd frontend
npm install
npm run build
```

## 3. Local Startup Commands (Two Terminals)
**Terminal 1 — Start Python Backend API (`127.0.0.1:8000`):**
```powershell
.\.venv\Scripts\python.exe -m src.api.server --host 127.0.0.1 --port 8000
```

**Terminal 2 — Start Next.js Frontend (`http://localhost:3000`):**
```powershell
$env:PATH = "C:\Program Files\nodejs;" + $env:PATH
cd frontend
npm run start
```
*(Or `npm run dev` for hot-reloading development mode.)*

## 4. Environment Variables
- `NEXT_PUBLIC_API_BASE` (optional, defaults to `http://127.0.0.1:8000`).

## 5. Test Commands
- **Frontend unit tests:** `cd frontend; npm test`
- **Backend + API adapter regression suite:** `.\.venv\Scripts\python.exe -m pytest tests/ -q`
