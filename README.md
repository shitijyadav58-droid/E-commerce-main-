# Supply Chain POC Backend

FastAPI backend with modular services for AI agents, demand forecasting, and optional blockchain payments.

## Quick start

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:PYTHONPATH = (Get-Location).Path
uvicorn main:app --reload
```

## Structure

- `api/` FastAPI app and routers
- `core/` configuration, logging, integrations
- `models/` pydantic models and ML artifacts
- `services/` business logic + ML + blockchain
- `agents/` agent definitions and orchestration

## Notes

- Mongo connection: set `MONGO_URI` and `MONGO_DB` in `.env`.
- Blockchain is optional; enable with `BLOCKCHAIN_ENABLED=true` and `WEB3_PROVIDER_URL`.
