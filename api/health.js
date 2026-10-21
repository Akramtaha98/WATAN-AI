import { backendBase, backendRequest } from './_lib/backend.js';
export default async function handler(request, response) {
  if (request.method !== 'GET') return response.status(405).json({ detail: 'Method not allowed.' });
  if (!backendBase()) return response.status(503).json({ status: 'degraded', mode: 'unconfigured', model_ready: false, database_ready: false });
  try {
    const data = await backendRequest('health');
    const ready = data.status === 'ready' && data.dbp_model_loaded && data.retrieval?.dbp_dense;
    return response.status(ready ? 200 : 503).json({ status: ready ? 'ready' : 'degraded',
      database_ready: Boolean(data.retrieval?.dbp_dense), model_ready: Boolean(data.dbp_model_loaded),
      model: data.model, provider: 'H200 · vLLM', collection: data.collection, records: data.records,
      mode: 'h200-rag', api_version: data.api_version, prompt_version: data.prompt_version, release_build: data.release_build, evaluation: data.evaluation, capabilities: data.capabilities });
  } catch {
    return response.status(503).json({ status: 'degraded', mode: 'h200-rag', model_ready: false, database_ready: false });
  }
}
