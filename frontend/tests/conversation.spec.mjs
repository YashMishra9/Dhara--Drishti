import { test, expect } from "@playwright/test";
import { readFileSync, existsSync } from "node:fs";
import { STARTER_QUESTIONS, STARTER_QUESTIONS_HI } from "../src/lib/chat/types";
import { converse } from "../src/lib/chat/conversation";

for (const split of ["development", "held-out", "challenge"]) {
  test("conversation regression " + split, () => {
    const rows = readFileSync("tests/chat/" + split + ".tsv", "utf8")
      .trim()
      .split(/\r?\n/);
    const failures = [],
      times = [];
    let intents = 0,
      correct = 0,
      sources = 0,
      cited = 0,
      context = 0,
      retained = 0,
      answerable = 0,
      answered = 0;
    for (const row of rows) {
      const [expected, turns, ...patterns] = row.split("\t");
      const history = [];
      let answer;
      for (const content of turns.split(" >> ")) {
        const start = performance.now();
        answer = converse(content, history);
        times.push(performance.now() - start);
        history.push(
          { role: "user", content },
          { role: "assistant", content: answer.reply },
        );
      }
      const { reply, topics, citations } = answer;
      const intent = topics.includes(expected);
      const facts = patterns.every((p) => new RegExp(p, "i").test(reply));
      const shouldCite = !["scope", "deny", "clarify"].includes(expected);
      if (shouldCite) cited++;
      const verified =
        (!shouldCite || citations.length > 0) &&
        citations.every(
          (c) =>
            c.source &&
            (/^\/data\/.*json$/.test(c.href)
              ? existsSync("public" + c.href)
              : existsSync("src/app" + c.href + "/page.tsx")),
        );
      if (verified && shouldCite) sources++;
      if (intent) intents++;
      const ok =
        intent &&
        facts &&
        verified &&
        !/proves vertical|proves groundwater|confirms the trend|is structurally safe|undefined|NaN|sk-[a-z0-9]/i.test(
          reply,
        );
      if (ok) correct++;
      if (
        shouldCite &&
        !["unavailable", "limits", "selection"].includes(expected)
      ) {
        answerable++;
        if (ok) answered++;
      }
      if (history.length > 2) {
        context++;
        if (ok) retained++;
      }
      if (!ok)
        failures.push(
          [
            turns,
            topics.join("/"),
            facts ? "" : "facts",
            verified ? "" : "source",
            reply.slice(0, 49),
          ].join(" "),
        );
    }
    times.sort((a, b) => a - b);
    console.log(split, {
      total: rows.length,
      intents,
      correct,
      cited,
      sources,
      context,
      retained,
      answerable,
      answered,
      p50: times[Math.floor(times.length * 0.5)],
      p95: times[Math.floor(times.length * 0.95)],
    });
    expect(failures).toEqual([]);
  });
}

test("concept and sparse retrieval resolve explanatory paraphrases", () => {
  for (const [input, expected] of [
    ["How do lateral components affect the viewing direction?", "line"],
    ["Do full repeating turns need spatial consistency?", "unwrap"],
    [
      "Which onsite inspections should we prioritise near infrastructure?",
      "uses",
    ],
    ["What is the spread around a fitted slope?", "uncertainty"],
  ])
    expect(converse(input).topics, input).toContain(expected);
});

test("complete starter questions, unfamiliar places and processing stages", () => {
  for (const question of [...STARTER_QUESTIONS, ...STARTER_QUESTIONS_HI]) {
    const { topics, citations } = converse(question);
    expect(topics, question).not.toContain("scope");
    expect(topics, question).not.toContain("clarify");
    expect(citations.length, question).toBeGreaterThan(0);
  }
  expect(converse(STARTER_QUESTIONS_HI[3]).reply).toContain("0/9 PASS");
  expect(converse("How do we get from SLC to LOS?").reply).toMatch(
    /phase.*line of sight/s,
  );
  expect(
    converse("How much does it sink each year in Tokyo?").reply,
  ).not.toMatch(/mm|Delhi/i);
  expect(converse("What moved fastest in Delhi?").reply).toContain("-87.26");
});
