# Local backend API

LeadChecker now has a small persistent HTTP API built with Python's standard
library and SQLite. It is intended for local MVP testing, not public deployment.

## Start it

From the `backend/` directory:

```powershell
python -m leadchecker.server
```

Open **http://127.0.0.1:8000**. The dashboard is served by the same process and
uses the API automatically. The database is created at
`backend/data/leadchecker.sqlite3` on first run. Set
`LEADCHECKER_DB_PATH` to use another location.

## Endpoints

- `GET /api/health` — health and storage mode
- `GET /api/industries` — available industry playbooks
- `GET /api/leads?industry=gym` — persistent leads for an industry
- `POST /api/leads` — create one lead (JSON)
- `POST /api/import` — validate and import CSV (JSON with `industry` and `csv_text`)
- `GET /api/analytics?industry=gym` — calculated workspace metrics

Example create request:

```json
{
  "industry": "gym",
  "full_name": "Asha Sharma",
  "phone": "+919876543210",
  "source": "website",
  "need": "membership",
  "consent_status": "unknown"
}
```

CSV imports retain the existing 1 MB / 1,000-row limits and consent validation.
Duplicate phone/email contacts are also checked against previously stored leads
in the same industry workspace.

## Test

```powershell
python -m unittest discover -s tests -v
```

## Important MVP security boundary

This local API binds to `127.0.0.1` by default and uses one local workspace.
It does **not** yet provide login, authorization, production-grade tenant
isolation, backups, rate limiting or encrypted database storage. Do not change
the host to `0.0.0.0` or deploy it publicly. The next production milestone is
authentication + tenant-scoped persistence and authorization tests before any
public hosting.
