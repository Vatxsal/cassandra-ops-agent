---
name: high-cpu-triage
description: Diagnose and fix sustained high CPU (90% or more) on a server. Use for incidents of type high_cpu.
---
# High CPU triage

## When to use
Incident type is `high_cpu`: CPU stayed at or above 90% for several consecutive samples.

## Diagnose (tools: get_server, get_recent_metrics)
1. Compare `net_in_kbps` now with earlier samples. Normal is roughly 100-800 kbps.
   - Inbound traffic several times higher than normal (thousands of kbps) and error_rate slightly raised: **traffic surge**. The fix is more capacity.
   - Inbound traffic normal while CPU is pinned: **runaway process** on the server. The fix is to stop that process.
2. Check memory and disk. If both are normal, CPU is the only problem.
3. Call `record_diagnosis` with the cause and the numbers you saw (cpu, net_in, error_rate).

## Fix (tool: propose_action; try the least risky effective action first)
- Runaway process: `kill_runaway_process` (low risk).
- Traffic surge: `scale_up` (medium risk).
- If the first action did not bring CPU down after verification, try `restart_service` (medium risk).
- Never repeat an action that already failed.

## Verify
After an action runs, call `check_recovery`. Call `resolve_incident` only when it reports recovered.

## Escalate
Call `escalate_incident` if two actions did not fix the problem, or if a human rejects an action.
