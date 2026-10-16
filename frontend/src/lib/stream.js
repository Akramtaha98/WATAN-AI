export function hideReasoning(text) {
  return String(text || '').replace(/<(think|analysis)\b[^>]*>[\s\S]*?<\/\1\s*>/gi, '')
    .replace(/<(think|analysis)\b[\s\S]*$/gi, '').replace(/<(?:t(?:h(?:i(?:n(?:k)?)?)?)?|a(?:n(?:a(?:l(?:y(?:s(?:i(?:s)?)?)?)?)?)?)?)?$/i, '').trimStart();
}

export async function readAnswerStream(response, onDelta = () => {}) {
  const reader = response.body?.getReader();
  if (!reader) throw new Error('Sambungan penstriman tidak tersedia.');
  const decoder = new TextDecoder();
  let buffer = '', answer = '', result = null;
  function event(block) {
    const lines = block.split('\n');
    const name = lines.find(x => x.startsWith('event:'))?.slice(6).trim();
    const raw = lines.filter(x => x.startsWith('data:')).map(x => x.slice(5).trimStart()).join('\n');
    if (!raw) return;
    const data = JSON.parse(raw);
    if (name === 'error') throw new Error(data.detail || 'Sambungan terputus. Sila cuba lagi.');
    if (name === 'delta') {
      if (typeof data.text !== 'string' || answer.length + data.text.length > 100_000) throw new Error('Jawapan tidak sah.');
      answer += data.text;
      onDelta(hideReasoning(answer));
    }
    if (name === 'result') result = data;
  }
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) { buffer += decoder.decode(); break; }
      buffer += decoder.decode(value, {stream:true});
      buffer = buffer.replace(/\r\n/g, '\n');
      if (buffer.length > 200_000) throw new Error('Respons terlalu besar.');
      let boundary;
      while ((boundary = buffer.indexOf('\n\n')) >= 0) {
        event(buffer.slice(0,boundary)); buffer = buffer.slice(boundary+2);
      }
    }
    if (buffer.trim()) event(buffer);
    if (!result || typeof result.answer !== 'string' || result.answer !== answer) throw new Error('Jawapan belum lengkap. Sila cuba semula.');
    return {...result, answer:hideReasoning(result.answer)};
  } finally { await reader.cancel().catch(() => {}); reader.releaseLock(); }
}
