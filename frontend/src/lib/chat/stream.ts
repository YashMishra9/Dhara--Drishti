import type { ChatApiResponse } from "./types";
export async function readAnswer(
  response: Response,
  update: (text: string) => void,
) {
  if (!response.headers.get("content-type")?.includes("application/x-ndjson"))
    return response.json();
  const reader = response
    .body!.pipeThrough(new TextDecoderStream())
    .getReader();
  let buffer = "",
    reply = "";
  try {
    while (true) {
      const next = await reader.read();
      if (next.done) throw Error("incomplete");
      buffer += next.value;
      const lines = buffer.split("\n");
      buffer = lines.pop()!;
      for (const line of lines) {
        const event = JSON.parse(line);
        if (event.delta) {
          reply += event.delta;
          update(reply);
        }
        if (event.done && reply)
          return { ...event.done, reply } as ChatApiResponse;
      }
    }
  } finally {
    await reader.cancel();
  }
}
