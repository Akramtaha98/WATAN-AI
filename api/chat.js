import { directResponse } from "./_lib/question-routing.js";
import { backendRequest } from "./_lib/backend.js";
import { createChatResponse } from "./_lib/chat-core.js";

// Response contract v1 (same field names as the Python backend; legacy names kept for the old UI):
// answer, question, api_version, conversation_id, model, provider, retrieval_method, cached, cache_similarity,
// insufficient_context, top_score, intent, response_time_ms, sources[{index,title,url,excerpt,kind,score,preview,category}]

const BACKEND_TIMEOUT_MS = Number(process.env.RAG_TIMEOUT_MS || 50_000);
const CONV_ID_RE = /^[A-Za-z0-9_-]{1,64}$/;

export function mapBackend(d, question, body) {
  const raw = Array.isArray(d.sources) && d.sources.length ? d.sources : (d.contexts || []);
  const sources = raw.map((x, i) => {
    const excerpt = String(x.excerpt ?? x.snippet ?? "").slice(0, 1200);
    return {
      index: x.index ?? i + 1,
      title: String(x.title || ""),
      reference_type: x.reference_type || "direct",
      record_id: x.record_id || "",
      url: String(x.url || ""),
      excerpt,
      kind: String(x.kind || ""),
      score: typeof x.score === "number" ? x.score : null,
      preview: excerpt,            // legacy field used by the current UI
      category: String(x.kind || ""),
    };
  });
  return {
    api_version: "1",
    answer_mode: "research", search_performed: sources.length > 0 || !["", "none"].includes(d.retrieval_method || d.retrieval_source || ""),
    answer: d.answer,
    question,
    conversation_id: d.conversation_id || (CONV_ID_RE.test(String(body?.conversation_id || "")) ? body.conversation_id : null),
    model: d.model || d.model_used || "",
    provider: "warisan-rag",
    retrieval_method: d.retrieval_method || d.retrieval_source || "",
    cached: Boolean(d.cached),
    cache_similarity: typeof d.cache_similarity === "number" ? d.cache_similarity : null,
    insufficient_context: Boolean(d.insufficient_context),
    top_score: typeof d.top_score === "number" ? d.top_score : null,
    intent: d.intent || "",
    resolved_question: d.resolved_question || "",
    response_time_ms: typeof d.response_time_ms === "number" ? d.response_time_ms : null,
    dataset_mode: "dbp-chroma",
    fallback_used: false,
    sources,
    context_count: sources.length,
    // legacy fields still read by the UI
    quality_score: null, quality_label: "", quality_breakdown: null, evaluation_note: "",
    used_hyde: false, expanded: false, question_type: d.intent || "general", thinking_mode: d.reasoning_mode === "deep" ? "thinking" : "direct",
    reasoning_depth: "standard", reasoning_requested: body?.reasoning_mode === "deep", feedback_memory_used: 0,
  };
}

async function callRagBackend(body, clientIp = "") {
  const base = String(process.env.RAG_BACKEND_URL || "").replace(/\/+$/, "");
  if (!base) return { configured: false };
  const question = String(body?.question || body?.message || "").replace(/\s+/g, " ").trim();
  if (question.length < 2 || question.length > 2000) {
    const e = new Error("Sila masukkan soalan antara 2 hingga 2000 aksara.");
    e.statusCode = 422;
    throw e;
  }
  const payload = { question, use_cache: body?.use_cache !== false };
  if (CONV_ID_RE.test(String(body?.conversation_id || ""))) payload.conversation_id = body.conversation_id;
  if (Array.isArray(body?.history)) {
    payload.history = body.history.slice(-6).map((h) => ({
      role: h?.role,
      content: String(h?.content ?? h?.text ?? "").slice(0, 700),
    })).filter((h) => ["user", "assistant"].includes(h.role) && h.content.trim());
  }
  payload.reasoning_mode = body?.reasoning_mode === "deep" ? "deep" : "auto";
  const d = await backendRequest("chat", { body: payload, ip: clientIp });
  if (!d || typeof d.answer !== "string" || !d.answer.trim()) {
    throw Object.assign(new Error("Perkhidmatan belum tersedia."), { statusCode: 503 });
  }
  return { configured: true, result: mapBackend(d, question, body) };
}

const windows = new Map();
const WINDOW_MS = 60_000;
const MAX_REQUESTS = 12;

function allowed(ip) {
  const now = Date.now();
  const active = (windows.get(ip) || []).filter((t) => now - t < WINDOW_MS);
  if (active.length >= MAX_REQUESTS) return false;
  active.push(now);
  windows.set(ip, active);
  return true;
}

export default async function handler(request, response) {
  if (request.method !== "POST") return response.status(405).json({ detail: "Kaedah tidak dibenarkan." });
  const ip = String(request.headers["x-forwarded-for"] || request.socket?.remoteAddress || "unknown").split(",")[0].trim();
  if (!allowed(ip)) return response.status(429).json({ detail: "Terlalu banyak permintaan. Cuba lagi sebentar." });
  try {
    const direct = directResponse(request.body);
    if (direct) return response.status(200).json(direct);
    const rag = await callRagBackend(request.body, ip);
    if (rag.result) return response.status(200).json(rag.result);
    if (rag.configured && process.env.ALLOW_DEMO_FALLBACK !== "1") {
      // Never silently answer from the synthetic demo dataset when the real backend is configured but down.
      return response.status(503).json({ detail: "Perkhidmatan Warisan sedang tidak tersedia. Sila cuba lagi sebentar." });
    }
    if (process.env.DEMO_MODE !== "1") return response.status(503).json({ detail: "Backend belum dikonfigurasi." });
    const oidcToken = request.headers["x-vercel-oidc-token"];
    const demo = await createChatResponse(request.body, { token: oidcToken });
    return response.status(200).json({ api_version: "1", cached: false, retrieval_method: "demo-fixtures",
      insufficient_context: false, conversation_id: null, ...demo });
  } catch (error) {
    console.error("chat request failed:", error?.message || error);
    const status = Number(error.statusCode) || 503;
    const detail = status < 500 ? error.message : "Perkhidmatan belum tersedia. Sila cuba lagi sebentar.";
    return response.status(status).json({ detail });
  }
}
