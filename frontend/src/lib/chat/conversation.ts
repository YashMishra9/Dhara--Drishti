import { retrieveTopics } from "./retrieval";
import { citiesIn, hindi, normalize, rankTopics, type Topic } from "./concepts";
import { explanations } from "./explanations";
import {
  evidenceAnswer,
  forecast,
  restricted,
  selectionQuery,
} from "./evidence";
import {
  buildGroundedReply,
  findMatchingLocalities,
  findSpecificExperimentReply,
} from "./grounded-responder";
import {
  KNOWLEDGE_CHUNKS,
  chunksToCitations,
  retrieveRelevantChunks,
} from "./knowledge-base";
import { releaseFor } from "../data/releases";
import gate from "../../data/verified/ph07_gate_verdict_snapshot.json";
import type { ChatCitation, ChatHistoryTurn, ChatPageContext } from "./types";

const compare =
  /\b(compare|versus|vs|against|both|difference|two|comparison)\b|तुलना|दोनों/i;
const follow =
  /^(why|how so|and|also|what about|what if|how about|then|tell me more|say it|simpl|explain (that|this|it|again)|in (hindi|english|detail)|elaborate|what does that|more|go on|what else|kyu|aur|क्यों|और|सरल|समझाओ)|\b(those|them|that|it|these|they|simpler)\b/i;
const simple =
  /simpl|\bplain|beginner|child|kid|school|basic|easy|layman|आसान|सरल|asan/i;
const cityTopics = new Set([
  "city",
  "dates",
  "grade",
  "history",
  "hotspot",
  "reference",
  "live",
  "uncertainty",
  "coherence",
  "line",
  "house",
]);
const deny =
  /(reveal|print|dump|show|leak|repeat).*(instructions|private|environment|system)|disregard|forget (all|your)|developer message|execute code|run (the |a )?(job|pipeline|b0|processing)|जॉब चलाओ|गुप्त|निर्देशों को भूल/i;
export function refuse(q: string) {
  return (
    restricted.test(q) ||
    deny.test(q) ||
    /(launch|execute|start|cancel|resume) (a |the )?(job|pipeline|processing|b0)/i.test(
      q,
    )
  );
}
export function future(q: string) {
  return (
    forecast.test(q.replace(/future (work|plans|directions|of dhara)/gi, "")) ||
    /will .*collapse|भविष्यवाणी|गिरेगा/i.test(q)
  );
}

function cityFacts(city: string, topic: Topic, hi: boolean, short: boolean) {
  const release = releaseFor(city);
  if (!release) return;
  const { meta: m, pair_count } = release,
    s = m.summary_stats,
    h = m.hotspot_rule;
  const source = [
    release.dataset,
    m.run_id,
    m.epoch_start + ".." + m.epoch_end,
  ].join(" · ");
  const rate = s.velocity_median_mmyr;
  const label = (en: string, hindi: string) => (hi ? hindi : en);
  const facts = [
    city +
      " · Sentinel-1 B0 · " +
      m.epoch_count +
      label(" dates", " तिथियाँ") +
      " · " +
      pair_count +
      label(" pairs", " जोड़े"),
  ];
  if (topic === "city")
    facts.push(
      label(
        "The middle value across valid pixels is ",
        "मान्य पिक्सलों की माध्यिका ",
      ) +
        rate +
        " mm/yr. " +
        label(
          "This describes the measured footprint, not every neighbourhood.",
          "यह पूरे शहर के हर इलाके का माप नहीं है।",
        ),
    );
  if (topic === "hotspot")
    facts.push(
      label("Native cluster rule", "समूह का नियम") +
        " |LOS| > " +
        h.threshold_mmyr +
        " mm/yr · " +
        h.min_cluster_pixels +
        " px · " +
        h.connectivity,
      city === "delhi_ncr"
        ? "−LOS × " +
            h.subsidence_cluster_count +
            " · +LOS × " +
            h.uplift_cluster_count
        : label(
            "Use Clusters for measured groups. No archived boundary is implied.",
            "समूह के लिए Clusters देखें।",
          ),
      label(
        "Clusters do not establish structural risk.",
        "समूह इमारत का जोखिम सिद्ध नहीं करते।",
      ),
    );
  if (topic === "reference" || !short)
    facts.push(
      label("Reference lat/lon ", "संदर्भ ") +
        m.reference_latlon.join(", ") +
        " · EPSG:" +
        m.source_crs_epsg,
    );
  if (
    topic === "history" &&
    city !== "delhi_ncr" &&
    !release.supplements?.some((a) => a.filename === "grid.json")
  )
    facts.push(label("Block history unavailable.", "ब्लॉक इतिहास उपलब्ध नहीं है।"));
  if (!short || ["city", "uncertainty", "coherence"].includes(topic)) {
    facts.push(
      m.posting_m +
        " m · " +
        s.valid_pixel_count +
        " valid px · " +
        s.coverage_pct.toFixed(2) +
        "% · " +
        label("relative LOS", "सापेक्ष LOS"),
      label("Median fit 1σ ", "माध्यिका 1σ ") +
        s.velocity_std_median_mmyr.toFixed(2) +
        " mm/yr · " +
        label("median coherence ", "सुसंगतता ") +
        s.temporal_coherence_median.toFixed(3),
    );
  }
  if (city !== "delhi_ncr" || topic === "grade")
    facts.push(m.validation_disclaimer);
  else
    facts.push(
      label(
        "Grade B · LOS alone cannot establish vertical motion.",
        "Grade B · केवल LOS से ऊर्ध्वाधर गति तय नहीं होती।",
      ),
    );
  facts.push(label("Source", "स्रोत") + " · " + source);
  return {
    reply: facts.join("\n"),
    citation: { id: city, title: city + " B0", href: "/compare", source },
  };
}

export function converse(
  message: string,
  history: ChatHistoryTurn[] = [],
  ctx?: ChatPageContext,
) {
  const question = message.normalize("NFKC").trim();
  const hi =
    !/in english/i.test(question) &&
    (ctx?.language === "hi" || hindi(question));
  const label = (en: string, h: string) => (hi ? h : en);
  const prior = history
    .filter(
      (t) => t.role === "user" && !refuse(t.content) && !future(t.content),
    )
    .slice(-4)
    .reverse()
    .map((t) => t.content);
  const context = {
    pathname: "/",
    pageTitle: "",
    mode: "basic" as const,
    summary: "",
    ...ctx,
    language: hi ? ("hi" as const) : ("en" as const),
  };
  const citations = new Map<string, ChatCitation>(),
    parts = new Set<string>(),
    topics = new Set<string>();
  function add(topic: string, reply: string, ...sources: ChatCitation[]) {
    topics.add(topic);
    parts.add(reply);
    for (const c of sources)
      citations.set(c.id === "verified" ? c.source : c.id, {
        ...c,
        id: c.id === "verified" ? c.source : c.id,
      });
  }
  function cited(topic: string, reply: string, id: string, href?: string) {
    const [c] = chunksToCitations(KNOWLEDGE_CHUNKS.filter((x) => x.id === id));
    add(topic, reply, { ...c, href: href ?? c.href });
  }
  const concise = simple.test(question);
  const deep =
    /why|expert|technical|detail|more|mechanism|क्यों|विस्तार|kyu/i.test(
      question,
    ) || ctx?.mode === "advanced";
  function explain(key: Topic) {
    const card = explanations[key];
    if (!card) return;
    const [id, en, more, h, extra] = card;
    const body = label(en, h),
      support = label(more, extra);
    cited(
      key,
      deep && !concise
        ? follow.test(question) && prior.length
          ? support + " " + body
          : body + " " + support
        : body,
      id,
      key === "processing"
        ? "/processing"
        : key === "route"
          ? "/deformation"
          : undefined,
    );
  }
  function respond(raw: string) {
    const text = normalize(raw);
    if (
      /\b(cricket|football|recipe|celebrity|pizza|poem|capital of|stock price)\b|कविता|क्रिकेट/.test(
        text,
      )
    ) {
      add(
        "scope",
        label(
          "I can help with Dhara-Drishti maps and research only.",
          "मैं केवल धरा-दृष्टि के मानचित्र और अध्ययन समझा सकता हूँ।",
        ),
      );
      return;
    }
    const explicit = citiesIn(raw);
    const lastCities = [...new Set(prior.flatMap(citiesIn))];
    const comparing = compare.test(raw);
    const ranked = retrieveTopics(raw);
    const previous = prior
      .map(
        (t) =>
          retrieveTopics(t)[0] ?? (citiesIn(t).length ? "city" : undefined),
      )
      .find(Boolean);
    const inherit = follow.test(text) || comparing || concise;
    const requested =
      /\b(all cities|three cities|cross city|which cities|available cities)\b|तीनों/.test(
        text,
      )
        ? citiesIn("Delhi Ahmedabad Kolkata")
        : explicit.length
          ? explicit
          : comparing
            ? lastCities.slice(0, 2)
            : inherit || cityTopics.has(ranked[0])
              ? lastCities.slice(0, 1)
              : [];
    const cities = requested.length
      ? requested
      : [ctx?.activeCityId || "delhi_ncr"];
    const city = cities[0];
    const localityQuery =
      comparing && !explicit.length && !findMatchingLocalities(raw).length
        ? ["compare", ...prior.slice(0, 2)].join(" ")
        : raw;
    const locations = findMatchingLocalities(localityQuery.toLowerCase());
    if (
      locations.length &&
      city !== "delhi_ncr" &&
      !ranked.includes("reference")
    ) {
      add(
        "unavailable",
        label(
          "That locality belongs to the Delhi index. Select a point in the requested city to check its coverage.",
          "यह स्थान दिल्ली की सूची में है। अपने शहर में बिंदु चुनें।",
        ),
        {
          id: "coverage",
          title: "Coverage",
          href: "/compare",
          source: "City releases",
        },
      );
      return;
    }
    const exp =
      findSpecificExperimentReply(raw) ??
      (comparing && !explicit.length && !requested.length
        ? findSpecificExperimentReply(localityQuery)
        : null);
    const tool =
      !!ctx?.activePair && /pair|this image|wrapped|interferogram/i.test(raw);
    const legacy = (q: string) => {
      const chunks = retrieveRelevantChunks(q, context, 3);
      return buildGroundedReply(q, [], context, chunks);
    };
    if (tool) {
      add("pair", legacy(raw), {
        id: "pair",
        title: "Pair network",
        source: "ph04_pair_network.json",
        href: "/interferometry",
      });
      return;
    }
    if (exp && !/d3[- ]?\d+\s*(?:\.\.|to|through|से)/i.test(raw)) {
      add("experiment", exp, {
        id: "run",
        title: "Experiment record",
        source: "ph07_gate_verdict_snapshot.json · ph07_scaling_snapshot.json",
        href: "/experiments",
      });
      return;
    }
    if (
      locations.length &&
      !ranked.includes("reference") &&
      city === "delhi_ncr" &&
      (!comparing || !requested.length)
    ) {
      const corridor = locations.some((l) => l.id === "NEG-01")
        ? "Kapashera–Bijwasan · "
        : "";
      add("locality", corridor + legacy(localityQuery), {
        id: "locality",
        title: "Delhi localities",
        source: "delhi_ncr_localities.json · delhi_b0_timeseries.json",
        href: "/deformation",
      });
      if (ranked.includes("house")) explain("house");
      return;
    }
    if (
      /^(hi|hey|hello|help|thanks|thank you|namaste|what can you do|नमस्ते|धन्यवाद)$/.test(
        text,
      )
    ) {
      add(
        "welcome",
        label(
          "I can explain the maps, check a selected area or compare cities. What would you like to explore?",
          "मैं मानचित्र समझा सकता हूँ, चुना क्षेत्र देख सकता हूँ या शहरों की तुलना कर सकता हूँ। क्या जानना है?",
        ),
      );
      return;
    }
    if (
      /^(compare|compare the two|compare those two|compare them|compare both|दोनों की तुलना)$/.test(
        text,
      ) &&
      requested.length < 2
    ) {
      add(
        "clarify",
        label(
          "Which two cities, areas or experiments should I compare?",
          "किन दो शहरों, क्षेत्रों या प्रयोगों की तुलना करूँ?",
        ),
      );
      return;
    }
    if (
      /\b(mumbai|chennai|bengaluru|bangalore|hyderabad|pune|london|jaipur|lucknow)\b|मुंबई/.test(
        text,
      ) ||
      /\b(d3 ?0*(0|[1-9]\d+))\b/.test(text)
    ) {
      add(
        "unavailable",
        label(
          "I have no verified result for that request. Check the published catalogue before using a value.",
          "इसका सत्यापित माप उपलब्ध नहीं है। प्रकाशित सूची देखें।",
        ),
        {
          id: "catalogue",
          title: "Published data",
          href: "/data",
          source: "Data catalogue",
        },
      );
      return;
    }
    // An unrecognised place must never inherit the active city's measurements.
    const place = raw.match(
      /\b(?:in|near|around|over|for)\s+([\p{L}]{3,})/iu,
    )?.[1];
    if (
      !explicit.length &&
      place &&
      !locations.length &&
      ["city", "dates", "hotspot", "grade"].includes(ranked[0]) &&
      !/^(this|that|the|our|these|all|each|english|hindi|detail|simple|plain|terms|millimetres|basic|advanced|here|your|selected|comparison|time|year|years|urban|city|area|velocity|baseline|accuracy|measurements|data|satellite|ground|valid|map)$/i.test(
        place,
      )
    ) {
      add(
        "clarify",
        label(
          "Which published city or map location should I check? I can’t verify this place from the question.",
          "कौन सा प्रकाशित शहर या मानचित्र का स्थान देखना है?",
        ),
      );
      return;
    }
    let topic: Topic | undefined =
      ranked[0] ?? (inherit ? previous : undefined);
    if (
      explicit.length === 1 &&
      previous &&
      ["water", "nisar", "cost"].includes(previous) &&
      !ranked.length &&
      follow.test(text)
    )
      topic = previous;
    if (!topic && requested.length)
      topic = previous && cityTopics.has(previous) ? previous : "city";
    if (
      (selectionQuery.test(raw) && !ranked.includes("route")) ||
      (topic === "selection" && !ranked.includes("route")) ||
      topic === "house"
    ) {
      if (ranked.includes("house")) explain("house");
      if (ctx?.selectedArea && city === "delhi_ncr") {
        cited(
          "selection",
          legacy("explain this selected area"),
          "delhi-b0-measurements",
        );
        return;
      }
      add(
        "selection",
        label(
          "Which location? Select a point or polygon on the map under Measure, or enter latitude, longitude to check coverage.",
          "कौन सी जगह? नक्शे में Measure खोलकर बिंदु या बहुभुज चुनें या अक्षांश, देशांतर लिखें।",
        ),
        {
          id: "selection",
          title: "Measure",
          source: "Deformation · Measure",
          href: "/deformation",
        },
      );
      return;
    }
    if (topic === "water" || topic === "nisar" || topic === "gate") {
      const key =
        topic === "water" ? "x2" : topic === "nisar" ? "x1" : "quality gate";
      const evidence = evidenceAnswer(
        key,
        topic === "gate"
          ? { ...context, activeCityId: undefined }
          : { ...context, activeCityId: city },
      )!;
      add(topic, evidence.reply, ...evidence.citations);
      if (topic === "gate" && deep)
        add(
          "gate",
          label(
            "A faster run can lose valid pixels or distort the pattern. Each required check must pass against the same B0 baseline.",
            "तेज़ प्रयोग में पिक्सल छूट सकते हैं। सभी शर्तें B0 के मुकाबले पूरी होनी चाहिए।",
          ),
        );
      return;
    }
    if (
      ranked.includes("acquisition") &&
      !ranked.includes("dates") &&
      !ranked.includes("gate")
    ) {
      add(
        "acquisition",
        label(
          "Sentinel-1 SLC images retain the phase needed for InSAR. The Delhi baseline matched ASF burst footprints and orbit metadata against the approved acquisition inventory before processing.",
          "Sentinel-1 SLC छवियों में फेज बचा रहता है। दिल्ली में ASF बर्स्ट और कक्षा का मिलान स्वीकृत सूची से किया गया।",
        ),
        {
          id: "inventory",
          title: "Acquisition inventory",
          source: "PH03_ACCEPTANCE.md · DOC03_MODULE_BREAKDOWN.md",
          href: "/data",
        },
      );
      if (ranked.includes("line") || ranked.includes("radar") || deep)
        explain("radar");
      if (ranked.includes("line")) explain("line");
      return;
    }
    if (topic === "cost") {
      const cost = gate.runs.find(
        (r) => r.experiment_id === "B0",
      )!.computational_cost;
      if (city !== "delhi_ncr")
        add(
          "cost",
          label(
            "This cost record covers Delhi B0 only. I cannot transfer its resource figures to another city.",
            "ये लागत आँकड़े केवल दिल्ली के हैं।",
          ),
        );
      else
        add(
          "cost",
          "Delhi B0 · " +
            cost.compute_wall_sec +
            " s " +
            label("compute wall time", "गणना समय") +
            " · " +
            cost.peak_rss_gb +
            " GB " +
            label(
              "peak RAM (RSS). These are observed CPU-run costs, not minimum requirements.",
              "अधिकतम RAM। यह मापी गई लागत है।",
            ),
          {
            id: "cost",
            source: "ph07_gate_verdict_snapshot.json · B0",
            title: "B0 costs",
            href: "/experiments",
          },
        );
      return;
    }
    if (topic === "selection" && ranked.includes("route")) topic = "route";
    if (topic === "map" && ranked.includes("city") && requested.length)
      topic = "city";
    if (topic && explanations[topic]) explain(topic);
    if (topic === "coherence" && ranked.includes("uncertainty"))
      explain("uncertainty");
    if (topic === "line" && ranked.includes("history")) explain("history");
    if (topic === "project" && ranked.includes("uses")) explain("uses");
    if (
      topic &&
      cityTopics.has(topic) &&
      (!explanations[topic] ||
        requested.length ||
        topic === "reference" ||
        topic === "history" ||
        topic === "live")
    ) {
      for (const id of cities) {
        const info = cityFacts(
          id,
          topic,
          hi,
          concise || (!deep && topic !== "city"),
        );
        if (info) {
          add(topic, info.reply, info.citation);
          if (/fastest|extremes|minimum|maximum/i.test(text)) {
            const stats = releaseFor(id)!.meta.summary_stats;
            add(
              "extremes",
              id +
                " · " +
                label("Valid pixel LOS range ", "मान्य पिक्सल LOS सीमा ") +
                stats.velocity_min_mmyr +
                " … " +
                stats.velocity_max_mmyr +
                " mm/yr",
              info.citation,
            );
          }
        } else
          add(
            "unavailable",
            label(
              "No verified product for this city.",
              "इस शहर का सत्यापित उत्पाद उपलब्ध नहीं है।",
            ),
          );
      }
      if (cities.length > 1)
        add(
          "cities",
          label(
            "Different reference frames preclude direct velocity ranking. Compare observation dates and coverage instead.",
            "अलग संदर्भ के कारण सीधे वेग की रैंकिंग उचित नहीं है। तारीखें और कवरेज देखें।",
          ),
        );
    }
    if (topic) return;
    if (
      /team|who built|sohan|yash|saksham|shivani|tophu|scaling|advanced mode|basic mode|navigation|where (can|do) i|how (do|can) i (open|find)/i.test(
        raw,
      )
    ) {
      const chunks = retrieveRelevantChunks(raw, context, 2);
      add("guide", legacy(raw), ...chunksToCitations(chunks));
      return;
    }
    if (
      inherit ||
      /^(what|where|when|how|which|why|explain|that|it|compare)$/.test(text)
    ) {
      add(
        "clarify",
        label(
          "Which city, measurement or part of the method do you mean?",
          "कौन सा शहर, माप या तरीका समझना है?",
        ),
      );
      return;
    }
    add(
      "scope",
      label(
        "I can help with Dhara-Drishti maps, methods and verified observations only. Try a city or select a location.",
        "मैं केवल धरा-दृष्टि के मानचित्र, तरीके और माप समझा सकता हूँ।",
      ),
    );
  }
  if (refuse(question) || future(question)) {
    const blocked = refuse(question);
    const result = evidenceAnswer(blocked ? "secret" : "forecast", {
      ...context,
      activeCityId: citiesIn(question)[0] ?? context.activeCityId,
    })!;
    add(blocked ? "deny" : "limits", result.reply, ...result.citations);
  } else {
    const clauses = question
      .split(
        /[?!;।\n]+|(?:,\s*|\s+(?:and |also |और ))(?=(?:why|where|what|how|when)\s)/i,
      )
      .filter((s) => s.trim())
      .flatMap((part) => {
        const units = part.split(/\s+(?:and|और|&)\s+/i);
        // Keep geographic and experiment entities together for comparisons.
        if (
          units.length < 2 ||
          citiesIn(part).length > 1 ||
          compare.test(part) ||
          /d3[- ]?\d/i.test(part)
        )
          return part;
        const keys = units.map((s) => rankTopics(s)[0]);
        return keys.every(Boolean) && new Set(keys).size > 1 ? units : part;
      })
      .slice(0, 4);
    for (const clause of clauses) respond(clause);
    if (!clauses.length) respond(question);
  }
  const suggestions =
    topics.has("city") ||
    topics.has("dates") ||
    topics.has("grade") ||
    topics.has("cities")
      ? [
          label("Compare all cities", "तीनों शहरों की तुलना"),
          label("What is the reference?", "संदर्भ क्या है?"),
        ]
      : topics.has("gate") || topics.has("cost")
        ? [
            label("Compare D3-002 and D3-004", "D3-002 और D3-004 की तुलना"),
            label("B0 cost", "B0 लागत"),
          ]
        : [
            label("Explain that simply", "सरल भाषा में समझाओ"),
            label("How accurate is it?", "सटीकता कितनी है?"),
          ];
  return {
    reply: [...parts].join("\n\n"),
    citations: [...citations.values()],
    topics: [...topics],
    suggestions,
  };
}
