"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import type { Channel, EventResponse } from "@/lib/types";

const ALL_CHANNELS: Channel[] = ["email", "sms", "push"];

type SimulationMode = "normal" | "fail_once" | "always_fail";

function makeEventId(): string {
  const ts = Date.now().toString(36);
  const rand = Math.random().toString(36).slice(2, 6);
  return `evt_${ts}_${rand}`;
}

interface SendEventFormProps {
  onCreated?: (event: EventResponse) => void;
}

export function SendEventForm({ onCreated }: SendEventFormProps) {
  const [eventId, setEventId] = useState<string>(makeEventId);
  const [eventType, setEventType] = useState<string>("payment.succeeded");
  const [recipient, setRecipient] = useState<string>("user@example.com");
  const [channels, setChannels] = useState<Channel[]>(["email", "push"]);
  const [simulation, setSimulation] = useState<SimulationMode>("normal");
  const [payloadText, setPayloadText] = useState<string>(
    '{"amount": 1499, "currency": "INR"}'
  );
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<{
    kind: "ok" | "error";
    message: string;
    eventId?: string;
  } | null>(null);

  function toggleChannel(channel: Channel) {
    setChannels((prev) =>
      prev.includes(channel) ? prev.filter((c) => c !== channel) : [...prev, channel]
    );
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setFeedback(null);

    if (!eventId.trim() || !eventType.trim() || !recipient.trim()) {
      setFeedback({
        kind: "error",
        message: "Event ID, event type, and recipient are required.",
      });
      return;
    }
    if (channels.length === 0) {
      setFeedback({ kind: "error", message: "Select at least one channel." });
      return;
    }

    let parsedData: Record<string, unknown> = {};
    if (payloadText.trim()) {
      try {
        const parsed = JSON.parse(payloadText);
        if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
          setFeedback({ kind: "error", message: "Payload must be a JSON object." });
          return;
        }
        parsedData = parsed as Record<string, unknown>;
      } catch {
        setFeedback({ kind: "error", message: "Payload is not valid JSON." });
        return;
      }
    }

    if (simulation !== "normal") {
      parsedData = { ...parsedData, simulate_failure: simulation };
    }

    setSubmitting(true);
    const result = await api.createEvent({
      event_id: eventId.trim(),
      event_type: eventType.trim(),
      recipient: recipient.trim(),
      channels,
      data: parsedData,
    });
    setSubmitting(false);

    if (result.kind === "ok") {
      setFeedback({
        kind: "ok",
        message: `Queued event ${result.data.event_id} across ${result.data.jobs.length} channel(s).`,
        eventId: result.data.event_id,
      });
      onCreated?.(result.data);
    } else if (result.kind === "error") {
      setFeedback({
        kind: "error",
        message: `${result.code}: ${result.message}`,
      });
    } else {
      setFeedback({
        kind: "error",
        message: "Backend unavailable: could not reach the Pulse API.",
      });
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="mb-6 space-y-4 border border-border bg-surface p-4"
      aria-label="Send test event"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-medium text-text-primary">Send test event</h2>
          <p className="text-xs text-text-tertiary">
            Dispatches POST /api/v1/events through the server proxy. Submit the same Event
            ID twice to test 409 idempotency.
          </p>
        </div>
        <button
          type="button"
          onClick={() => {
            setEventId(makeEventId());
            setFeedback(null);
          }}
          className="border border-border px-2 py-1 text-xs text-text-secondary hover:border-accent hover:text-text-primary focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent"
        >
          New event ID
        </button>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <label className="flex flex-col gap-1 text-xs text-text-secondary">
          Event ID
          <input
            type="text"
            value={eventId}
            onChange={(e) => setEventId(e.target.value)}
            className="border border-border bg-bg px-2 py-1.5 font-mono text-xs text-text-primary focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent"
          />
        </label>
        <label className="flex flex-col gap-1 text-xs text-text-secondary">
          Event type
          <input
            type="text"
            value={eventType}
            onChange={(e) => setEventType(e.target.value)}
            placeholder="payment.succeeded"
            className="border border-border bg-bg px-2 py-1.5 text-sm text-text-primary focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent"
          />
        </label>
        <label className="flex flex-col gap-1 text-xs text-text-secondary">
          Recipient
          <input
            type="text"
            value={recipient}
            onChange={(e) => setRecipient(e.target.value)}
            placeholder="user@example.com"
            className="border border-border bg-bg px-2 py-1.5 text-sm text-text-primary focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent"
          />
        </label>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div>
          <span className="mb-1 block text-xs text-text-secondary">Channels</span>
          <div className="flex flex-wrap gap-3 pt-1">
            {ALL_CHANNELS.map((channel) => (
              <label
                key={channel}
                className="flex cursor-pointer items-center gap-1.5 font-mono text-xs text-text-primary"
              >
                <input
                  type="checkbox"
                  checked={channels.includes(channel)}
                  onChange={() => toggleChannel(channel)}
                  className="accent-accent"
                />
                {channel}
              </label>
            ))}
          </div>
        </div>

        <label className="flex flex-col gap-1 text-xs text-text-secondary">
          Delivery simulation (local prototype)
          <select
            value={simulation}
            onChange={(e) => setSimulation(e.target.value as SimulationMode)}
            className="border border-border bg-bg px-2 py-1.5 text-xs text-text-primary focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent"
          >
            <option value="normal">Normal (deliver)</option>
            <option value="fail_once">Transient failure (fail attempt 1, succeed on retry)</option>
            <option value="always_fail">Permanent failure (exhaust retries -&gt; dead letter)</option>
          </select>
        </label>
      </div>

      <label className="flex flex-col gap-1 text-xs text-text-secondary">
        Payload JSON
        <textarea
          rows={2}
          value={payloadText}
          onChange={(e) => setPayloadText(e.target.value)}
          className="border border-border bg-bg px-2 py-1.5 font-mono text-xs text-text-primary focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent"
        />
      </label>

      <div className="flex flex-wrap items-center gap-3">
        <button
          type="submit"
          disabled={submitting}
          className="border border-accent bg-accent-dim px-3 py-1.5 text-xs font-medium text-text-primary hover:enabled:border-accent disabled:opacity-40 focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent"
        >
          {submitting ? "Sending..." : "Send event"}
        </button>

        {feedback && (
          <p
            role={feedback.kind === "error" ? "alert" : "status"}
            className={`text-xs ${
              feedback.kind === "ok" ? "text-success" : "text-error"
            }`}
          >
            {feedback.message}{" "}
            {feedback.eventId && (
              <Link
                href={`/events/${encodeURIComponent(feedback.eventId)}`}
                className="text-accent underline"
              >
                View detail
              </Link>
            )}
          </p>
        )}
      </div>
    </form>
  );
}
