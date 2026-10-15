export const HISTORY_STORAGE_KEY = "warisan.chat-history.v1";
export const MAX_SAVED_CONVERSATIONS = 24;
export const HISTORY_EVENT_PREFIX = "warisan.history.v2.";
// Each message is an immutable, atomic localStorage entry. Two tabs never replace
// the same conversation snapshot; deletion uses a tombstone so stale tabs cannot resurrect it.
function keys(storage) {
  return Array.from({ length: storage?.length || 0 }, (_, i) => storage.key(i))
    .filter((key) => key?.startsWith(HISTORY_EVENT_PREFIX));
}
function put(storage, key, value) {
  if (storage.getItem(key) !== value) storage.setItem(key, value);
}
export function mergeChatHistory(left, right) {
  const deleted = { ...(left.deleted || {}), ...(right.deleted || {}) };
  const all = new Map();
  for (const session of [...(left.sessions || []), ...(right.sessions || [])]) {
    if (deleted[session.id]) continue;
    const old = all.get(session.id);
    const messages = new Map((old?.messages || []).map((m) => [m.id, m]));
    for (const message of session.messages) if (!messages.has(message.id)) messages.set(message.id, message);
    all.set(session.id, { ...session, createdAt: Math.min(old?.createdAt || session.createdAt, session.createdAt),
      updatedAt: Math.max(old?.updatedAt || 0, session.updatedAt),
      messages: [...messages.values()].sort((a, b) => (a.createdAt || 0) - (b.createdAt || 0)).slice(-80) });
  }
  const sessions = [...all.values()].sort((a, b) => b.updatedAt - a.updatedAt).slice(0, MAX_SAVED_CONVERSATIONS);
  return { sessions, activeSessionId: left.activeSessionId, ...(Object.keys(deleted).length ? { deleted } : {}) };
}

function validMessage(message) {
  return message &&
    typeof message.id === "string" &&
    ["user", "assistant"].includes(message.role) &&
    typeof message.content === "string";
}

function normalizeSession(session) {
  if (!session || typeof session.id !== "string" || !Array.isArray(session.messages)) return null;
  const messages = session.messages.filter(validMessage).slice(-80);
  if (!messages.length) return null;
  return {
    id: session.id,
    title: makeSessionTitle(messages),
    messages,
    createdAt: Number(session.createdAt) || Date.now(),
    updatedAt: Number(session.updatedAt) || Date.now(),
  };
}

export function makeSessionTitle(messages) {
  const firstQuestion = messages.find((message) => message.role === "user")?.content?.trim();
  if (!firstQuestion) return "Perbualan baharu";
  return firstQuestion.length > 46 ? `${firstQuestion.slice(0, 45).trim()}…` : firstQuestion;
}

export function loadChatHistory(storage = globalThis.localStorage) {
  try {
    const parsed = JSON.parse(storage?.getItem(HISTORY_STORAGE_KEY) || "null");
    let sessions = Array.isArray(parsed?.sessions) ? parsed.sessions.map(normalizeSession).filter(Boolean) : [];
    const deleted = { ...(parsed?.deleted || {}) };
    const events = [];
    for (const key of keys(storage)) {
      try { events.push(JSON.parse(storage.getItem(key))); } catch { /* ignore corrupt records */ }
    }
    for (const event of events) if (event?.deleted && typeof event.sessionId === "string") deleted[event.sessionId] = event.at;
    const byId = new Map();
    for (const event of events) {
      if (!event || typeof event.sessionId !== "string" || !validMessage(event.message)) continue;
      const item = byId.get(event.sessionId) || { id: event.sessionId, messages: [], createdAt: event.at, updatedAt: event.at };
      item.messages.push(event.message); item.updatedAt = Math.max(item.updatedAt, event.at); byId.set(item.id, item);
    }
    sessions = mergeChatHistory({ sessions, activeSessionId: null, deleted },
      { sessions: [...byId.values()].map(normalizeSession).filter(Boolean), deleted }).sessions;
    const requestedActive = typeof parsed?.activeSessionId === "string" ? parsed.activeSessionId : null;
    const activeSessionId = sessions.some((session) => session.id === requestedActive)
      ? requestedActive
      : sessions[0]?.id || null;
    return { sessions, activeSessionId, ...(Object.keys(deleted).length ? { deleted } : {}) };
  } catch {
    return { sessions: [], activeSessionId: null };
  }
}

export function saveChatHistory(state, storage = globalThis.localStorage) {
  try {
    if (!storage) return false;
    for (const [id, at] of Object.entries(state.deleted || {})) {
      put(storage, `${HISTORY_EVENT_PREFIX}deleted.${id}`, JSON.stringify({ sessionId: id, deleted: true, at }));
    }
    for (const session of state.sessions) for (const [index, message] of session.messages.entries()) {
      const key = `${HISTORY_EVENT_PREFIX}message.${session.id}.${message.id}`;
      if (!storage.getItem(key)) storage.setItem(key, JSON.stringify({ sessionId: session.id,
        at: message.createdAt || session.createdAt + index, message: { ...message, createdAt: message.createdAt || session.createdAt + index } }));
    }
    const merged = mergeChatHistory(state, loadChatHistory(storage));
    put(storage, HISTORY_STORAGE_KEY, JSON.stringify(merged));
    return true;
  } catch {
    return false;
  }
}

export function updateConversation(state, sessionId, messages, now = Date.now()) {
  const existing = state.sessions.find((session) => session.id === sessionId);
  const updated = {
    id: sessionId,
    title: makeSessionTitle(messages),
    messages: messages.map((m, i) => ({ ...m, createdAt: m.createdAt || now + i })).slice(-80),
    createdAt: existing?.createdAt || now,
    updatedAt: now,
  };
  return {
    ...state,
    activeSessionId: sessionId,
    sessions: [updated, ...state.sessions.filter((session) => session.id !== sessionId)].slice(0, MAX_SAVED_CONVERSATIONS),
  };
}

export function removeConversation(state, sessionId) {
  const sessions = state.sessions.filter((session) => session.id !== sessionId);
  return {
    ...state,
    sessions,
    deleted: { ...(state.deleted || {}), [sessionId]: Date.now() },
    activeSessionId: state.activeSessionId === sessionId ? sessions[0]?.id || null : state.activeSessionId,
  };
}

