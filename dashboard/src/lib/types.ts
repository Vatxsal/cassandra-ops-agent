// Types mirroring src/opsagent/api/schemas.py. Timestamps are ISO 8601 UTC strings.

export type Health = {
  status: string;
  cassandra: boolean;
};

export type Metric = {
  ts: string;
  cpu_pct: number;
  mem_pct: number;
  disk_pct: number;
  net_in_kbps: number;
  error_rate: number;
};

export type Server = {
  server_id: string;
  hostname: string;
  env: string;
  server_role: string;
  region: string;
  status: string;
  updated_at: string;
  latest: Metric | null;
  open_incidents: number;
};

export type Incident = {
  incident_id: string;
  server_id: string;
  incident_type: string;
  severity: string;
  title: string;
  description: string;
  status: string;
  diagnosis: string | null;
  resolution_summary: string | null;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
};

export type IncidentEvent = {
  ts: string;
  actor: string;
  event_type: string;
  payload: Record<string, unknown> | null;
};

export type Action = {
  action_id: string;
  action_name: string;
  params: Record<string, unknown>;
  risk: string;
  status: string;
  reason: string;
  approved_by: string | null;
  result: string | null;
  created_at: string;
  updated_at: string;
};

export type IncidentDetail = {
  incident: Incident;
  events: IncidentEvent[];
  actions: Action[];
};

export type PendingApproval = {
  incident_id: string;
  action_id: string;
  server_id: string;
  incident_type: string;
  action_name: string;
  risk: string;
  reason: string;
  created_at: string;
};

export type Fault = {
  server_id: string;
  fault_type: string;
  cause: string;
  severity: number;
  started_at: string;
};

export type ServerCounts = {
  healthy: number;
  degraded: number;
  down: number;
};

export type IncidentCounts = {
  open: number;
  awaiting_approval: number;
  resolved: number;
  escalated: number;
  total: number;
};

export type Stats = {
  servers: ServerCounts;
  incidents: IncidentCounts;
  avg_resolution_seconds: number | null;
};

export type NotificationStatus = {
  email_ready: boolean;
  problem: string | null;
  digest_enabled: boolean;
  interval_seconds: number;
  last_sent_at: string | null;
  last_error: string | null;
};
