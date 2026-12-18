// Run with: npm test   (Node built-in test runner; Node 24 runs TypeScript files directly)
import assert from "node:assert/strict";
import { test } from "node:test";

import { safeNext } from "./safe-next.ts";

test("keeps paths on this site", () => {
  assert.equal(safeNext("/applications/12"), "/applications/12");
  assert.equal(safeNext("/opportunities?q=ai&page=2"), "/opportunities?q=ai&page=2");
  assert.equal(safeNext(["/saved", "/admin"]), "/saved");
});

test("falls back when nothing is given", () => {
  assert.equal(safeNext(undefined), "/dashboard");
  assert.equal(safeNext(""), "/dashboard");
});

test("blocks open redirects to other sites", () => {
  for (const attack of [
    "https://evil.example",
    "//evil.example",
    "/\\evil.example",
    "\\\\evil.example",
    "/\t/evil.example",
    "/\n/evil.example",
    "javascript:alert(1)",
    "evil.example",
  ]) {
    assert.equal(safeNext(attack), "/dashboard", attack);
  }
});
