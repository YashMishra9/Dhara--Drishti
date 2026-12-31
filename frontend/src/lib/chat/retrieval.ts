import { normalize, rankTopics, type Topic } from "./concepts";
import { explanations } from "./explanations";

// Sparse retrieval over the two language versions of each verified explanation.
// Fold domain synonyms into shared dimensions, then weight distinctive terms
// higher than words occurring in most explanations.
const dimensions = [
  "passes visits captures observations dates snapshots",
  "combines combine reconstruct reconstructs recover estimates estimate",
  "overlapping shared common corresponding matching aligned",
  "images scenes acquisitions imagery",
  "whole complete full",
  "cycles repeats repetitions repeating loops turns",
  "atmospheric atmosphere",
  "phase phases",
  "consistency consistent repeatable reliable stable",
  "horizontal sideways lateral",
  "uncertainty spread scatter variation",
  "fitted fit slope rate trend",
  "ground terrain land surface",
  "radar echoes reflections signals",
  "screening prioritise prioritizing prioritising prioritization triage",
  "surveys surveying inspection survey inspections",
  "surrounding nearby neighbouring neighboring",
  "research project platform study",
  "building structure property apartment house",
  "displacement movement motion moving",
  "faster cheaper cost budget",
  "field onsite site local",
  "सापेक्ष सापेक्षिक",
  "छवियाँ छवि तस्वीर तस्वीरें",
  "गति बदलाव खिसकना खिसकाव",
  "दिशा ओर तरफ",
  "तारीख तारीखों तिथि दिन",
];
const expand = new Map(
  dimensions.flatMap((line) => {
    const terms = line.split(" ");
    return terms.map((t) => [t, terms[0]] as const);
  }),
);
function features(text: string) {
  return new Set(
    normalize(text)
      .split(" ")
      .filter(
        (t) =>
          t.length > 3 &&
          !/^(this|that|what|which|they|with|from|their|where|about|could|would|does|have|explain|when|please|into|your|only|using|alone|लिए|कैसे|किसी|इससे)$/.test(
            t,
          ),
      )
      .map((t) => expand.get(t) ?? t),
  );
}
const docs = Object.entries(explanations).map(([key, card]) => ({
  key: key as Topic,
  terms: features(card.slice(1).join(" ")),
}));
const weights = new Map<string, number>();
for (const { terms } of docs)
  for (const term of terms) weights.set(term, 1 + (weights.get(term) ?? 0));
for (const [term, count] of weights)
  weights.set(term, Math.log((1 + docs.length) / count) ** 2);
function norm(tokens: Set<string>) {
  let sum = 0;
  for (const token of tokens) sum += weights.get(token) ?? 0;
  return Math.sqrt(sum);
}
const indexed = docs.map((doc) => ({ ...doc, length: norm(doc.terms) }));
export function retrieveTopics(text: string): Topic[] {
  const topics = rankTopics(text);
  if (
    topics.length &&
    !["project", "city", "radar", "map", "dates"].includes(topics[0])
  )
    return topics;
  const query = features(text);
  const length = norm(query);
  if (!length) return topics;
  const candidates = indexed
    .map(({ key, terms, length: docLength }) => {
      let shared = 0,
        dot = 0;
      for (const token of query)
        if (terms.has(token)) {
          shared++;
          dot += weights.get(token)!;
        }
      return { key, score: shared >= 2 ? dot / (length * docLength) : 0 };
    })
    .sort((a, b) => b.score - a.score);
  const [best, next] = candidates;
  return best.score >= 0.18 && best.score - next.score > 0.06
    ? [best.key, ...topics.filter((t) => t !== best.key)]
    : topics;
}
