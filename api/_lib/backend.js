// Server-only transport. Never forward browser credentials or expose the gateway secret.
export const backendBase = () => String(process.env.RAG_BACKEND_URL || '').replace(/\/+$/, '');
export async function backendRequest(path, { body, ip = '', fetcher = fetch } = {}) {
  const base = backendBase();
  if (!base) return null;
  if (!process.env.GATEWAY_TOKEN) throw Object.assign(new Error('Backend gateway is not configured.'), { statusCode: 503 });
  const timeout = Math.min(50_000, Math.max(1000, Number(process.env.RAG_TIMEOUT_MS) || 50_000));
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeout);
  try {
    const response = await fetcher(`${base}/api/${path}`, {
      method: body === undefined ? 'GET' : 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Gateway-Token': process.env.GATEWAY_TOKEN,
        ...(body?.image != null ? {'X-Image-Upload':'1'} : {}),
        ...(ip ? { 'X-Client-IP': ip.slice(0, 64) } : {}) },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }), signal: controller.signal,
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const statusCode = [400, 413, 422, 429].includes(response.status) ? response.status : 503;
      const detail = statusCode === 429 ? 'Terlalu banyak permintaan. Cuba lagi sebentar.'
        : statusCode === 422 ? 'Permintaan tidak sah. Sila semak input anda.'
        : 'Perkhidmatan belum tersedia. Sila cuba lagi sebentar.';
      throw Object.assign(new Error(detail), { statusCode });
    }
    return data;
  } catch (error) {
    if (error.statusCode) throw error;
    throw Object.assign(new Error('Perkhidmatan belum tersedia. Sila cuba lagi sebentar.'), { statusCode: 503 });
  } finally { clearTimeout(timer); }
}
export function clientIp(request) {
  return String(request.headers['x-forwarded-for'] || request.socket?.remoteAddress || 'unknown').split(',')[0].trim();
}
