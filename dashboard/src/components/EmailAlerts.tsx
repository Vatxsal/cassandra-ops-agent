"use client";

import { useState } from "react";
import { mutate } from "swr";

import { useToast } from "@/components/ToastProvider";
import { apiPost } from "@/lib/api";
import { useNotifications } from "@/lib/hooks";
import { timeAgo } from "@/lib/format";
import type { NotificationStatus } from "@/lib/types";

const KEY = "/notifications";

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Request failed";
}

export function EmailAlerts() {
  const toast = useToast();
  const { data } = useNotifications();
  const [busy, setBusy] = useState<"send" | "toggle" | null>(null);

  if (!data) {
    return null;
  }

  const everyMinutes = Math.max(1, Math.round(data.interval_seconds / 60));

  const sendNow = async () => {
    setBusy("send");
    try {
      await apiPost<NotificationStatus>("/notifications/send-now", {});
      toast.success("Summary email sent");
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(null);
      await mutate(KEY);
    }
  };

  const toggle = async () => {
    setBusy("toggle");
    const enabled = !data.digest_enabled;
    try {
      await apiPost<NotificationStatus>("/notifications/digest", { enabled });
      toast.success(
        enabled ? "Email summary on: the first one is on its way" : "Email summary off",
      );
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(null);
      await mutate(KEY);
    }
  };

  return (
    <section className="flex flex-col gap-3 rounded-xl border border-slate-800 bg-slate-900/60 p-4">
      <div>
        <h2 className="text-lg font-semibold">Email alerts</h2>
        <p className="text-sm text-slate-400">
          Get a summary email (healthy servers, open and resolved incidents). Approval requests
          and escalations are emailed automatically.
        </p>
      </div>

      {data.email_ready ? null : (
        <p className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-sm text-amber-200">
          {data.problem ?? "Email is not set up."}
        </p>
      )}

      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={() => {
            void sendNow();
          }}
          disabled={busy !== null || !data.email_ready}
          className="rounded-lg bg-cyan-500 px-3 py-1.5 text-xs font-semibold text-cyan-950 transition hover:bg-cyan-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-300 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {busy === "send" ? "Sending..." : "Send summary now"}
        </button>

        <button
          type="button"
          role="switch"
          aria-checked={data.digest_enabled}
          onClick={() => {
            void toggle();
          }}
          disabled={busy !== null || (!data.email_ready && !data.digest_enabled)}
          className="flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs font-semibold text-slate-100 transition hover:border-slate-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-300 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <span
            className={`inline-block h-2.5 w-2.5 rounded-full ${
              data.digest_enabled ? "bg-emerald-400" : "bg-slate-600"
            }`}
          />
          {data.digest_enabled
            ? `Summary every ${everyMinutes} min: ON`
            : `Summary every ${everyMinutes} min: OFF`}
        </button>

        {data.last_sent_at ? (
          <span className="text-xs text-slate-400">
            Last sent {timeAgo(data.last_sent_at)}
          </span>
        ) : null}
      </div>

      {data.last_error ? (
        <p className="text-xs text-red-300">Last send failed: {data.last_error}</p>
      ) : null}
    </section>
  );
}
