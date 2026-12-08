---
name: disk-full-cleanup
description: Diagnose and fix a server whose disk usage is 90% or more and rising. Use for incidents of type disk_full.
---
# Disk full cleanup

## When to use
Incident type is `disk_full`: disk usage at or above 90% on the newest samples.

## Diagnose (tools: get_server, get_recent_metrics)
1. Confirm disk_pct is rising over the last samples and note how fast.
2. Check that cpu and memory are normal, so the cause is storage, not load.
3. Call `record_diagnosis` with the disk values and the growth you observed.

## Fix (tool: propose_action)
- First try `clear_logs` (low risk): frees space by removing old logs.
- If disk is still at or above 85% after verification, use `expand_disk` (medium risk).
- Never repeat an action that already failed.

## Verify
Call `check_recovery` after the action. Resolve only when recovered (disk below 85%).

## Escalate
Escalate if both actions failed, or if a human rejects an action.
