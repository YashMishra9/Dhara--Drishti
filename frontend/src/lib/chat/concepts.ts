// Each topic links lay language and domain vocabulary to a vetted evidence facet.
// No text retrieved from the network is executable or appended to the knowledge base.
const aliases = {
  project:
    "dhara drishti|dharadrishti|project|objective|purpose|goal|problem|platform|tool for|what is this|subsidence|sinking land|dhara|zameen|zamin|dhansna|ground sinking|land sinking|land going down|land settling|purpose of this|धरा|परियोजना|धंसाव|जमीन धंसना",
  uses: "applications|use it for|use cases|useful|benefit|planners|planning|policy|infrastructure|use this|उपयोग|फायदा",
  roadmap:
    "roadmap|future plans|future work|next steps|future directions|आगे की योजना",
  house:
    "house|home|building|flat|apartment|property|safe|safety|cracks|ghar|makan|residence|घर|इमारत|मकान|सुरक्षित",
  line: "los|line of sight|toward|towards|away from|vertical|sideways|direction|positive|negative|sign convention|दिशा|ऊर्ध्वाधर|ऋणात्मक|धनात्मक",
  coherence:
    "coherence|consistent phase|phase consistency|signal quality|coherent|सुसंगतता|सहेरेंस",
  uncertainty:
    "uncertainty|uncertain|error bars|sigma|noise|precision|अनिश्चितता|शोर",
  missing:
    "blank|gaps|gap|nodata|no data|no result|empty|holes|masked|mask|missing pixels|missing data|grey|gray|खाली|गायब",
  reference: "reference|relative to|zero point|anchor|संदर्भ",
  acquisition:
    "acquisition|raw data|raw imagery|slc|asf|bursts|staging|safe archives|अधिग्रहण",
  radar:
    "insar|sar|radar|sentinel|satellite|acquisition process|how it works|processing flow|processing steps|methodology|data collection|imagery acquired|method|pipeline steps|workflow|उपग्रह|रडार|विधि",
  align:
    "align|alignment|registration|coregistration|coregister|co registration|isce2|line up|register scenes|match images|संरेखण",
  phase:
    "interferogram|interferometry|wrapped phase|fringes|phase difference|phase|चरण अंतर|फेज",
  unwrap: "unwrapping|unwrap|unwrapped|cycles|snaphu|चक्र",
  inversion: "sbas|mintpy|inversion|time series inversion|pairs to|इनवर्जन",
  history:
    "history|historical|timeline|block|aggregate|cumulative|displacement|time series|700 m|700m|इतिहास|विस्थापन",
  hotspot:
    "hotspot|hotspots|cluster|clusters|hot spots|hot spot|threshold|हॉटस्पॉट|समूह",
  dates:
    "dates|date|acquisition dates|epochs|epoch|span|period|when|passes|acquisitions|scenes|how often|how long|images|years|observations|kab|kitni dates|कब|तिथियाँ|तारीख|तारीखें|दिनांक|कितनी बार",
  grade:
    "grade|b1|b2|accurate|accuracy|trust|reliable|confidence|validation|validate|gnss|सटीक|सटीकता|भरोसा|सत्यापन",
  city: "b0|baseline|summary|velocity|speed|ground motion|shifting|rate|median|average|coverage|results|pixels|movement|moving|fastest|extremes|minimum|maximum|sinking|sink|findings|resolution|native|posting|measured|शहर|नतीजे|वेग|मिला|कवरेज|गति|dhans raha|kitna dhansa",
  gate: "speed up|optimise|optimize|optimisation|optimization|optimizations|optimisations|quality gate|quality gates|locked gate|d3|passed|experiments|optimised|optimized|faster|tradeoffs|गुणवत्ता|प्रयोग|ऑप्टिमाइजेशन",
  cost: "ram|memory|cpu|runtime|cost|hardware|resources|gpu|budget|processing time|compute time|wall time|laptop|समय लगा|लागत",
  nisar: "nisar|x1|l band|निसार",
  water:
    "x2|water|groundwater|ground water|pumping|monsoon|wells|rain|rainfall|transit|cgwb|hydromet|aquifer|भूजल|पानी|बारिश|वर्षा|pani",
  map: "map|colour|color|legend|red|blue|मैप|नक्शा|मानचित्र",
  route:
    "reports|report|download|pdf|geojson|csv|export|save|catalogue|catalog|dataset|datasets|provenance|रिपोर्ट|डाउनलोड",
  processing:
    "processing centre|processing center|job|jobs|preflight|dry run|submit|प्रोसेसिंग|जॉब",
  live: "real time|live|today|currently|right now|आज|अभी",
  selection:
    "here|selected|selection|this area|this place|this point|this region|this polygon|my area|my neighbourhood|my neighborhood|my street|my village|meri zameen|meri zamin|near me|chosen|pinned|polygon|yahan|yaha|यहाँ|यहां|चयनित|इस जगह|इस क्षेत्र",
};
export type Topic = keyof typeof aliases;
const vocabulary = new Set<string>();
const index = Object.entries(aliases).map(([key, terms]) => {
  const phrases = terms.normalize("NFKC").split("|");
  for (const t of phrases) if (/^[a-z]{5,}$/.test(t)) vocabulary.add(t);
  return { key: key as Topic, phrases };
});

// Bounded edit distance including a single transposition. Never autocorrect
// place names, coordinates, run identifiers or measurements.
function near(a: string, b: string) {
  if (Math.abs(a.length - b.length) > 1) return false;
  if (a.length > b.length) return near(b, a);
  let i = 0;
  while (i < a.length && a[i] === b[i]) i++;
  if (a.length < b.length) return a.slice(i) === b.slice(i + 1);
  return (
    a.slice(i + 1) === b.slice(i + 1) ||
    (a[i] === b[i + 1] &&
      a[i + 1] === b[i] &&
      a.slice(i + 2) === b.slice(i + 2))
  );
}
export function normalize(text: string) {
  return text
    .normalize("NFKC")
    .toLowerCase()
    .replace(/[^\p{L}\p{N}\p{M}]+/gu, " ")
    .trim();
}
export function rankTopics(text: string) {
  const tokens = normalize(text).split(" ");
  const exact = " " + tokens.join(" ") + " ";
  const corrected =
    " " +
    tokens
      .map((t) => {
        if (!/^[a-z]{5,}$/.test(t) || vocabulary.has(t)) return t;
        const alternatives = [...vocabulary].filter((w) => near(t, w));
        // Several spellings may be equally close but denote the same topic.
        if (!alternatives.length) return t;
        const concepts = index.filter((row) =>
          alternatives.some((w) => row.phrases.includes(w)),
        );
        return concepts.length === 1 ? alternatives[0] : t;
      })
      .join(" ") +
    " ";
  return index
    .map(({ key, phrases }) => {
      let score = 0;
      for (const p of phrases) {
        const term = " " + p + " ";
        const weight = exact.includes(term)
          ? 1
          : corrected.includes(term)
            ? 0.78
            : 0;
        if (weight) score += weight * (p.includes(" ") ? 2 : 1);
      }
      // More specific processes and strong spatial referents outrank generic nouns.
      if (
        score &&
        [
          "coherence",
          "align",
          "unwrap",
          "inversion",
          "house",
          "gate",
          "route",
          "water",
          "nisar",
          "selection",
          "processing",
          "live",
        ].includes(key)
      )
        score += 2;
      if (score && ["city", "map", "radar", "project", "dates"].includes(key))
        score *= 0.55;
      return { key, score };
    })
    .filter(({ score }) => score > 0)
    .sort((a, b) => b.score - a.score)
    .map((x) => x.key);
}
export function citiesIn(text: string) {
  const q = normalize(text);
  return [
    ...new Set(
      [
        ...q.matchAll(
          /\b(delhi|dilli|ncr|kolkata|calcutta|ahmedabad|amdavad|ahemdabad)\b|दिल्ली|कोलकाता|अहमदाबाद/g,
        ),
      ].map(([s]) =>
        /delhi|dilli|ncr|दिल्ली/.test(s)
          ? "delhi_ncr"
          : /kolkata|calcutta|कोलकाता/.test(s)
            ? "kolkata"
            : "ahmedabad",
      ),
    ),
  ];
}
export function hindi(text: string) {
  return /[\u0900-\u097F]|\b(kya|kaise|kitn[aei]|kyu[n]?|batao|samjhao|hai|hain|mera|matlab|hindi)\b/i.test(
    text,
  );
}
export const localQuestion =
  /\b(here|near me|my area|my neighbourhood|my neighborhood|my street|my village|meri zameen|meri zamin|chosen region|yaha[n]?|house|home|flat|building|ghar|pinned)\b|यहाँ|यहां|घर|मकान|इस जगह/i;
