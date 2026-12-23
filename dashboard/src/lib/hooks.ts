"use client";

import useSWR from "swr";

import { apiGet } from "@/lib/api";
import type {
  Fault,
  Health,
  Incident,
  IncidentDetail,
  Metric,
  NotificationStatus,
  PendingApproval,
  Server,
  Stats,
} from "@/lib/types";

const SWR_OPTIONS = { refreshInterval: 3000, keepPreviousData: true };

export function useHealth() {
  return useSWR<Health>("/health", (path: string) => apiGet<Health>(path), SWR_OPTIONS);
}

export function useServers() {
  return useSWR<Server[]>("/servers", (path: string) => apiGet<Server[]>(path), SWR_OPTIONS);
}

export function useStats() {
  return useSWR<Stats>("/stats", (path: string) => apiGet<Stats>(path), SWR_OPTIONS);
}

export function useIncidents(limit: number) {
  const key = `/incidents?limit=${limit}`;
  return useSWR<Incident[]>(key, (path: string) => apiGet<Incident[]>(path), SWR_OPTIONS);
}

export function useIncident(id: string) {
  const key = `/incidents/${id}`;
  return useSWR<IncidentDetail>(key, (path: string) => apiGet<IncidentDetail>(path), SWR_OPTIONS);
}

export function usePendingApprovals() {
  return useSWR<PendingApproval[]>(
    "/approvals/pending",
    (path: string) => apiGet<PendingApproval[]>(path),
    SWR_OPTIONS,
  );
}

export function useMetrics(serverId: string, minutes: number) {
  const key = `/servers/${serverId}/metrics?minutes=${minutes}`;
  return useSWR<Metric[]>(key, (path: string) => apiGet<Metric[]>(path), SWR_OPTIONS);
}

export function useNotifications() {
  return useSWR<NotificationStatus>(
    "/notifications",
    (path: string) => apiGet<NotificationStatus>(path),
    SWR_OPTIONS,
  );
}

export function useFaults() {
  return useSWR<Fault[]>("/simulator/faults", (path: string) => apiGet<Fault[]>(path), SWR_OPTIONS);
}
