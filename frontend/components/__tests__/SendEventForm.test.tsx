import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { SendEventForm } from "../SendEventForm";
import { api } from "@/lib/api";

vi.mock("@/lib/api", () => ({
  api: {
    createEvent: vi.fn(),
  },
}));

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe("SendEventForm", () => {
  it("submits valid event payload and invokes onCreated", async () => {
    const onCreated = vi.fn();
    vi.mocked(api.createEvent).mockResolvedValue({
      kind: "ok",
      data: {
        event_id: "evt_test_1",
        event_type: "payment.succeeded",
        status: "queued",
        created_at: new Date().toISOString(),
        jobs: [
          { job_id: "j1", channel: "email", status: "queued", attempt_count: 0 },
          { job_id: "j2", channel: "push", status: "queued", attempt_count: 0 },
        ],
      },
    });

    render(<SendEventForm onCreated={onCreated} />);

    fireEvent.change(screen.getByLabelText("Event ID"), {
      target: { value: "evt_test_1" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send event" }));

    await waitFor(() => {
      expect(screen.getByRole("status")).toHaveTextContent(
        "Queued event evt_test_1 across 2 channel(s)."
      );
    });
    expect(onCreated).toHaveBeenCalledTimes(1);
    expect(api.createEvent).toHaveBeenCalledWith(
      expect.objectContaining({
        event_id: "evt_test_1",
        event_type: "payment.succeeded",
        recipient: "user@example.com",
        channels: ["email", "push"],
      })
    );
  });

  it("shows validation error when payload JSON is invalid", async () => {
    render(<SendEventForm />);

    fireEvent.change(screen.getByLabelText("Payload JSON"), {
      target: { value: "{not json" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send event" }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("Payload is not valid JSON.");
    });
    expect(api.createEvent).not.toHaveBeenCalled();
  });

  it("includes simulate_failure when permanent failure mode is selected", async () => {
    vi.mocked(api.createEvent).mockResolvedValue({
      kind: "error",
      status: 409,
      code: "EVENT_ALREADY_EXISTS",
      message: "Already exists",
    });

    render(<SendEventForm />);

    fireEvent.change(screen.getByLabelText("Delivery simulation (local prototype)"), {
      target: { value: "always_fail" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send event" }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("EVENT_ALREADY_EXISTS");
    });
    expect(api.createEvent).toHaveBeenCalledWith(
      expect.objectContaining({
        data: { amount: 1499, currency: "INR", simulate_failure: "always_fail" },
      })
    );
  });
});
