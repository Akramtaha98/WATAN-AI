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
