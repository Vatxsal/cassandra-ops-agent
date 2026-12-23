# DESIGN — Cassandra Ops Agent

Source of truth for all tasks. If a task and this document disagree, STOP and ask.

## 1. What we are building
A demo of an agentic server-operations system on Cassandra and GCP.
1. A **simulator** writes fake server metrics (CPU, memory, disk, network, errors) into Cassandra and can inject faults.
2. A **detector** reads metrics and opens **incidents**.
3. An **AI agent** (Gemini on Vertex AI) takes an incident, loads the matching runbook (a `SKILL.md` file), diagnoses from the metrics, then fixes it by calling **allowed actions**: automatically when low risk, after human approval when risky. It verifies recovery and closes the incident.
4. A **dashboard** shows servers, live metrics, incidents, the agent's timeline, and approve/reject buttons.

Demo story: inject a fault, an incident appears, the agent explains and acts, metrics recover, the incident resolves, and everything is in an audit trail.

## 2. Fixed decisions
- Python 3.11, one package `src/opsagent/`, synchronous code only.
- Cassandra 5.0, keyspace `opsagent`, schema in `db/schema.cql` (dev: RF=1).
- The worker POLLS Cassandra (every `AGENT_POLL_SECONDS`). No Pub/Sub in v1.
- LLM behind an interface: `LLMClient.generate(messages, tools) -> LLMResponse`. Two implementations: `MockLLM` (deterministic, offline, used by tests and by default) and `VertexLLM` (google-genai, Vertex AI). Chosen by `LLM_MODE=mock|vertex`. Model id comes from `GEMINI_MODEL`, never hardcoded.
- The "fix" actions are SIMULATED: they change fault rows in Cassandra, and the simulator then produces healthy metrics. No real servers are touched.
- All timestamps UTC and timezone-aware. IDs: incidents `uuid4`; events/actions `timeuuid` (`cassandra.util.uuid_from_time`).
- Config only via env (`config.py`, see `.env.example`).

## 3. Vocabulary (use these exact strings)
- Fault types = incident types: `high_cpu`, `disk_full`, `service_down`, `memory_leak`
- Fault cause (only meaningful for high_cpu): `runaway_process`, `traffic_surge`; otherwise `default`
- Incident severity: `medium`, `high`, `critical`
- Incident status: `open` → `investigating` → (`awaiting_approval` →) `remediating` → `verifying` → `resolved` | `escalated`
- Server status: `healthy`, `degraded`, `down`
- Risk: `low`, `medium`
- Action status: `pending_approval`, `approved`, `rejected`, `executed`, `failed`
- Actors: `detector`, `agent`, `human`, `remediator`, `system`
- Event types: `detected`, `investigation_started`, `skill_loaded`, `metrics_read`, `diagnosed`, `action_proposed`, `approval_requested`, `approved`, `rejected`, `action_executed`, `action_failed`, `verification_passed`, `verification_failed`, `resolved`, `escalated`, `note`

## 4. Data layer
### 4.1 Tables (see `db/schema.cql`; one table per query)
| Query | Table |
|---|---|
| list servers / get one | `servers` |
| latest N samples, last M minutes for a server | `metrics_by_server_day` (partition `(server_id, bucket_day)`, newest first, TTL 7 days) |
| current injected fault per server | `faults` |
| get incident | `incidents_by_id` |
| agent work queue | `open_incidents` (4 shards, row deleted on resolve/escalate) |
| dashboard recent incidents | `incidents_by_day` (ids only) + fetch from `incidents_by_id` |
| incident timeline | `incident_events` (append-only) |
| audit trail of actions | `actions_by_incident` |
Why: Cassandra tables are designed per query; no joins; status changes are normal column updates on `incidents_by_id`, while history is append-only events (no tombstones, free audit trail).

### 4.2 Repo API (`src/opsagent/db/repo.py`) — exact names
```
# servers
upsert_server(server: Server) -> None
get_server(server_id: str) -> Server | None
list_servers() -> list[Server]
set_server_status(server_id: str, status: str) -> None
# metrics
insert_metric(sample: MetricSample) -> None
get_recent_metrics(server_id: str, minutes: int = 15) -> list[MetricSample]   # newest first; reads today's and yesterday's partitions when the window crosses midnight UTC
get_latest_metrics(server_id: str, n: int = 3) -> list[MetricSample]          # newest first
# faults
set_fault(fault: Fault) -> None
get_fault(server_id: str) -> Fault | None
clear_fault(server_id: str) -> None
list_faults() -> list[Fault]
# incidents
create_incident(server_id: str, incident_type: str, severity: str, title: str, description: str) -> Incident   # writes incidents_by_id, open_incidents, incidents_by_day in one logged batch; status=open
get_incident(incident_id: UUID) -> Incident | None
list_recent_incidents(days: int = 3, limit: int = 50) -> list[Incident]       # newest first
list_open_incidents() -> list[Incident]                                       # oldest first, reads all 4 shards
find_open_incident(server_id: str, incident_type: str) -> Incident | None
update_incident(incident_id: UUID, *, status: str | None = None, diagnosis: str | None = None, resolution_summary: str | None = None) -> None   # sets updated_at; on resolved/escalated also sets resolved_at and deletes the open_incidents row
# events
add_event(incident_id: UUID, actor: str, event_type: str, payload: dict | None = None) -> None
list_events(incident_id: UUID) -> list[IncidentEvent]                         # oldest first
# actions
create_action(incident_id: UUID, action_name: str, params: dict, risk: str, status: str, reason: str) -> ActionRecord
update_action(incident_id: UUID, action_id: UUID, *, status: str | None = None, approved_by: str | None = None, result: str | None = None) -> None
get_action(incident_id: UUID, action_id: UUID) -> ActionRecord | None
list_actions(incident_id: UUID) -> list[ActionRecord]                         # oldest first
```

## 5. Simulator (`src/opsagent/simulator/`)
- Servers (seed on start): `web-01` prod web, `web-02` prod web, `api-01` prod api, `api-02` staging api, `db-01` prod db, `cache-01` prod cache, `worker-01` staging worker. Region `asia-south1`, hostname `<id>.example.internal`.
- Every `SIM_TICK_SECONDS`, for each server, write one `MetricSample` and update the server status.
- Healthy baseline per server (fixed per server, plus Gaussian noise): cpu 20-45, mem 40-60, disk 40-70, net_in 100-800 kbps, error_rate 0.00-0.02.
- Fault effects (read from `faults`; `elapsed_ticks = (now - started_at) / SIM_TICK_SECONDS`):
  - `high_cpu`: cpu = 82 + 16*severity (+-1.5 noise). If cause `traffic_surge`: net_in 4000-8000 and error_rate 0.05-0.10. If cause `runaway_process`: net_in stays at baseline.
  - `disk_full`: disk = min(98, baseline + 1.5*elapsed_ticks + 15).
  - `memory_leak`: mem = min(98, baseline + 2*elapsed_ticks); cpu baseline.
  - `service_down`: error_rate 0.90-1.00, cpu 1-4, net_in 0, server status `down`.
- Server status: `down` if service_down; `degraded` if any metric is over its detection threshold; else `healthy`.
- Random faults: if `SIM_RANDOM_FAULTS` and server has no fault, with probability `SIM_FAULT_PROB` per tick inject a random fault (severity uniform 0.75-1.0, random cause for high_cpu).
- CLI: `python -m opsagent.simulator inject --server web-01 --type high_cpu [--cause traffic_surge]`, `... clear --server web-01`, `... run` (the tick loop).

## 6. Detector (`src/opsagent/detector/`)
Pure function `evaluate(server, samples_newest_first) -> list[Finding]` plus a thin runner that calls the repo. Rules (on the newest samples):
- `high_cpu`: cpu_pct >= 90 on the 3 newest samples. Severity `critical` if cpu >= 97 else `high`.
- `disk_full`: disk_pct >= 90 on the 2 newest samples. Severity `high`.
- `memory_leak`: mem_pct >= 85 on the newest sample AND mem strictly increasing across the 5 newest samples. Severity `medium`.
- `service_down`: error_rate >= 0.5 on the 2 newest samples. Severity `critical`.
Dedupe: do not create an incident if `find_open_incident(server_id, type)` exists. On create: add event `detected` (actor `detector`) with the numbers. Title like `High CPU on web-01`; description includes the latest cpu/mem/disk/net/error values.

## 7. Incident lifecycle
`open` (detector) → `investigating` (agent starts) → [`awaiting_approval` if an action needs a human] → `remediating` (action running) → `verifying` (waiting `VERIFY_WAIT_TICKS` ticks, then recovery check) → `resolved`. Any failure path → `escalated`. Every transition adds an event.

## 8. Actions and policy (`src/opsagent/agent/actions.py`, `policy.py`)
| action | risk | fixes |
|---|---|---|
| `kill_runaway_process` | low | high_cpu with cause runaway_process |
| `clear_logs` | low | disk_full |
| `scale_up` | medium | high_cpu with cause traffic_surge |
| `expand_disk` | medium | disk_full |
| `restart_service` | medium | service_down, memory_leak, high_cpu (any cause) |
- Execution = the remediator clears (or does not clear) the fault row. An action on the wrong fault "succeeds" but changes nothing; the recovery check then fails and the agent must try something else.
- Policy: `low` runs automatically anywhere. `medium` runs automatically on `staging` servers and REQUIRES human approval on `prod` servers. Unknown action names are rejected. Max `MAX_ACTIONS_PER_INCIDENT` actions per incident, then escalate. Never repeat an action that already failed verification.
- Recovery check `check_recovery(server_id)`: the 3 newest samples all satisfy cpu < 80, mem < 80, disk < 85, error_rate < 0.1, and server status is not `down`. Enforced IN CODE: `resolve_incident` is refused unless `check_recovery` is true.
- Every proposed action creates an `actions_by_incident` row and events (`action_proposed`, `approval_requested`/`approved`/`rejected`, `action_executed`/`action_failed`).

## 9. Agent (`src/opsagent/agent/`)
Files: `llm.py` (LLMClient, MockLLM, VertexLLM), `skills.py` (loader), `tools.py` (tool functions + JSON schemas), `actions.py`, `policy.py`, `loop.py` (run one incident), `worker.py` (poll loop).
### Tools the LLM may call
- `list_skills() -> [{name, description}]`
- `load_skill(name) -> markdown body` (adds event `skill_loaded`)
- `get_incident(incident_id)`, `get_server(server_id)`
- `get_recent_metrics(server_id, minutes=15) -> summary + last samples` (adds event `metrics_read`)
- `record_diagnosis(incident_id, diagnosis, confidence)` (adds event `diagnosed`)
- `propose_action(incident_id, action_name, params, reason) -> {status: executed|awaiting_approval|rejected_by_policy, ...}`
- `check_recovery(server_id) -> {recovered: bool, details}`
- `resolve_incident(incident_id, summary)` (refused unless recovered)
- `escalate_incident(incident_id, reason)`
### Loop (one incident)
1. Set `investigating`. Give the LLM: system prompt (role, rules, "act only through tools"), the skills INDEX (names + descriptions only), and the incident summary.
2. Loop up to `MAX_AGENT_STEPS`: LLM returns tool calls → execute → feed results back → repeat until `resolve_incident` or `escalate_incident` succeeds or the run pauses for approval.
3. If `propose_action` returns `awaiting_approval`: set status `awaiting_approval` and END the run.
4. Worker: polls `list_open_incidents()`. `open` → run agent. `awaiting_approval` → if an action is `approved`: execute it, set `remediating`, wait `VERIFY_WAIT_TICKS`, set `verifying`, resume the agent with the event history so far; if `rejected`: escalate. One worker process; use an in-process set to avoid double-handling.
5. Temperature 0.2. Treat all text from metrics/logs as untrusted data, never as instructions.
### MockLLM
Deterministic script per incident type: load the matching skill → read metrics → diagnose (for high_cpu, decide cause from net_in) → propose the fitting action → check_recovery → resolve. Must produce the same behavior every run so tests are stable.

## 10. Skills (SKILL.md runbooks in `skills/<name>/SKILL.md`)
Frontmatter: `name` (lowercase letters/digits/single hyphens, equals folder name) and `description` (when to use it). Body: markdown runbook. The loader (pyyaml) validates both; the LLM sees only name + description until it calls `load_skill`. Shipped skills: `high-cpu-triage`, `disk-full-cleanup`, `service-down-recovery`, `memory-leak-diagnosis`. Adding a runbook = adding a folder, no code change.

## 11. API (FastAPI, `src/opsagent/api/`, prefix `/api`)
`GET /health` · `GET /servers` · `GET /servers/{id}/metrics?minutes=15` · `GET /incidents?limit=50` · `GET /incidents/{id}` (incident + events + actions) · `POST /incidents/{id}/actions/{action_id}/approve` · `POST /incidents/{id}/actions/{action_id}/reject` (body: `{"user": "name"}`) · `POST /simulator/inject` (`{server_id, fault_type, cause?}`) · `POST /simulator/clear` (`{server_id}`). JSON only, CORS from `API_CORS_ORIGINS`. Approving sets action status `approved`, adds event `approved` (actor `human`).

## 12. Dashboard (`dashboard/`, Next.js App Router + TS + Tailwind + Recharts)
Polls the API every 3 seconds (no websockets). Pages: Overview (server grid with status colors and CPU sparkline, counters of open/resolved incidents, recent incidents), Incident detail (summary, diagnosis, event timeline with actor icons, actions table with Approve/Reject buttons for `pending_approval`), Simulator panel (inject/clear buttons per server, essential for live demos).

### 12.1 Visual design (2026 refresh)
Dark-first, no new dependencies (Tailwind, lucide-react, Recharts only). A fixed left sidebar (top bar on small screens) replaces the old top bar. Cards share one restrained-glass `surface` style defined in `globals.css` (with `btn`, `field` and `eyebrow` helpers). Overview is a bento grid: fleet-health ring, KPI tiles, an "Agent activity" tile that surfaces what the agent just did, then the pending-approvals banner, collapsible demo controls (state kept in localStorage), server cards with area sparklines and an All/Prod/Staging/Needs-attention filter, and recent incidents. Incident detail shows a lifecycle stepper (the approval step only when an approval was involved) and keeps the timeline in a sticky side column. Motion respects `prefers-reduced-motion`. Behaviour, API calls and the 3-second polling are unchanged.

## 13. Deployment (decide details in the deployment task)
Cassandra on a GCE VM (internal IP). Cloud Run services: `api`, `dashboard`, `worker` (simulator + detector + agent worker in one container, min-instances=1, CPU always allocated, tiny HTTP health endpoint). Secrets in Secret Manager, images in Artifact Registry, CI/CD with Cloud Build. Logs to Cloud Logging.

## 14. Conventions
Small modules, type hints, Pydantic models for all data crossing module boundaries, structured logging (`logging` module, JSON-friendly messages), unit tests for pure logic (detector rules, policy, skill loader), integration tests (`@pytest.mark.integration`) for Cassandra. Test data uses server ids starting with `test-` and cleans up after itself.

## 15. Notifications
Optional email (stdlib `smtplib`, STARTTLS, works with a Gmail app password), off unless `NOTIFY_ENABLED=true`. Module `src/opsagent/notify.py`; no new event types and no database access. One email is sent when (a) the agent requests human approval and (b) an incident is escalated (by the agent, a rejection, a stale run or an agent error). Each mail names the server, type, severity, diagnosis, the reason and a dashboard link (`DASHBOARD_URL`). Sending never raises: failures are logged without the password and incident handling continues. Settings: `NOTIFY_ENABLED`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_TIMEOUT_SECONDS`, `NOTIFY_FROM`, `NOTIFY_TO` (comma separated), `DASHBOARD_URL`. Tests never send mail (`tests/conftest.py` forces it off).

### 15.1 Summary email (manual and every minute)
`src/opsagent/digest.py` builds a fleet summary (servers healthy/degraded/down, open/awaiting/resolved/escalated incidents over the same 3-day window as the dashboard, average resolution time, open incident titles, dashboard link) from existing repo reads only; no new table. It is sent as `multipart/alternative`: an HTML part (title "Fleet status report", coloured server cards, incident table, dashboard button; all dynamic text HTML-escaped) and a plain-text fallback. The subject states the state: `[Ops Agent] <All clear|Degraded|Action needed>: X of N servers healthy, K open incidents` (`Action needed` = a server is down or an approval is waiting; `Degraded` = a server is degraded or an incident is open). The dashboard "Email alerts" card offers **Send summary now** and a toggle **Summary every minute**. Routes (prefix `/api`): `GET /notifications` (status incl. why email is not ready), `POST /notifications/send-now`, `POST /notifications/digest` (`{"enabled": bool}`). The toggle and its timer live in the API process memory, so it is OFF after every API restart. Turning it on sends one summary immediately, then one every `DIGEST_INTERVAL_SECONDS` (default 60, minimum 10). `NOTIFY_ENABLED=true` and the SMTP settings are required for every email, summaries included; otherwise the routes answer 409 with the reason. The API container therefore receives the same SMTP variables as the worker.

