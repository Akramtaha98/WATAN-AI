export async function proxyRag(request, response, path) {
  const base = process.env.RAG_BACKEND_URL?.replace(/\/+$/, "");
  if (!base) return false;
  try {
    const upstream = await fetch(`${base}/api/${path}`, {
      method: request.method || "GET",
      headers: { "Content-Type": "application/json" },
      ...(request.method === "POST" ? { body: JSON.stringify(request.body) } : {}),
      signal: AbortSignal.timeout(path === "health" ? 10000 : 55000),
    });
    let payload = await upstream.json();
    if (upstream.ok && path === "health" && payload.status === "ok") {
      const databaseReady = Boolean(payload.retrieval?.dbp_dense);
      const modelReady = Boolean(payload.vllm && payload.dbp_model_loaded);
      payload = {
        ...payload,
        status: databaseReady && modelReady ? "ready" : "degraded",
        database_ready: databaseReady,
        model_ready: modelReady,
        model: payload.models?.includes("warisan3") ? "warisan3" : "warisan",
      };
    }
    if (upstream.ok && path === "chat" && payload.model_used !== undefined) {
      payload = {
        ...payload,
        question: request.body?.question || "",
        model: payload.model_used,
        provider: "h200-rag",
        question_type: payload.intent,
        sources: (payload.insufficient_context ? [] : payload.contexts || []).map((context, index) => ({
          index: index + 1,
          preview: context.snippet || context.title || "",
          url: context.url,
        })),
      };
    }
    response.status(upstream.status).json(payload);
  } catch {
    response.status(503).json({ detail: "Pelayan RAG belum tersedia. Sila cuba lagi sebentar." });
  }
  return true;
}
