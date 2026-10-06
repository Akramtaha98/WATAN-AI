import assert from "node:assert/strict";
import test from "node:test";
import { extractCoreImageText } from "../src/lib/ocr-content.js";

test("removes controls and footers while preserving a question", () => {
  assert.equal(extractCoreImageText("Khidmat bahasa\nTranslate to English\nApakah fungsi tanda soal?\nBerguna?\nPenaakulan automatik\nDemo menggunakan data sintetik. Skor Qwen3 bukan pengesahan rasmi."), "Apakah fungsi tanda soal?");
});
test("keeps the latest user question and excludes assistant answers and history", () => {
  assert.equal(extractCoreImageText("WARISAN\nPerbualan baharu\nSoalan lama\nANDA\nApakah perbezaan antara ialah\ndengan adalah?\nWARISAN\nJawapan lama\nTranslate to English\nANDA: Adakah ayat ini betul?\nSaya ialah guru.\nWARISAN Jawapan tidak berkaitan\nBerguna?"), "Adakah ayat ini betul?\nSaya ialah guru.");
});
test("preserves document paragraphs, questions, numbering and quoted UI terms", () => {
  const document = 'Nota tatabahasa\n1. Apakah fungsi tanda soal?\nFrasa "Translate to English" digunakan pada butang.\nKhidmat bahasa membantu pengguna.\nPenaakulan automatik ialah topik kajian ini.\n2. Jelaskan penggunaan kata pemeri.';
  assert.equal(extractCoreImageText(document), document);
});
test("does not mistake normal document instructions for a user chat label", () => {
  const document = "Latihan\nAnda dikehendaki menjawab soalan berikut.\nUser interface ialah antara muka pengguna.\nApakah maksud ayat ini?";
  assert.equal(extractCoreImageText(document), document);
});
test("removes scores, reference buttons and composer instructions", () => {
  assert.equal(extractCoreImageText("Penaakulan automatik Skor 1.00\nKualiti Qwen3 93/100\n6 petikan rujukan\nSoalan: Apakah ejaan yang betul?\nEnter untuk hantar · Shift + Enter untuk baris baharu\nSemua soalan berfikir · soalan sukar lebih mendalam"), "Soalan: Apakah ejaan yang betul?");
});
test("returns no content for a screenshot of only interface controls", () => {
  assert.equal(extractCoreImageText("Lampirkan gambar\nBahasa Melayu\nFikir automatik\nTanyakan sesuatu tentang Bahasa Melayu…\nHantar soalan"), "");
});
test("normalizes whitespace, line endings and punctuation on UI lines", () => {
  assert.equal(extractCoreImageText("  BERGUNA?  \r\n| Translate to English |\r\nApakah maksud perkataan ini?"), "Apakah maksud perkataan ini?");
});
