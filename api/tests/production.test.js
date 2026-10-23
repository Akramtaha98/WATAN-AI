import test from 'node:test';
import assert from 'node:assert/strict';
import { backendRequest } from '../_lib/backend.js';
import { mapBackend } from '../chat.js';

test('backend transport preserves safe rate-limit errors and authenticates server-side', async () => {
  const original = {...process.env};
  process.env.RAG_BACKEND_URL = 'https://example.test'; process.env.GATEWAY_TOKEN = 'test-only';
  try {
    await assert.rejects(backendRequest('chat', {body: {question: 'Test'}, fetcher: async (_url, options) => {
      assert.equal(options.headers['X-Gateway-Token'], 'test-only');
      return {ok:false,status:429,json:async()=>({detail:'private trace'})};
    }}), error => error.statusCode === 429 && !error.message.includes('private trace'));
    delete process.env.GATEWAY_TOKEN;
    await assert.rejects(backendRequest('chat'), error => error.statusCode === 503);
  } finally {
    for (const key of ['RAG_BACKEND_URL','GATEWAY_TOKEN']) {
      if (original[key] === undefined) delete process.env[key]; else process.env[key] = original[key];
    }
  }
});
test('gateway exposes real model, sources, cache and deep-mode identity', () => {
  const result = mapBackend({answer:'Answer',model_used:'warisan3',reasoning_mode:'deep',cached:true,
    sources:[{title:'DBP',url:'https://prpm.dbp.gov.my/',excerpt:'Evidence',kind:'rule'}]},'Question',{});
  assert.equal(result.model,'warisan3'); assert.equal(result.thinking_mode,'thinking');
  assert.equal(result.sources[0].title,'DBP'); assert.equal(result.cached,true);
});

test('image answers are labelled as image analysis without claiming web search', () => {
  const result=mapBackend({answer:'Kad pelajar.',intent:'IMAGE_UNDERSTANDING',retrieval_source:'user_image',model_used:'watan-vision'},'Question',{});
  assert.equal(result.answer_mode,'image');
  assert.equal(result.search_performed,false);
  assert.equal(result.model,'watan-vision');
  assert.deepEqual(result.sources,[]);
});

test('provided passages are labelled as reading without claiming DBP or web retrieval', () => {
  const result=mapBackend({answer:'Kad pelajar.',intent:'READING_COMPREHENSION',retrieval_source:'user_passage',model_used:'warisan3'},'Question',{});
  assert.equal(result.answer_mode,'reading');
  assert.equal(result.search_performed,false);
  assert.equal(result.provider,'user-provided-context');
  assert.deepEqual(result.sources,[]);
});

test('model general knowledge is labelled separately from retrieved evidence', () => {
  const d=mapBackend({answer:'Penjelasan umum.',model_used:'m',retrieval_source:'general_assistance',contexts:[]},'Soalan',{});
  assert.equal(d.provider,'model-general-assistance');
  assert.equal(d.answer_mode,'direct');
  assert.equal(d.search_performed,false);
  assert.equal(d.sources.length,0);
});

test("temporary service responses preserve operational status and never claim research", () => {
  const result = mapBackend({answer:"Sila cuba lagi.",service_status:"temporary_unavailable",retryable:true,model_used:"none",retrieval_source:"temporary_unavailable",insufficient_context:false}, "Soalan", {});
  assert.equal(result.service_status,"temporary_unavailable");
  assert.equal(result.retryable,true);
  assert.equal(result.answer_mode,"direct");
  assert.equal(result.search_performed,false);
  assert.equal(result.insufficient_context,false);
});
