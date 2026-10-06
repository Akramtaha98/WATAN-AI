export default async function handler(request, response) {
  if (request.method !== "POST") return response.status(405).json({ detail: "Kaedah tidak dibenarkan." });
  const base = process.env.OCR_BACKEND_URL?.replace(/\/+$/, "");
  if (!base) return response.status(503).json({ detail: "OCR H200 belum dikonfigurasi." });
  const { image, language = "ms" } = request.body || {};
  if (typeof image !== "string" || image.length > 4_000_000 || !["ms", "ch"].includes(language)) {
    return response.status(422).json({ detail: "Gambar atau bahasa tidak sah." });
  }
  try {
    const upstream = await fetch(`${base}/api/ocr`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...(process.env.OCR_API_KEY ? { Authorization: `Bearer ${process.env.OCR_API_KEY}` } : {}) },
      body: JSON.stringify({ image, language }),
      signal: AbortSignal.timeout(55000),
    });
    return response.status(upstream.status).json(await upstream.json());
  } catch {
    return response.status(503).json({ detail: "OCR H200 belum tersedia." });
  }
}
