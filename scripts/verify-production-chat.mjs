#!/usr/bin/env node

import assert from "node:assert/strict";

const baseUrl = String(process.env.PRODUCTION_URL || "https://warisanproject.vercel.app").replace(/\/+$/, "");

async function request(path, options = {}) {
  const response = await fetch(`${baseUrl}${path}`, {
    ...options,
    signal: AbortSignal.timeout(45_000),
  });
  const body = await response.json().catch(() => ({}));
  assert.equal(response.ok, true, `${path} returned HTTP ${response.status}`);
  return body;
}

const health = await request("/api/health");
assert.equal(health.status, "ready");
assert.equal(health.database_ready, true);
assert.equal(health.model_ready, true);

if (process.argv.includes("--health-only")) {
  console.log("PRODUCTION HEALTH VERIFIED");
  process.exit(0);
}

const result = await request("/api/chat", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    question: "Apakah fungsi tanda soal?",
    history: [],
    reasoning_mode: "auto",
  }),
});
assert.ok(String(result.answer || "").trim().length >= 20, "chat returned no usable answer");
assert.doesNotMatch(result.answer, /<think>|<\/think>/i, "private reasoning leaked into the answer");
assert.ok(String(result.provider || "").length > 0, "chat response did not identify a provider");
console.log("PRODUCTION CHAT VERIFIED");
