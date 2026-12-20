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

For a public deployment behind a reverse proxy on the same host, set these in the frontend server environment instead. Never set `TRACKSIDE_LOCAL_REAL_DATA` there; the server refuses to start with both.

| Variable | Value |
| --- | --- |
| `TRACKSIDE_PUBLIC_ORIGIN` | The exact public https origin, such as `https://apex.example.com` (no path or trailing slash) |
| `TRACKSIDE_BACKEND_URL` | The loopback backend root, such as `http://127.0.0.1:8000` |
| `TRACKSIDE_ACCESS_KEY` | The backend's key: 32 or more printable ASCII characters, no spaces. Server-only |
| `TRACKSIDE_SATELLITE_REGISTRATION_DIR`, `TRACKSIDE_SATELLITE_LAYOUT_REGISTRY` | Optional reviewed imagery registrations. Without them the map stays on graphite |

The proxy must forward `Host` and `X-Forwarded-Host` as the public host and `X-Forwarded-Proto: https`, and strip any client `X-Trackside-*` headers. Trackside then refuses any request with a foreign `Host`, `Origin` or cross-site `Sec-Fetch-Site`, requires a matching `Origin` on every POST, never forwards catalogue refreshes or job cancellation (operator actions use the backend directly), and limits request bodies to 16 KiB. Reads (GET) carry only public data and need no `Origin`, which browsers omit on same-origin reads; rate limiting belongs to the reverse proxy. The server also refuses to start if the build included the prototype lab (`APEX_LAB=1`) or the synthetic fixture (`NEXT_PUBLIC_TRACKSIDE_FIXTURE=1`), so build without either.

Latest selection wins. The proxy gives each browser an anonymous session cookie, `apex_tsv` (`HttpOnly; SameSite=Lax; Path=/api/trackside`, `Secure` except for the local http integration), and each page load sends its in-memory tab ID and selection generation as `X-Apex-Tab` and `X-Apex-Generation`. The proxy forwards only a keyed digest of cookie and tab (`X-Trackside-Visitor`, keyed by the existing access key, so there is no new secret) with the generation; the backend never sees the cookie. When a tab moves on, or leaves through `POST visitor/release` (a keepalive request on page exit, counted as a write by the reverse proxy), the backend cancels work that only that tab wanted after a 3-second grace. Work another tab still polls, or that an anonymous or operator request submitted, is never cancelled; an unpolled lease lapses after 5 minutes. Keep stripping client `X-Trackside-*` headers: the browser's headers use the `X-Apex-` prefix.

From `web/`:

```bash
npm ci
npm run build
npm run start -- --hostname 127.0.0.1
```

Open http://127.0.0.1:3000.

[API schema](../contracts/trackside/v1/) · [Python backend](../src/apex/trackside/) · [Frontend source](app/) · [Research](../research/README.md)
