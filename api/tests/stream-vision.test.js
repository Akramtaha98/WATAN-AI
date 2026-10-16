import test from 'node:test';
import assert from 'node:assert/strict';
import {createDelivery} from '../_lib/stream-response.js';
import {directAnswerFor} from '../_lib/question-routing.js';
import {backendRequest} from '../_lib/backend.js';
function sink() {return {output:'',headers:{},status(){return this;},setHeader(k,v){this.headers[k]=v;},write(x){this.output+=x;},end(){this.ended=true;},on(){}};}
test('only completed validated payload is emitted; Unicode remains intact',()=>{
  const res=sink();const writer=createDelivery({body:{stream:true}},res);
  assert.ok(!res.output.includes('delta'));
  writer.success({answer:'Jawapan مرحبا 🌺',sources:[]});
  assert.ok(res.output.includes('event: delta'));assert.ok(res.output.includes('event: result'));assert.ok(res.ended);
});
test('stream failure is explicit and cannot masquerade as a successful answer',()=>{
  const res=sink();createDelivery({body:{stream:true}},res).error(503,'Unavailable');
  assert.ok(res.output.includes('event: error'));assert.ok(!res.output.includes('event: result'));assert.ok(res.ended);
});
test('an attached image bypasses even a familiar direct answer',()=>{
  assert.equal(directAnswerFor({question:'Apakah fungsi tanda soal?',image:'data:image/png;base64,AAAA'}),null);
});
test('image transport uses authenticated bounded-upload marker',async()=>{
  const before={...process.env};process.env.RAG_BACKEND_URL='https://example.test';process.env.GATEWAY_TOKEN='test';
  try {await backendRequest('chat',{body:{image:'data:image/png;base64,AAAA'},fetcher:async(_u,o)=>{
    assert.equal(o.headers['X-Image-Upload'],'1');assert.equal(o.headers['X-Gateway-Token'],'test');return {ok:true,json:async()=>({answer:'ok'})};
  }});} finally {for(const k of ['RAG_BACKEND_URL','GATEWAY_TOKEN']) if(before[k]===undefined)delete process.env[k];else process.env[k]=before[k];}
});

test('image requests cannot silently degrade to text on an older backend',async()=>{
  const {default:handler}=await import('../chat.js');
  const original={...process.env};const originalFetch=globalThis.fetch;const urls=[];
  process.env.RAG_BACKEND_URL='https://example.test';process.env.GATEWAY_TOKEN='test';
  globalThis.fetch=async(url)=>{urls.push(url);return {ok:true,json:async()=>({status:'ready',capabilities:{vision:false}})};};
  try {
    const result={statusCode:0,status(x){this.statusCode=x;return this;},json(x){this.payload=x;return this;}};
    await handler({method:'POST',headers:{'x-forwarded-for':'image-off-test'},body:{question:'Apakah fungsi tanda soal?',image:'data:image/png;base64,AAAA'}},result);
    assert.equal(result.statusCode,503);assert.ok(!result.payload.answer);assert.equal(urls.length,1);assert.ok(urls[0].endsWith('/api/health'));
  } finally {
    globalThis.fetch=originalFetch;for(const k of ['RAG_BACKEND_URL','GATEWAY_TOKEN']) if(original[k]===undefined)delete process.env[k];else process.env[k]=original[k];
  }
});
