export type ChatRole = "user" | "assistant";

export interface ChatCitation {
  id: string;
  title: string;
  source: string;
  href?: string;
}

export interface ChatMessage {
  id: string;
  role: ChatRole;
  content: string;
  timestamp: string;
  citations?: ChatCitation[];
  provider?: string;
  errorCode?: string;
}

export interface ChatHistoryTurn {
  role: ChatRole;
  content: string;
}

export interface ChatPageContext {
  pathname: string;
  pageTitle: string;
  mode: "basic" | "advanced";
  summary: string;
  activeCityId?: string;
  activeCityName?: string;
  selectedArea?: {
    id: string;
    name: string;
    kind: string;
    velocityMmYr: number | null;
    medianVelocityMmYr?: number | null;
    uncertaintyMmYr?: number | null;
    temporalCoherence?: number | null;
    cumulativeDispMm?: number | null;
    validPixels?: number | null;
    areaKm2?: number | null;
    measurementPeriod?: string;
    provenance?: string;
  } | null;
  activeLayers?: string[];
  activePair?: {
    pairId: string;
    temporalDays?: number | null;
    perpBaselineM?: number | null;
    activeLayer?: string;
    compareMode?: boolean;
  } | null;
  experimentScope?: string;
  catalogueTab?: string;
  catalogueSearch?: string;
}

export interface ChatRequestBody {
  message: string;
  history?: ChatHistoryTurn[];
  pageContext?: ChatPageContext;
}

export interface ChatApiResponse {
  reply: string;
  citations: ChatCitation[];
  provider: "gemini" | "openai" | "verified-kb";
  model: string;
  groundedPage: string;
}

export interface ChatStatusResponse {
  configured: boolean;
  mode: "llm" | "grounded-kb";
  provider: "gemini" | "openai" | "verified-kb";
  maxMessageChars: number;
  rateLimitPerMinute: number;
}

export const STARTER_QUESTIONS: readonly string[] = [
  "What is Dhara-Drishti?",
  "How do I read the deformation map?",
  "What does LOS velocity mean?",
  "Why did our optimisation experiments fail?",
  "How accurate are these measurements?",
  "Where can I download the Delhi NCR report?",
] as const;
