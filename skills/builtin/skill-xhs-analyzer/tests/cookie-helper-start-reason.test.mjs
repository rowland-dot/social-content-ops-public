// The cookie helper's "not running" reason points at the reader-browser tool's start, never at a start script
// that belongs to another project (issue 255).
//
// Run:  node --test tests/cookie-helper-start-reason.test.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const helper = readFileSync(new URL("../scripts/xhs-cdp-cookies.mjs", import.meta.url), "utf8");
const reason = helper.split("\n").find((l) => l.includes("scanning browser is not running"));

test("the not-running reason names the reader-browser tool's start", () => {
  assert.ok(reason, "reason line exists");
  assert.match(reason, /reader_browser\.py start/);
});

test("the not-running reason does not name another project's start script", () => {
  assert.doesNotMatch(reason, /SOP|\.bat/);
});
