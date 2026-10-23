import { backendRequest, clientIp } from './_lib/backend.js';
export default async function handler(request, response) {
  if (request.method !== 'POST') return response.status(405).json({detail:'Method not allowed.'});
  const text=request.body?.text;
  const target=request.body?.target_language ?? 'en';
  if (typeof text!=='string' || !text.trim() || text.length>4000 || !['ms','en','ar'].includes(target)) return response.status(422).json({detail:'Supply text and a supported target language (ms, en, ar).'});
  try {
    const result=await backendRequest('translate',{body:{text,target_language:target},ip:clientIp(request)});
    if (!result || typeof result.translation!=='string' || !result.translation.trim()) throw Object.assign(new Error('Translation is unavailable.'),{statusCode:503});
    return response.status(200).json(result);
  } catch(error) {return response.status(error.statusCode || 503).json({detail:'Translation could not be verified. Please retry.'});}
}
