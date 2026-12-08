---
name: memory-leak-diagnosis
description: Diagnose and fix steadily rising memory usage that points to a memory leak. Use for incidents of type memory_leak.
---
# Memory leak diagnosis

## When to use
Incident type is `memory_leak`: memory at or above 85% and strictly increasing over the last samples.

## Diagnose (tools: get_server, get_recent_metrics)
1. Check that mem_pct rises at every sample and estimate the rate per sample.
2. Check CPU and net_in. If both are normal, load is not the cause: this is a leak, not a traffic problem.
3. Call `record_diagnosis` with the memory trend (first value, latest value, rate).

## Fix (tool: propose_action)
- Use `restart_service` (medium risk): releases the leaked memory.
- `scale_up` and the low-risk actions do not fix a leak. Do not try them.
- On prod servers this needs human approval. State the memory numbers in the `reason`.

## Verify
Call `check_recovery`. Resolve only when recovered (memory below 80%).

## Escalate
If memory climbs again after a restart, or a human rejects the restart, call `escalate_incident`.
