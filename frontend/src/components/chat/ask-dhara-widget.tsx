"use client";

import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
} from "react";
import { Button, Dialog } from "@/components/ui/controls";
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
  Orbit,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useChatContext } from "@/lib/chat/chat-context";
import {
  STARTER_QUESTIONS,
  STARTER_QUESTIONS_HI,
  type ChatMessage,
} from "@/lib/chat/types";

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
              <strong key={idx} className="font-semibold text-ink">
                {inner.map((sub, subIdx) =>
                  sub.startsWith("`") && sub.endsWith("`") && sub.length > 2 ? (
                    <code
                      key={subIdx}
                      className="rounded bg-ink/[0.08] px-1 py-0.5 font-mono text-[11px] font-medium text-accent"
                    >
                      {sub.slice(1, -1)}
                    </code>
                  ) : (
                    <span key={subIdx}>{sub}</span>
                  ),
                )}
              </strong>
            );
          }
          if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
            return (
              <code
                key={idx}
                className="rounded bg-ink/[0.08] px-1 py-0.5 font-mono text-[11px] text-accent"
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
              <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-lg bg-accent/80" />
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
        <div className="max-w-[85%] rounded-xl rounded-br-sm bg-accent px-3.5 py-2 text-[12.5px] font-medium leading-relaxed text-canvas">
          {message.content}
        </div>
      </div>
    );
  }

  return (
    <div ref={bubbleRef} className="flex justify-start">
      <div
        className={cn(
          "max-w-[94%] rounded-xl rounded-bl-sm border px-3.5 py-2.5",
          isError
            ? "border-danger/35 bg-danger/10 text-danger"
            : "border-ink/[0.08] bg-panel text-ink",
        )}
      >
        {isError && (
          <div className="mb-1 flex items-center gap-1.5 text-[11px] font-semibold text-danger">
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
          <div className="mt-2.5 border-t border-ink/[0.07] pt-2">
            <div className="flex items-center justify-between gap-2 text-[11px] text-muted">
              <span className="flex items-center gap-1 font-medium">
                <BookOpen className="h-3 w-3 text-accent/80" />
                <span>Jump to verified sources</span>
              </span>
              <button
                type="button"
                onClick={handleCopy}
                aria-label="Copy response"
                className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[11px] text-muted transition-colors hover:bg-ink/[0.06] hover:text-ink"
              >
                {copied ? (
                  <>
                    <Check className="h-2.5 w-2.5 text-accent" />
                    <span className="text-accent">Copied</span>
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
                      className="inline-flex items-center gap-1 rounded-md border border-ink/[0.09] bg-ink/[0.03] px-1.5 py-0.5 font-mono text-[9.5px] text-soft transition-colors hover:border-accent/50 hover:text-ink"
                    >
                      <span>{cit.title}</span>
                      <ArrowUpRight className="h-2.5 w-2.5 text-accent" />
                    </Link>
                  ) : (
                    <span
                      key={cit.id}
                      title={cit.source}
                      className="rounded-md border border-ink/[0.08] bg-ink/[0.03] px-1.5 py-0.5 font-mono text-[9.5px] text-soft"
                    >
                      {cit.title}
                    </span>
                  ),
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
    language,
    setLanguage,
    pageContext,
    setOpen,
    sendMessage,
    clearMessages,
    streaming,
    stop,
    retry,
    mapTools,
  } = useChatContext();

  const [confirmClear, setConfirmClear] = useState(false);
  const [draft, setDraft] = useState("");
  const [showTopics, setShowTopics] = useState(false);
  const bodyRef = useRef<HTMLDivElement | null>(null);
  const lastMsgElRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);

  const latest = messages.at(-1);
  const hi = language === "hi";
  const maxChars = status?.maxMessageChars ?? 600;
  const starters = language === "hi" ? STARTER_QUESTIONS_HI : STARTER_QUESTIONS;
  const statusBadge =
    status?.mode === "llm"
      ? status.provider === "openai"
        ? "OpenAI · guided"
        : "Gemini · guided"
      : "Verified KB";

  useEffect(() => {
    if (!isOpen) return;
    const container = bodyRef.current;
    if (container) {
      if (messages.length === 0 && !isLoading) {
        container.scrollTo({ top: 0, behavior: "smooth" });
      } else if (
        !isLoading &&
        messages.length > 0 &&
        messages[messages.length - 1]?.role === "assistant"
      ) {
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
      if (e.key === "Escape" && !document.querySelector("dialog[open]")) {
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
    : pageContext.activeCityName &&
        ["/deformation", "/dashboard"].includes(pageContext.pathname)
      ? `${pageContext.pageTitle} · ${pageContext.activeCityName}`
      : pageContext.activePair
        ? `${pageContext.pageTitle} · Pair ${pageContext.activePair.pairId}`
        : `${pageContext.pageTitle} · ${pageContext.mode === "advanced" ? "Advanced" : "Basic"} view`;

  return (
    <div className="pointer-events-none fixed bottom-4 right-4 z-50 flex flex-col items-end sm:bottom-5 sm:right-5">
      {confirmClear && (
        <Dialog
          title="Clear conversation?"
          close={() => setConfirmClear(false)}
          className="pointer-events-auto"
        >
          <p>This removes the messages in this conversation.</p>
          <div className="flex gap-2 mt-6">
            <Button onClick={() => setConfirmClear(false)}>Cancel</Button>
            <Button
              className="text-danger"
              onClick={() => {
                clearMessages();
                setConfirmClear(false);
              }}
            >
              Clear messages
            </Button>
          </div>
        </Dialog>
      )}
      {isOpen ? (
        <section
          role="dialog"
          aria-label="Ask Dhara research assistant"
          data-testid="ask-dhara-panel"
          className="pointer-events-auto flex h-[min(600px,calc(100dvh-4.5rem))] w-[calc(100vw-2rem)] flex-col overflow-hidden rounded-xl border border-ink/[0.15] bg-panel shadow-2xl sm:w-[438px]"
        >
          {/* Compact Research Header */}
          <header className="flex items-center justify-between gap-2 border-b border-ink/[0.08] bg-canvas px-4 py-2.5">
            <div className="flex min-w-0 items-center gap-2.5">
              <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-accent/30 bg-accent/10 text-accent">
                <Orbit className="h-3.5 w-3.5" />
              </span>
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <h2 className="truncate font-display text-sm font-bold tracking-tight text-ink">
                    Ask Dhara
                  </h2>
                </div>
                <p className="truncate text-xs text-muted">{statusBadge}</p>
              </div>
            </div>

            <div className="flex shrink-0 items-center gap-1">
              <button
                type="button"
                onClick={() => setLanguage(language === "hi" ? "en" : "hi")}
                aria-label={
                  language === "hi"
                    ? "Switch assistant language to English"
                    : "Switch assistant language to Hindi"
                }
                aria-pressed={language === "hi"}
                title={language === "hi" ? "Switch to English" : "हिंदी में पढ़ें"}
                className={cn(
                  "rounded-lg border px-1.5 py-0.5 font-mono text-[10px] font-semibold transition-colors",
                  language === "hi"
                    ? "border-accent/50 bg-accent/15 text-accent"
                    : "border-ink/[0.12] bg-panel text-muted hover:text-ink",
                )}
              >
                {language === "hi" ? "हिं" : "EN"}
              </button>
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
                        ? "bg-accent/15 text-accent"
                        : "text-muted hover:bg-ink/[0.06] hover:text-ink",
                    )}
                  >
                    <ListChecks className="h-3.5 w-3.5" />
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setShowTopics(false);
                      setConfirmClear(true);
                    }}
                    title="Clear conversation"
                    aria-label="Clear conversation"
                    className="flex h-7 w-7 items-center justify-center rounded-lg text-muted transition-colors hover:bg-ink/[0.06] hover:text-ink"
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
                className="flex h-7 w-7 items-center justify-center rounded-lg text-muted transition-colors hover:bg-ink/[0.06] hover:text-ink"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          </header>

          {/* Live Page-Aware Context Strip */}
          <div className="flex items-center gap-2 border-b border-ink/[0.06] bg-panel px-4 py-1.5 text-xs text-soft">
            <Compass className="h-3 w-3 shrink-0 text-accent" />
            <span className="truncate font-mono">{activeContextLabel}</span>
          </div>

          {/* Conversation History + Compact Starter Questions */}
          <div
            ref={bodyRef}
            role="log"
            aria-live="polite"
            aria-label="Conversation"
            className="relative flex-1 space-y-2.5 overflow-y-auto px-3.5 py-3"
          >
            {messages.length === 0 ? (
              <>
                <div className="rounded-xl border border-ink/[0.08] bg-panel px-3 py-2.5 text-[11.5px] leading-relaxed text-soft">
                  <p className="font-medium text-ink">
                    {language === "hi"
                      ? "धरा-दृष्टि के नक्शे, माप, प्रयोग या डाउनलोड के बारे में पूछें।"
                      : "Ask me about Dhara-Drishti maps, measurements, experiments, or downloads."}
                  </p>
                  <p className="mt-1 text-[11px] text-muted">
                    {language === "hi"
                      ? "उत्तर केवल सत्यापित प्रोजेक्ट डेटा पर आधारित हैं और LOS गति तथा वास्तविक ऊर्ध्वाधर धंसाव में स्पष्ट अंतर बताते हैं।"
                      : "Answers come directly from verified project data and clearly distinguish Line-of-Sight radar motion from vertical subsidence."}
                  </p>
                </div>

                {pageContext.selectedArea && (
                  <button
                    type="button"
                    disabled={isLoading}
                    onClick={() =>
                      void handleQuickPrompt("Explain this selected area")
                    }
                    className="flex w-full items-center justify-between gap-2 rounded-xl border border-accent/35 bg-accent/10 px-3 py-2 text-left text-[11.5px] font-medium text-accent transition-colors hover:bg-accent/15"
                  >
                    <span className="flex min-w-0 items-center gap-2">
                      <MapPin className="h-3.5 w-3.5 shrink-0" />
                      <span className="truncate">
                        Explain selected: {pageContext.selectedArea.name}
                      </span>
                    </span>
                    <ArrowUpRight className="h-3.5 w-3.5 shrink-0" />
                  </button>
                )}

                <div className="space-y-1.5 pt-0.5">
                  <div className="px-0.5 text-[11px] font-medium uppercase tracking-wider text-muted">
                    {language === "hi" ? "सुझाए गए प्रश्न" : "Suggested questions"}
                  </div>
                  <div className="grid grid-cols-1 gap-1.5">
                    {starters.map((q) => (
                      <button
                        key={q}
                        type="button"
                        disabled={isLoading}
                        onClick={() => void handleQuickPrompt(q)}
                        className="flex items-center justify-between gap-2 rounded-xl border border-ink/[0.09] bg-panel px-3 py-2 text-left text-[11.5px] text-ink transition-colors hover:border-accent/50 hover:bg-raised hover:text-ink disabled:opacity-50"
                      >
                        <span className="truncate">{q}</span>
                        <ArrowUpRight className="h-3 w-3 shrink-0 text-muted" />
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
                    if (
                      typeof window !== "undefined" &&
                      window.innerWidth < 640
                    ) {
                      setOpen(false);
                    }
                  }}
                />
              ))
            )}

            {/* Inline Topics Drawer when toggled mid-conversation */}
            {messages.length > 0 && showTopics && (
              <div className="rounded-xl border border-ink/[0.1] bg-panel p-2.5 space-y-1.5">
                <div className="text-[11px] font-medium uppercase tracking-wider text-muted">
                  Suggested topics
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {starters.map((q) => (
                    <button
                      key={q}
                      type="button"
                      disabled={isLoading}
                      onClick={() => void handleQuickPrompt(q)}
                      className="rounded-lg border border-ink/[0.09] bg-canvas px-2 py-1 text-left text-xs text-ink transition-colors hover:border-accent/50 hover:text-ink"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {!isLoading && latest && (
              <div className="flex flex-wrap gap-2 text-xs">
                {latest.fallback && (
                  <span role="status" className="w-full text-muted">
                    {hi
                      ? "मॉडल अनुपलब्ध। सत्यापित स्रोतों से उत्तर।"
                      : "Provider unavailable · verified engine used"}
                  </span>
                )}
                {latest.suggestions?.map((q) => (
                  <button
                    type="button"
                    key={q}
                    className="rounded-lg border border-ink/15 px-2 py-2 text-soft hover:text-accent"
                    onClick={() => void sendMessage(q)}
                  >
                    {q}
                  </button>
                ))}
                {mapTools && (
                  <button
                    type="button"
                    className="p-2 text-accent"
                    onClick={() => {
                      mapTools.showReport();
                      setOpen(false);
                    }}
                  >
                    {hi ? "रिपोर्ट खोलें" : "Open selection report"}
                  </button>
                )}
                <button
                  type="button"
                  className="p-2 text-soft hover:text-accent"
                  onClick={retry}
                >
                  {latest.errorCode || latest.role === "user"
                    ? hi
                      ? "दोबारा प्रयास"
                      : "Retry"
                    : hi
                      ? "फिर से उत्तर दें"
                      : "Regenerate"}
                </button>
              </div>
            )}
            {isLoading && streaming && (
              <div
                aria-live="off"
                className="whitespace-pre-wrap break-words text-sm"
              >
                {streaming}
              </div>
            )}
            {/* Typing / Loading State */}
            {isLoading && (
              <div
                className="flex justify-start"
                data-testid="ask-dhara-loading"
              >
                <div className="inline-flex items-center gap-2 rounded-xl rounded-bl-sm border border-ink/[0.08] bg-panel px-3.5 py-2.5 text-xs text-soft">
                  <span className="flex gap-1">
                    <span className="h-1.5 w-1.5 animate-bounce rounded-lg bg-accent [animation-delay:-0.25s]" />
                    <span className="h-1.5 w-1.5 animate-bounce rounded-lg bg-accent [animation-delay:-0.1s]" />
                    <span className="h-1.5 w-1.5 animate-bounce rounded-lg bg-accent" />
                  </span>
                  <span role="status">
                    {hi ? "स्रोत जाँच रहे हैं…" : "Checking verified records..."}
                  </span>
                </div>
              </div>
            )}
          </div>

          {/* Input Composer + Live Contextual Selected-Area Chip */}
          <form
            onSubmit={handleSubmit}
            className="border-t border-ink/[0.08] bg-canvas p-2.5 sm:p-3"
          >
            {isLoading && (
              <button
                type="button"
                className="mb-1 rounded p-2 text-xs text-accent"
                onClick={stop}
              >
                {hi ? "रोकें" : "Stop generating"}
              </button>
            )}
            {messages.length > 0 && pageContext.selectedArea && (
              <div className="mb-2 flex items-center gap-1.5 overflow-x-auto pb-0.5">
                <button
                  type="button"
                  disabled={isLoading}
                  onClick={() =>
                    void handleQuickPrompt("Explain this selected area")
                  }
                  className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-accent/35 bg-accent/10 px-2.5 py-1 text-xs font-medium text-accent transition-colors hover:bg-accent/20"
                >
                  <MapPin className="h-3 w-3" />
                  <span className="max-w-[260px] truncate">
                    Explain selected: {pageContext.selectedArea.name}
                  </span>
                </button>
              </div>
            )}

            <div className="flex items-center gap-2 rounded-xl border border-ink/[0.11] bg-panel px-3 py-1.5 focus-within:border-accent/70">
              <input
                ref={inputRef}
                type="text"
                value={draft}
                onChange={(e) => setDraft(e.target.value.slice(0, maxChars))}
                onKeyDown={handleInputKeyDown}
                maxLength={maxChars}
                placeholder={
                  hi
                    ? "जगह या माप के बारे में पूछें…"
                    : "Ask about a place or a measurement…"
                }
                aria-label="Ask Dhara question input"
                data-testid="ask-dhara-input"
                className="min-w-0 flex-1 bg-transparent py-1 text-[12.5px] text-ink placeholder:text-muted focus:outline-none"
              />
              <button
                type="submit"
                disabled={isLoading || draft.trim().length === 0}
                aria-label="Send question"
                data-testid="ask-dhara-send"
                className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent text-canvas transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:bg-ink/[0.08] disabled:text-muted"
              >
                <Send className="h-3.5 w-3.5" />
              </button>
            </div>
            <div className="mt-1.5 flex items-center justify-between px-0.5 text-[11px] text-muted">
              <span>
                {hi
                  ? "प्रकाशित माप और परियोजना स्रोत"
                  : "Published observations and project records"}
              </span>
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
          aria-label="Open Ask Dhara research assistant"
          aria-expanded={false}
          data-testid="ask-dhara-trigger"
          className="pointer-events-auto group flex items-center gap-2 rounded-lg border border-ink/[0.16] bg-canvas/95 px-3.5 py-2 text-xs font-semibold text-ink shadow-[0_12px_32px_rgba(0,0,0,0.55)] backdrop-blur-md transition-all hover:-translate-y-0.5 hover:border-accent/65 hover:bg-panel focus:outline-none focus:ring-2 focus:ring-accent/50 sm:px-4 sm:py-2.5"
        >
          <span className="relative flex h-6 w-6 items-center justify-center rounded-lg bg-accent/15 text-accent">
            <MessageSquareText className="h-3.5 w-3.5" />
            <span className="absolute -right-0.5 -top-0.5 h-2 w-2 rounded-lg bg-accent ring-2 ring-canvas" />
          </span>
          <span className="tracking-tight">Ask Dhara</span>
        </button>
      )}
    </div>
  );
}
