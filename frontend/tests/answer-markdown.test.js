import assert from "node:assert/strict";
import test from "node:test";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { AnswerMarkdown } from "../src/lib/answer-markdown.js";
const render = (text) => renderToStaticMarkup(React.createElement(AnswerMarkdown, null, text));

test("plain source URLs become protected links without trailing punctuation", () => {
  const html = render("Rujukan: https://prpm.dbp.gov.my/Cari1?keyword=urus+setia. Selesai.");
  assert.match(html, /href="https:\/\/prpm.dbp.gov.my\/Cari1\?keyword=urus\+setia"/);
  assert.match(html, /target="_blank" rel="noopener noreferrer"/);
  assert.match(html, /<\/a>\. Selesai/);
});
test("explicit links and balanced URL parentheses render correctly", () => {
  const html = render("[DBP](https://prpm.dbp.gov.my/) https://example.org/wiki/Test_(topic)");
  assert.equal((html.match(/<a /g) || []).length, 2);
  assert.match(html, /href="https:\/\/example.org\/wiki\/Test_\(topic\)"/);
});
test("untrusted model output cannot create executable links or tracking images", () => {
  const html = render('[bad](javascript:alert%281%29) [data](data:text/html,bad) ![caption](https://tracker.example/pixel) <script>alert(1)</script>');
  assert.doesNotMatch(html, /<a |<img|<script/);
  assert.match(html, /caption/);
});
