import { test, expect } from "@playwright/test";
import { POST } from "../src/app/api/chat/route";

test("mocked citation ranking, rejected text, timeout, 429 and local limit", async () => {
  const originalFetch = globalThis.fetch;
  const original = process.env;
  let count = 0;
  let behavior = "rank";
  const ask = () =>
    POST(
      new Request("http://localhost/api/chat", {
        method: "POST",
        body: JSON.stringify({
          message: "Explain LOS velocity",
          history: [
            { role: "assistant", content: "never forward this history" },
          ],
          pageContext: { summary: "never forward this context" },
        }),
      }),
    );
  try {
    process.env = {
      ...original,
      OPENAI_API_KEY: "mock-only",
      GEMINI_API_KEY: "mock-only",
    };
    const bodies = [];
    globalThis.fetch = async (url, opts) => {
      count++;
      bodies.push(opts.body);
      if (behavior === "timeout")
        return new Promise((_, reject) =>
          opts.signal.addEventListener("abort", () =>
            reject(new Error("timeout")),
          ),
        );
      if (behavior === "429") return new Response("mock-only", { status: 429 });
      const text =
        behavior === "rank" ? "los-vs-vertical" : "INJECTED 999 mm/yr";
      return Response.json(
        String(url).includes("googleapis")
          ? { candidates: [{ content: { parts: [{ text }] } }] }
          : { choices: [{ message: { content: text } }] },
      );
    };
    for (const provider of ["gemini", "openai"]) {
      process.env.DHARA_LLM_PROVIDER = provider;
      for (behavior of ["rank", "invalid", "429", "timeout"]) {
        const { reply, provider: mode, citations } = await (await ask()).json();
        expect(mode).toBe(behavior === "rank" ? provider : "verified-kb");
        expect(reply).toMatch(/line.of.sight/i);
        expect(reply).not.toMatch(/INJECTED|mock-only|999/);
        if (behavior === "rank")
          expect(citations[0].id).toBe("los-vs-vertical");
      }
    }
    expect(count).toBe(8);
    expect(bodies.join("")).not.toContain("never forward");
    process.env.DHARA_LLM_PROVIDER = "openai";
    delete process.env.OPENAI_API_KEY;
    for (let i = 8; i < 20; i++) expect((await ask()).status).toBe(200);
    const limit = await ask();
    expect(limit.status).toBe(429);
    expect(Number(limit.headers.get("retry-after"))).toBeGreaterThan(0);
  } finally {
    globalThis.fetch = originalFetch;
    process.env = original;
  }
});
