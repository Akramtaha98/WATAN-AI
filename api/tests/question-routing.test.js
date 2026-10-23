import test from "node:test";
import assert from "node:assert/strict";
import handler from "../chat.js";
import { directAnswerFor, directResponse } from "../_lib/question-routing.js";

test("reviewed common question has a short answer and no search or citations", () => {
  const result = directResponse({ question: "Apakah fungsi tanda soal?" });
  assert.match(result.answer, /akhir ayat tanya/);
  assert.equal(result.search_performed, false);
  assert.deepEqual(result.sources, []);
  assert.equal(result.answer_mode, "direct");
});
test("explicit research, context, hard and unrecognized questions cannot bypass grounding", () => {
  for (const body of [
    { question: "Apakah fungsi tanda soal? Berikan rujukan." },
    { question: "Apakah fungsi tanda soal?", context: "Petikan yang disediakan pengguna." },
    { question: "Apakah fungsi tanda soal?", reasoning_mode: "deep" },
    { question: "Apakah fungsi tanda soal?", history: [{role:"user",content:"Bandingkan dengan tanda seru"}] },
    { question: "Betulkah ejaan mengulangkaji dan keretapi?" },
    { question: "Semak peraturan terkini DBP" },
    { question: "Jelaskan sesuatu yang tidak diketahui" },
  ]) assert.equal(directAnswerFor(body), null);
});
test("live gateway direct branch never invokes backend fetch", async () => {
  const oldFetch = globalThis.fetch;
  globalThis.fetch = () => { throw new Error("backend must not be called"); };
  let status, payload;
  const res = {status(n){status=n;return this;},json(x){payload=x;return this;}};
  try {
    await handler({method:"POST",headers:{"x-forwarded-for":"routing-test"},body:{question:"Apakah fungsi tanda soal?"}},res);
    assert.equal(status,200);
    assert.equal(payload.search_performed,false);
  } finally {globalThis.fetch=oldFetch;}
});

test('provided context reaches backend even when question matches a direct starter', async () => {
  const oldFetch=globalThis.fetch, oldUrl=process.env.RAG_BACKEND_URL, oldToken=process.env.GATEWAY_TOKEN;
  process.env.RAG_BACKEND_URL='https://backend.example';process.env.GATEWAY_TOKEN='test-only';
  let payload;
  globalThis.fetch=async (_url, options) => {
    const body=JSON.parse(options.body);
    assert.equal(body.context,'Tanda soal menandakan ayat tanya.');
    return {ok:true,status:200,json:async()=>({answer:'Menurut petikan, tanda soal menandakan ayat tanya.',retrieval_source:'user_passage',intent:'READING_COMPREHENSION'})};
  };
  try {
    await handler({method:'POST',headers:{'x-forwarded-for':'context-forward-test'},body:{question:'Apakah fungsi tanda soal?',context:'Tanda soal menandakan ayat tanya.'}}, {status(n){assert.equal(n,200);return this;},json(x){payload=x;return this;}});
    assert.equal(payload.answer_mode,'reading');assert.equal(payload.search_performed,false);
  } finally {
    globalThis.fetch=oldFetch;
    for (const [key,value] of [['RAG_BACKEND_URL',oldUrl],['GATEWAY_TOKEN',oldToken]]) {if(value===undefined) delete process.env[key];else process.env[key]=value;}
  }
});


test("configured gateway gives approved backend corrections precedence over local starter answers", async () => {
  const oldFetch=globalThis.fetch, oldUrl=process.env.RAG_BACKEND_URL, oldToken=process.env.GATEWAY_TOKEN;
  process.env.RAG_BACKEND_URL='https://backend.example';process.env.GATEWAY_TOKEN='test-only';
  globalThis.fetch=async () => ({ok:true,status:200,json:async()=>({answer:'Pembetulan yang diluluskan.',retrieval_source:'approved_feedback',model_used:'human-verified'})});
  try {
    await handler({method:'POST',headers:{'x-forwarded-for':'approved-starter-test'},body:{question:'Apakah fungsi tanda soal?'}}, {status(n){assert.equal(n,200);return this;},json(x){assert.equal(x.answer,'Pembetulan yang diluluskan.');return this;}});
  } finally {
    globalThis.fetch=oldFetch;
    for (const [key,value] of [['RAG_BACKEND_URL',oldUrl],['GATEWAY_TOKEN',oldToken]]) {if(value===undefined) delete process.env[key];else process.env[key]=value;}
  }
});
