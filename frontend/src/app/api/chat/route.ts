import { NextResponse, type NextRequest } from "next/server";
import { buildGroundedReply } from "@/lib/chat/grounded-responder";
import { chunksToCitations, retrieveRelevantChunks } from "@/lib/chat/knowledge-base";
import type {
  ChatHistoryTurn,
  ChatPageContext,
  ChatRequestBody,
  ChatStatusResponse,
} from "@/lib/chat/types";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const MAX_MESSAGE_CHARS = 600;
const MAX_HISTORY_TURNS = 8;
const MAX_HISTORY_ITEM_CHARS = 1200;
const MAX_CONTEXT_JSON_CHARS = 1800;
const RATE_LIMIT_MAX_REQUESTS = 20;
const RATE_LIMIT_WINDOW_MS = 60_000;
const LLM_TIMEOUT_MS = 18_000;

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
  const geminiModel = process.env.DHARA_GEMINI_MODEL?.trim() || "gemini-2.5-flash";
  const openaiModel = process.env.DHARA_OPENAI_MODEL?.trim() || "gpt-4o-mini";

  if (pinned === "openai") {
    return openaiKey ? { provider: "openai", apiKey: openaiKey, model: openaiModel } : null;
  }
  if (pinned === "gemini") {
    return geminiKey ? { provider: "gemini", apiKey: geminiKey, model: geminiModel } : null;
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
  const forwarded = req.headers.get("x-forwarded-for");
  if (forwarded) {
    const first = forwarded.split(",")[0]?.trim();
    if (first) return first;
  }
  return req.headers.get("x-real-ip")?.trim() || "local";
}

function checkRateLimit(clientKey: string): { allowed: boolean; retryAfterSec: number } {
  const now = Date.now();
  const cutoff = now - RATE_LIMIT_WINDOW_MS;
  const recent = (ipWindowMap.get(clientKey) ?? []).filter((ts) => ts > cutoff);

  if (recent.length >= RATE_LIMIT_MAX_REQUESTS) {
    const oldest = recent[0] ?? now;
    const retryAfterSec = Math.max(1, Math.ceil((oldest + RATE_LIMIT_WINDOW_MS - now) / 1000));
    ipWindowMap.set(clientKey, recent);
    return { allowed: false, retryAfterSec };
  }

  recent.push(now);
  ipWindowMap.set(clientKey, recent);

  if (ipWindowMap.size > 500) {
    for (const [key, stamps] of ipWindowMap.entries()) {
      const alive = stamps.filter((ts) => ts > cutoff);
      if (alive.length === 0) ipWindowMap.delete(key);
      else ipWindowMap.set(key, alive);
    }
  }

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
    if ((role !== "user" && role !== "assistant") || typeof content !== "string") continue;
    const text = stripControlChars(content).trim().slice(0, MAX_HISTORY_ITEM_CHARS);
    if (text) clean.push({ role, content: text });
  }
  return clean;
}

function sanitizePageContext(raw: unknown): ChatPageContext | undefined {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return undefined;
  const serialized = JSON.stringify(raw);
  if (serialized.length > MAX_CONTEXT_JSON_CHARS * 2) return undefined;

  const obj = raw as Record<string, unknown>;
  const pathname = typeof obj.pathname === "string" ? stripControlChars(obj.pathname).slice(0, 80) : "/";
  const pageTitle = typeof obj.pageTitle === "string" ? stripControlChars(obj.pageTitle).slice(0, 100) : "Dhara-Drishti";
  const mode = obj.mode === "advanced" ? "advanced" : "basic";
  const summary = typeof obj.summary === "string" ? stripControlChars(obj.summary).slice(0, 500) : "";

  const ctx: ChatPageContext = {
    pathname,
    pageTitle,
    mode,
    language: obj.language === "hi" ? "hi" : "en",
    summary,
  };

  if (typeof obj.activeCityId === "string") ctx.activeCityId = stripControlChars(obj.activeCityId).slice(0, 40);
  if (typeof obj.activeCityName === "string") ctx.activeCityName = stripControlChars(obj.activeCityName).slice(0, 80);
  if (typeof obj.experimentScope === "string") ctx.experimentScope = stripControlChars(obj.experimentScope).slice(0, 80);
  if (typeof obj.catalogueTab === "string") ctx.catalogueTab = stripControlChars(obj.catalogueTab).slice(0, 40);
  if (typeof obj.catalogueSearch === "string") ctx.catalogueSearch = stripControlChars(obj.catalogueSearch).slice(0, 80);
  if (Array.isArray(obj.activeLayers)) {
    ctx.activeLayers = obj.activeLayers
      .filter((x): x is string => typeof x === "string")
      .slice(0, 12)
      .map((x) => stripControlChars(x).slice(0, 40));
  }

  if (obj.selectedArea && typeof obj.selectedArea === "object" && !Array.isArray(obj.selectedArea)) {
    const a = obj.selectedArea as Record<string, unknown>;
    ctx.selectedArea = {
      id: typeof a.id === "string" ? stripControlChars(a.id).slice(0, 64) : "selected",
      name: typeof a.name === "string" ? stripControlChars(a.name).slice(0, 120) : "Selected area",
      kind: typeof a.kind === "string" ? stripControlChars(a.kind).slice(0, 40) : "area",
      velocityMmYr: typeof a.velocityMmYr === "number" && Number.isFinite(a.velocityMmYr) ? a.velocityMmYr : null,
      medianVelocityMmYr:
        typeof a.medianVelocityMmYr === "number" && Number.isFinite(a.medianVelocityMmYr) ? a.medianVelocityMmYr : null,
      uncertaintyMmYr:
        typeof a.uncertaintyMmYr === "number" && Number.isFinite(a.uncertaintyMmYr) ? a.uncertaintyMmYr : null,
      temporalCoherence:
        typeof a.temporalCoherence === "number" && Number.isFinite(a.temporalCoherence) ? a.temporalCoherence : null,
      cumulativeDispMm:
        typeof a.cumulativeDispMm === "number" && Number.isFinite(a.cumulativeDispMm) ? a.cumulativeDispMm : null,
      validPixels: typeof a.validPixels === "number" && Number.isFinite(a.validPixels) ? a.validPixels : null,
      areaKm2: typeof a.areaKm2 === "number" && Number.isFinite(a.areaKm2) ? a.areaKm2 : null,
      measurementPeriod:
        typeof a.measurementPeriod === "string" ? stripControlChars(a.measurementPeriod).slice(0, 64) : undefined,
      provenance: typeof a.provenance === "string" ? stripControlChars(a.provenance).slice(0, 80) : undefined,
    };
  }

  if (obj.activePair && typeof obj.activePair === "object" && !Array.isArray(obj.activePair)) {
    const p = obj.activePair as Record<string, unknown>;
    ctx.activePair = {
      pairId: typeof p.pairId === "string" ? stripControlChars(p.pairId).slice(0, 64) : "",
      temporalDays: typeof p.temporalDays === "number" && Number.isFinite(p.temporalDays) ? p.temporalDays : null,
      perpBaselineM: typeof p.perpBaselineM === "number" && Number.isFinite(p.perpBaselineM) ? p.perpBaselineM : null,
      activeLayer: typeof p.activeLayer === "string" ? stripControlChars(p.activeLayer).slice(0, 40) : undefined,
      compareMode: typeof p.compareMode === "boolean" ? p.compareMode : undefined,
    };
  }

  return ctx;
}

function buildSystemPrompt(
  chunks: ReturnType<typeof retrieveRelevantChunks>,
  pageContext?: ChatPageContext
): string {
  const langInstruction =
    pageContext?.language === "hi"
      ? "Respond in clear, natural Hindi (Devanagari script) while retaining scientific identifiers (LOS, mm/yr, InSAR, SBAS, B0, D3, sigma_stable, Grade B) in Latin/parens."
      : "Respond in concise, plain English tailored to the user's mode.";

  const modeInstruction =
    pageContext?.mode === "advanced"
      ? `The user is viewing Advanced Mode: include concise technical identifiers, CRS, uncertainty/noise-floor thresholds, and gate metrics where helpful, while staying clear and structured. ${langInstruction}`
      : `The user is viewing Basic Mode: prioritize accessible language while preserving every scientific caveat and accurate number. ${langInstruction}`;

  const contextBlock = pageContext
    ? `\nCURRENT PAGE CONTEXT (verified client state — never invent unselected locations or measurements):\n${JSON.stringify(
        pageContext,
        null,
        2
      ).slice(0, MAX_CONTEXT_JSON_CHARS)}\n`
    : "";

  const knowledgeBlock = chunks
    .map((c) => `### [${c.title}] (${c.source})\n${c.content}`)
    .join("\n\n");

  return `You are "Ask Dhara", the read-only AI research and navigation assistant for the Dhara-Drishti Sentinel-1 InSAR land deformation platform (EYICPS#50).

STRICT SCIENTIFIC & OPERATIONAL RULES:
1. Read-only assistant: You cannot modify files, configs, datasets, map layers, or run scientific jobs.
2. Distinguish Line-of-Sight (LOS) displacement from vertical ground subsidence: ALWAYS clarify that Pass 27 Ascending Track 27 LOS measurements mix vertical and horizontal motion; NEVER describe a negative LOS rate as confirmed pure vertical subsidence.
3. Uncertainty & noise floor: Cite formal 1-sigma velocity uncertainty (median ±1.625 mm/yr), the measured stable-ground noise floor sigma_stable = 3.824 mm/yr (movements smaller than ~4 mm/yr lie within background noise), temporal coherence (median 0.7976; quality mask >= 0.70), and Validation Grade B (multi-proxy cross-check via B1 Garg et al. 2022, B2 COMET-LiCSAR 027A r=0.9748 across 526 500m blocks / RMSE 2.551 mm/yr, and CGWB wells r=-0.150 / 0.276; still zero overlapping 2021-2022 GNSS truth because DELH starts Sept 2023).
4. Experiment honesty: ALL NINE tested D3 optimisation runs (D3-001 through D3-009) FAILED the locked DEC-12 quality gate (D3-001..007 & D3-009 tophu_icu failed full gate evaluation; D3-008 collapsed at 0.0% connected-component intersection across the first 10 pairs). ZERO D3 shortcuts pass (0/9). NEVER claim proven optimisation or passing full-stack speedups.
5. Benchmark scope honesty: The 30.3x tophu ICU vs SNAPHU speedup (2.84 s vs 86.09 s) applied strictly to ONE winter interferogram pair (2021-01-03 vs 2021-01-15); when tested across the full 230-pair stack with Goldstein alpha=0.5 in D3-009, compute dropped 66.9% (5,379.73 s) yet coverage collapsed to 34.02% and F1 to 0.151 -> FAIL. B0-N45 (11,835.96 s) is stack-length scaling evidence only (T ~ N^0.7654), not an optimisation.
6. Grounding & humility: Answer ONLY from the verified knowledge chunks and current page context below. For EVERY numerical value, cite the dataset name, observation dates (2021-01-03..2022-12-24), and spatial aggregation level (single 38.71m native pixel, ~700m block, connected cluster, ward/district median, or city-wide valid pixels). Distinguish measured values, literature comparisons (e.g., Garg et al. 2022), external COMET-LiCSAR B2 checks (Delhi 027A r=0.9748; Kolkata 012A 94 pairs), 3-epoch coherence screening (Ahmedabad Track 34), and unimplemented velocity maps. If information is unavailable, state clearly that it is unavailable.
7. Tone & style: Concise (aim for 2-5 short paragraphs or clean bullet points), helpful, direct, no hype or invented metrics. ${modeInstruction}
${contextBlock}
RETRIEVED VERIFIED KNOWLEDGE BASE:
${knowledgeBlock}`;
}

async function callGemini(
  apiKey: string,
  model: string,
  systemPrompt: string,
  history: ChatHistoryTurn[],
  userMessage: string,
  signal: AbortSignal
): Promise<string> {
  const endpoint = `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(
    model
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
      generationConfig: {
        temperature: 0.2,
        maxOutputTokens: 700,
      },
    }),
    signal,
  });

  if (!response.ok) {
    const errText = await response.text().catch(() => "");
    throw new Error(`GEMINI_HTTP_${response.status}:${errText.slice(0, 160)}`);
  }

  const data = (await response.json()) as {
    candidates?: Array<{
      content?: { parts?: Array<{ text?: string }> };
    }>;
  };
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
  signal: AbortSignal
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
      messages: [
        { role: "system", content: systemPrompt },
        ...history.map((h) => ({ role: h.role, content: h.content })),
        { role: "user", content: userMessage },
      ],
    }),
    signal,
  });

  if (!response.ok) {
    const errText = await response.text().catch(() => "");
    throw new Error(`OPENAI_HTTP_${response.status}:${errText.slice(0, 160)}`);
  }

  const data = (await response.json()) as {
    choices?: Array<{ message?: { content?: string } }>;
  };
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
      }
    );
  }

  let body: ChatRequestBody;
  try {
    const parsed = (await req.json()) as unknown;
    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      return NextResponse.json(
        { code: "INVALID_INPUT", error: "Request body must be a JSON object." },
        { status: 400 }
      );
    }
    body = parsed as ChatRequestBody;
  } catch {
    return NextResponse.json(
      { code: "INVALID_JSON", error: "Malformed JSON payload." },
      { status: 400 }
    );
  }

  if (typeof body.message !== "string") {
    return NextResponse.json(
      { code: "INVALID_INPUT", error: "Field 'message' must be a non-empty string." },
      { status: 400 }
    );
  }

  const cleanMessage = stripControlChars(body.message).trim();
  if (cleanMessage.length === 0 || cleanMessage.length > MAX_MESSAGE_CHARS) {
    return NextResponse.json(
      {
        code: "INVALID_LENGTH",
        error: `Message must be between 1 and ${MAX_MESSAGE_CHARS} characters.`,
      },
      { status: 400 }
    );
  }

  const history = sanitizeHistory(body.history);
  const rawPageContext = sanitizePageContext(body.pageContext);
  const detectedHindi =
    body.language === "hi" ||
    rawPageContext?.language === "hi" ||
    /[\u0900-\u097F]/.test(cleanMessage);
  const pageContext: ChatPageContext | undefined = rawPageContext
    ? { ...rawPageContext, language: detectedHindi ? "hi" : "en" }
    : detectedHindi
      ? {
          pathname: "/",
          pageTitle: "Dhara-Drishti",
          mode: "basic",
          language: "hi",
          summary: "",
        }
      : undefined;
  const chunks = retrieveRelevantChunks(cleanMessage, pageContext, 5);
  const resolved = resolveProviderConfig();

  // Primary path when server-side GEMINI_API_KEY / OPENAI_API_KEY is configured;
  // graceful automatic upgrade/fallback to built-in verified knowledge engine otherwise.
  if (resolved) {
    const systemPrompt = buildSystemPrompt(chunks, pageContext);
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), LLM_TIMEOUT_MS);

    try {
      const reply =
        resolved.provider === "gemini"
          ? await callGemini(resolved.apiKey, resolved.model, systemPrompt, history, cleanMessage, controller.signal)
          : await callOpenAI(resolved.apiKey, resolved.model, systemPrompt, history, cleanMessage, controller.signal);

      return NextResponse.json(
        {
          reply,
          citations: chunksToCitations(chunks),
          provider: resolved.provider,
          model: resolved.model,
          groundedPage: pageContext?.pathname ?? "/",
        },
        { headers: { "Cache-Control": "no-store" } }
      );
    } catch {
      // Fall back cleanly to deterministic verified knowledge engine so public users still receive accurate, cited answers.
      const fallbackReply = buildGroundedReply(cleanMessage, history, pageContext, chunks);
      return NextResponse.json(
        {
          reply: fallbackReply,
          citations: chunksToCitations(chunks),
          provider: "verified-kb",
          model: "deterministic-rag-v1",
          groundedPage: pageContext?.pathname ?? "/",
        },
        { headers: { "Cache-Control": "no-store" } }
      );
    } finally {
      clearTimeout(timeout);
    }
  }

  const reply = buildGroundedReply(cleanMessage, history, pageContext, chunks);
  return NextResponse.json(
    {
      reply,
      citations: chunksToCitations(chunks),
      provider: "verified-kb",
      model: "deterministic-rag-v1",
      groundedPage: pageContext?.pathname ?? "/",
    },
    { headers: { "Cache-Control": "no-store" } }
  );
}
