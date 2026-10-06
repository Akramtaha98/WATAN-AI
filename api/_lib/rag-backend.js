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
    const payload = await upstream.json();
    response.status(upstream.status).json(payload);
  } catch {
    response.status(503).json({ detail: "Pelayan RAG belum tersedia. Sila cuba lagi sebentar." });
  }
  return true;
}
