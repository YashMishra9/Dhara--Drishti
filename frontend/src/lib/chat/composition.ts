import type { converse } from "./conversation";
type Evidence = ReturnType<typeof converse>;

// A provider writes a short discourse frame around immutable facts. The closed
// grammar rejects new assertions, reordered signs, omitted facts and arbitrary links.
export function composition(
  evidence: Evidence,
  hi: boolean,
  followUp: boolean,
) {
  const facts = evidence.reply.split("\n\n");
  const leads = hi
    ? ["", "सरल भाषा में,", "इसे ऐसे समझें।", "मुख्य बात यह है।", "इस संदर्भ में,"]
    : [
        "",
        "In short,",
        "Think of it this way.",
        "Here’s the key point.",
        "In this context,",
        "For your comparison,",
        "Here’s how to read this.",
      ];
  const joins = hi
    ? ["", "साथ ही,", "एक और बात।"]
    : ["", "Also,", "One more detail.", "For context,"];
  const prompt =
    'Call compose using JSON only. Choose a natural conversational opening and transitions appropriate to the resolved topics, previous context and evidence. Return {"tool":"compose","lead":"one exact opening","joins":["one exact transition per gap"],"source":"one listed id"}. Never rewrite or supply facts. Empty strings allowed.';
  const input = JSON.stringify({
    topics: evidence.topics,
    followUp,
    openings: leads,
    transitions: joins,
    gaps: facts.length - 1,
    facts,
    sources: evidence.citations.map((c) => c.id),
  });
  function render(output: string) {
    const legacy = evidence.citations.some((c) => c.id === output);
    const plan = legacy
      ? {
          source: output,
          lead: "",
          joins: facts.slice(1).map(() => ""),
          tool: "compose",
        }
      : JSON.parse(output);
    if (
      plan.tool !== "compose" ||
      !leads.includes(plan.lead) ||
      !Array.isArray(plan.joins) ||
      plan.joins.length !== facts.length - 1 ||
      !plan.joins.every(
        (s: unknown) => typeof s === "string" && joins.includes(s),
      )
    )
      return;
    const primary = evidence.citations.find((c) => c.id === plan.source);
    if (!primary) return;
    const reply = facts
      .map((fact, i) =>
        [i ? plan.joins[i - 1] : plan.lead, fact].filter(Boolean).join(" "),
      )
      .join("\n\n");
    return {
      ...evidence,
      reply,
      citations: [primary, ...evidence.citations.filter((c) => c !== primary)],
    };
  }
  return { prompt, input, render };
}

// Only presentation is callable. This schema has no filesystem, network, or
// processing arguments. Validate every argument again in render().
export const composeTool = {
  name: "compose",
  description: "Compose the answer around the supplied immutable evidence.",
  parameters: {
    type: "object",
    properties: {
      tool: { type: "string", enum: ["compose"] },
      lead: { type: "string" },
      joins: { type: "array", items: { type: "string" } },
      source: { type: "string" },
    },
    required: ["tool", "lead", "joins", "source"],
  },
};
