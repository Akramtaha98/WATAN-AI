import assert from "node:assert/strict";
import test from "node:test";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { AnswerMarkdown } from "../src/lib/answer-markdown.js";
const render = (text) => renderToStaticMarkup(React.createElement(AnswerMarkdown, null, text));

test("DBP URLs are hidden while explanation stays visible", () => {
  const html = render("Tanda soal menamatkan ayat tanya.\n\nRujukan: https://prpm.dbp.gov.my/Cari1?keyword=tanda+soal");
  assert.match(html, /Tanda soal/);
  assert.doesNotMatch(html, /href=|prpm\.dbp|Rujukan:/);
});
test("DBP descriptive links become plain text; unrelated links stay clickable", () => {
  const html = render("[DBP](https://prpm.dbp.gov.my/) https://example.org/wiki/Test_(topic)");
  assert.equal((html.match(/<a /g) || []).length, 1);
  assert.match(html, /DBP/);
  assert.match(html, /href="https:\/\/example.org/);
});
test("untrusted model output cannot create executable links or tracking images", () => {
  const html = render('[bad](javascript:alert%281%29) [data](data:text/html,bad) ![caption](https://tracker.example/pixel) <script>alert(1)</script>');
  assert.doesNotMatch(html, /<a |<img|<script/);
  assert.match(html, /caption/);
});
test("official Jendela DBP links are hidden with other DBP references", () => {
  const html=render('[Jendela DBP](https://dewanbahasa.jendeladbp.my/2022/04/11/3186/)');
  assert.match(html,/Jendela DBP/);
  assert.doesNotMatch(html,/<a /);
});
