# APEX application

## Run locally

Use Python 3.13 and Node.js 22.13 or later within Node 22.

### Backend

From the repository root:

```bash
python -m pip install -e ".[dev,trackside]"
python -m uvicorn apex.trackside.api:create_app --factory --host 127.0.0.1 --port 8765
```

For local real-data access, configure the backend environment before startup:

| Variable | Value |
| --- | --- |
| `TRACKSIDE_REAL_DATA` | `1` |
| `TRACKSIDE_ACCESS_KEY` | Private random secret, shared with the frontend server |
| `TRACKSIDE_INPUT_CACHE` | Existing telemetry cache directory (default: `data/cache`) |
| `TRACKSIDE_FIA_DIR` | Local FIA reference directory |
| `TRACKSIDE_STORAGE` | Writable private runtime storage directory |
| `TRACKSIDE_ALLOW_ACQUISITION` | `1` to acquire missing sessions, `0` for cached-only operation |

Keep credentials outside Git. The backend requires its access key for real-data requests.

### Frontend

Set `TRACKSIDE_BACKEND_URL=http://127.0.0.1:8765`, `TRACKSIDE_LOCAL_REAL_DATA=1` and the same private `TRACKSIDE_ACCESS_KEY` in the frontend server environment for local real-data access.

From `web/`:

```bash
npm ci
npm run build
npm run start -- --hostname 127.0.0.1
```

Open http://127.0.0.1:3000.

[API schema](../contracts/trackside/v1/) · [Python backend](../src/apex/trackside/) · [Frontend source](app/) · [Research](../research/README.md)
