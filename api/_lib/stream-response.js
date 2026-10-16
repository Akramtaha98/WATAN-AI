// Stream only the already-validated public answer. Never stream raw reasoning.
export function createDelivery(request, response) {
  const streaming = request.body?.stream === true;
  let heartbeat;
  let closed = false;
  const emit = (event, data) => {
    if (!closed) response.write(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`);
  };
  if (streaming) {
    response.status(200);
    response.setHeader('Content-Type', 'text/event-stream; charset=utf-8');
    response.setHeader('Cache-Control', 'no-store, no-transform');
    response.setHeader('X-Accel-Buffering', 'no');
    response.flushHeaders?.();
    emit('status', { status: 'processing' });
    heartbeat = setInterval(() => emit('status', { status: 'processing' }), 8000);
    response.on?.('close', () => { closed = true; clearInterval(heartbeat); });
  }
  const finish = () => { clearInterval(heartbeat); if (!closed) response.end(); closed = true; };
  return {
    success(payload) {
      if (!streaming) return response.status(200).json(payload);
      const chars = Array.from(payload.answer);
      for (let i = 0; i < chars.length; i += 96) emit('delta', { text: chars.slice(i, i + 96).join('') });
      emit('result', payload);
      finish();
    },
    error(status, detail) {
      if (!streaming) return response.status(status).json({ detail });
      emit('error', { status, detail });
      finish();
    },
  };
}
