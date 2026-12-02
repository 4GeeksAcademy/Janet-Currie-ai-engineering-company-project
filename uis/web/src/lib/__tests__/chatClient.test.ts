import { applyFrame, retryDelayMs, socketUrl } from "@/lib/chatClient";

describe("chat client", () => {
  it("derives a browser socket url from the API base", () => {
    const url = new URL(socketUrl("ab".repeat(16)));
    expect(url.protocol === "ws:" || url.protocol === "wss:").toBe(true);
    expect(url.hostname).not.toBe("backend");
    expect(url.pathname).toBe("/agent/chat/ws");
    expect(url.searchParams.get("session_id")).toBe("ab".repeat(16));
  });

  it("backs off and then stays at 30 seconds", () => {
    expect(retryDelayMs(0, () => 0)).toBe(800);
    expect(retryDelayMs(2, () => 0)).toBe(3200);
    expect(retryDelayMs(8, () => 0)).toBe(24000);
  });

  it("ignores an old chunk after the message is interrupted", () => {
    const started = applyFrame([], {
      event: "generation_started",
      data: { message_id: "m1", generation_id: "g1" },
    });
    const partial = applyFrame(started, {
      event: "token_chunk",
      data: { message_id: "m1", generation_id: "g1", token: "Alpha ", sequence: 1 },
    });
    const interrupted = applyFrame(partial, {
      event: "generation_interrupted",
      data: { message_id: "m1", generation_id: "g1", status: "interrupted" },
    });
    const late = applyFrame(interrupted, {
      event: "token_chunk",
      data: { message_id: "m1", generation_id: "g1", token: "late", sequence: 2 },
    });
    expect(late[0].status).toBe("interrupted");
    expect(late[0].text).toBe("Alpha ");
  });

  it("replaces a withheld answer", () => {
    const started = applyFrame([], {
      event: "generation_started",
      data: { message_id: "m1", generation_id: "g1" },
    });
    const replaced = applyFrame(started, {
      event: "output_withheld",
      data: { message_id: "m1", text: "I cannot share that response." },
    });
    expect(replaced[0].text).toBe("I cannot share that response.");
  });
});
