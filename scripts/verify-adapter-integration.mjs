#!/usr/bin/env node

import assert from "node:assert/strict";
import { open, readFile, stat } from "node:fs/promises";
import path from "node:path";
import { createChatResponse } from "../api/_lib/chat-core.js";

function option(name) {
  const index = process.argv.indexOf(name);
  return index >= 0 ? process.argv[index + 1] : undefined;
}

async function validateAdapter(adapterPath) {
  assert.ok(adapterPath, "--adapter is required");
  const configPath = path.join(adapterPath, "adapter_config.json");
  const weightsPath = path.join(adapterPath, "adapter_model.safetensors");
  const tokenizerPath = path.join(adapterPath, "tokenizer.json");
  const config = JSON.parse(await readFile(configPath, "utf8"));
  assert.match(String(config.base_model_name_or_path || ""), /qwen3-14b/i);
  assert.equal(String(config.peft_type || "").toUpperCase(), "LORA");

  const weights = await stat(weightsPath);
  assert.ok(weights.size > 1_000_000, "adapter weights are missing or truncated");
  const tokenizer = await stat(tokenizerPath);
  assert.ok(tokenizer.size > 1_000, "tokenizer.json is missing or truncated");
  JSON.parse(await readFile(tokenizerPath, "utf8"));

  const handle = await open(weightsPath, "r");
  try {
    const lengthBuffer = Buffer.alloc(8);
    await handle.read(lengthBuffer, 0, 8, 0);
    const headerLength = Number(lengthBuffer.readBigUInt64LE());
    assert.ok(headerLength > 2 && headerLength < weights.size - 8, "invalid safetensors header length");
    const headerBuffer = Buffer.alloc(headerLength);
    await handle.read(headerBuffer, 0, headerLength, 8);
    const header = JSON.parse(headerBuffer.toString("utf8"));
    const tensors = Object.keys(header).filter((key) => key !== "__metadata__");
    assert.ok(tensors.length > 0, "safetensors file contains no tensors");
  } finally {
    await handle.close();
  }
  console.log("ADAPTER VALIDATION PASSED");
}

async function validateApiRouting() {
  const calls = [];
  const fetcher = async (url, options) => {
    calls.push({ url, options, body: JSON.parse(options.body) });
    return {
      ok: true,
      status: 200,
      json: async () => ({
        choices: [{
          message: {
            content: calls.length === 1
              ? "<think>private reasoning</think>‘Saya ialah Hakim’ ialah bentuk yang tepat sebelum frasa nama."
              : '{"overall":95,"grounding":97,"relevance":96,"completeness":91,"language":95}',
          },
        }],
      }),
    };
  };
  const result = await createChatResponse(
    { question: "Saya adalah Hakim atau Saya ialah Hakim? Jelaskan mengikut tatabahasa DBP." },
    {
      fetcher,
      env: {
        FINETUNED_API_BASE: "https://model.example.test/v1",
        FINETUNED_API_KEY: "test-token",
        FINETUNED_MODEL: "warisan-qwen3-14b-ft",
        OPENROUTER_API_KEY: "backup-token",
      },
    },
  );
  assert.equal(calls[0].url, "https://model.example.test/v1/chat/completions");
  assert.equal(calls[0].body.model, "warisan-qwen3-14b-ft");
  assert.equal(calls[0].options.headers.Authorization, "Bearer test-token");
  assert.equal(result.provider, "warisan-qwen3-finetuned");
  assert.doesNotMatch(result.answer, /private reasoning|<think>/i);
  console.log("ADAPTER API ROUTING PASSED");
}

const checkAdapter = process.argv.includes("--check-adapter");
const checkRouting = process.argv.includes("--check-api-routing");
if (!checkAdapter && !checkRouting) throw new Error("choose --check-adapter or --check-api-routing");
if (checkAdapter) await validateAdapter(option("--adapter"));
if (checkRouting) await validateApiRouting();
