import assert from "node:assert/strict";
export function origin(value) {
  const url = new URL(value);
  assert.equal(
    url.origin,
    value,
    "Use a bare origin without credentials, paths or query parameters",
  );
  assert(
    url.protocol === "https:" ||
      (url.protocol === "http:" &&
        ["localhost", "127.0.0.1"].includes(url.hostname)),
  );
  return value;
}
