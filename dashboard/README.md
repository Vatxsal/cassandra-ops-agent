# Ops Agent Dashboard

Next.js (App Router) + TypeScript + Tailwind dashboard for the Cassandra Ops Agent
demo. It shows live fleet health, incidents, the agent timeline, and lets a human
approve or reject risky actions and inject simulated faults.

## Pages

- **Overview** (`/`): stat cards (server status, incident counts, avg resolution),
  a pending-approvals banner with Approve/Reject, a server grid (CPU/memory/disk,
  status colors, CPU sparkline) and a recent-incidents table.
- **Incident detail** (`/incidents/[id]`): header with severity/status and duration,
  summary + diagnosis + resolution, an “Approval required” card when an action needs
  approval, an actions table, a 30-minute CPU/memory/disk chart with detected/action
  markers, and the full event timeline (with payload details).
- **Simulator** (`/simulator`): one-click demo scenarios, a custom fault form, and an
  active-faults table with per-row Clear buttons.

All pages poll every 3 seconds via SWR (`keepPreviousData`) — no websockets.

## API proxy

Browser code never talks to the Python API directly. `src/app/api/[...path]/route.ts`
forwards `GET`/`POST` requests to `${OPS_API_URL}/api/<path>` (query string and JSON
body included), adds `X-API-Key` when `OPS_API_KEY` is set, and only allows the
`health`, `servers`, `incidents`, `approvals`, `simulator`, and `stats` paths.

## Configuration

Copy the example env file and adjust if needed:

```bash
copy .env.local.example .env.local      # Windows
# cp .env.local.example .env.local      # macOS/Linux
```

| Variable | Description |
| --- | --- |
| `OPS_API_URL` | Python API base URL (default `http://localhost:8000`). Server-side only. |
| `OPS_API_KEY` | Optional API key sent as `X-API-Key`. Server-side only. |

These are **not** `NEXT_PUBLIC_` variables, so they never reach the browser.

## Run locally

Start the backend (Cassandra + runner + worker + API) and the dashboard. The simplest
way from the repo root:

```powershell
.\scripts\dev.ps1
```

That starts Cassandra, waits for it to be healthy, applies the schema, and opens the
runner, worker, API, and dashboard in separate PowerShell windows.

To run only the dashboard:

```bash
npm run dev        # http://localhost:3000
```

The dashboard expects the Python API at `OPS_API_URL` (default `http://localhost:8000`).

## Build

```bash
npm run build      # production build (output: standalone)
npm run start      # serve the production build
```

## Quality checks

```bash
npm run lint
npx tsc --noEmit
```

## Reset demo data

From the repo root (clears faults and incidents, keeps servers/schema):

```powershell
.\scripts\reset-demo.ps1
```
