import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { KnowledgeAssistant, type ChatSocket, type ChatTransport } from "@/components/KnowledgeAssistant";
import { setAccessToken } from "@/lib/apiClient";

class FakeSocket implements ChatSocket {
  sent: string[] = [];
  closed = false;
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onclose: ((event: { code?: number }) => void) | null = null;

  send(data: string) {
    this.sent.push(data);
  }

  close() {
    this.closed = true;
    this.onclose?.({ code: 1000 });
  }

  emit(frame: unknown) {
    this.onmessage?.({ data: JSON.stringify(frame) });
  }
}

function transportFor(sockets: FakeSocket[]): ChatTransport {
  return {
    createSession: async () => ({ sessionId: "a".repeat(32) }),
    openSocket: () => {
      const socket = new FakeSocket();
      sockets.push(socket);
      return socket;
    },
    retryDelay: () => 60_000,
  };
}

async function ready(sockets: FakeSocket[]) {
  await waitFor(() => expect(sockets[0]).toBeDefined());
  sockets[0].onopen?.();
  await waitFor(() => expect(sockets[0].sent.some((item) => item.includes("\"auth\""))).toBe(true));
  sockets[0].emit({
    event: "session_snapshot",
    data: { session_id: "a".repeat(32), status: "active", messages: [] },
  });
  expect(await screen.findByText("Connected")).toBeInTheDocument();
}

describe("KnowledgeAssistant", () => {
  beforeEach(() => {
    setAccessToken("staff-token");
  });

  it("shows a streamed answer and keeps the composer usable", async () => {
    const sockets: FakeSocket[] = [];
    const user = userEvent.setup();
    render(<KnowledgeAssistant transport={transportFor(sockets)} />);
    await ready(sockets);
    await user.type(screen.getByLabelText("Compliance question"), "What does UK GDPR require?");
    await user.click(screen.getByRole("button", { name: "Ask" }));
    expect(screen.getByLabelText("Compliance question")).toBeEnabled();
    expect(screen.getByText("Looking through the HealthCore policies…")).toBeInTheDocument();
    const sent = JSON.parse(sockets[0].sent.at(-1) || "{}");
    expect(sent.event).toBe("user_message");
    sockets[0].emit({
      event: "generation_started",
      data: { message_id: "m1", generation_id: "g1", input_retained: true },
    });
    sockets[0].emit({
      event: "token_chunk",
      data: { message_id: "m1", generation_id: "g1", token: "UK GDPR applies.", sequence: 1 },
    });
    expect(await screen.findByText("UK GDPR applies.")).toBeInTheDocument();
    await user.type(screen.getByLabelText("Compliance question"), "wait, my question was about UK GDPR");
    await user.click(screen.getByRole("button", { name: "Ask" }));
    const redirect = JSON.parse(sockets[0].sent.at(-1) || "{}");
    expect(redirect.event).toBe("interrupt_requested");
    expect(redirect.data.new_input).toContain("UK GDPR");
  });

  it("keeps an interrupted answer and shows the new reply", async () => {
    const sockets: FakeSocket[] = [];
    const user = userEvent.setup();
    render(<KnowledgeAssistant transport={transportFor(sockets)} />);
    await ready(sockets);
    sockets[0].emit({
      event: "generation_started",
      data: { message_id: "m1", generation_id: "g1" },
    });
    sockets[0].emit({
      event: "token_chunk",
      data: { message_id: "m1", generation_id: "g1", token: "HIPAA note", sequence: 1 },
    });
    sockets[0].emit({
      event: "generation_interrupted",
      data: { message_id: "m1", generation_id: "g1", status: "interrupted" },
    });
    expect(await screen.findByText("HIPAA note")).toBeInTheDocument();
    expect(screen.getByText("Interrupted")).toBeInTheDocument();
    sockets[0].emit({
      event: "generation_started",
      data: { message_id: "m2", generation_id: "g2" },
    });
    sockets[0].emit({
      event: "token_chunk",
      data: { message_id: "m2", generation_id: "g2", token: "UK GDPR applies.", sequence: 1 },
    });
    sockets[0].emit({
      event: "generation_completed",
      data: { message_id: "m2", generation_id: "g2", memory_proposal: null },
    });
    expect(await screen.findByText("UK GDPR applies.")).toBeInTheDocument();
    expect(screen.getByText("HIPAA note")).toBeInTheDocument();
  });

  it("does not send an empty question", async () => {
    const sockets: FakeSocket[] = [];
    const user = userEvent.setup();
    render(<KnowledgeAssistant transport={transportFor(sockets)} />);
    await ready(sockets);
    await user.click(screen.getByRole("button", { name: "Ask" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Enter a compliance question.");
    expect(sockets[0].sent.some((item) => item.includes("user_message"))).toBe(false);
  });

  it("does not send the question when Enter adds a new line", async () => {
    const sockets: FakeSocket[] = [];
    const user = userEvent.setup();
    render(<KnowledgeAssistant transport={transportFor(sockets)} />);
    await ready(sockets);
    const box = screen.getByLabelText("Compliance question");
    await user.type(box, "First line{enter}Second line");
    expect(sockets[0].sent.some((item) => item.includes("user_message"))).toBe(false);
    expect(box).toHaveValue("First line\nSecond line");
  });

  it("keeps the question and offers retry when the turn fails", async () => {
    const sockets: FakeSocket[] = [];
    const user = userEvent.setup();
    render(<KnowledgeAssistant transport={transportFor(sockets)} />);
    await ready(sockets);
    const box = screen.getByLabelText("Compliance question");
    await user.type(box, "Is the guidance available?");
    await user.click(screen.getByRole("button", { name: "Ask" }));
    sockets[0].emit({
      event: "error",
      data: { code: "generation_failed", message: "The answer service is unavailable. Please try again." },
    });
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(box).toHaveValue("Is the guidance available?");
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(sockets[0].sent.filter((item) => item.includes("user_message"))).toHaveLength(2);
  });

  it("shows a pending memory on the completed answer", async () => {
    const sockets: FakeSocket[] = [];
    render(<KnowledgeAssistant transport={transportFor(sockets)} />);
    await ready(sockets);
    sockets[0].emit({
      event: "generation_started",
      data: { message_id: "m1", generation_id: "g1" },
    });
    sockets[0].emit({
      event: "token_chunk",
      data: { message_id: "m1", generation_id: "g1", token: "Saved for later.", sequence: 1 },
    });
    sockets[0].emit({
      event: "generation_completed",
      data: {
        message_id: "m1",
        generation_id: "g1",
        memory_proposal: { content: "Use the coordinator for referrals." },
      },
    });
    expect(await screen.findByText(/Use the coordinator for referrals/)).toBeInTheDocument();
  });

  it("waits for a snapshot before accepting a restored turn", async () => {
    const sockets: FakeSocket[] = [];
    const user = userEvent.setup();
    render(<KnowledgeAssistant transport={transportFor(sockets)} />);
    await waitFor(() => expect(sockets[0]).toBeDefined());
    sockets[0].onopen?.();
    expect(screen.getByLabelText("Compliance question")).toBeDisabled();
    sockets[0].emit({
      event: "token_chunk",
      data: { message_id: "m1", token: "early", sequence: 1 },
    });
    sockets[0].emit({
      event: "session_snapshot",
      data: {
        session_id: "a".repeat(32),
        messages: [
          {
            message_id: "m1",
            role: "assistant",
            text: "Restored guidance",
            generation_id: "g1",
            status: "completed",
            sequence: 1,
          },
        ],
      },
    });
    expect(await screen.findByText("Restored guidance")).toBeInTheDocument();
    expect(screen.queryByText("early")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Compliance question")).toBeEnabled();
    sockets[0].onclose?.({ code: 1006 });
    expect(await screen.findByText("Reconnecting…")).toBeInTheDocument();
    expect(screen.getByLabelText("Compliance question")).toBeDisabled();
  });

  it("closes the socket on unmount and stops after an auth failure", async () => {
    const sockets: FakeSocket[] = [];
    const view = render(<KnowledgeAssistant transport={transportFor(sockets)} />);
    await ready(sockets);
    view.unmount();
    expect(sockets[0].closed).toBe(true);

    const again: FakeSocket[] = [];
    render(<KnowledgeAssistant transport={transportFor(again)} />);
    await waitFor(() => expect(again[0]).toBeDefined());
    again[0].onopen?.();
    again[0].onclose?.({ code: 1008 });
    expect(await screen.findByText("Sign in to use the compliance assistant.")).toBeInTheDocument();
    expect(again).toHaveLength(1);
  });

  it("shows the fixed retry sentence when the assistant is rate limited", async () => {
    const sockets: FakeSocket[] = [];
    render(<KnowledgeAssistant transport={transportFor(sockets)} />);
    await ready(sockets);
    sockets[0].emit({
      event: "error",
      data: { code: "rate_limited", message: "SECRET provider body" },
    });
    expect(
      await screen.findByText("The assistant is busy. Please wait a minute and try again."),
    ).toBeInTheDocument();
    expect(screen.queryByText(/SECRET/)).not.toBeInTheDocument();
  });
});
