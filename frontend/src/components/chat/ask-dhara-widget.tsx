"use client";

import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import {
  AlertTriangle,
  BookOpen,
  Compass,
  MessageSquareText,
  RotateCcw,
  Send,
  Sparkles,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useChatContext } from "@/lib/chat/chat-context";
import { STARTER_QUESTIONS, type ChatMessage } from "@/lib/chat/types";

function renderFormattedText(text: string) {
  // Lightweight safe formatter supporting paragraph breaks, bullet items, and **bold** spans.
  const lines = text.split("\n");
  return (
    <div className="space-y-1.5 text-[12.5px] leading-relaxed">
      {lines.map((line, i) => {
        const trimmed = line.trim();
        if (!trimmed) return <div key={i} className="h-1" />;

        const isBullet = trimmed.startsWith("- ") || trimmed.startsWith("• ");
        const cleanLine = isBullet ? trimmed.slice(2) : trimmed;

        const parts = cleanLine.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
        const renderedParts = parts.map((part, idx) => {
          if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
            return (
              <strong key={idx} className="font-semibold text-white">
                {part.slice(2, -2)}
              </strong>
            );
          }
          if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
            return (
              <code
                key={idx}
                className="rounded bg-white/[0.08] px-1 py-0.5 font-mono text-[11px] text-[#f5c527]"
              >
                {part.slice(1, -1)}
              </code>
            );
          }
          return <span key={idx}>{part}</span>;
        });

        if (isBullet) {
          return (
            <div key={i} className="flex items-start gap-2 pl-0.5">
              <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-[#f5c527]/80" />
              <span className="min-w-0 flex-1">{renderedParts}</span>
            </div>
          );
        }

        return <p key={i}>{renderedParts}</p>;
      })}
    </div>
  );
}

function MessageBubble({ message }: { message: ChatMessage }) {
  const isUser = message.role === "user";
  const isError = Boolean(message.errorCode);

  if (isUser) {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-[#f5c527] px-3.5 py-2.5 text-[12.5px] font-medium leading-relaxed text-[#121311]">
          {message.content}
        </div>
      </div>
    );
  }

  return (
    <div className="flex justify-start">
      <div
        className={cn(
          "max-w-[92%] rounded-2xl rounded-bl-sm border px-3.5 py-2.5",
          isError
            ? "border-[#e25b4b]/35 bg-[#e25b4b]/10 text-[#f3b6ae]"
            : "border-white/[0.08] bg-[#1e1f1c] text-[#e5e7df]"
        )}
      >
        {isError && (
          <div className="mb-1 flex items-center gap-1.5 text-[11px] font-semibold text-[#fca5a5]">
            <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
            <span>
              {message.errorCode === "LLM_NOT_CONFIGURED"
                ? "AI Service Not Configured"
                : message.errorCode === "RATE_LIMITED"
                ? "Rate Limit Reached"
                : "Unable to Answer Right Now"}
            </span>
          </div>
        )}

        {renderFormattedText(message.content)}

        {message.citations && message.citations.length > 0 && (
          <div className="mt-2.5 border-t border-white/[0.07] pt-2">
            <div className="mb-1 flex items-center gap-1 text-[10px] font-medium text-[#8e9088]">
              <BookOpen className="h-3 w-3 text-[#f5c527]/80" />
              <span>Grounded project sources</span>
            </div>
            <div className="flex flex-wrap gap-1">
              {message.citations.slice(0, 3).map((cit) => (
                <span
                  key={cit.id}
                  title={cit.source}
                  className="rounded-md border border-white/[0.08] bg-white/[0.03] px-1.5 py-0.5 font-mono text-[9.5px] text-[#aeb0a8]"
                >
                  {cit.title}
                </span>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export function AskDharaWidget() {
  const {
    messages,
    isOpen,
    isLoading,
    status,
    pageContext,
    setOpen,
    sendMessage,
    clearMessages,
  } = useChatContext();

  const [draft, setDraft] = useState("");
  const endRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);

  const maxChars = status?.maxMessageChars ?? 600;
  const isUnconfigured = status !== null && !status.configured;

  useEffect(() => {
    if (isOpen) {
      if (messages.length > 0 || isLoading) {
        endRef.current?.scrollIntoView({ behavior: "smooth" });
      }
      const timer = setTimeout(() => inputRef.current?.focus(), 60);
      return () => clearTimeout(timer);
    }
  }, [isOpen, messages.length, isLoading]);

  useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (e: globalThis.KeyboardEvent) => {
      if (e.key === "Escape") {
        setOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isOpen, setOpen]);

  const handleSubmit = async (e?: React.FormEvent) => {
    e?.preventDefault();
    const trimmed = draft.trim();
    if (!trimmed || isLoading) return;
    setDraft("");
    await sendMessage(trimmed);
  };

  const handleInputKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void handleSubmit();
    }
  };

  const activeContextLabel = pageContext.selectedArea
    ? `${pageContext.pageTitle} · ${pageContext.selectedArea.name}`
    : pageContext.activeCityName && pageContext.pathname === "/deformation"
    ? `${pageContext.pageTitle} · ${pageContext.activeCityName}`
    : pageContext.activePair
    ? `${pageContext.pageTitle} · Pair ${pageContext.activePair.pairId}`
    : `${pageContext.pageTitle} · ${pageContext.mode === "advanced" ? "Advanced" : "Basic"} view`;

  return (
    <div className="pointer-events-none fixed bottom-4 right-4 z-50 flex flex-col items-end sm:bottom-5 sm:right-5">
      {isOpen ? (
        <section
          role="dialog"
          aria-label="Ask Dhara research assistant"
          data-testid="ask-dhara-panel"
          className="pointer-events-auto flex h-[min(560px,calc(100dvh-5.5rem))] w-[calc(100vw-2rem)] flex-col overflow-hidden rounded-2xl border border-white/[0.14] bg-[#161714]/95 shadow-[0_24px_60px_rgba(0,0,0,0.65)] backdrop-blur-xl sm:w-[400px]"
        >
          {/* Compact Research Header */}
          <header className="flex items-center justify-between gap-2 border-b border-white/[0.08] bg-[#121311] px-4 py-3">
            <div className="flex min-w-0 items-center gap-2.5">
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border border-[#f5c527]/30 bg-[#f5c527]/12 text-[#f5c527]">
                <Sparkles className="h-4 w-4" />
              </span>
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <h2 className="truncate font-display text-sm font-bold tracking-tight text-white">
                    Ask Dhara
                  </h2>
                  <span
                    className={cn(
                      "rounded-full px-1.5 py-0.5 font-mono text-[9.5px] uppercase tracking-wider",
                      isUnconfigured
                        ? "bg-amber-500/15 text-amber-300"
                        : "bg-emerald-500/15 text-emerald-300"
                    )}
                  >
                    {isUnconfigured ? "Key needed" : "Read-only"}
                  </span>
                </div>
                <p className="truncate text-[10.5px] text-[#8e9088]">
                  InSAR research &amp; navigation assistant
                </p>
              </div>
            </div>

            <div className="flex shrink-0 items-center gap-1">
              {messages.length > 0 && (
                <button
                  type="button"
                  onClick={clearMessages}
                  title="Clear conversation"
                  aria-label="Clear conversation"
                  className="flex h-8 w-8 items-center justify-center rounded-lg text-[#8e9088] transition-colors hover:bg-white/[0.06] hover:text-white"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                </button>
              )}
              <button
                type="button"
                onClick={() => setOpen(false)}
                title="Minimize Ask Dhara (Esc)"
                aria-label="Close Ask Dhara"
                data-testid="ask-dhara-close"
                className="flex h-8 w-8 items-center justify-center rounded-lg text-[#8e9088] transition-colors hover:bg-white/[0.06] hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          </header>

          {/* Live Page-Aware Context Strip */}
          <div className="flex items-center gap-2 border-b border-white/[0.06] bg-[#1a1b18] px-4 py-1.5 text-[10.5px] text-[#aeb0a8]">
            <Compass className="h-3 w-3 shrink-0 text-[#f5c527]" />
            <span className="truncate font-mono">{activeContextLabel}</span>
          </div>

          {/* Conversation History + Starter Questions */}
          <div className="flex-1 space-y-3 overflow-y-auto px-4 py-3.5">
            {/* Unconfigured Server Key Notice (honest, zero silent fallback) */}
            {isUnconfigured && (
              <div
                role="status"
                data-testid="ask-dhara-unconfigured"
                className="rounded-xl border border-amber-400/25 bg-amber-400/10 px-3 py-2 text-[11px] leading-relaxed text-amber-200"
              >
                <strong className="font-semibold text-amber-100">Credentials required:</strong> Set{" "}
                <code className="rounded bg-black/30 px-1 font-mono text-[10px]">GEMINI_API_KEY</code>{" "}
                (or{" "}
                <code className="rounded bg-black/30 px-1 font-mono text-[10px]">OPENAI_API_KEY</code>)
                on the server (<code className="font-mono text-[10px]">frontend/.env.local</code>) to
                enable live AI answers.
              </div>
            )}

            {/* Persistent Welcome Guidance Card */}
            <div className="rounded-2xl border border-white/[0.07] bg-[#1b1c19] p-3.5 text-[12px] leading-relaxed text-[#cfd1c9]">
              <p className="font-medium text-white">
                Ask me about Dhara-Drishti maps, measurements, experiments, or downloads.
              </p>
              <p className="mt-1 text-[11.5px] text-[#9a9c93]">
                Answers are grounded strictly in verified repository documentation and datasets.
                I distinguish Line-of-Sight radar motion from vertical subsidence and report uncertainty
                and failed quality-gate runs transparently.
              </p>
            </div>

            {/* Starter Prompts when conversation is fresh */}
            {messages.length === 0 && (
              <div className="space-y-2 pt-1">
                <div className="text-[10.5px] font-medium uppercase tracking-wider text-[#8e9088]">
                  Suggested questions
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {STARTER_QUESTIONS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      disabled={isLoading}
                      onClick={() => void sendMessage(q)}
                      className="rounded-xl border border-white/[0.1] bg-[#1c1d1a] px-2.5 py-1.5 text-left text-[11.5px] text-[#e5e7df] transition-colors hover:border-[#f5c527]/50 hover:bg-[#22231f] hover:text-white disabled:opacity-50"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Message List */}
            {messages.map((msg) => (
              <MessageBubble key={msg.id} message={msg} />
            ))}

            {/* Typing / Loading State */}
            {isLoading && (
              <div className="flex justify-start" data-testid="ask-dhara-loading">
                <div className="inline-flex items-center gap-2 rounded-2xl rounded-bl-sm border border-white/[0.08] bg-[#1e1f1c] px-3.5 py-2.5 text-xs text-[#aeb0a8]">
                  <span className="flex gap-1">
                    <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-[#f5c527] [animation-delay:-0.25s]" />
                    <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-[#f5c527] [animation-delay:-0.1s]" />
                    <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-[#f5c527]" />
                  </span>
                  <span>Checking verified records...</span>
                </div>
              </div>
            )}

            <div ref={endRef} />
          </div>

          {/* Input Composer */}
          <form
            onSubmit={handleSubmit}
            className="border-t border-white/[0.08] bg-[#121311] p-3"
          >
            <div className="flex items-center gap-2 rounded-xl border border-white/[0.11] bg-[#1a1b18] px-3 py-1.5 focus-within:border-[#f5c527]/70">
              <input
                ref={inputRef}
                type="text"
                value={draft}
                onChange={(e) => setDraft(e.target.value.slice(0, maxChars))}
                onKeyDown={handleInputKeyDown}
                maxLength={maxChars}
                placeholder="Ask about LOS velocity, D3 gates, or Delhi NCR..."
                aria-label="Ask Dhara question input"
                data-testid="ask-dhara-input"
                className="min-w-0 flex-1 bg-transparent py-1 text-[12.5px] text-white placeholder:text-[#72746c] focus:outline-none"
              />
              <button
                type="submit"
                disabled={isLoading || draft.trim().length === 0}
                aria-label="Send question"
                data-testid="ask-dhara-send"
                className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#f5c527] text-[#121311] transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:bg-white/[0.08] disabled:text-[#6f7169]"
              >
                <Send className="h-3.5 w-3.5" />
              </button>
            </div>
            <div className="mt-1.5 flex items-center justify-between px-0.5 text-[10px] text-[#72746c]">
              <span>Grounded in Delhi NCR B0 &amp; PH-07 records</span>
              {draft.length > 400 && (
                <span className="font-mono tabular-nums">
                  {draft.length}/{maxChars}
                </span>
              )}
            </div>
          </form>
        </section>
      ) : (
        <button
          type="button"
          onClick={() => setOpen(true)}
          aria-label="Open Ask Dhara AI research assistant"
          aria-expanded={false}
          data-testid="ask-dhara-trigger"
          className="pointer-events-auto group flex items-center gap-2 rounded-full border border-white/[0.15] bg-[#161714]/95 px-3.5 py-2 text-xs font-semibold text-white shadow-[0_12px_32px_rgba(0,0,0,0.45)] backdrop-blur-md transition-all hover:border-[#f5c527]/60 hover:bg-[#1c1d1a] focus:outline-none focus:ring-2 focus:ring-[#f5c527]/50 sm:px-4 sm:py-2.5"
        >
          <span className="relative flex h-6 w-6 items-center justify-center rounded-full bg-[#f5c527]/15 text-[#f5c527]">
            <MessageSquareText className="h-3.5 w-3.5" />
            <span
              className={cn(
                "absolute -right-0.5 -top-0.5 h-2 w-2 rounded-full ring-2 ring-[#161714]",
                isUnconfigured ? "bg-amber-400" : "bg-[#6ed491]"
              )}
            />
          </span>
          <span className="tracking-tight">Ask Dhara</span>
        </button>
      )}
    </div>
  );
}
