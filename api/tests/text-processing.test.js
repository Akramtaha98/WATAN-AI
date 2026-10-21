import assert from 'node:assert/strict';
import test from 'node:test';
import translate from '../translate.js';
import chat, {mapBackend} from '../chat.js';
function response() {return {code:0,status(code){this.code=code;return this},json(data){this.data=data;return this}};}

test('translation validates its source and target before any backend request',async()=>{
  for(const body of [{text:''},{text:'Ali di rumah.',target_language:'xx'},{text:'x'.repeat(4001)}]) {
    const r=response();await translate({method:'POST',body,headers:{}},r);assert.equal(r.code,422);
  }
  const r=response();await translate({method:'GET',headers:{}},r);assert.equal(r.code,405);
});

test('translation forwards only supplied text to the authenticated backend and never a provider fallback',async()=>{
  const oldEnv={url:process.env.RAG_BACKEND_URL,key:process.env.GATEWAY_TOKEN};const oldFetch=global.fetch;
  process.env.RAG_BACKEND_URL='https://backend.test';process.env.GATEWAY_TOKEN='test-secret';
  try {
    let sent;
    global.fetch=async(url,options)=>{sent={url,options};return {ok:true,json:async()=>({translation:'Ali is at home.',fallback_used:false})}};
    const r=response();await translate({method:'POST',body:{text:'Ali di rumah.',history:[{content:'RM999'}]},headers:{}},r);
    assert.equal(r.code,200);assert.equal(r.data.translation,'Ali is at home.');
    assert.equal(sent.url,'https://backend.test/api/translate');
    assert.deepEqual(JSON.parse(sent.options.body),{text:'Ali di rumah.',target_language:'en'});
    assert.equal(sent.options.headers['X-Gateway-Token'],'test-secret');
    global.fetch=async()=>({ok:false,status:503,json:async()=>({detail:'backend details'})});
    const failed=response();await translate({method:'POST',body:{text:'Ali di rumah.'},headers:{}},failed);assert.equal(failed.code,503);
    assert.doesNotMatch(JSON.stringify(failed.data),/test-secret|backend details/);
  } finally {
    global.fetch=oldFetch;
    for(const [name,value] of [['RAG_BACKEND_URL',oldEnv.url],['GATEWAY_TOKEN',oldEnv.key]])if(value===undefined)delete process.env[name];else process.env[name]=value;
  }
});

test('isolated text transformations are labelled without search, cache, or invented source evidence',()=>{
  const result=mapBackend({answer:'Ali is at home.',intent:'TEXT_TRANSFORMATION',retrieval_source:'user_text',sources:[]},'Translate',{});
  assert.equal(result.provider,'isolated-text-processing');assert.equal(result.answer_mode,'reading');
  assert.equal(result.search_performed,false);assert.deepEqual(result.sources,[]);assert.equal(result.cached,false);
});


test('an unconfigured text operation fails closed without a legacy provider answer',async()=>{
  const oldUrl=process.env.RAG_BACKEND_URL;const oldKey=process.env.OPENROUTER_API_KEY;const oldFetch=global.fetch;
  delete process.env.RAG_BACKEND_URL;process.env.OPENROUTER_API_KEY='test-only';
  let fetched=false;global.fetch=async()=>{fetched=true;throw new Error('No provider should receive the text')};
  try {
    const r=response();await chat({method:'POST',body:{question:'Translate to English: Ali di rumah.'},headers:{'x-forwarded-for':'text-isolation-test'}},r);
    assert.equal(r.code,503);assert.equal(fetched,false);assert.equal(r.data.answer,undefined);
  } finally {global.fetch=oldFetch;if(oldUrl===undefined)delete process.env.RAG_BACKEND_URL;else process.env.RAG_BACKEND_URL=oldUrl;if(oldKey===undefined)delete process.env.OPENROUTER_API_KEY;else process.env.OPENROUTER_API_KEY=oldKey;}
});
