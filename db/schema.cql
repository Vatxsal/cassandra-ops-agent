-- Cassandra Ops Agent schema. Dev: SimpleStrategy, RF=1. Every statement is idempotent.
-- Tables are designed per QUERY (see docs/DESIGN.md section 4).

CREATE KEYSPACE IF NOT EXISTS opsagent
  WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

-- Q: list servers / get one server
CREATE TABLE IF NOT EXISTS opsagent.servers (
  server_id   text PRIMARY KEY,
  hostname    text,
  env         text,          -- prod | staging
  server_role text,          -- web | api | db | cache | worker
  region      text,
  status      text,          -- healthy | degraded | down
  updated_at  timestamp
);

-- Q: latest N samples / last M minutes for one server (time series, newest first)
-- Partition = one server for one UTC day -> bounded partition size. TTL = 7 days.
CREATE TABLE IF NOT EXISTS opsagent.metrics_by_server_day (
  server_id   text,
  bucket_day  date,
  ts          timestamp,
  cpu_pct     double,
  mem_pct     double,
  disk_pct    double,
  net_in_kbps double,
  error_rate  double,
  PRIMARY KEY ((server_id, bucket_day), ts)
) WITH CLUSTERING ORDER BY (ts DESC)
  AND default_time_to_live = 604800;

-- Q: which fault is currently injected on a server (simulator input; remediator clears it)
CREATE TABLE IF NOT EXISTS opsagent.faults (
  server_id  text PRIMARY KEY,
  fault_type text,           -- high_cpu | disk_full | service_down | memory_leak
  cause      text,           -- runaway_process | traffic_surge | default
  severity   double,         -- 0.0 - 1.0
  started_at timestamp
);

-- Q: get one incident by id (status etc. are normal columns, updated in place)
CREATE TABLE IF NOT EXISTS opsagent.incidents_by_id (
  incident_id        uuid PRIMARY KEY,
  server_id          text,
  incident_type      text,
  severity           text,   -- medium | high | critical
  title              text,
  description        text,
  status             text,   -- open | investigating | awaiting_approval | remediating | verifying | resolved | escalated
  diagnosis          text,
  resolution_summary text,
  created_at         timestamp,
  updated_at         timestamp,
  resolved_at        timestamp
);

-- Q: agent work queue = incidents that are not resolved/escalated.
-- Sharded into 4 partitions (shard = incident_id.int % 4) so no single hot partition.
-- Row is DELETED when the incident reaches resolved/escalated.
CREATE TABLE IF NOT EXISTS opsagent.open_incidents (
  shard         int,
  created_at    timestamp,
  incident_id   uuid,
  server_id     text,
  incident_type text,
  PRIMARY KEY ((shard), created_at, incident_id)
) WITH CLUSTERING ORDER BY (created_at ASC, incident_id ASC);

-- Q: dashboard "recent incidents" (newest first). IDs only; details come from incidents_by_id.
CREATE TABLE IF NOT EXISTS opsagent.incidents_by_day (
  bucket_day  date,
  created_at  timestamp,
  incident_id uuid,
  PRIMARY KEY ((bucket_day), created_at, incident_id)
) WITH CLUSTERING ORDER BY (created_at DESC, incident_id ASC);

-- Q: full timeline of one incident. Append-only: never updated, so no tombstones.
CREATE TABLE IF NOT EXISTS opsagent.incident_events (
  incident_id uuid,
  ts          timeuuid,
  actor       text,          -- detector | agent | human | remediator | system
  event_type  text,
  payload     text,          -- JSON string
  PRIMARY KEY ((incident_id), ts)
) WITH CLUSTERING ORDER BY (ts ASC);

-- Q: all actions (proposed/approved/executed) of one incident = the audit trail.
CREATE TABLE IF NOT EXISTS opsagent.actions_by_incident (
  incident_id uuid,
  action_id   timeuuid,
  action_name text,
  params      text,          -- JSON string
  risk        text,          -- low | medium
  status      text,          -- pending_approval | approved | rejected | executed | failed
  reason      text,
  approved_by text,
  result      text,
  created_at  timestamp,
  updated_at  timestamp,
  PRIMARY KEY ((incident_id), action_id)
) WITH CLUSTERING ORDER BY (action_id ASC);
