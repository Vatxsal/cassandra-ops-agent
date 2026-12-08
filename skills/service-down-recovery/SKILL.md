---
name: service-down-recovery
description: Recover a server whose service is down (very high error rate, near-zero CPU and network). Use for incidents of type service_down.
---
# Service down recovery

## When to use
Incident type is `service_down`: error_rate at or above 0.5, CPU near zero, inbound network near zero, server status `down`.

## Diagnose (tools: get_server, get_recent_metrics)
1. Confirm error_rate is very high and CPU and net_in collapsed at the same moment.
2. Confirm memory and disk are normal, so the service stopped rather than the resources running out.
3. Call `record_diagnosis` with these numbers.

## Fix (tool: propose_action)
- Use `restart_service` (medium risk). Other actions do not help a stopped service, so do not try them.
- On prod servers this needs human approval. Explain the impact clearly in the `reason`.

## Verify
Call `check_recovery` after the restart. Resolve only when recovered (error_rate below 0.1 and status not down).

## Escalate
If the restart did not recover the service, or a human rejects it, call `escalate_incident` right away.
