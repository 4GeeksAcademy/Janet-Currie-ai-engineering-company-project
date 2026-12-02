import { apiBaseUrl, apiFetch, messageForStatus, parseError, readJson, ApiHttpError } from "@/lib/apiClient";

export type ChatMessage = {
  messageId: string;
  role: "user" | "assistant";
  text: string;
  generationId?: string | null;
  status: string;
  sequence: number;
};

export type ChatFrame = {
  event: string;
  data: Record<string, unknown>;
};

const RETRY_STEPS = [1000, 2000, 4000, 8000, 16000, 30000];

export function retryDelayMs(attempt: number, random: () => number = Math.random): number {
  const base = RETRY_STEPS[Math.min(Math.max(attempt, 0), RETRY_STEPS.length - 1)];
  return Math.round(base * (0.8 + random() * 0.4));
}

export function socketUrl(sessionId: string): string {
  const url = new URL(apiBaseUrl());
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  url.pathname = "/agent/chat/ws";
  url.search = "";
  url.searchParams.set("session_id", sessionId);
  return url.toString();
}

export async function createChatSession(): Promise<{ sessionId: string }> {
  const response = await apiFetch("/agent/chat/sessions", { method: "POST" });
  if (!response.ok) {
    await parseError(response);
  }
  const payload = await readJson<{ session_id?: unknown }>(response);
  if (typeof payload.session_id !== "string" || !payload.session_id) {
    throw new ApiHttpError(messageForStatus(500), 500);
  }
  return { sessionId: payload.session_id };
}

export function applyFrame(messages: ChatMessage[], frame: ChatFrame): ChatMessage[] {
  const data = frame.data || {};
  if (frame.event === "session_snapshot" && Array.isArray(data.messages)) {
    return data.messages.map(asMessage);
  }
  if (frame.event === "generation_started") {
    const next = asMessage({
      message_id: data.message_id,
      role: "assistant",
      text: "",
      generation_id: data.generation_id,
      status: "streaming",
      sequence: 0,
    });
    return [...messages.filter((item) => item.messageId !== next.messageId), next];
  }
  if (frame.event === "token_chunk") {
    return messages.map((item) => {
      if (item.messageId !== data.message_id) return item;
      if (item.status !== "streaming") return item;
      const sequence = typeof data.sequence === "number" ? data.sequence : 0;
      if (sequence <= item.sequence) return item;
      const token = typeof data.token === "string" ? data.token : "";
      return { ...item, text: item.text + token, sequence };
    });
  }
  if (frame.event === "output_withheld") {
    const text = typeof data.text === "string" ? data.text : "";
    return messages.map((item) =>
      item.messageId === data.message_id ? { ...item, text, status: "streaming" } : item,
    );
  }
  if (frame.event === "generation_interrupted") {
    return messages.map((item) =>
      item.messageId === data.message_id ? { ...item, status: "interrupted" } : item,
    );
  }
  if (frame.event === "generation_failed") {
    return messages.map((item) =>
      item.messageId === data.message_id ? { ...item, status: "failed" } : item,
    );
  }
  if (frame.event === "generation_completed") {
    return messages.map((item) => {
      if (item.messageId !== data.message_id) return item;
      const proposal = data.memory_proposal as { content?: unknown } | null;
      const content = typeof proposal?.content === "string" ? proposal.content : "";
      const text = content && !item.text.includes(content) ? `${item.text}\n\n${content}` : item.text;
      return { ...item, text, status: "completed" };
    });
  }
  return messages;
}

function asMessage(value: unknown): ChatMessage {
  const row = value && typeof value === "object" ? (value as Record<string, unknown>) : {};
  const role = row.role === "user" ? "user" : "assistant";
  return {
    messageId: typeof row.message_id === "string" ? row.message_id : "",
    role,
    text: typeof row.text === "string" ? row.text : "",
    generationId: typeof row.generation_id === "string" ? row.generation_id : null,
    status: typeof row.status === "string" ? row.status : "completed",
    sequence: typeof row.sequence === "number" ? row.sequence : 0,
  };
}
