"use client";

import { Mail } from "lucide-react";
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
    <section className="surface flex flex-col gap-4 p-5">
      <div className="flex items-start gap-3">
        <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-cyan-400/10 text-cyan-300">
          <Mail className="h-4 w-4" />
        </span>
        <div>
          <h2 className="text-sm font-semibold text-zinc-100">Email alerts</h2>
          <p className="mt-0.5 text-xs text-zinc-500">
            Approval requests and escalations are emailed automatically. Add a recurring fleet summary
            below.
          </p>
        </div>
      </div>

      {data.email_ready ? null : (
        <p className="rounded-xl border border-amber-400/30 bg-amber-400/10 px-3 py-2 text-xs text-amber-200">
          {data.problem ?? "Email is not set up."}
        </p>
      )}

      <button
        type="button"
        role="switch"
        aria-checked={data.digest_enabled}
        onClick={() => {
          void toggle();
        }}
        disabled={busy !== null || (!data.email_ready && !data.digest_enabled)}
        className="flex items-center justify-between gap-3 rounded-xl border border-white/10 bg-black/20 px-3.5 py-3 text-left transition hover:border-white/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-300/60 disabled:cursor-not-allowed disabled:opacity-50"
      >
        <span>
          <span className="block text-sm font-medium text-zinc-100">
            Summary every {everyMinutes} min
          </span>
          <span className="block text-xs text-zinc-500">
            {data.digest_enabled ? "On. Turns off when the API restarts." : "Off"}
          </span>
        </span>
        <span
          className={`relative h-6 w-11 shrink-0 rounded-full transition ${
            data.digest_enabled ? "bg-emerald-400" : "bg-white/15"
          }`}
        >
          <span
            className={`absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-all ${
              data.digest_enabled ? "left-[22px]" : "left-0.5"
            }`}
          />
        </span>
      </button>

      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={() => {
            void sendNow();
          }}
          disabled={busy !== null || !data.email_ready}
          className="btn btn-primary"
        >
          {busy === "send" ? "Sending..." : "Send summary now"}
        </button>
        {data.last_sent_at ? (
          <span className="text-xs text-zinc-500">Last sent {timeAgo(data.last_sent_at)}</span>
        ) : null}
      </div>

      {data.last_error ? (
        <p className="text-xs text-rose-300">Last send failed: {data.last_error}</p>
      ) : null}
    </section>
  );
}
