import { clearAccessToken, getAccessToken, apiBaseUrl } from "@/lib/apiClient";
import { listAllTickets, listTickets, type TicketSummary } from "@/lib/rfp";

export const RETRY_DELAYS_MS = [1000, 2000, 4000, 8000, 16000, 30000];
export const FRAME_LIMIT = 65_536;
const STATUS_RANK: Record<string, number> = {
  analyzing: 1,
  discarded: 2,
  intake_complete: 3,
  drafting: 4,
  under_evaluation: 5,
  needs_human_review: 6,
  waiting_for_approval: 7,
  done: 8,
};

export type ConnectionState = "connecting" | "live" | "reconnecting" | "unavailable";

export type ArrivalNotice = {
  ticket_id: string;
  rfp_id: string;
  status: "analyzing";
  created_at: string;
  client_name?: string;
  client_country?: string;
  program_type?: string;
};

export type SseFrame = {
  id?: string;
  event?: string;
  data: string;
  comment: boolean;
};

export class SseParseError extends Error {
  constructor() {
    super("frame_too_large");
    this.name = "SseParseError";
  }
}

export function retryDelayMs(attempt: number, random: () => number = Math.random): number {
  const base = RETRY_DELAYS_MS[Math.min(Math.max(attempt, 0), RETRY_DELAYS_MS.length - 1)];
  const jitter = 0.8 + random() * 0.4;
  return Math.round(base * jitter);
}

export function parseSseBuffer(buffer: string): { frames: SseFrame[]; rest: string } {
  const frames: SseFrame[] = [];
  let rest = buffer;
  while (rest.length > FRAME_LIMIT) {
    const splitAt = findFrameEnd(rest);
    if (!splitAt) throw new SseParseError();
    frames.push(parseBlock(rest.slice(0, splitAt.index)));
    rest = rest.slice(splitAt.next);
  }
  while (true) {
    const splitAt = findFrameEnd(rest);
    if (!splitAt) break;
    const frame = parseBlock(rest.slice(0, splitAt.index));
    if (frame.comment || frame.event || frame.data || frame.id !== undefined) frames.push(frame);
    rest = rest.slice(splitAt.next);
  }
  if (rest.length > FRAME_LIMIT) throw new SseParseError();
  return { frames, rest };
}

function findFrameEnd(value: string): { index: number; next: number } | null {
  const lf = value.indexOf("\n\n");
  const crlf = value.indexOf("\r\n\r\n");
  if (lf < 0 && crlf < 0) return null;
  if (crlf >= 0 && (lf < 0 || crlf < lf)) return { index: crlf, next: crlf + 4 };
  return { index: lf, next: lf + 2 };
}

function parseBlock(block: string): SseFrame {
  const lines = block.split(/\r?\n/);
  let id: string | undefined;
  let event: string | undefined;
  const data: string[] = [];
  let comment = false;
  for (const line of lines) {
    if (!line) continue;
    if (line.startsWith(":")) {
      comment = true;
      continue;
    }
    const separator = line.indexOf(":");
    const field = separator === -1 ? line : line.slice(0, separator);
    let raw = separator === -1 ? "" : line.slice(separator + 1);
    if (raw.startsWith(" ")) raw = raw.slice(1);
    if (field === "id") id = raw;
    else if (field === "event") event = raw;
    else if (field === "data") data.push(raw);
  }
  return { id, event, data: data.join("\n"), comment: comment && data.length === 0 && !event };
}

export class SseByteParser {
  private decoder = new TextDecoder();
  private rest = "";

  push(chunk: Uint8Array): SseFrame[] {
    this.rest += this.decoder.decode(chunk, { stream: true });
    const parsed = parseSseBuffer(this.rest);
    this.rest = parsed.rest;
    return parsed.frames;
  }

  end(): boolean {
    this.rest += this.decoder.decode();
    return this.rest.trim().length > 0;
  }
}

export function arrivalFromData(data: string): ArrivalNotice | null {
  let parsed: unknown;
  try {
    parsed = JSON.parse(data);
  } catch {
    return null;
  }
  if (!parsed || typeof parsed !== "object") return null;
  const body = parsed as Record<string, unknown>;
  const allowed = ["ticket_id", "rfp_id", "status", "created_at", "client_name", "client_country", "program_type"];
  if (Object.keys(body).some((key) => !allowed.includes(key))) return null;
  if (typeof body.ticket_id !== "string" || typeof body.rfp_id !== "string" || typeof body.created_at !== "string") {
    return null;
  }
  if (body.status !== "analyzing") return null;
  const notice: ArrivalNotice = {
    ticket_id: body.ticket_id,
    rfp_id: body.rfp_id,
    status: "analyzing",
    created_at: body.created_at,
  };
  if (typeof body.client_name === "string") notice.client_name = body.client_name;
  if (body.client_country === "US" || body.client_country === "UK") notice.client_country = body.client_country;
  if (typeof body.program_type === "string") notice.program_type = body.program_type;
  return notice;
}

function rank(status: string | undefined): number {
  return STATUS_RANK[status || ""] || 0;
}

export function mergeTicketLists(current: TicketSummary[], snapshot: TicketSummary[]): TicketSummary[] {
  const byId = new Map(current.map((item) => [item.ticket_id, item]));
  for (const row of snapshot) {
    const existing = byId.get(row.ticket_id);
    if (!existing) {
      byId.set(row.ticket_id, row);
      continue;
    }
    const preferred = rank(row.status) >= rank(existing.status) ? row.status : existing.status;
    byId.set(row.ticket_id, { ...existing, ...row, status: preferred, processing_state: row.processing_state || existing.processing_state });
  }
  return [...byId.values()];
}

export function applyArrival(current: TicketSummary[], arrival: ArrivalNotice): TicketSummary[] {
  const existing = current.find((item) => item.ticket_id === arrival.ticket_id);
  if (!existing) {
    return [
      {
        ticket_id: arrival.ticket_id,
        status: arrival.status,
        processing_state: "queued",
        client_name: arrival.client_name,
        client_country: arrival.client_country,
        program_type: arrival.program_type,
      },
      ...current,
    ];
  }
  return current.map((item) => {
    if (item.ticket_id !== arrival.ticket_id) return item;
    return {
      ...item,
      client_name: item.client_name || arrival.client_name,
      client_country: item.client_country || arrival.client_country,
      program_type: item.program_type || arrival.program_type,
      status: rank(item.status) >= rank(arrival.status) ? item.status : arrival.status,
    };
  });
}

export type StreamHandlers = {
  onState: (state: ConnectionState) => void;
  onArrival: (arrival: ArrivalNotice) => void;
  onReconcile: (items: TicketSummary[]) => void;
};

type StreamDeps = {
  fetchImpl: typeof fetch;
  sleep: (ms: number, signal: AbortSignal) => Promise<void>;
  random: () => number;
  idleTimeoutMs: number;
  token: () => string | null;
  listSnapshot: () => Promise<TicketSummary[]>;
  listRecovery: () => Promise<TicketSummary[]>;
};

function defaultSleep(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      signal.removeEventListener("abort", onAbort);
      resolve();
    }, ms);
    const onAbort = () => {
      clearTimeout(timer);
      reject(new DOMException("Aborted", "AbortError"));
    };
    if (signal.aborted) onAbort();
    else signal.addEventListener("abort", onAbort, { once: true });
  });
}

async function readWithWatchdog(
  reader: ReadableStreamDefaultReader<Uint8Array>,
  signal: AbortSignal,
  idleTimeoutMs: number,
): Promise<ReadableStreamReadResult<Uint8Array>> {
  let timer = 0;
  const timeout = new Promise<ReadableStreamReadResult<Uint8Array>>((_, reject) => {
    timer = window.setTimeout(() => reject(new Error("stalled")), idleTimeoutMs);
  });
  try {
    return await Promise.race([reader.read(), timeout]);
  } finally {
    window.clearTimeout(timer);
    if (signal.aborted) await reader.cancel().catch(() => undefined);
  }
}

export async function connectRfpStream(
  handlers: StreamHandlers,
  signal: AbortSignal,
  deps?: Partial<StreamDeps>,
): Promise<void> {
  const fetchImpl = deps?.fetchImpl || fetch;
  const sleep = deps?.sleep || defaultSleep;
  const random = deps?.random || Math.random;
  const idleTimeoutMs = deps?.idleTimeoutMs ?? 45_000;
  const token = deps?.token || getAccessToken;
  const listSnapshot = deps?.listSnapshot || listTickets;
  const listRecovery = deps?.listRecovery || listAllTickets;
  let cursor: string | null = null;
  let attempt = 0;
  let stopped = false;

  const fail = (messageState: ConnectionState) => {
    handlers.onState(messageState);
  };

  while (!signal.aborted && !stopped) {
    const access = token();
    if (!access) {
      fail("unavailable");
      return;
    }
    handlers.onState(attempt === 0 ? "connecting" : "reconnecting");
    let response: Response;
    try {
      const headers = new Headers({
        Accept: "text/event-stream",
        Authorization: `Bearer ${access}`,
      });
      if (cursor) headers.set("Last-Event-ID", cursor);
      response = await fetchImpl(`${apiBaseUrl()}/notifications/stream`, { headers, signal });
    } catch (err) {
      if (signal.aborted || (err instanceof DOMException && err.name === "AbortError")) return;
      attempt += 1;
      try {
        await sleep(retryDelayMs(attempt - 1, random), signal);
      } catch {
        return;
      }
      continue;
    }

    if (response.status === 401) {
      clearAccessToken();
      fail("unavailable");
      try {
        if (typeof window !== "undefined" && !window.location.pathname.startsWith("/login")) {
          window.location.href = "/login";
        }
      } catch {
        // The session is already cleared when the test DOM refuses navigation.
      }
      return;
    }
    if (response.status === 403 || response.status === 422) {
      fail("unavailable");
      return;
    }
    if (response.status === 409) {
      try {
        const items = await listRecovery();
        handlers.onReconcile(items);
      } catch {
        fail("unavailable");
        return;
      }
      cursor = null;
      attempt += 1;
      try {
        await sleep(retryDelayMs(attempt - 1, random), signal);
      } catch {
        return;
      }
      continue;
    }
    const contentType = response.headers.get("content-type") || "";
    if (!response.ok || !contentType.includes("text/event-stream") || !response.body) {
      attempt += 1;
      try {
        await sleep(retryDelayMs(attempt - 1, random), signal);
      } catch {
        return;
      }
      continue;
    }

    const reader = response.body.getReader();
    const parser = new SseByteParser();
    let healthy = false;
    try {
      while (!signal.aborted) {
        const next = await readWithWatchdog(reader, signal, idleTimeoutMs);
        if (next.done) throw new Error("eof");
        for (const frame of parser.push(next.value)) {
          if (frame.comment && !frame.event) {
            healthy = true;
            handlers.onState("live");
            continue;
          }
          if (frame.event === "stream_ready") {
            healthy = true;
            handlers.onState("live");
            if (frame.id) cursor = frame.id;
            try {
              const items = await listSnapshot();
              handlers.onReconcile(items);
            } catch {
              handlers.onState("reconnecting");
            }
            continue;
          }
          if (frame.event !== "rfp_ticket_created") continue;
          const arrival = arrivalFromData(frame.data);
          if (!arrival) {
            try {
              const items = await listRecovery();
              handlers.onReconcile(items);
            } catch {
              handlers.onState("reconnecting");
            }
            if (frame.id) cursor = frame.id;
            continue;
          }
          handlers.onArrival(arrival);
          if (frame.id) cursor = frame.id;
          handlers.onState("live");
        }
      }
    } catch (err) {
      await reader.cancel().catch(() => undefined);
      if (signal.aborted || (err instanceof DOMException && err.name === "AbortError")) return;
      if (healthy) attempt = 0;
      else attempt += 1;
      handlers.onState("reconnecting");
      try {
        await sleep(retryDelayMs(healthy ? 0 : attempt - 1, random), signal);
      } catch {
        return;
      }
      continue;
    }
  }
}

export function rememberNotice(current: ArrivalNotice[], arrival: ArrivalNotice, limit = 50): ArrivalNotice[] {
  if (current.some((item) => item.ticket_id === arrival.ticket_id)) return current;
  return [arrival, ...current].slice(0, limit);
}
