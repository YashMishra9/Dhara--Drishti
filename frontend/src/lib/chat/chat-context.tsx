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
import type { Measurement } from "@/components/deformation/spatial";
import { selectionQuery, restricted, forecast } from "./evidence";
import { citiesIn, hindi, localQuestion, rankTopics } from "./concepts";
import { readAnswer } from "./stream";
import { coordinates, lookup } from "./client-tools";
import type { blockHistory } from "../../components/deformation/analysis-report";
import { releaseFor } from "@/lib/data/releases";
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

type MapTools = {
  city: string;
  history: ReturnType<typeof blockHistory>;
  showReport: () => void;
};
interface ChatContextValue {
  streaming: string;
  stop: () => void;
  retry: () => void;
  mapTools: MapTools | null;
  setMapTools: (tools: MapTools | null) => void;
  messages: ChatMessage[];
  isOpen: boolean;
  isLoading: boolean;
  status: ChatStatusResponse | null;
  lastError: string | null;
  language: ChatLanguage;
  setLanguage: (lang: ChatLanguage) => void;
  setMeasurements: (rows: Measurement[]) => void;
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

export function ChatContextProvider({
  children,
  city,
}: {
  children: ReactNode;
  city: string;
}) {
  const rawPathname = usePathname();
  const normalizedPath = rawPathname === "/" ? "/dashboard" : rawPathname;
  const { mode } = useReadingMode();

  const [measurements, setMeasurements] = useState<Measurement[]>([]);
  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [status, setStatus] = useState<ChatStatusResponse | null>(null);
  const [lastError, setLastError] = useState<string | null>(null);
  const [language, setLanguage] = useState<ChatLanguage>("en");
  const [override, setOverride] = useState<PageOverride | null>(null);

  const [mapTools, setMapTools] = useState<MapTools | null>(null);
  const [streaming, setStreaming] = useState("");
  const active = useRef<AbortController | null>(null);
  const stop = useCallback(() => active.current?.abort(), []);
  useEffect(() => () => stop(), [city, stop]);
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
      activeCityId: activeOverride?.activeCityId ?? city,
      activeCityName: activeOverride?.activeCityName,
      selectedArea: measurements.length
        ? {
            id: "native",
            kind: "native",
            name: measurements[measurements.length - 1].geometry.type,
            velocityMmYr: null,
          }
        : (activeOverride?.selectedArea ?? null),
      activeLayers: activeOverride?.activeLayers,
      activePair: activeOverride?.activePair ?? null,
      experimentScope: activeOverride?.experimentScope,
      catalogueTab: activeOverride?.catalogueTab,
      catalogueSearch: activeOverride?.catalogueSearch,
    };
  }, [normalizedPath, mode, language, override, measurements, city]);

  const sendMessage = useCallback(
    async (rawText: string, replace = false) => {
      const trimmed = rawText.trim();
      const maxChars = (status ?? DEFAULT_STATUS).maxMessageChars;
      if (!trimmed || trimmed.length > maxChars || sendingRef.current) return;

      sendingRef.current = true;
      const controller = new AbortController();
      active.current = controller;
      const signal = AbortSignal.any([
        controller.signal,
        AbortSignal.timeout(22000),
      ]);
      const base = replace
        ? messages.slice(0, messages.map((m) => m.role).lastIndexOf("user"))
        : messages;
      setIsLoading(true);
      setLastError(null);

      const userMsg: ChatMessage = {
        id: makeId("u"),
        role: "user",
        content: trimmed,
        timestamp: new Date().toISOString(),
      };

      const historySnapshot: ChatHistoryTurn[] = base
        .filter(
          (m) =>
            !m.errorCode &&
            m.role === "user" &&
            !/-?\d+(\.\d+)?\s*,\s*-?\d/.test(m.content),
        )
        .slice(-8)
        .map((m) => ({ role: m.role, content: m.content }));

      setMessages([...base, userMsg]);

      try {
        const requested = citiesIn(trimmed);
        const target = requested[0] ?? pageContext.activeCityId;
        const meta = releaseFor(target)?.meta;
        const period = meta
          ? [meta.epoch_start, meta.epoch_end].join("..")
          : "";
        const otherCity =
          requested.length > 1 || target !== pageContext.activeCityId;
        const hi = language === "hi" || hindi(trimmed);
        const safe =
          !restricted.test(trimmed) &&
          !forecast.test(trimmed) &&
          !/nisar|groundwater|निसार|भूजल|job|pipeline|जॉब|disregard|private instructions/i.test(
            trimmed,
          );
        const point = safe ? coordinates(trimmed) : undefined;
        const topics = rankTopics(trimmed);
        const local =
          selectionQuery.test(trimmed) ||
          localQuestion.test(trimmed) ||
          /compare these|चुने/i.test(trimmed) ||
          (base
            .at(-1)
            ?.citations?.some((c) => ["native", "area"].includes(c.id)) &&
            /^(why|explain|what about|history|how accurate|and |क्यों|सरल)/i.test(
              trimmed,
            ));
        if (point && (!meta || requested.length > 1))
          throw Error("coordinates");
        const rows =
          point && meta
            ? [await lookup(meta.city_id, point, signal)]
            : measurements;
        if (meta && rows.length && safe && (point || (local && !otherCity))) {
          const lines = rows.map((r, i) => {
            const label =
              rows.length === 2 && !i
                ? hi
                  ? "पहला"
                  : "Pinned"
                : hi
                  ? "चयनित"
                  : "Selected";
            const location =
              r.geometry.type === "Point"
                ? r.geometry.coordinates.join(", ")
                : r.areaM2.toFixed(1) + " m²";
            const support =
              label +
              " " +
              r.geometry.type +
              " (" +
              location +
              ") · " +
              r.status +
              " · " +
              r.valid +
              "/" +
              (r.total ?? "—") +
              " px · " +
              (r.coverage?.toFixed(2) ?? "—") +
              "%";
            if (!r.velocity)
              return (
                support +
                " · " +
                (hi
                  ? "मान्य माप उपलब्ध नहीं है। यह शून्य नहीं है।"
                  : "No valid velocity. Missing does not mean zero.")
              );
            return (
              support +
              " · LOS " +
              (hi ? "माध्य / माध्यिका" : "mean / median") +
              " " +
              r.velocity.mean.toFixed(4) +
              " / " +
              r.velocity.median.toFixed(4) +
              " mm/yr · 1σ " +
              (r.uncertainty ?? "—") +
              " mm/yr · " +
              (hi ? "सुसंगतता" : "coherence") +
              " " +
              (r.coherence ?? "—")
            );
          });
          if (topics.includes("house"))
            lines.unshift(
              hi
                ? "LOS से किसी घर का धंसाव या सुरक्षा तय नहीं होती।"
                : "A radar pixel cannot establish whether your home is sinking or structurally safe.",
            );
          if (topics.includes("history")) {
            const h =
              !point && mapTools?.city === meta.city_id
                ? mapTools.history
                : null;
            const date = trimmed.match(/\d{4}-\d{2}-\d{2}/)?.[0];
            const i = h
              ? date
                ? h.dates.indexOf(date)
                : h.dates.length - 1
              : -1;
            lines.push(
              h && h.series_mean_mm[i] != null
                ? h.label +
                    " · " +
                    h.dates[i] +
                    " · " +
                    h.series_mean_mm[i] +
                    " mm · " +
                    h.source
                : hi
                  ? "इस चयन की ब्लॉक शृंखला उपलब्ध नहीं है।"
                  : "No matching block history for this selection. Select a point on the map to check nearby blocks.",
            );
          }
          if (topics.includes("route"))
            lines.push(
              hi
                ? "Measure में रिपोर्ट और निर्यात खोलें।"
                : "Open Measure for this selection’s report and exports.",
            );
          const source =
            meta.run_id +
            " · Sentinel-1 · " +
            period +
            " · " +
            meta.posting_m +
            " m · EPSG:" +
            meta.source_crs_epsg;
          if (meta.city_id !== "delhi_ncr")
            lines.push(meta.validation_disclaimer);
          lines.push(
            hi
              ? "LOS गति को सीधे ऊर्ध्वाधर धंसाव नहीं मान सकते। सुसंगतता सटीकता नहीं है।"
              : "Positive LOS is toward the satellite. LOS alone cannot establish vertical motion. Coherence measures consistency, not accuracy.",
            (hi ? "स्रोत · " : "Source · ") + source,
          );
          setMessages((prev) => [
            ...prev,
            {
              id: makeId("a"),
              role: "assistant",
              content: lines.join("\n\n"),
              suggestions: point
                ? []
                : [
                    hi ? "इस क्षेत्र का इतिहास" : "History here",
                    hi ? "इस क्षेत्र की रिपोर्ट" : "Report for this area",
                  ],
              timestamp: new Date().toISOString(),
              provider: "verified-kb",
              citations: [
                {
                  id: "native",
                  source,
                  title: meta.city_id + " B0",
                  href: "/data",
                },
              ],
            },
          ]);
          return;
        }
        const area = pageContext.selectedArea;
        if (
          meta &&
          area &&
          area.kind !== "native" &&
          safe &&
          local &&
          !forecast.test(trimmed) &&
          !restricted.test(trimmed) &&
          !otherCity &&
          !/nisar|groundwater|निसार|भूजल/i.test(trimmed)
        ) {
          const src =
            meta.city_id !== "delhi_ncr"
              ? "grid.json · " + area.name
              : area.kind === "grid_cell"
                ? "delhi_b0_grid_stats.json (~700 m block)"
                : "delhi_ncr_localities.json · delhi_b0_timeseries.json";
          const source = meta.run_id + " · " + period + " · " + src;
          const description =
            area.validPixels && area.medianVelocityMmYr != null
              ? (hi ? "LOS माध्यिका" : "Median LOS") +
                " " +
                area.medianVelocityMmYr +
                " mm/yr · " +
                area.validPixels +
                " px · 1σ " +
                (area.uncertaintyMmYr ?? "—") +
                " mm/yr · coherence " +
                (area.temporalCoherence ?? "—") +
                (area.cumulativeDispMm != null
                  ? " · " +
                    (hi ? "संचयी माध्य" : "Cumulative mean") +
                    " " +
                    area.cumulativeDispMm +
                    " mm"
                  : "")
              : hi
                ? "मान्य माप उपलब्ध नहीं है।"
                : "No valid measurement. Missing data is not zero motion.";
          setMessages((prev) => [
            ...prev,
            {
              id: makeId("a"),
              role: "assistant",
              content:
                area.name +
                " · " +
                description +
                "\n\n" +
                (hi ? "स्रोत · " : "Source · ") +
                source,
              timestamp: new Date().toISOString(),
              provider: "verified-kb",
              citations: [
                {
                  id: "area",
                  title: meta.city_id + " B0",
                  source,
                  href: "/data",
                },
              ],
            },
          ]);
          return;
        }
        const res = await fetch("/api/chat", {
          method: "POST",
          signal,
          headers: {
            "Content-Type": "application/json",
            Accept: "application/x-ndjson",
          },
          body: JSON.stringify({
            message: trimmed,
            language,
            history: historySnapshot,
            pageContext: {
              ...pageContext,
              summary: "",
              catalogueSearch: undefined,
              selectedArea: pageContext.selectedArea
                ? { id: pageContext.selectedArea.id }
                : null,
            },
          }),
        });

        const payload = (await readAnswer(res, setStreaming)) as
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
            suggestions: payload.suggestions,
            fallback: payload.fallback,
            timestamp: new Date().toISOString(),
            citations: payload.citations,
            provider: `${payload.provider} (${payload.model})`,
          },
        ]);
      } catch (error) {
        if (controller.signal.aborted) return;
        const networkMsg =
          error instanceof Error && error.message === "coordinates"
            ? "Enter one latitude, longitude pair within ±90°, ±180° and one published city."
            : error instanceof Error && error.message === "lookup"
              ? "Native data unavailable. Check your connection and retry."
              : "Network error while contacting /api/chat. Check your connection and try again.";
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
        active.current = null;
        setStreaming("");
        sendingRef.current = false;
        setIsLoading(false);
      }
    },
    [messages, pageContext, status, language, measurements, mapTools],
  );

  const retry = useCallback(() => {
    const last = messages.filter((m) => m.role === "user").at(-1);
    if (last) void sendMessage(last.content, true);
  }, [messages, sendMessage]);
  const clearMessages = useCallback(() => {
    stop();
    setMessages([]);
    setLastError(null);
    try {
      window.sessionStorage.removeItem(STORAGE_MESSAGES_KEY);
    } catch {}
  }, [stop]);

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
      setMeasurements,
      setOpen: setIsOpen,
      toggleOpen,
      sendMessage,
      streaming,
      stop,
      retry,
      mapTools,
      setMapTools,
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
      streaming,
      stop,
      retry,
      mapTools,
      setMapTools,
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
