import { readAnswerStream, hideReasoning } from "./stream.js";
async function parseResponse(response) {
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || "Permintaan tidak dapat diproses. Sila cuba lagi.");
  }
  return payload;
}

function normalizeSource(x, i) {
  const excerpt = String(x?.excerpt ?? x?.preview ?? x?.snippet ?? "");
  return {
    index: x?.index ?? i + 1,
    title: String(x?.title || ""),
    referenceType: String(x?.reference_type || "direct"),
    recordId: String(x?.record_id || ""),
    url: String(x?.url || ""),
    excerpt,
    kind: String(x?.kind || x?.category || ""),
    score: typeof x?.score === "number" ? x.score : null,
    preview: excerpt,             // kept for components that still read these names
    category: String(x?.kind || x?.category || ""),
  };
}

export function normalizeChatResponse(payload) {
  return {
    answer: hideReasoning(payload?.answer).trim(),
    serviceStatus: payload?.service_status || "ok",
    retryable: payload?.retryable === true,
    answerMode: ["direct", "image", "reading"].includes(payload?.answer_mode) ? payload.answer_mode : "research",
    searchPerformed: payload?.search_performed !== false,
    question: String(payload?.question || "").trim(),
    apiVersion: String(payload?.api_version || ""),
    conversationId: payload?.conversation_id || null,
    cached: Boolean(payload?.cached),
    cacheSimilarity: typeof payload?.cache_similarity === "number" ? payload.cache_similarity : null,
    retrievalMethod: payload?.retrieval_method || "",
    insufficientContext: Boolean(payload?.insufficient_context),
    intent: payload?.intent || "",
    responseTimeMs: typeof payload?.response_time_ms === "number" ? payload.response_time_ms : null,
    topScore: typeof payload?.top_score === "number" ? payload.top_score : null,
    usedHyde: Boolean(payload?.used_hyde),
    expanded: Boolean(payload?.expanded),
    questionType: payload?.question_type || "general",
    thinkingMode: payload?.thinking_mode || "direct",
    reasoningRequested: Boolean(payload?.reasoning_requested),
    fallbackUsed: Boolean(payload?.fallback_used),
    feedbackMemoryUsed: Number.isFinite(Number(payload?.feedback_memory_used)) ? Number(payload.feedback_memory_used) : 0,
    qualityScore: typeof payload?.quality_score === "number" ? payload.quality_score : null,
    qualityLabel: payload?.quality_label || "",
    qualityBreakdown: payload?.quality_breakdown || null,
    evaluationNote: payload?.evaluation_note || "",
    datasetMode: payload?.dataset_mode || "production",
    model: payload?.model || "",
    provider: payload?.provider || "",
    sources: Array.isArray(payload?.sources) ? payload.sources.map(normalizeSource) : [],
  };
}

export async function askQuestion(question, history = [], fetcher = fetch, reasoningMode = "auto", feedbackMemory = [], conversationId = null, options = {}) {
  const response = await fetcher("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, history, reasoning_mode: reasoningMode, feedback_memory: feedbackMemory, conversation_id: conversationId, ...(options.stream ? {stream:true} : {}), ...(options.image ? {image:options.image} : {}) }),
  });
  if (response.ok && response.headers?.get('content-type')?.includes('text/event-stream')) {
    return normalizeChatResponse(await readAnswerStream(response, options.onDelta));
  }
  return normalizeChatResponse(await parseResponse(response));
}

export async function getHealth(fetcher = fetch) {
  const response = await fetcher("/api/health");
  return parseResponse(response);
}

export async function translateAnswer(text, fetcher = fetch) {
  const response = await fetcher("/api/translate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
  });
  const payload = await parseResponse(response);
  return {
    text: String(payload?.translation || "").trim(),
    fallbackUsed: Boolean(payload?.fallback_used),
  };
}

export async function sendFeedback(payload, fetcher = fetch) {
  const response = await fetcher("/api/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseResponse(response);
}

export async function requestPreference(question, history = [], fetcher = fetch) {
  const response = await fetcher('/api/preferences', {method:'POST', headers:{'Content-Type':'application/json'},
    body:JSON.stringify({question, history, use_cache:false, reasoning_mode:'deep'})});
  return parseResponse(response);
}
export async function votePreference(pair_id, choice, fetcher = fetch) {
  const response = await fetcher('/api/preference-vote', {method:'POST', headers:{'Content-Type':'application/json'},
    body:JSON.stringify({pair_id, choice})});
  return parseResponse(response);
}
