// Bounded, reviewed rule summaries from api/grounding.py (2026-10-16).
// No fuzzy matching: unfamiliar, multi-part and contextual questions use the grounded backend.
const directAnswers = [
  [/^(?:hai|hello|hi|salam|assalamualaikum)$/, "Salam! Saya WATAN AI. Saya boleh membantu dengan ejaan, tatabahasa dan penggunaan Bahasa Melayu."],
  [/^(?:terima kasih|thank you|thanks)$/, "Sama-sama! Ada soalan bahasa lain yang ingin ditanyakan?"],
  [/^(?:apakah |apa )?(?:fungsi|kegunaan) tanda soal$/, "Tanda soal (?) digunakan pada akhir ayat tanya. Contoh: Siapakah nama kamu?"],
  [/^(?:yang manakah |mana |apakah )?(?:ejaan yang betul[ ,]*)?(?:kerjasama atau kerja sama|kerja sama atau kerjasama)$/, "Ejaan yang betul ialah kerjasama, sebagai satu perkataan. Kerjasama ialah kata majmuk mantap."],
  [/^(?:adakah |betulkah )?(?:ejaan )?mengulangkaji(?: betul)?$/, "Ejaan yang betul ialah mengulang kaji. Kata majmuk yang menerima awalan sahaja masih ditulis terpisah."],
  [/^(?:adakah |betulkah )?(?:ejaan )?di tulis(?: betul)?$/, "Ejaan yang betul ialah ditulis. Awalan pasif di- ditulis rapat dengan kata kerja."],
];

export function directAnswerFor(body) {
  if (body?.context != null || body?.image != null || body?.reasoning_mode === "deep" || (Array.isArray(body?.history) && body.history.length)) return null;
  const q = String(body?.question || body?.message || "").normalize("NFKC").toLowerCase()
    .replace(/[‘’'“”"]/g, "").replace(/[?.!]+$/g, "").replace(/\s+/g, " ").trim();
  if (q.length > 130) return null;
  return directAnswers.find(([pattern]) => pattern.test(q))?.[1] || null;
}

export function directResponse(body) {
  const answer = directAnswerFor(body);
  return answer ? {
    api_version: "1", answer, question: String(body.question || body.message || "").trim(),
    answer_mode: "direct", search_performed: false, retrieval_method: "reviewed-rule",
    model: "reviewed-rules-v1", provider: "reviewed-rules", sources: [], context_count: 0,
    cached: false, insufficient_context: false, question_type: "language", thinking_mode: "direct",
  } : null;
}
