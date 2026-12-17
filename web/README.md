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
| `TRACKSIDE_FASTF1_ONLINE` | `1` (default) to try FastF1 online first; `0` on hosts that cannot reach the F1 archive or must never wait for an F1 TV sign-in: no session or weather download goes through FastF1 (cached FastF1 sessions are still read). The catalogue refresh reads the event schedule from FastF1's own schedule backend, then Ergast, never from the signed-in live-timing backend |
| `TRACKSIDE_TRACINGINSIGHTS` | `1` (default) to acquire from the TracingInsights archive: merged, interpolated telemetry, so research-grade alignment and measurements, and the event locations, peak deceleration and entry maximum speed that depend on original sample timing, are withheld; zone-time differences under 50 ms are not shown (a conservative display rule) |
| `TRACKSIDE_TRACINGINSIGHTS_CACHE` | Archive cache directory (default: `$TRACKSIDE_STORAGE/tracinginsights`) |
| `TRACKSIDE_TRACINGINSIGHTS_WORKERS` | Parallel archive downloads (default: `6`) |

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
