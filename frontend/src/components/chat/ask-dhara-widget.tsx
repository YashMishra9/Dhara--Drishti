"use client";

import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowUpRight,
  BookOpen,
  Check,
  Compass,
  Copy,
  ListChecks,
  MapPin,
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
            const inner = part.slice(2, -2).split(/(`[^`]+`)/g);
            return (
              <strong key={idx} className="font-semibold text-white">
                {inner.map((sub, subIdx) =>
                  sub.startsWith("`") && sub.endsWith("`") && sub.length > 2 ? (
                    <code
                      key={subIdx}
                      className="rounded bg-white/[0.08] px-1 py-0.5 font-mono text-[11px] font-medium text-[#f5c527]"
                    >
                      {sub.slice(1, -1)}
                    </code>
                  ) : (
                    <span key={subIdx}>{sub}</span>
                  )
                )}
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

function MessageBubble({
  message,
  bubbleRef,
  onNavigateSource,
}: {
  message: ChatMessage;
  bubbleRef?: (el: HTMLDivElement | null) => void;
  onNavigateSource?: () => void;
}) {
  const [copied, setCopied] = useState(false);
  const isUser = message.role === "user";
  const isError = Boolean(message.errorCode);

  const uniqueSources = useMemo(() => {
    if (!message.citations) return [];
    const seen = new Set<string>();
    return message.citations.filter((c) => {
      const key = c.href ?? c.id;
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
  }, [message.citations]);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(message.content.replace(/[`*]/g, ""));
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    } catch {}
  };

  if (isUser) {
    return (
      <div ref={bubbleRef} className="flex justify-end">
        <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-[#f5c527] px-3.5 py-2 text-[12.5px] font-medium leading-relaxed text-[#121311]">
          {message.content}
        </div>
      </div>
    );
  }

  return (
    <div ref={bubbleRef} className="flex justify-start">
      <div
        className={cn(
          "max-w-[94%] rounded-2xl rounded-bl-sm border px-3.5 py-2.5",
          isError
            ? "border-[#e25b4b]/35 bg-[#e25b4b]/10 text-[#f3b6ae]"
            : "border-white/[0.08] bg-[#1c1d1a] text-[#e5e7df]"
        )}
      >
        {isError && (
          <div className="mb-1 flex items-center gap-1.5 text-[11px] font-semibold text-[#fca5a5]">
            <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
            <span>
              {message.errorCode === "RATE_LIMITED"
                ? "Rate Limit Reached"
                : "Unable to Answer Right Now"}
            </span>
          </div>
        )}

        {renderFormattedText(message.content)}

        {!isError && (
          <div className="mt-2.5 border-t border-white/[0.07] pt-2">
            <div className="flex items-center justify-between gap-2 text-[10px] text-[#8e9088]">
              <span className="flex items-center gap-1 font-medium">
                <BookOpen className="h-3 w-3 text-[#f5c527]/80" />
                <span>Jump to verified sources</span>
              </span>
              <button
                type="button"
                onClick={handleCopy}
                aria-label="Copy response"
                className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[10px] text-[#8e9088] transition-colors hover:bg-white/[0.06] hover:text-white"
              >
                {copied ? (
                  <>
                    <Check className="h-2.5 w-2.5 text-[#6ed491]" />
                    <span className="text-[#6ed491]">Copied</span>
                  </>
                ) : (
                  <>
                    <Copy className="h-2.5 w-2.5" />
                    <span>Copy</span>
                  </>
                )}
              </button>
            </div>

            {uniqueSources.length > 0 && (
              <div className="mt-1.5 flex flex-wrap gap-1">
                {uniqueSources.slice(0, 3).map((cit) =>
                  cit.href ? (
                    <Link
                      key={cit.id}
                      href={cit.href}
                      onClick={onNavigateSource}
                      title={`${cit.source} — Open ${cit.href}`}
                      className="inline-flex items-center gap-1 rounded-md border border-white/[0.09] bg-white/[0.03] px-1.5 py-0.5 font-mono text-[9.5px] text-[#b7b9b2] transition-colors hover:border-[#f5c527]/50 hover:text-white"
                    >
                      <span>{cit.title}</span>
                      <ArrowUpRight className="h-2.5 w-2.5 text-[#f5c527]" />
                    </Link>
                  ) : (
                    <span
                      key={cit.id}
                      title={cit.source}
                      className="rounded-md border border-white/[0.08] bg-white/[0.03] px-1.5 py-0.5 font-mono text-[9.5px] text-[#aeb0a8]"
                    >
                      {cit.title}
                    </span>
                  )
                )}
              </div>
            )}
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
  const [showTopics, setShowTopics] = useState(false);
  const bodyRef = useRef<HTMLDivElement | null>(null);
  const lastMsgElRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);

  const maxChars = status?.maxMessageChars ?? 600;
  const statusBadge =
    status?.mode === "llm"
      ? status.provider === "openai"
        ? "OpenAI"
        : "Gemini AI"
      : "Verified KB";

  useEffect(() => {
    if (!isOpen) return;
    const container = bodyRef.current;
    if (container) {
      if (messages.length === 0 && !isLoading) {
        container.scrollTo({ top: 0, behavior: "smooth" });
      } else if (!isLoading && messages.length > 0 && messages[messages.length - 1]?.role === "assistant") {
        // Frame the top of the latest assistant reply cleanly so opening lines never clip above the fold.
        const targetEl = lastMsgElRef.current;
        if (targetEl) {
          container.scrollTo({
            top: Math.max(0, targetEl.offsetTop - 12),
            behavior: "smooth",
          });
        }
      } else {
        container.scrollTo({ top: container.scrollHeight, behavior: "smooth" });
      }
    }
    const timer = setTimeout(() => inputRef.current?.focus(), 60);
    return () => clearTimeout(timer);
  }, [isOpen, messages, isLoading]);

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
    setShowTopics(false);
    setDraft("");
    await sendMessage(trimmed);
  };

  const handleQuickPrompt = async (prompt: string) => {
    if (isLoading) return;
    setShowTopics(false);
    await sendMessage(prompt);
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
          className="pointer-events-auto flex h-[min(600px,calc(100dvh-4.5rem))] w-[calc(100vw-2rem)] flex-col overflow-hidden rounded-2xl border border-white/[0.15] bg-[#141512] shadow-[0_24px_72px_rgba(0,0,0,0.88)] ring-1 ring-black/70 sm:w-[404px]"
        >
          {/* Compact Research Header */}
          <header className="flex items-center justify-between gap-2 border-b border-white/[0.08] bg-[#10110e] px-4 py-2.5">
            <div className="flex min-w-0 items-center gap-2.5">
              <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-[#f5c527]/30 bg-[#f5c527]/12 text-[#f5c527]">
                <Sparkles className="h-3.5 w-3.5" />
              </span>
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <h2 className="truncate font-display text-sm font-bold tracking-tight text-white">
                    Ask Dhara
                  </h2>
                  <span className="rounded-full bg-emerald-500/15 px-1.5 py-0.5 font-mono text-[9.5px] uppercase tracking-wider text-emerald-300">
                    {statusBadge}
                  </span>
                </div>
                <p className="truncate text-[10.5px] text-[#8e9088]">
                  InSAR research &amp; navigation assistant
                </p>
              </div>
            </div>

            <div className="flex shrink-0 items-center gap-1">
              {messages.length > 0 && (
                <>
                  <button
                    type="button"
                    onClick={() => setShowTopics((v) => !v)}
                    title="Browse suggested questions"
                    aria-label="Browse suggested questions"
                    aria-pressed={showTopics}
                    className={cn(
                      "flex h-7 w-7 items-center justify-center rounded-lg transition-colors",
                      showTopics
                        ? "bg-[#f5c527]/15 text-[#f5c527]"
                        : "text-[#8e9088] hover:bg-white/[0.06] hover:text-white"
                    )}
                  >
                    <ListChecks className="h-3.5 w-3.5" />
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setShowTopics(false);
                      clearMessages();
                    }}
                    title="Clear conversation"
                    aria-label="Clear conversation"
                    className="flex h-7 w-7 items-center justify-center rounded-lg text-[#8e9088] transition-colors hover:bg-white/[0.06] hover:text-white"
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                  </button>
                </>
              )}
              <button
                type="button"
                onClick={() => setOpen(false)}
                title="Minimize Ask Dhara (Esc)"
                aria-label="Close Ask Dhara"
                data-testid="ask-dhara-close"
                className="flex h-7 w-7 items-center justify-center rounded-lg text-[#8e9088] transition-colors hover:bg-white/[0.06] hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          </header>

          {/* Live Page-Aware Context Strip */}
          <div className="flex items-center gap-2 border-b border-white/[0.06] bg-[#191a17] px-4 py-1.5 text-[10.5px] text-[#aeb0a8]">
            <Compass className="h-3 w-3 shrink-0 text-[#f5c527]" />
            <span className="truncate font-mono">{activeContextLabel}</span>
          </div>

          {/* Conversation History + Compact Starter Questions */}
          <div
            ref={bodyRef}
            className="relative flex-1 space-y-2.5 overflow-y-auto px-3.5 py-3"
          >
            {messages.length === 0 ? (
              <>
                <div className="rounded-xl border border-white/[0.08] bg-[#1a1b18] px-3 py-2.5 text-[11.5px] leading-relaxed text-[#cfd1c9]">
                  <p className="font-medium text-white">
                    Ask me about Dhara-Drishti maps, measurements, experiments, or downloads.
                  </p>
                  <p className="mt-1 text-[11px] text-[#9a9c93]">
                    Answers come directly from verified project data and clearly distinguish Line-of-Sight radar motion from vertical subsidence.
                  </p>
                </div>

                {pageContext.selectedArea && (
                  <button
                    type="button"
                    disabled={isLoading}
                    onClick={() => void handleQuickPrompt("Explain this selected area")}
                    className="flex w-full items-center justify-between gap-2 rounded-xl border border-[#f5c527]/35 bg-[#f5c527]/10 px-3 py-2 text-left text-[11.5px] font-medium text-[#f5c527] transition-colors hover:bg-[#f5c527]/15"
                  >
                    <span className="flex min-w-0 items-center gap-2">
                      <MapPin className="h-3.5 w-3.5 shrink-0" />
                      <span className="truncate">Explain selected: {pageContext.selectedArea.name}</span>
                    </span>
                    <ArrowUpRight className="h-3.5 w-3.5 shrink-0" />
                  </button>
                )}

                <div className="space-y-1.5 pt-0.5">
                  <div className="px-0.5 text-[10px] font-medium uppercase tracking-wider text-[#8e9088]">
                    Suggested questions
                  </div>
                  <div className="grid grid-cols-1 gap-1.5">
                    {STARTER_QUESTIONS.map((q) => (
                      <button
                        key={q}
                        type="button"
                        disabled={isLoading}
                        onClick={() => void handleQuickPrompt(q)}
                        className="flex items-center justify-between gap-2 rounded-xl border border-white/[0.09] bg-[#1a1b18] px-3 py-2 text-left text-[11.5px] text-[#e5e7df] transition-colors hover:border-[#f5c527]/50 hover:bg-[#21221e] hover:text-white disabled:opacity-50"
                      >
                        <span className="truncate">{q}</span>
                        <ArrowUpRight className="h-3 w-3 shrink-0 text-[#7e8078]" />
                      </button>
                    ))}
                  </div>
                </div>
              </>
            ) : (
              messages.map((msg, idx) => (
                <MessageBubble
                  key={msg.id}
                  message={msg}
                  bubbleRef={
                    idx === messages.length - 1
                      ? (el) => {
                          lastMsgElRef.current = el;
                        }
                      : undefined
                  }
                  onNavigateSource={() => {
                    if (typeof window !== "undefined" && window.innerWidth < 640) {
                      setOpen(false);
                    }
                  }}
                />
              ))
            )}

            {/* Inline Topics Drawer when toggled mid-conversation */}
            {messages.length > 0 && showTopics && (
              <div className="rounded-xl border border-white/[0.1] bg-[#1a1b18] p-2.5 space-y-1.5">
                <div className="text-[10px] font-medium uppercase tracking-wider text-[#8e9088]">
                  Suggested topics
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {STARTER_QUESTIONS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      disabled={isLoading}
                      onClick={() => void handleQuickPrompt(q)}
                      className="rounded-lg border border-white/[0.09] bg-[#141512] px-2 py-1 text-left text-[10.5px] text-[#e5e7df] transition-colors hover:border-[#f5c527]/50 hover:text-white"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Typing / Loading State */}
            {isLoading && (
              <div className="flex justify-start" data-testid="ask-dhara-loading">
                <div className="inline-flex items-center gap-2 rounded-2xl rounded-bl-sm border border-white/[0.08] bg-[#1c1d1a] px-3.5 py-2.5 text-xs text-[#aeb0a8]">
                  <span className="flex gap-1">
                    <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-[#f5c527] [animation-delay:-0.25s]" />
                    <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-[#f5c527] [animation-delay:-0.1s]" />
                    <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-[#f5c527]" />
                  </span>
                  <span>Checking verified records...</span>
                </div>
              </div>
            )}
          </div>

          {/* Input Composer + Live Contextual Selected-Area Chip */}
          <form
            onSubmit={handleSubmit}
            className="border-t border-white/[0.08] bg-[#10110e] p-2.5 sm:p-3"
          >
            {messages.length > 0 && pageContext.selectedArea && (
              <div className="mb-2 flex items-center gap-1.5 overflow-x-auto pb-0.5">
                <button
                  type="button"
                  disabled={isLoading}
                  onClick={() => void handleQuickPrompt("Explain this selected area")}
                  className="inline-flex shrink-0 items-center gap-1.5 rounded-full border border-[#f5c527]/35 bg-[#f5c527]/10 px-2.5 py-1 text-[10.5px] font-medium text-[#f5c527] transition-colors hover:bg-[#f5c527]/20"
                >
                  <MapPin className="h-3 w-3" />
                  <span className="max-w-[260px] truncate">
                    Explain selected: {pageContext.selectedArea.name}
                  </span>
                </button>
              </div>
            )}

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
              <span>Grounded in verified Delhi NCR B0 &amp; PH-07 records</span>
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
          className="pointer-events-auto group flex items-center gap-2 rounded-full border border-white/[0.16] bg-[#141512]/95 px-3.5 py-2 text-xs font-semibold text-white shadow-[0_12px_32px_rgba(0,0,0,0.55)] backdrop-blur-md transition-all hover:-translate-y-0.5 hover:border-[#f5c527]/65 hover:bg-[#1b1c19] focus:outline-none focus:ring-2 focus:ring-[#f5c527]/50 sm:px-4 sm:py-2.5"
        >
          <span className="relative flex h-6 w-6 items-center justify-center rounded-full bg-[#f5c527]/15 text-[#f5c527]">
            <MessageSquareText className="h-3.5 w-3.5" />
            <span className="absolute -right-0.5 -top-0.5 h-2 w-2 rounded-full bg-[#6ed491] ring-2 ring-[#141512]" />
          </span>
          <span className="tracking-tight">Ask Dhara</span>
        </button>
      )}
    </div>
  );
}
