import assert from "node:assert/strict";
import test from "node:test";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { AnswerMarkdown } from "../src/lib/answer-markdown.js";
const render = (text) => renderToStaticMarkup(React.createElement(AnswerMarkdown, null, text));

test("response bodies hide URLs while preserving explanations", () => {
  const html = render("Tanda soal menamatkan ayat tanya.\n\nRujukan: https://prpm.dbp.gov.my/Cari1?keyword=tanda+soal");
  assert.match(html, /Tanda soal/);
  assert.doesNotMatch(html, /href=|prpm\.dbp|Rujukan:/);
});
test("descriptive links become plain labels in response bodies", () => {
  const html = render("[DBP](https://prpm.dbp.gov.my/) https://example.org/wiki/Test_(topic)");
  assert.equal((html.match(/<a /g) || []).length, 0);
  assert.match(html, /DBP/);
  assert.doesNotMatch(html, /href=/);
});
test("untrusted model output cannot create executable links or tracking images", () => {
  const html = render('[bad](javascript:alert%281%29) [data](data:text/html,bad) ![caption](https://tracker.example/pixel) <script>alert(1)</script>');
  assert.doesNotMatch(html, /<a |<img|<script/);
  assert.match(html, /caption/);
});
test("Jendela links are excluded from response bodies", () => {
  const html=render('[Jendela DBP](https://dewanbahasa.jendeladbp.my/2022/04/11/3186/)');
  assert.match(html,/Jendela DBP/);
  assert.doesNotMatch(html,/<a /);
});
