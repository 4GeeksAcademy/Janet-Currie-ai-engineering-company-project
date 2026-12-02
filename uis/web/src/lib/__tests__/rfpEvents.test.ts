import { TextDecoder, TextEncoder } from "util";
import { clearAccessToken, setAccessToken } from "@/lib/apiClient";

Object.assign(globalThis, { TextDecoder, TextEncoder });
import {
  FRAME_LIMIT,
  SseByteParser,
  SseParseError,
  applyArrival,
  arrivalFromData,
  connectRfpStream,
  mergeTicketLists,
  parseSseBuffer,
  retryDelayMs,
  type ArrivalNotice,
} from "@/lib/rfpEvents";
import type { TicketSummary } from "@/lib/rfp";

const arrival: ArrivalNotice = {
  ticket_id: "t-9",
  rfp_id: "r-9",
  status: "analyzing",
  created_at: "2026-07-24T14:32:00Z",
  client_name: "Westbrook Manufacturing",
  client_country: "US",
  program_type: "occupational_health",
};

function frame(body: string, id = "5"): string {
  return `id: ${id}\nevent: rfp_ticket_created\ndata: ${body}\n\n`;
}

describe("SSE parser", () => {
  it("joins split frames, CRLF, comments, and unknown events", () => {
    const payload = JSON.stringify(arrival);
    const split = parseSseBuffer(`id: 5\nevent: rfp_ticket_created\ndata: ${payload.slice(0, 8)}`);
    expect(split.frames).toEqual([]);
    const done = parseSseBuffer(`${split.rest}${payload.slice(8)}\n\n: keep-alive\n\n`);
    expect(done.frames[0].data).toBe(payload);
    expect(done.frames[1].comment).toBe(true);

    const crlf = parseSseBuffer(`id: 6\r\nevent: rfp_ticket_created\r\ndata: ${payload}\r\n\r\n`);
    expect(crlf.frames).toHaveLength(1);
    expect(arrivalFromData(crlf.frames[0].data)?.ticket_id).toBe("t-9");

    const multi = parseSseBuffer(`${frame(payload, "1")}${frame(payload, "2")}`);
    expect(multi.frames.map((item) => item.id)).toEqual(["1", "2"]);

    const unknown = parseSseBuffer("event: kpi_threshold_alert\ndata: {}\n\n");
    expect(unknown.frames[0].event).toBe("kpi_threshold_alert");
    expect(arrivalFromData("{")).toBeNull();
    expect(arrivalFromData(JSON.stringify({ ticket_id: "t", rfp_id: "r", status: "done", created_at: "t" }))).toBeNull();
  });

  it("decodes a UTF-8 character split across chunks and rejects an oversized buffer", () => {
    const bytes = new TextEncoder().encode('id: 1\nevent: note\ndata: "caf\u00e9"\n\n');
    const cut = bytes.indexOf(0xc3);
    const parser = new SseByteParser();
    expect(parser.push(bytes.slice(0, cut + 1))).toEqual([]);
    const frames = parser.push(bytes.slice(cut + 1));
    expect(frames[0].data).toBe('"caf\u00e9"');
    expect(parser.end()).toBe(false);

    const partial = new SseByteParser();
    partial.push(new TextEncoder().encode("id: 1\n"));
    expect(partial.end()).toBe(true);
    expect(() => parseSseBuffer("x".repeat(FRAME_LIMIT + 1))).toThrow(SseParseError);
  });

  it("joins multiline data and does not downgrade a newer ticket", () => {
    const parsed = parseSseBuffer("data: {\"ok\":\ndata: true}\n\n");
    expect(JSON.parse(parsed.frames[0].data)).toEqual({ ok: true });
    const current: TicketSummary[] = [{ ticket_id: "t-9", status: "intake_complete", processing_state: "succeeded" }];
    const next = applyArrival(current, arrival);
    expect(next[0].status).toBe("intake_complete");
    expect(next[0].client_name).toBe("Westbrook Manufacturing");
    const merged = mergeTicketLists(
      [{ ticket_id: "t-9", status: "done", processing_state: "succeeded" }],
      [{ ticket_id: "t-9", status: "analyzing", processing_state: "queued" }],
    );
    expect(merged[0].status).toBe("done");
  });
});

describe("arrival stream client", () => {
  const handlers = () => {
    const states: string[] = [];
    const arrivals: ArrivalNotice[] = [];
    return {
      states,
      arrivals,
      onState: (state: string) => states.push(state),
      onArrival: (item: ArrivalNotice) => arrivals.push(item),
      onReconcile: jest.fn().mockResolvedValue(undefined),
    };
  };

  beforeEach(() => {
    setAccessToken("jwt-test-token");
  });

  afterEach(() => {
    clearAccessToken();
  });

  it("stops on 401 and 403 without another attempt", async () => {
    const seen = handlers();
    const fetchImpl = jest.fn().mockResolvedValue({ status: 401, ok: false, headers: new Headers() });
    await connectRfpStream(seen, new AbortController().signal, {
      fetchImpl: fetchImpl as unknown as typeof fetch,
      token: () => "jwt-test-token",
      random: () => 0,
    });
    expect(fetchImpl).toHaveBeenCalledTimes(1);
    expect(seen.states.at(-1)).toBe("unavailable");

    const forbidden = handlers();
    const denied = jest.fn().mockResolvedValue({ status: 403, ok: false, headers: new Headers() });
    await connectRfpStream(forbidden, new AbortController().signal, {
      fetchImpl: denied as unknown as typeof fetch,
      token: () => "jwt-test-token",
    });
    expect(denied).toHaveBeenCalledTimes(1);
    expect(forbidden.states.at(-1)).toBe("unavailable");
  });

  it("backs off after network failures and aborts on unmount", async () => {
    const delays: number[] = [];
    const controller = new AbortController();
    let sleeps = 0;
    const sleep = async (ms: number, signal: AbortSignal) => {
      delays.push(ms);
      sleeps += 1;
      if (sleeps >= 3) controller.abort();
      if (signal.aborted) throw new DOMException("Aborted", "AbortError");
    };
    const fetchImpl = jest.fn().mockRejectedValue(new TypeError("offline"));
    await connectRfpStream(handlers(), controller.signal, {
      fetchImpl: fetchImpl as unknown as typeof fetch,
      sleep,
      random: () => 0,
      token: () => "jwt-test-token",
    });
    expect(retryDelayMs(0, () => 0)).toBe(800);
    expect(delays).toEqual([800, 1600, 3200]);
    expect(controller.signal.aborted).toBe(true);
  });

  it("applies one arrival from a split stream and reconciles a cursor gap", async () => {
    const seen = handlers();
    const payload = JSON.stringify(arrival);
    const encoder = new TextEncoder();
    const chunks = [
      encoder.encode(": connected\n\n"),
      encoder.encode(`id: 4\nevent: stream_ready\ndata: {"cursor":4}\n\n${frame(payload)}`),
    ];
    let index = 0;
    const body = {
      getReader() {
        return {
          async read() {
            if (index >= chunks.length) return { done: true as const, value: undefined };
            const value = chunks[index];
            index += 1;
            return { done: false as const, value };
          },
          async cancel() {
            return undefined;
          },
        };
      },
    };
    const fetchImpl = jest
      .fn()
      .mockResolvedValueOnce({
        status: 200,
        ok: true,
        headers: new Headers({ "content-type": "text/event-stream" }),
        body,
      })
      .mockResolvedValue({ status: 401, ok: false, headers: new Headers() });
    const listSnapshot = jest.fn().mockResolvedValue([]);
    await connectRfpStream(seen, new AbortController().signal, {
      fetchImpl: fetchImpl as unknown as typeof fetch,
      token: () => "jwt-test-token",
      listSnapshot,
      idleTimeoutMs: 50,
      sleep: async () => undefined,
      random: () => 0,
    });
    expect(seen.arrivals).toHaveLength(1);
    expect(listSnapshot).toHaveBeenCalled();
    expect(seen.states).toContain("live");
  });
});
