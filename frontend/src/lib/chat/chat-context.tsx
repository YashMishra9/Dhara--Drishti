"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { usePathname } from "next/navigation";
import { useReadingMode } from "@/lib/mode-context";
import type {
  ChatApiResponse,
  ChatHistoryTurn,
  ChatLanguage,
  ChatMessage,
  ChatPageContext,
  ChatStatusResponse,
} from "./types";

const ROUTE_TITLES: Record<string, { title: string; summary: string }> = {
  "/dashboard": {
    title: "Overview",
    summary:
      "Delhi NCR 61-epoch B0 baseline mission overview, 8-stage pipeline status, and verified milestone ledger.",
  },
  "/interferometry": {
    title: "Interferometry",
    summary:
      "Sentinel-1 Path 27 interferogram (2021-01-03 vs 2021-01-15), 230-pair SBAS network, 236 alignment QC points, and 1-pair unwrapper benchmarks.",
  },
  "/deformation": {
    title: "Ground Movement",
    summary:
      "Interactive MapLibre GIS workspace displaying verified 61-epoch Delhi NCR B0 LOS velocity, 1-sigma uncertainty, quality mask, and 49 hotspot outlines.",
  },
  "/experiments": {
    title: "Experiments",
    summary:
      "Baseline B0, all 7 failed D3 quality-gate optimisation sweeps, and 4-point stack scaling analysis.",
  },
  "/processing": {
    title: "Processing Centre",
    summary:
      "CPU-first MOD-07 run preflight validator, reproducible CLI provenance, and token-guarded job console.",
  },
  "/data": {
    title: "Data Catalogue",
    summary:
      "Downloadable Delhi NCR PDF brief, CSV exports, reproducible YAML configs, GeoTIFF release assets, 61-epoch scene inventory, and static catalog API.",
  },
  "/about": {
    title: "Project Info",
    summary:
      "Dhara-Drishti research objective, D3 CPU-first architecture, team workstreams (WS-A to WS-D), scientific caveats, and staged roadmap.",
  },
};

const STORAGE_MESSAGES_KEY = "dhara_ask_messages_v1";

interface PageOverride {
  pathname: string;
  partial: Partial<Omit<ChatPageContext, "pathname" | "mode">>;
}

interface ChatContextValue {
  messages: ChatMessage[];
  isOpen: boolean;
  isLoading: boolean;
  status: ChatStatusResponse | null;
  lastError: string | null;
  language: ChatLanguage;
  setLanguage: (lang: ChatLanguage) => void;
  pageContext: ChatPageContext;
  setOpen: (open: boolean) => void;
  toggleOpen: () => void;
  sendMessage: (text: string) => Promise<void>;
  clearMessages: () => void;
  publishPageContext: (
    pathname: string,
    partial: Partial<Omit<ChatPageContext, "pathname" | "mode">>,
  ) => void;
}

const DEFAULT_STATUS: ChatStatusResponse = {
  configured: true,
  mode: "grounded-kb",
  provider: "verified-kb",
  maxMessageChars: 600,
  rateLimitPerMinute: 20,
};

const ChatContext = createContext<ChatContextValue | null>(null);

function makeId(prefix: string): string {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
}

export function ChatContextProvider({ children }: { children: ReactNode }) {
  const rawPathname = usePathname();
  const normalizedPath = rawPathname === "/" ? "/dashboard" : rawPathname;
  const { mode } = useReadingMode();

  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [status, setStatus] = useState<ChatStatusResponse | null>(null);
  const [lastError, setLastError] = useState<string | null>(null);
  const [language, setLanguage] = useState<ChatLanguage>("en");
  const [override, setOverride] = useState<PageOverride | null>(null);

  const sendingRef = useRef(false);

  // Restore session messages if user refreshes or opens another tab in the same browser session.
  useEffect(() => {
    try {
      const saved = window.sessionStorage.getItem(STORAGE_MESSAGES_KEY);
      if (saved) {
        const parsed = JSON.parse(saved) as ChatMessage[];
        if (Array.isArray(parsed)) {
          setMessages(parsed.slice(-24));
        }
      }
    } catch {
      // Ignore sessionStorage restrictions.
    }
  }, []);

  useEffect(() => {
    try {
      window.sessionStorage.setItem(
        STORAGE_MESSAGES_KEY,
        JSON.stringify(messages.slice(-24)),
      );
    } catch {
      // Ignore sessionStorage quota issues.
    }
  }, [messages]);

  // Check server configuration status (no secrets exposed).
  useEffect(() => {
    let active = true;
    fetch("/api/chat", { method: "GET", cache: "no-store" })
      .then((res) =>
        res.ok ? (res.json() as Promise<ChatStatusResponse>) : null,
      )
      .then((data) => {
        if (active && data) setStatus(data);
      })
      .catch(() => {
        if (active) setStatus(null);
      });
    return () => {
      active = false;
    };
  }, []);

  const publishPageContext = useCallback(
    (
      pathname: string,
      partial: Partial<Omit<ChatPageContext, "pathname" | "mode">>,
    ) => {
      setOverride((prev) => {
        const next: PageOverride = { pathname, partial };
        if (
          prev &&
          prev.pathname === next.pathname &&
          JSON.stringify(prev.partial) === JSON.stringify(next.partial)
        ) {
          return prev;
        }
        return next;
      });
    },
    [],
  );

  const pageContext = useMemo<ChatPageContext>(() => {
    const defaults = ROUTE_TITLES[normalizedPath] ?? {
      title: "Dhara-Drishti",
      summary: "Satellite-powered land deformation monitoring workspace.",
    };
    const activeOverride =
      override && override.pathname === normalizedPath
        ? override.partial
        : undefined;

    return {
      pathname: normalizedPath,
      pageTitle: activeOverride?.pageTitle ?? defaults.title,
      mode,
      language,
      summary: activeOverride?.summary ?? defaults.summary,
      activeCityId: activeOverride?.activeCityId,
      activeCityName: activeOverride?.activeCityName,
      selectedArea: activeOverride?.selectedArea ?? null,
      activeLayers: activeOverride?.activeLayers,
      activePair: activeOverride?.activePair ?? null,
      experimentScope: activeOverride?.experimentScope,
      catalogueTab: activeOverride?.catalogueTab,
      catalogueSearch: activeOverride?.catalogueSearch,
    };
  }, [normalizedPath, mode, language, override]);

  const sendMessage = useCallback(
    async (rawText: string) => {
      const trimmed = rawText.trim();
      const maxChars = (status ?? DEFAULT_STATUS).maxMessageChars;
      if (!trimmed || trimmed.length > maxChars || sendingRef.current) return;

      sendingRef.current = true;
      setIsLoading(true);
      setLastError(null);

      const userMsg: ChatMessage = {
        id: makeId("u"),
        role: "user",
        content: trimmed,
        timestamp: new Date().toISOString(),
      };

      const historySnapshot: ChatHistoryTurn[] = messages
        .filter((m) => !m.errorCode)
        .slice(-8)
        .map((m) => ({ role: m.role, content: m.content }));

      setMessages((prev) => [...prev, userMsg]);

      try {
        const res = await fetch("/api/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            message: trimmed,
            language,
            history: historySnapshot,
            pageContext,
          }),
        });

        const payload = (await res.json().catch(() => null)) as
          ChatApiResponse | { code?: string; error?: string } | null;

        if (!res.ok || !payload || !("reply" in payload)) {
          const errCode =
            (payload && "code" in payload && payload.code) ||
            `HTTP_${res.status}`;
          const errMessage =
            (payload && "error" in payload && payload.error) ||
            "Ask Dhara could not complete this request right now.";

          setLastError(errMessage);
          setMessages((prev) => [
            ...prev,
            {
              id: makeId("err"),
              role: "assistant",
              content: errMessage,
              timestamp: new Date().toISOString(),
              errorCode: errCode,
            },
          ]);
          return;
        }

        setMessages((prev) => [
          ...prev,
          {
            id: makeId("a"),
            role: "assistant",
            content: payload.reply,
            timestamp: new Date().toISOString(),
            citations: payload.citations,
            provider: `${payload.provider} (${payload.model})`,
          },
        ]);
      } catch {
        const networkMsg =
          "Network error while contacting /api/chat. Check your connection and try again.";
        setLastError(networkMsg);
        setMessages((prev) => [
          ...prev,
          {
            id: makeId("err"),
            role: "assistant",
            content: networkMsg,
            timestamp: new Date().toISOString(),
            errorCode: "NETWORK_ERROR",
          },
        ]);
      } finally {
        sendingRef.current = false;
        setIsLoading(false);
      }
    },
    [messages, pageContext, status, language],
  );

  const clearMessages = useCallback(() => {
    setMessages([]);
    setLastError(null);
    try {
      window.sessionStorage.removeItem(STORAGE_MESSAGES_KEY);
    } catch {}
  }, []);

  const toggleOpen = useCallback(() => setIsOpen((v) => !v), []);

  const value = useMemo<ChatContextValue>(
    () => ({
      messages,
      isOpen,
      isLoading,
      status,
      lastError,
      language,
      setLanguage,
      pageContext,
      setOpen: setIsOpen,
      toggleOpen,
      sendMessage,
      clearMessages,
      publishPageContext,
    }),
    [
      messages,
      isOpen,
      isLoading,
      status,
      lastError,
      language,
      pageContext,
      toggleOpen,
      sendMessage,
      clearMessages,
      publishPageContext,
    ],
  );

  return <ChatContext.Provider value={value}>{children}</ChatContext.Provider>;
}

export function useChatContext() {
  const ctx = useContext(ChatContext);
  if (!ctx) {
    throw new Error("useChatContext must be used inside ChatContextProvider");
  }
  return ctx;
}

/**
 * Lets each route publish verified live view state (selected area, active pair, filter, tab)
 * into Ask Dhara without triggering infinite render loops.
 */
export function usePublishPageContext(
  pathname: string,
  partial: Partial<Omit<ChatPageContext, "pathname" | "mode">>,
) {
  const { publishPageContext } = useChatContext();
  const serialized = JSON.stringify(partial);

  useEffect(() => {
    publishPageContext(
      pathname,
      JSON.parse(serialized) as Partial<
        Omit<ChatPageContext, "pathname" | "mode">
      >,
    );
  }, [pathname, serialized, publishPageContext]);
}
