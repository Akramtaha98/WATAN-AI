import { createChatResponse } from "./_lib/chat-core.js";


async function callRagBackend(body) {
  const base = String(process.env.RAG_BACKEND_URL || "").replace(/\/+$/, "");
  if (!base) return null;
  const question = String(body?.question || "").replace(/\s+/g, " ").trim();
  if (question.length < 2 || question.length > 2000) return null;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 50_000);
  try {
    const r = await fetch(`${base}/api/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
      signal: controller.signal,
    });
    if (!r.ok) throw new Error(`RAG backend HTTP ${r.status}`);
    const d = await r.json();
    if (!d || typeof d.answer !== "string" || !d.answer.trim()) throw new Error("RAG backend empty answer");
    const sources = Array.isArray(d.sources) ? d.sources : [];
    return {
      answer: d.answer,
      question,
      top_score: Number(d.top_score ?? 0),
      quality_score: null,
      quality_label: "",
      quality_breakdown: null,
      evaluation_note: "",
      used_hyde: Boolean(d.used_hyde),
      expanded: Boolean(d.expanded),
      question_type: d.question_type || "general",
      thinking_mode: d.thinking_mode || "direct",
      reasoning_depth: "standard",
      reasoning_requested: body?.reasoning_mode === "deep",
      fallback_used: false,
      feedback_memory_used: 0,
      context_count: sources.length,
      model: d.model || "warisan",
      provider: "warisan-rag",
      dataset_mode: "dbp-chroma",
      sources: sources.map((x, i) => ({
        index: x.index ?? i + 1,
        preview: String(x.preview || "").slice(0, 320),
        category: x.category || "",
      })),
    };
  } catch (error) {
    console.error("RAG backend failed, falling back:", error?.message || error);
    return null;
  } finally {
    clearTimeout(timer);
  }
}

const windows = new Map();
const WINDOW_MS = 60_000;
const MAX_REQUESTS = 12;

function allowed(ip) {
  const now = Date.now();
  const previous = windows.get(ip) || [];
  const active = previous.filter((timestamp) => now - timestamp < WINDOW_MS);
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
    const oidcToken = request.headers["x-vercel-oidc-token"];
    const result = (await callRagBackend(request.body)) || (await createChatResponse(request.body, { token: oidcToken }));
    return response.status(200).json(result);
  } catch (error) {
    console.error("Qwen3 request failed:", error?.message || error);
    const status = Number(error.statusCode) || 503;
    const detail = status < 500 ? error.message : "Qwen3 belum tersedia. Sila cuba lagi sebentar.";
    return response.status(status).json({ detail });
  }
}
