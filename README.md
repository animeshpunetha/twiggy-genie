# Twiggy Genie

Order food from any AI assistant, over MCP.

**Status:** Phase 0, project setup. Only `/health` works so far.

## Run locally (Windows PowerShell)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Open http://localhost:8000/health. It should show `{"status":"ok"}`.

## Run tests

```powershell
cd backend
pytest
```
