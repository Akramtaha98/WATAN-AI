import assert from "node:assert/strict";
import test from "node:test";
import { createChatResponse, createTranslationResponse, DEFAULT_FREE_MODEL, DEFAULT_MODEL } from "../_lib/chat-core.js";

function response(content) {
  return {
    ok: true,
    status: 200,
    json: async () => ({ choices: [{ message: { content } }] }),
  };
}

test("Qwen3 answers from retrieved context and judges answer quality", async () => {
  const calls = [];
  const fetcher = async (_url, options) => {
    calls.push(JSON.parse(options.body));
    return calls.length === 1
      ? response("<think>private</think>'Ialah' digunakan sebelum frasa nama.")
      : response('{"overall":91,"grounding":95,"relevance":92,"completeness":84,"language":93,"note":"Tepat dan jelas."}');
  };
  const result = await createChatResponse(
    {
      question: "Dan contoh pula?",
      history: [{ role: "user", content: "Apakah perbezaan ialah dan adalah?" }],
    },
    { fetcher, env: { AI_GATEWAY_API_KEY: "test-token" } },
  );

  assert.equal(calls.length, 2);
  assert.equal(calls[0].model, DEFAULT_MODEL);
  assert.match(calls[0].messages[1].content, /Apakah perbezaan ialah dan adalah/);
  assert.doesNotMatch(result.answer, /private|think/i);
  assert.equal(result.quality_score, 91);
  assert.equal(result.quality_label, "Sangat baik");
  assert.deepEqual(result.quality_breakdown, {
    grounding: 95,
    relevance: 92,
    completeness: 84,
    language: 93,
  });
  assert.equal(result.question_type, "follow_up");
  assert.equal(result.thinking_mode, "thinking");
  assert.equal(result.reasoning_depth, "standard");
  assert.match(calls[0].messages[0].content, /\/think/);
  assert.ok(result.sources.length > 0);
});

test("hard multi-rule questions use Qwen3 thinking mode and six references", async () => {
  const calls = [];
  const fetcher = async (_url, options) => {
    const body = JSON.parse(options.body);
    calls.push(body);
    return calls.length === 1
      ? response("Ayat yang betul ialah 'Para pelajar diminta mengulang kaji nota mereka supaya lulus.'")
      : response('{"overall":94,"grounding":96,"relevance":95,"completeness":92,"language":93,"note":"Semua pembetulan disokong rujukan."}');
  };

  const result = await createChatResponse(
    { question: "Betulkan dan jelaskan kesalahan dalam ayat 'Para pelajar-pelajar di minta untuk mengulangkaji nota-nota mereka supaya agar lulus'." },
    { fetcher, env: { OPENROUTER_API_KEY: "free-test-key" } },
  );

  assert.equal(calls[0].max_tokens, 1000);
  assert.deepEqual(calls[0].reasoning, { effort: "medium", exclude: true });
  assert.match(calls[0].messages[0].content, /\/think/);
  assert.match(calls[0].messages[0].content, /penaakulan lebih teliti/i);
  assert.equal(result.thinking_mode, "deep");
  assert.equal(result.reasoning_depth, "deep");
  assert.equal(result.question_type, "correction");
  assert.equal(result.context_count, 6);
  assert.equal(result.sources.length, 6);
});

test("simple questions automatically use standard thinking rather than forced deep mode", async () => {
  const calls = [];
  const fetcher = async (_url, options) => {
    calls.push(JSON.parse(options.body));
    return calls.length === 1
      ? response("Tanda soal digunakan pada akhir ayat tanya selepas semakan rujukan.")
      : response('{"overall":92,"grounding":94,"relevance":93,"completeness":88,"language":94}');
  };

  const result = await createChatResponse(
    { question: "Apakah fungsi tanda soal?", reasoning_mode: "deep" },
    { fetcher, env: { OPENROUTER_API_KEY: "free-test-key" } },
  );

  assert.equal(calls[0].max_tokens, 700);
  assert.deepEqual(calls[0].reasoning, { effort: "low", exclude: true });
  assert.match(calls[0].messages[0].content, /\/think/);
  assert.equal(result.thinking_mode, "thinking");
  assert.equal(result.reasoning_requested, false);
  assert.equal(result.context_count, 4);
});

test("Qwen receives relevant likes and corrections as non-authoritative guidance", async () => {
  const calls = [];
  const fetcher = async (_url, options) => {
    calls.push(JSON.parse(options.body));
    return calls.length === 1
      ? response("Tanda soal digunakan pada akhir ayat tanya langsung.")
      : response('{"overall":90,"grounding":92,"relevance":91,"completeness":86,"language":93}');
  };
  const result = await createChatResponse({
    question: "Apakah fungsi tanda soal?",
    feedback_memory: [{
      rating: "unhelpful",
      question: "Apakah fungsi tanda soal?",
      answer: "Jawapan salah.",
      correction: "Tanda soal digunakan pada akhir ayat tanya langsung.",
    }],
  }, { fetcher, env: { OPENROUTER_API_KEY: "free-test-key" } });
  assert.match(calls[0].messages[1].content, /Pembetulan pengguna: Tanda soal digunakan/);
  assert.match(calls[0].messages[0].content, /bukan sebagai sumber fakta/i);
  assert.equal(result.feedback_memory_used, 1);
});

test("an exact saved correction remains useful during a Qwen outage", async () => {
  const result = await createChatResponse({
    question: "Apakah fungsi tanda soal?",
    feedback_memory: [{
      rating: "unhelpful",
      question: "Apakah fungsi tanda soal?",
      answer: "Jawapan salah.",
      correction: "Tanda soal digunakan pada akhir ayat tanya langsung.",
    }],
  }, { env: {} });
  assert.equal(result.provider, "browser-feedback-memory");
  assert.equal(result.feedback_memory_used, 1);
  assert.match(result.answer, /pembetulan yang anda simpan/i);
});

test("judge values are clamped and missing credentials use the local dataset", async () => {
  const fetcher = async (_url, options) => {
    const body = JSON.parse(options.body);
    return body.max_tokens > 300
      ? response("Jawapan ringkas.")
      : response('{"overall":999,"grounding":-5,"relevance":80,"completeness":70,"language":90}');
  };
  const result = await createChatResponse(
    { question: "Apakah fungsi tanda soal?" },
    { fetcher, env: {}, token: "oidc-header-token" },
  );
  assert.equal(result.quality_score, 100);
  assert.equal(result.quality_breakdown.grounding, 0);
  const fallback = await createChatResponse({ question: "Apakah fungsi tanda soal?" }, { fetcher, env: {} });
  assert.equal(fallback.fallback_used, true);
  assert.equal(fallback.provider, "local-dataset-fallback");
  assert.match(fallback.answer, /tanda soal/i);
});

test("OpenRouter uses the free Qwen3 model when its key is configured", async () => {
  const calls = [];
  const fetcher = async (url, options) => {
    calls.push({ url, options, body: JSON.parse(options.body) });
    return calls.length === 1
      ? response("Warisan budaya ialah peninggalan bernilai daripada generasi terdahulu.")
      : response('{"overall":88,"grounding":90,"relevance":90,"completeness":82,"language":92}');
  };

  const result = await createChatResponse(
    { question: "Apakah maksud warisan budaya?" },
    { fetcher, env: { OPENROUTER_API_KEY: "free-test-key" } },
  );

  assert.equal(result.model, DEFAULT_FREE_MODEL);
  assert.equal(calls[0].url, "https://openrouter.ai/api/v1/chat/completions");
  assert.equal(calls[0].body.model, DEFAULT_FREE_MODEL);
  assert.deepEqual(calls[0].body.reasoning, { effort: "low", exclude: true });
  assert.equal(calls[0].options.headers.Authorization, "Bearer free-test-key");
});

test("the trained Warisan adapter endpoint takes priority and keeps reasoning private", async () => {
  const calls = [];
  const fetcher = async (url, options) => {
    calls.push({ url, options, body: JSON.parse(options.body) });
    return calls.length === 1
      ? response("<think>private adapter reasoning</think>‘Saya ialah Hakim’ ialah bentuk yang tepat sebelum frasa nama.")
      : response('{"overall":95,"grounding":97,"relevance":96,"completeness":91,"language":95}');
  };

  const result = await createChatResponse(
    { question: "Saya adalah Hakim atau Saya ialah Hakim? Jelaskan." },
    {
      fetcher,
      env: {
        FINETUNED_API_BASE: "https://model.example.test/v1/",
        FINETUNED_API_KEY: "private-model-token",
        FINETUNED_MODEL: "warisan-qwen3-14b-ft",
        OPENROUTER_API_KEY: "backup-key",
      },
    },
  );

  assert.equal(calls[0].url, "https://model.example.test/v1/chat/completions");
  assert.equal(calls[0].body.model, "warisan-qwen3-14b-ft");
  assert.equal(calls[0].options.headers.Authorization, "Bearer private-model-token");
  assert.equal(result.provider, "warisan-qwen3-finetuned");
  assert.equal(result.model, "warisan-qwen3-14b-ft");
  assert.doesNotMatch(result.answer, /private adapter reasoning|<think>/i);
  assert.equal(result.thinking_mode, "deep");
});

test("empty thinking responses are retried before returning the final answer", async () => {
  let calls = 0;
  const fetcher = async (_url, options) => {
    calls += 1;
    const body = JSON.parse(options.body);
    if (calls === 1) return response("");
    if (body.max_tokens > 300) return response("Ayat itu dibetulkan selepas semakan teliti.");
    return response('{"overall":86,"grounding":88,"relevance":87,"completeness":83,"language":90}');
  };

  const result = await createChatResponse(
    { question: "Betulkan dan jelaskan semua kesalahan dalam ayat ini supaya lebih tepat." },
    { fetcher, env: { OPENROUTER_API_KEY: "free-test-key" } },
  );

  assert.equal(calls, 3);
  assert.equal(result.answer, "Ayat itu dibetulkan selepas semakan teliti.");
  assert.equal(result.thinking_mode, "deep");
});

test("temporary provider limits are retried before succeeding", async () => {
  let calls = 0;
  const fetcher = async () => {
    calls += 1;
    if (calls < 3) {
      return {
        ok: false,
        status: 429,
        json: async () => ({ error: { message: "Provider returned error" } }),
      };
    }
    return calls === 3
      ? response("Jawapan selepas percubaan semula.")
      : response('{"overall":80,"grounding":80,"relevance":80,"completeness":80,"language":80}');
  };

  const result = await createChatResponse(
    { question: "Apakah fungsi tanda soal?" },
    { fetcher, env: { OPENROUTER_API_KEY: "free-test-key" } },
  );

  assert.equal(calls, 4);
  assert.equal(result.answer, "Jawapan selepas percubaan semula.");
});

test("permanent provider limits fall back to a grounded dataset answer", async () => {
  let calls = 0;
  const fetcher = async () => {
    calls += 1;
    return {
      ok: false,
      status: 429,
      json: async () => ({ error: { message: "Provider returned error" } }),
    };
  };

  const result = await createChatResponse(
    { question: "Apakah fungsi tanda soal?", reasoning_mode: "deep" },
    { fetcher, env: { OPENROUTER_API_KEY: "free-test-key" } },
  );

  assert.equal(calls, 3);
  assert.equal(result.fallback_used, true);
  assert.equal(result.provider, "local-dataset-fallback");
  assert.equal(result.model, "local-dataset");
  assert.equal(result.thinking_mode, "retrieval");
  assert.equal(result.context_count, 4);
  assert.match(result.answer, /tanda soal/i);
});

test("greetings work locally without Qwen credentials or irrelevant sources", async () => {
  const result = await createChatResponse({ question: "hi" }, { env: {} });
  assert.equal(result.fallback_used, true);
  assert.match(result.answer, /Hai!|Warisan/);
  assert.equal(result.context_count, 0);
  assert.equal(result.quality_score, null);
  assert.deepEqual(result.sources, []);
});

test("Qwen translates a Malay answer into English without exposing reasoning", async () => {
  let requestBody;
  const fetcher = async (_url, options) => {
    requestBody = JSON.parse(options.body);
    return response("<think>private translation reasoning</think>A question mark is placed at the end of a direct question.");
  };
  const result = await createTranslationResponse(
    { text: "Tanda soal diletakkan pada akhir ayat tanya langsung." },
    { fetcher, env: { OPENROUTER_API_KEY: "free-test-key" } },
  );
  assert.equal(result.translation, "A question mark is placed at the end of a direct question.");
  assert.equal(result.model, DEFAULT_FREE_MODEL);
  assert.match(requestBody.messages[0].content, /Malay-to-English/);
  assert.doesNotMatch(result.translation, /think|private/i);
});

test("translation falls back locally when Qwen is unavailable", async () => {
  const fetcher = async () => ({
    ok: false,
    status: 429,
    json: async () => ({ error: { message: "Provider returned error" } }),
  });
  const result = await createTranslationResponse(
    { text: "Tanda soal diletakkan pada akhir ayat tanya langsung. Contohnya, 'Bilakah mesyuarat itu akan bermula?'" },
    { fetcher, env: { OPENROUTER_API_KEY: "free-test-key" } },
  );
  assert.equal(result.fallback_used, true);
  assert.equal(result.provider, "local-translation-fallback");
  assert.match(result.translation, /question mark is placed at the end of a direct question/i);
  assert.match(result.translation, /When will the meeting begin\?/i);
});
