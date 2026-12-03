"use client";

import { useEffect, useRef, useState } from "react";
import { ErrorBanner } from "@/components/ErrorBanner";
import { getAccessToken } from "@/lib/apiClient";
import {
  applyFrame,
  createChatSession,
  retryDelayMs,
  socketUrl,
  type ChatFrame,
  type ChatMessage,
} from "@/lib/chatClient";

export type ChatSocket = {
  send(data: string): void;
  close(): void;
  onopen: (() => void) | null;
  onmessage: ((event: { data: string }) => void) | null;
  onclose: ((event: { code?: number }) => void) | null;
};

export type ChatTransport = {
  createSession: () => Promise<{ sessionId: string }>;
  openSocket: (url: string) => ChatSocket;
  retryDelay?: (attempt: number) => number;
};

const browserTransport: ChatTransport = {
  createSession: createChatSession,
  openSocket: (url) => new WebSocket(url) as unknown as ChatSocket,
};

type Phase = "connecting" | "restoring" | "ready" | "streaming" | "reconnecting" | "auth_failed";

const PHASE_LABEL: Record<Phase, string> = {
  connecting: "Connecting…",
  restoring: "Restoring the conversation…",
  ready: "Connected",
  streaming: "Looking through the HealthCore policies…",
  reconnecting: "Reconnecting…",
  auth_failed: "Sign in to use the compliance assistant.",
};

export function KnowledgeAssistant({ transport = browserTransport }: { transport?: ChatTransport }) {
  const viewerKey = getAccessToken() ?? "";
  const [phase, setPhase] = useState<Phase>(viewerKey ? "connecting" : "auth_failed");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [uncertain, setUncertain] = useState(false);
  const sendRef = useRef<((frame: ChatFrame) => void) | null>(null);
  const sessionRef = useRef("");
  const pendingRef = useRef(false);

  useEffect(() => {
    if (!viewerKey) {
      setPhase("auth_failed");
      setMessages([]);
      return;
    }
    let stopped = false;
    let attempt = 0;
    let socket: ChatSocket | null = null;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let restoring = true;
    const buffered: ChatFrame[] = [];

    const failAuth = () => {
      setPhase("auth_failed");
      setMessages([]);
    };

    const schedule = () => {
      if (stopped) return;
      setPhase("reconnecting");
      const delay = (transport.retryDelay ?? retryDelayMs)(attempt);
      attempt += 1;
      timer = setTimeout(() => {
        void connect();
      }, delay);
    };

    const onFrame = (frame: ChatFrame) => {
      if (frame.event === "session_snapshot") {
        restoring = false;
        attempt = 0;
        setMessages(applyFrame([], frame));
        setPhase("ready");
        setError(null);
        buffered.splice(0).forEach((item) => onFrame(item));
        return;
      }
      if (restoring) {
        buffered.push(frame);
        return;
      }
      if (frame.event === "error") {
        const message =
          frame.data.code === "rate_limited"
            ? "The assistant is busy. Please wait a minute and try again."
            : typeof frame.data.message === "string"
              ? frame.data.message
              : "That message could not be used.";
        setPhase("ready");
        setError(message);
        if (frame.data.code === "input_rejected" || frame.data.input_retained === false) {
          setMessages((current) => current.filter((item) => item.messageId !== "pending-user"));
        }
        pendingRef.current = false;
        return;
      }
      if (frame.event === "generation_started") {
        pendingRef.current = false;
        setUncertain(false);
        setPhase("streaming");
        if (frame.data.input_retained !== false) setDraft("");
        if (frame.data.input_retained === false) {
          setMessages((current) => current.filter((item) => item.messageId !== "pending-user"));
        }
      }
      if (frame.event === "generation_completed" || frame.event === "generation_interrupted" || frame.event === "generation_failed") {
        setPhase("ready");
        pendingRef.current = false;
      }
      setMessages((current) => applyFrame(current, frame));
    };

    const connect = async () => {
      if (stopped) return;
      setPhase(attempt === 0 ? "connecting" : "reconnecting");
      restoring = true;
      try {
        if (!sessionRef.current) {
          const created = await transport.createSession();
          if (stopped) return;
          sessionRef.current = created.sessionId;
        }
        const next = transport.openSocket(socketUrl(sessionRef.current));
        socket = next;
        next.onopen = () => {
          if (stopped) {
            next.close();
            return;
          }
          setPhase("restoring");
          next.send(JSON.stringify({ event: "auth", data: { token: viewerKey } }));
        };
        next.onmessage = (event) => {
          try {
            onFrame(JSON.parse(String(event.data)) as ChatFrame);
          } catch {
            setError("That message could not be used.");
          }
        };
        next.onclose = (event) => {
          sendRef.current = null;
          if (stopped) return;
          if (event.code === 1008) {
            failAuth();
            return;
          }
          if (pendingRef.current) setUncertain(true);
          schedule();
        };
        sendRef.current = (frame) => next.send(JSON.stringify(frame));
      } catch {
        if (!stopped) schedule();
      }
    };

    void connect();
    return () => {
      stopped = true;
      if (timer) clearTimeout(timer);
      sendRef.current = null;
      socket?.close();
    };
  }, [transport, viewerKey]);

  const streaming = messages.some((item) => item.status === "streaming");
  const composerReady = phase === "ready" || phase === "streaming" || streaming;

  const submit = () => {
    const cleaned = draft.trim();
    if (!composerReady) return;
    if (!cleaned && !streaming) {
      setError("Enter a compliance question.");
      return;
    }
    const send = sendRef.current;
    if (!send || !sessionRef.current) {
      setUncertain(true);
      return;
    }
    setError(null);
    if (streaming) {
      const open = [...messages].reverse().find((item) => item.status === "streaming");
      send({
        event: "interrupt_requested",
        data: {
          session_id: sessionRef.current,
          generation_id: open?.generationId || "",
          new_input: cleaned,
          client_event_id: `cmd-${Date.now()}`,
        },
      });
      return;
    }
    const commandId = `cmd-${Date.now()}`;
    pendingRef.current = true;
    setMessages((current) => [
      ...current,
      {
        messageId: "pending-user",
        role: "user",
        text: cleaned,
        status: "completed",
        sequence: 0,
      },
    ]);
    send({
      event: "user_message",
      data: {
        session_id: sessionRef.current,
        text: cleaned,
        client_event_id: commandId,
      },
    });
    setPhase("streaming");
  };

  return (
    <section className="mx-auto max-w-3xl">
      <h2 className="text-2xl font-semibold text-slate-900">Compliance assistant</h2>
      <p className="mt-2 text-sm text-slate-600">
        Ask a HealthCore compliance question. A refusal or a redirect is shown as the answer.
      </p>
      <p className="mt-3 text-sm text-slate-600" aria-live="polite">
        {PHASE_LABEL[streaming && phase === "ready" ? "streaming" : phase]}
      </p>
      <form
        className="mt-6 space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
        onSubmit={(event) => {
          event.preventDefault();
          submit();
        }}
      >
        <label htmlFor="knowledge-question" className="block text-sm font-semibold text-slate-800">
          Compliance question
        </label>
        <textarea
          id="knowledge-question"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          rows={5}
          disabled={!composerReady}
          className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900"
        />
        <div className="flex gap-3">
          <button
            type="submit"
            disabled={!composerReady}
            className="rounded-md bg-sky-700 px-4 py-2 text-sm font-semibold text-white hover:bg-sky-800 disabled:cursor-not-allowed disabled:opacity-50"
          >
            Ask
          </button>
          {streaming ? (
            <button
              type="button"
              className="rounded-md border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-800"
              onClick={() => {
                const send = sendRef.current;
                const open = [...messages].reverse().find((item) => item.status === "streaming");
                if (!send || !sessionRef.current) return;
                send({
                  event: "interrupt_requested",
                  data: {
                    session_id: sessionRef.current,
                    generation_id: open?.generationId || "",
                    new_input: "",
                    client_event_id: `stop-${Date.now()}`,
                  },
                });
              }}
            >
              Stop
            </button>
          ) : null}
        </div>
      </form>
      <div className="mt-4 space-y-3" aria-live="polite">
        {uncertain ? (
          <p className="text-sm text-slate-600">The message may not have been sent.</p>
        ) : null}
        {error ? <ErrorBanner message={error} onRetry={submit} /> : null}
        {messages.map((item) => (
          <article
            key={item.messageId || item.text}
            className="rounded-xl border border-slate-200 bg-white p-6 text-sm leading-6 text-slate-800 shadow-sm"
          >
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              {item.role === "user" ? "You" : "Answer"}
            </h3>
            <p className="mt-2 whitespace-pre-wrap">{item.text}</p>
            {item.status === "interrupted" ? <p className="mt-2 text-xs font-semibold text-slate-500">Interrupted</p> : null}
            {item.status === "failed" ? <p className="mt-2 text-xs font-semibold text-slate-500">Failed</p> : null}
          </article>
        ))}
      </div>
    </section>
  );
}
