import test from 'node:test';
import assert from 'node:assert/strict';
import {readAnswerStream, hideReasoning} from '../src/lib/stream.js';
import {askQuestion} from '../src/lib/api.js';
function response(text, width=3) {
  const bytes=new TextEncoder().encode(text); let n=0;
  return new Response(new ReadableStream({pull(c) {if(n>=bytes.length)return c.close();c.enqueue(bytes.slice(n,n+=width));}}), {headers:{'content-type':'text/event-stream'}});
}
const frame=(name,data)=>`event: ${name}\ndata: ${JSON.stringify(data)}\n\n`;
test('split UTF-8/SSE frames preserve Arabic, result metadata and real deltas',async()=>{
  const answer='Salam مرحبا 🌺'; const updates=[];
  const r=await readAnswerStream(response(frame('status',{})+frame('delta',{text:answer})+frame('result',{answer,sources:[{url:'https://dbp.gov.my'}]})),x=>updates.push(x));
  assert.equal(r.answer,answer);assert.deepEqual(updates,[answer]);assert.equal(r.sources.length,1);
});
test('missing final result, mismatched result and error frames fail rather than save partial answers',async()=>{
  for(const data of [frame('delta',{text:'partial'}),frame('delta',{text:'one'})+frame('result',{answer:'two'}),frame('error',{detail:'Unavailable'})]) {
    await assert.rejects(readAnswerStream(response(data)));
  }
});
test('reasoning never appears in completed or incomplete reasoning blocks',()=>{
  assert.equal(hideReasoning('<think>private steps</think>Answer.'),'Answer.');
  assert.equal(hideReasoning('<think>unfinished steps'),'');
  assert.equal(hideReasoning('<thi'),'');
});
test('chat API includes image only in the in-memory request and parses streaming response',async()=>{
  let body; const r=await askQuestion('Maksud?',[],async(_u,options)=>{body=JSON.parse(options.body);return response(frame('delta',{text:'Maksud tanda.'})+frame('result',{answer:'Maksud tanda.',sources:[]}));},'auto',[],null,{image:'data:image/png;base64,AAAA',stream:true});
  assert.equal(body.stream,true);assert.equal(body.image,'data:image/png;base64,AAAA');assert.equal(r.answer,'Maksud tanda.');
});
