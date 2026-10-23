import { backendRequest, backendBase, clientIp } from './_lib/backend.js';
export default async function handler(request, response) {
  if (request.method !== 'POST') return response.status(405).json({ detail: 'Kaedah tidak dibenarkan.' });
  try {
    if (!backendBase()) return response.status(503).json({ detail: 'Maklum balas belum tersedia.' });
    const result = await backendRequest('preferences', { body: request.body, ip: clientIp(request) });
    return response.status(200).json(result);
  } catch (error) { return response.status(error.statusCode || 503).json({ detail: error.message }); }
}
