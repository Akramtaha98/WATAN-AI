// Match interface lines, not words appearing inside real document sentences.
const UI_LINE = /^(?:translate\s+to\s+english|terjemah(?:kan)?(?:\s+ke\s+bahasa\s+inggeris)?|khidmat\s+(?:nasihat\s+)?bahasa|berguna|jawapan\s+(?:tidak\s+)?berguna|salin\s+jawapan|penaakulan\s+(?:automatik|mendalam)|fikir\s+(?:automatik|mendalam)|lampirkan\s+gambar|muat\s+naik\s+gambar|hantar(?:\s+soalan)?|chat\s+baharu|perbualan\s+baharu|sejarah\s+perbualan(?:\s+\d+)?|bahasa\s+melayu|pembantu\s+bahasa\s+melayu|sumber\s+dipercayai|dataset\s+(?:demonstrasi|latihan\s+h200)|sedia|mod\s+terhad|menu|home|navigation|search|settings|sign\s+out|log\s+out|jpg\s*[·.]\s*png)[\s?!:.,|·]*$/iu;
const UI_DETAIL = /^(?:penaakulan\s+(?:automatik|mendalam)(?:\s+skor.*)?|skor\s+\d+(?:[.,]\d+)?|kualiti\s+(?:qwen3|dataset)\s+\d+\s*\/\s*100|\d+\s+petikan\s+rujukan|\d[\d,.]*\s+(?:qa\s+bahasa\s+melayu\s+sintetik|rekod\s+(?:qa\s+bahasa\s+melayu|khidmat\s+nasihat\s+bahasa\s+dbp))|qwen3\s*[·|]\s*(?:h200|vercel\s+ai|bge-m3)|tanyakan\s+sesuatu\s+tentang\s+bahasa\s+melayu.*|enter\s+untuk\s+hantar.*|semua\s+soalan\s+berfikir.*|demo\s+menggunakan\s+data\s+sintetik.*|jawapan\s+dijana\s+berdasarkan\s+sumber\s+dbp\.\s*sila\s+sahkan\s+maklumat\s+penting\.?|copyright\s+\d{4}.*|hak\s+cipta\s+\d{4}.*)$/iu;

function cleanLine(line) {
  const value = line.trim().replace(/^[|•·]+\s*|\s*[|•·]+$/g, "");
  return UI_LINE.test(value) || UI_DETAIL.test(value) ? "" : value;
}

export function extractCoreImageText(raw) {
  const lines = String(raw || "").normalize("NFKC").replace(/\r\n?/g, "\n").split("\n");
  // Chat screenshots can contain earlier answers and sidebar history. Use the
  // latest explicitly labelled user message; documents without labels stay whole.
  const userMarker = /^(?:(?:ANDA|USER|PENGGUNA)(?:\s*[:：]\s*|\s+|$)|(?:anda|user|pengguna)(?:\s*[:：]\s*|$))/u;
  const assistantMarker = /^(?:warisan|assistant|pembantu)(?:\s*[:：]\s*|\s+|$)/iu;
  const starts = lines.map((line, index) => userMarker.test(line.trim()) ? index : -1).filter((index) => index >= 0);
  let selected = lines;
  if (starts.length) {
    const start = starts.at(-1);
    const end = lines.findIndex((line, index) => index > start && assistantMarker.test(line.trim()));
    selected = lines.slice(start, end < 0 ? undefined : end);
    selected[0] = selected[0].trim().replace(userMarker, "");
  }
  return selected.map(cleanLine).filter(Boolean).join("\n").trim();
}
