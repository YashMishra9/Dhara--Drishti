import { NextResponse, type NextRequest } from "next/server";
import { converse } from "../../../lib/chat/conversation";
import { composition, composeTool } from "../../../lib/chat/composition";
import { hindi } from "../../../lib/chat/concepts";
import network from "../../../data/verified/ph04_pair_network.json";
import localities from "../../../../public/data/delhi_ncr_localities.json";
import type {
  ChatHistoryTurn,
  ChatPageContext,
  ChatRequestBody,
  ChatStatusResponse,
} from "../../../lib/chat/types";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const MAX_MESSAGE_CHARS = 600;
const MAX_HISTORY_TURNS = 8;
const MAX_HISTORY_ITEM_CHARS = 1200;
const MAX_CONTEXT_JSON_CHARS = 1800;
const RATE_LIMIT_MAX_REQUESTS = 20;
const RATE_LIMIT_WINDOW_MS = 60_000;
const LLM_TIMEOUT_MS = 6000;

// In-memory sliding window map per server instance. Keeps protection dependency-free on Edge/Node.
const ipWindowMap = new Map<string, number[]>();

type LlmProvider = "gemini" | "openai";

interface ResolvedProvider {
  provider: LlmProvider;
  apiKey: string;
  model: string;
}

function resolveProviderConfig(): ResolvedProvider | null {
  const pinned = process.env.DHARA_LLM_PROVIDER?.trim().toLowerCase();
  const geminiKey = process.env.GEMINI_API_KEY?.trim();
  const openaiKey = process.env.OPENAI_API_KEY?.trim();
  const geminiModel =
    process.env.DHARA_GEMINI_MODEL?.trim() || "gemini-2.5-flash";
  const openaiModel = process.env.DHARA_OPENAI_MODEL?.trim() || "gpt-4o-mini";

  if (pinned === "openai") {
    return openaiKey
      ? { provider: "openai", apiKey: openaiKey, model: openaiModel }
      : null;
  }
  if (pinned === "gemini") {
    return geminiKey
      ? { provider: "gemini", apiKey: geminiKey, model: geminiModel }
      : null;
  }
  if (geminiKey) {
    return { provider: "gemini", apiKey: geminiKey, model: geminiModel };
  }
  if (openaiKey) {
    return { provider: "openai", apiKey: openaiKey, model: openaiModel };
  }
  return null;
}

function getClientIp(req: NextRequest): string {
  const forwarded = process.env.VERCEL
    ? req.headers.get("x-forwarded-for")
    : null;
  if (forwarded) {
    const first = forwarded.split(",")[0]?.trim();
    if (first && first.length <= 64) return first;
  }
  return "local";
}

function checkRateLimit(clientKey: string): {
  allowed: boolean;
  retryAfterSec: number;
} {
  const now = Date.now();
  const cutoff = now - RATE_LIMIT_WINDOW_MS;
  const recent = (ipWindowMap.get(clientKey) ?? []).filter((ts) => ts > cutoff);

  if (recent.length >= RATE_LIMIT_MAX_REQUESTS) {
    const oldest = recent[0] ?? now;
    const retryAfterSec = Math.max(
      1,
      Math.ceil((oldest + RATE_LIMIT_WINDOW_MS - now) / 1000),
    );
    ipWindowMap.set(clientKey, recent);
    return { allowed: false, retryAfterSec };
  }

  if (!ipWindowMap.has(clientKey) && ipWindowMap.size >= 4096) {
    for (const [key, stamps] of ipWindowMap.entries()) {
      const alive = stamps.filter((ts) => ts > cutoff);
      if (alive.length === 0) ipWindowMap.delete(key);
      else ipWindowMap.set(key, alive);
    }
    if (ipWindowMap.size >= 4096) return { allowed: false, retryAfterSec: 60 };
  }
  recent.push(now);
  ipWindowMap.set(clientKey, recent);

  return { allowed: true, retryAfterSec: 0 };
}

function stripControlChars(input: string): string {
  return input.replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/g, " ");
}

function sanitizeHistory(raw: unknown): ChatHistoryTurn[] {
  if (!Array.isArray(raw)) return [];
  const clean: ChatHistoryTurn[] = [];
  for (const item of raw.slice(-MAX_HISTORY_TURNS)) {
    if (!item || typeof item !== "object") continue;
    const role = (item as { role?: unknown }).role;
    const content = (item as { content?: unknown }).content;
    if (
      (role !== "user" && role !== "assistant") ||
      typeof content !== "string"
    )
      continue;
    const text = stripControlChars(content)
      .trim()
      .slice(0, MAX_HISTORY_ITEM_CHARS);
    if (text) clean.push({ role, content: text });
  }
  return clean;
}

function sanitizePageContext(raw: unknown): ChatPageContext | undefined {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return undefined;
  const serialized = JSON.stringify(raw);
  if (serialized.length > MAX_CONTEXT_JSON_CHARS * 2) return undefined;

  const obj = raw as Record<string, unknown>;
  const pathname =
    typeof obj.pathname === "string"
      ? stripControlChars(obj.pathname).slice(0, 80)
      : "/";
  const pageTitle =
    pathname === "/deformation" ? "Ground Movement Map" : "Dhara-Drishti";
  const mode = obj.mode === "advanced" ? "advanced" : "basic";
  const summary = "";

  const ctx: ChatPageContext = {
    pathname,
    pageTitle,
    mode,
    language: obj.language === "hi" ? "hi" : "en",
    summary,
  };

  if (typeof obj.activeCityId === "string")
    ctx.activeCityId = stripControlChars(obj.activeCityId).slice(0, 40);
  if (typeof obj.activeCityName === "string")
    ctx.activeCityName = stripControlChars(obj.activeCityName).slice(0, 80);
  if (typeof obj.experimentScope === "string")
    ctx.experimentScope = stripControlChars(obj.experimentScope).slice(0, 80);
  if (typeof obj.catalogueTab === "string")
    ctx.catalogueTab = stripControlChars(obj.catalogueTab).slice(0, 40);
  if (typeof obj.catalogueSearch === "string")
    ctx.catalogueSearch = stripControlChars(obj.catalogueSearch).slice(0, 80);
  if (Array.isArray(obj.activeLayers)) {
    ctx.activeLayers = obj.activeLayers
      .filter((x): x is string => typeof x === "string")
      .slice(0, 12)
      .map((x) => stripControlChars(x).slice(0, 40));
  }

  if (
    obj.selectedArea &&
    typeof obj.selectedArea === "object" &&
    !Array.isArray(obj.selectedArea)
  ) {
    const a = obj.selectedArea as Record<string, unknown>;
    // Never treat measurements submitted by a client as archived observations.
    const loc = localities.find((row) => row.id === a.id);
    if (loc && ctx.activeCityId === "delhi_ncr") {
      ctx.selectedArea = {
        id: loc.id,
        name: loc.name,
        kind: loc.kind,
        velocityMmYr: null,
        validPixels: loc.valid_px,
        medianVelocityMmYr: loc.median_vel_mmyr,
        uncertaintyMmYr: loc.median_std_mmyr,
      };
    }
  }

  if (
    pathname === "/interferometry" &&
    obj.activePair &&
    typeof obj.activePair === "object"
  ) {
    const input = obj.activePair as Record<string, unknown>;
    const pair = network.pairs.find((p) => p.pair_id === input.pairId);
    if (pair)
      ctx.activePair = {
        pairId: pair.pair_id,
        temporalDays: pair.temporal_baseline_days,
        perpBaselineM: pair.perp_baseline_m,
        activeLayer:
          input.activeLayer === "coherence" || input.activeLayer === "unwrapped"
            ? input.activeLayer
            : "wrapped",
        compareMode: input.compareMode === true,
      };
  }
  return ctx;
}

async function callGemini(
  apiKey: string,
  model: string,
  systemPrompt: string,
  history: ChatHistoryTurn[],
  userMessage: string,
  signal: AbortSignal,
): Promise<string> {
  const endpoint = `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(
    model,
  )}:generateContent`;

  const contents = [
    ...history.map((h) => ({
      role: h.role === "assistant" ? "model" : "user",
      parts: [{ text: h.content }],
    })),
    { role: "user", parts: [{ text: userMessage }] },
  ];

  const response = await fetch(endpoint, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "x-goog-api-key": apiKey,
    },
    body: JSON.stringify({
      systemInstruction: { parts: [{ text: systemPrompt }] },
      contents,
      tools: [{ functionDeclarations: [composeTool] }],
      toolConfig: {
        functionCallingConfig: {
          mode: "ANY",
          allowedFunctionNames: ["compose"],
        },
      },
      generationConfig: {
        temperature: 0.2,
        maxOutputTokens: 700,
      },
    }),
    signal,
  });

  if (!response.ok) {
    throw new Error(`GEMINI_HTTP_${response.status}`);
  }

  const data = (await response.json()) as {
    candidates?: Array<{
      content?: {
        parts?: Array<{
          text?: string;
          functionCall?: { name: string; args: unknown };
        }>;
      };
    }>;
  };
  const fn = data.candidates?.[0]?.content?.parts?.find(
    (p) => p.functionCall,
  )?.functionCall;
  if (fn?.name === "compose") return JSON.stringify(fn.args);
  const reply = data.candidates?.[0]?.content?.parts
    ?.map((p) => p.text ?? "")
    .join("")
    .trim();

  if (!reply) {
    throw new Error("GEMINI_EMPTY_RESPONSE");
  }
  return reply;
}

async function callOpenAI(
  apiKey: string,
  model: string,
  systemPrompt: string,
  history: ChatHistoryTurn[],
  userMessage: string,
  signal: AbortSignal,
): Promise<string> {
  const response = await fetch("https://api.openai.com/v1/chat/completions", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${apiKey}`,
    },
    body: JSON.stringify({
      model,
      temperature: 0.2,
      max_tokens: 700,
      tools: [{ type: "function", function: composeTool }],
      tool_choice: { type: "function", function: { name: "compose" } },
      messages: [
        { role: "system", content: systemPrompt },
        ...history.map((h) => ({ role: h.role, content: h.content })),
        { role: "user", content: userMessage },
      ],
    }),
    signal,
  });

  if (!response.ok) {
    throw new Error(`OPENAI_HTTP_${response.status}`);
  }

  const data = (await response.json()) as {
    choices?: Array<{
      message?: {
        content?: string;
        tool_calls?: Array<{ function?: { name: string; arguments: string } }>;
      };
    }>;
  };
  const fn = data.choices?.[0]?.message?.tool_calls?.[0]?.function;
  if (fn?.name === "compose") return fn.arguments;
  const reply = data.choices?.[0]?.message?.content?.trim();
  if (!reply) {
    throw new Error("OPENAI_EMPTY_RESPONSE");
  }
  return reply;
}

export async function GET() {
  const resolved = resolveProviderConfig();
  const payload: ChatStatusResponse = {
    configured: true,
    mode: resolved ? "llm" : "grounded-kb",
    provider: resolved?.provider ?? "verified-kb",
    maxMessageChars: MAX_MESSAGE_CHARS,
    rateLimitPerMinute: RATE_LIMIT_MAX_REQUESTS,
  };
  return NextResponse.json(payload, {
    headers: { "Cache-Control": "no-store" },
  });
}

export async function POST(req: NextRequest) {
  const clientIp = getClientIp(req);
  const limit = checkRateLimit(clientIp);
  if (!limit.allowed) {
    return NextResponse.json(
      {
        code: "RATE_LIMITED",
        error: `Rate limit reached (${RATE_LIMIT_MAX_REQUESTS} messages/minute). Please retry in ${limit.retryAfterSec}s.`,
      },
      {
        status: 429,
        headers: {
          "Retry-After": String(limit.retryAfterSec),
          "Cache-Control": "no-store",
        },
      },
    );
  }

  let body: ChatRequestBody;
  try {
    // Bound the wire body before JSON parsing, including requests without a length.
    const reader = req.body?.getReader();
    const decoder = new TextDecoder("utf-8", { fatal: true });
    let bytes = 0,
      text = "";
    while (reader) {
      const chunk = await reader.read();
      if (chunk.done) break;
      bytes += chunk.value.byteLength;
      if (bytes > 128 * 1024) {
        void reader.cancel().catch(() => {});
        return NextResponse.json(
          { code: "PAYLOAD_TOO_LARGE", error: "Request exceeds 128 KiB." },
          { status: 413 },
        );
      }
      text += decoder.decode(chunk.value, { stream: true });
    }
    const parsed: unknown = JSON.parse(text + decoder.decode());
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      return NextResponse.json(
        { code: "INVALID_INPUT", error: "Request body must be a JSON object." },
        { status: 400 },
      );
    }
    body = parsed as ChatRequestBody;
  } catch {
    return NextResponse.json(
      { code: "INVALID_JSON", error: "Malformed JSON payload." },
      { status: 400 },
    );
  }

  if (typeof body.message !== "string") {
    return NextResponse.json(
      {
        code: "INVALID_INPUT",
        error: "Field 'message' must be a non-empty string.",
      },
      { status: 400 },
    );
  }

  const cleanMessage = stripControlChars(body.message).trim();
  if (cleanMessage.length === 0 || cleanMessage.length > MAX_MESSAGE_CHARS) {
    return NextResponse.json(
      {
        code: "INVALID_LENGTH",
        error: `Message must be between 1 and ${MAX_MESSAGE_CHARS} characters.`,
      },
      { status: 400 },
    );
  }

  const history = sanitizeHistory(body.history);
  const rawPageContext = sanitizePageContext(body.pageContext);
  const hi =
    !/in english/i.test(cleanMessage) &&
    (body.language === "hi" ||
      rawPageContext?.language === "hi" ||
      hindi(cleanMessage));
  const pageContext = {
    pathname: "/",
    pageTitle: "",
    summary: "",
    mode: "basic" as const,
    ...rawPageContext,
    language: hi ? ("hi" as const) : ("en" as const),
  };
  const evidence = converse(cleanMessage, history, pageContext);
  const resolved = resolveProviderConfig();
  async function answer(signal: AbortSignal) {
    const common = { groundedPage: pageContext.pathname };
    const eligible =
      evidence.citations.length > 0 &&
      !pageContext.selectedArea &&
      !evidence.topics.some((t) =>
        [
          "deny",
          "limits",
          "selection",
          "unavailable",
          "pair",
          "locality",
        ].includes(t),
      );
    if (resolved && eligible) {
      const compose = composition(evidence, hi, history.length > 0);
      const call = resolved.provider === "gemini" ? callGemini : callOpenAI;
      const controller = new AbortController();
      const abort = () => controller.abort();
      signal.addEventListener("abort", abort, { once: true });
      const timeout = setTimeout(abort, LLM_TIMEOUT_MS);
      try {
        for (let attempt = 0; attempt < 2 && !signal.aborted; attempt++) {
          try {
            const output = await call(
              resolved.apiKey,
              resolved.model,
              compose.prompt,
              [],
              compose.input,
              controller.signal,
            );
            const validated = compose.render(output);
            if (validated)
              return {
                ...common,
                ...validated,
                provider: resolved.provider,
                model: resolved.model,
              };
            break;
          } catch (e) {
            if (
              controller.signal.aborted ||
              !(e instanceof Error && /_HTTP_50[234]$/.test(e.message))
            )
              break;
          }
        }
      } finally {
        clearTimeout(timeout);
        signal.removeEventListener("abort", abort);
      }
    }
    return {
      ...common,
      ...evidence,
      provider: "verified-kb",
      model: "concept-retrieval-v2",
      fallback: Boolean(resolved && eligible),
    };
  }
  const headers = { "Cache-Control": "no-store" };
  if (!req.headers.get("accept")?.includes("application/x-ndjson"))
    return NextResponse.json(await answer(req.signal), { headers });
  const encoder = new TextEncoder();
  const pending = new AbortController();
  const stream = new ReadableStream({
    async start(controller) {
      const send = (frame: unknown) =>
        controller.enqueue(encoder.encode(JSON.stringify(frame) + "\n"));
      send({ status: "grounding" });
      const { reply, ...meta } = await answer(
        AbortSignal.any([req.signal, pending.signal]),
      );
      if (pending.signal.aborted) return;
      // Stream validated sentences only. Never forward unchecked provider tokens.
      for (const delta of reply.match(/[^.!?\n]+[.!?\n]*|[.!?\n]+/gu) ?? [])
        send({ delta });
      send({ done: meta });
      controller.close();
    },
    cancel() {
      pending.abort();
    },
  });
  return new Response(stream, {
    headers: {
      ...headers,
      "Content-Type": "application/x-ndjson; charset=utf-8",
      "X-Accel-Buffering": "no",
    },
  });
}
