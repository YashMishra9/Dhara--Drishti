import { test, expect } from "@playwright/test";
import { POST } from "../src/app/api/chat/route";

test("chat caps untrusted bytes before parsing and never echoes the body", async () => {
  const body = new ReadableStream({
    start(controller) {
      for (let i = 0; i < 3; i++)
        controller.enqueue(new TextEncoder().encode("private".repeat(8000)));
      controller.close();
    },
  });
  const result = await POST(
    new Request("http://localhost/api/chat", {
      method: "POST",
      body,
      duplex: "half",
    }),
  );
  expect(result.status).toBe(413);
  expect(await result.text()).not.toContain("private");
});
