"use client";

import { useState } from "react";
import { mutate } from "swr";

import { apiPost } from "@/lib/api";
import type { Action } from "@/lib/types";

import { RiskBadge } from "./RiskBadge";
import { useToast } from "./ToastProvider";

const REVALIDATE_KEYS = ["/approvals/pending", "/incidents?limit=15", "/servers"];

async function revalidate() {
  await Promise.all(REVALIDATE_KEYS.map((key) => mutate(key)));
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Request failed";
}

type ApprovalButtonsProps = {
  incidentId: string;
  actionId: string;
  actionName: string;
  risk: string;
};

export function ApprovalButtons({
  incidentId,
  actionId,
  actionName,
  risk,
}: ApprovalButtonsProps) {
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const [rejecting, setRejecting] = useState(false);
  const [reason, setReason] = useState("");

  const approve = async () => {
    if (busy) {
      return;
    }
    setBusy(true);
    try {
      await apiPost<Action>(
        `/incidents/${incidentId}/actions/${actionId}/approve`,
        { user: "dashboard-user" },
      );
      toast.success(`Approved ${actionName}`);
      await revalidate();
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  const reject = async () => {
    if (busy) {
      return;
    }
    setBusy(true);
    try {
      await apiPost<Action>(
        `/incidents/${incidentId}/actions/${actionId}/reject`,
        { user: "dashboard-user", reason },
      );
      toast.success(`Rejected ${actionName}`);
      setRejecting(false);
      setReason("");
      await revalidate();
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex flex-col items-end gap-2">
      <div className="flex flex-wrap items-center justify-end gap-2">
        <RiskBadge risk={risk} />
        <button
          type="button"
          onClick={approve}
          disabled={busy}
          className="btn btn-success"
        >
          Approve
        </button>
        <button
          type="button"
          onClick={() => setRejecting((current) => !current)}
          disabled={busy}
          className="btn btn-danger"
        >
          Reject
        </button>
      </div>

      {rejecting ? (
        <div className="flex flex-wrap items-center justify-end gap-2">
          <input
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            placeholder="Reason (optional)"
            className="field w-48 py-1 text-xs"
          />
          <button
            type="button"
            onClick={reject}
            disabled={busy}
            className="btn bg-rose-500 text-white hover:bg-rose-400"
          >
            Confirm reject
          </button>
          <button
            type="button"
            onClick={() => {
              setRejecting(false);
              setReason("");
            }}
            disabled={busy}
            className="btn btn-ghost"
          >
            Cancel
          </button>
        </div>
      ) : null}
    </div>
  );
}
