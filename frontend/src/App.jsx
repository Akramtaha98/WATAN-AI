import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { AnswerMarkdown, isDbpUrl, citationText } from "./lib/answer-markdown.js";
import { validateImageDimensions } from "./lib/image-input.js";
import {
  ArrowUp,
  Paperclip,
  Image as ImageIcon,
  BookMarked,
  Check,
  ChevronDown,
  Clipboard,
  Database,
  HelpCircle,
  History,
  Languages,
  LoaderCircle,
  Gauge,
  Menu,
  MessageCircleMore,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  Plus,
  RotateCcw,
  Search,
  SearchCheck,
  Sparkles,
  Sun,
  ThumbsDown,
  ThumbsUp,
  Trash2,
  X,
  Zap,
} from "lucide-react";
import { askQuestion, getHealth, sendFeedback, requestPreference, votePreference, translateAnswer } from "./lib/api";
import { loadFeedbackMemory, relevantFeedback, rememberFeedback } from "./lib/feedback-memory";
import { HISTORY_EVENT_PREFIX, HISTORY_STORAGE_KEY, mergeChatHistory, loadChatHistory, removeConversation, saveChatHistory, updateConversation } from "./lib/history";
import { applyTheme, resolveTheme, saveTheme } from "./lib/theme";

import { directAnswerFor } from "../../api/_lib/question-routing.js";

const MAX_QUESTION_LENGTH = 2000;

function Brand() {
  return (
    <div className="brand" aria-label="WATAN AI">
      <div className="brand-mark"><img src="/watan-icon.svg" width="37" height="37" alt="" /></div>
      <div>
        <div className="brand-name">WATAN<span className="brand-ai">AI</span></div>
        <div className="brand-caption">Pembantu Bahasa Melayu</div>
      </div>
    </div>
  );
}

function StatusPill({ health }) {
  const ready = health?.status === "ready";
  return (
    <div className={`status-pill ${ready ? "is-ready" : "is-waiting"}`} title={ready ? "Text service is ready" : "Checking service availability"}>
      <span className="status-dot" />
      <span>{ready ? "Ready" : "Limited service"}</span>
    </div>
  );
}

function formatHistoryTime(timestamp) {
  const date = new Date(timestamp);
  const today = new Date();
  if (date.toDateString() === today.toDateString()) {
    return date.toLocaleTimeString("ms-MY", { hour: "2-digit", minute: "2-digit" });
  }
  return date.toLocaleDateString("ms-MY", { day: "numeric", month: "short" });
}

function Sidebar({ open, collapsed, onClose, onToggleCollapse, onNewChat, sessions, activeSessionId, onSelectSession, onDeleteSession, health }) {
  const demo = health?.mode === "vercel-demo";
  const [historyQuery, setHistoryQuery] = useState("");
  const visibleSessions = useMemo(() => {
    const query = historyQuery.trim().toLocaleLowerCase("ms");
    return query ? sessions.filter((session) => session.title.toLocaleLowerCase("ms").includes(query)) : sessions;
  }, [historyQuery, sessions]);
  return (
    <>
      {open && <button className="sidebar-scrim" onClick={onClose} aria-label="Tutup menu" />}
      <aside className={`sidebar ${open ? "is-open" : ""} ${collapsed ? "is-collapsed" : ""}`}>
        <div className="sidebar-top">
          <Brand />
          <button
            className="icon-button sidebar-collapse"
            onClick={onToggleCollapse}
            aria-label={collapsed ? "Kembangkan panel sisi" : "Runtuhkan panel sisi"}
            title={collapsed ? "Kembangkan panel" : "Runtuhkan panel"}
          >
            {collapsed ? <PanelLeftOpen size={19} /> : <PanelLeftClose size={19} />}
          </button>
          <button className="icon-button sidebar-close" onClick={onClose} aria-label="Tutup menu"><X size={20} /></button>
        </div>

        <button className="new-chat-button" onClick={onNewChat} aria-label="Perbualan baharu" title={collapsed ? "Perbualan baharu" : undefined}>
          <Plus size={18} />
          <span>Perbualan baharu</span>
        </button>

        <div className="sidebar-section history-section">
          <div className="sidebar-label">
            <History size={14} />
            <span className="sidebar-label-text">Sejarah perbualan</span>
            <span className="history-count">{sessions.length}</span>
          </div>
          {sessions.length > 3 && (
            <label className="history-search">
              <Search size={14} />
              <input value={historyQuery} onChange={(event) => setHistoryQuery(event.target.value)} placeholder="Cari perbualan" />
            </label>
          )}
          <div className="history-list">
            {visibleSessions.map((session) => (
              <div className={`history-item ${session.id === activeSessionId ? "is-active" : ""}`} key={session.id}>
                <button className="history-main" onClick={() => onSelectSession(session.id)}>
                  <span className="history-icon"><MessageCircleMore size={16} /></span>
                  <span className="history-copy">
                    <strong>{session.title}</strong>
                    <small>{formatHistoryTime(session.updatedAt)} · {session.messages.length} mesej</small>
                  </span>
                </button>
                <button className="history-delete" onClick={() => onDeleteSession(session.id)} aria-label={`Padam ${session.title}`} title="Padam perbualan">
                  <Trash2 size={14} />
                </button>
              </div>
            ))}
            {!visibleSessions.length && (
              <div className="history-empty">
                <MessageCircleMore size={18} />
                <span>{sessions.length ? "Tiada padanan ditemui" : "Perbualan anda akan muncul di sini"}</span>
              </div>
            )}
          </div>
        </div>

        <div className="knowledge-card">
          <div className="knowledge-icon"><Database size={18} /></div>
          <div>
            <strong>{demo ? "Dataset demonstrasi" : "Sumber dipercayai"}</strong>
            <p>{demo ? `${health?.records || 100} QA Bahasa Melayu sintetik` : health?.records ? `${health.records.toLocaleString()} petikan DBP` : "Sumber DBP · sedang disemak"}</p>
          </div>
        </div>

        <div className="sidebar-footer">
          <StatusPill health={health} />
          <span>{health?.model ? `${health.model} · ${health.provider || "H200"}` : "Menyemak sambungan model…"}</span>
        </div>
      </aside>
    </>
  );
}

function Welcome({ onSelect }) {
  const groups = [
    { label: "Jawapan langsung", caption: "Soalan asas · tanpa carian", icon: Zap, items: [
      ["Ejaan", "Apakah ejaan yang betul bagi kerjasama?"],
      ["Tanda baca", "Apakah fungsi tanda soal?"],
    ] },
    { label: "Carian & rujukan", caption: "Soalan mendalam · bukti berkaitan", icon: SearchCheck, items: [
      ["Bandingkan aturan", "Apakah perbezaan antara 'ialah' dengan 'adalah'? Berikan rujukan."],
      ["Contoh ayat", "Berikan dua contoh ayat menggunakan ialah dan dua contoh ayat menggunakan adalah."],
    ] },
  ];
  return (
    <section className="welcome" aria-labelledby="welcome-title">
      <div className="welcome-kicker"><span className="studio-dot" /> WATAN AI / Bahasa Melayu</div>
      <div className="songket-emblem" aria-hidden="true">✳</div>
      <h1 id="welcome-title">Selamat datang.<br /><em>Apa yang boleh saya bantu?</em></h1>
      <p className="welcome-copy">Ruang untuk bertanya, memahami dan menyusun idea. Bahasa Melayu, dengan lebih yakin.</p>
      <div className="question-paths">
        {groups.map(({label,caption,icon:Icon,items},index) => (
          <section className={`question-path path-${index}`} key={label} aria-label={label}>
            <div className="path-heading"><span className="path-icon"><Icon size={20} /></span><span><h2>{label}</h2><p>{caption}</p></span><span className="path-number">0{index+1}</span></div>
            {items.map(([title,prompt]) => <button className="path-question" key={title} onClick={() => onSelect(prompt)}><span><strong>{title}</strong><small>{prompt}</small></span><ArrowUp size={16} /></button>)}
          </section>
        ))}
      </div>
      <p className="routing-explainer">Pemilihan automatik · Soalan baharu atau tidak jelas disemak melalui rujukan. Pilih “Carian mendalam” untuk meminta semakan tambahan.</p>
    </section>
  );
}

function safeSourceUrl(value) {
  try { const url = new URL(value); return ["http:", "https:"].includes(url.protocol) ? url.href : null; } catch { return null; }
}

function SourceList({ sources }) {
  const [open, setOpen] = useState(false);
  if (!sources?.length) return null;
  return (
    <div className={`sources ${open ? "is-open" : ""}`}>
      <button className="sources-toggle" onClick={() => setOpen(!open)} aria-expanded={open}>
        <span><SearchCheck size={16} /> {sources.length} petikan rujukan</span>
        <ChevronDown size={16} />
      </button>
      {open && (
        <div className="source-list">
          {sources.map((source) => (
            <div className="source-item" key={source.index}>
              <span>{source.index}</span>
              <div>
                {safeSourceUrl(source.url)
                  ? <a href={safeSourceUrl(source.url)} target="_blank" rel="noopener noreferrer">{source.title || source.url}</a>
                  : <strong>{source.title || (isDbpUrl(source.url) ? "Rujukan DBP" : "Rujukan tanpa pautan")}</strong>}
                {source.referenceType === "archive_lookup" && <small>Petikan arkib DBP</small>}
                <p>{citationText(source.excerpt || source.preview)}</p>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function Feedback({ message, commentsReady = false }) {
  const [pair, setPair] = useState(null);
  const [comparing, setComparing] = useState(false);
  const [choice, setChoice] = useState(null);
  const [pairNote, setPairNote] = useState("");
  const [rating, setRating] = useState(() =>
    loadFeedbackMemory().find((item) => item.id === message.id)?.rating || null);
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState(false);
  const [showCorrection, setShowCorrection] = useState(false);
  const [correction, setCorrection] = useState("");
  const [userComment, setUserComment] = useState("");
  const [feedbackNote, setFeedbackNote] = useState("");
  const [saving, setSaving] = useState(false);

  async function saveRating(value, correctedAnswer = "") {
    if (saving || rating) return;
    setSaving(true);
    try {
      await sendFeedback({
        message_id: message.id,
        question: message.question,
        answer: message.content,
        rating: value,
        top_score: message.meta?.topScore,
        question_type: message.meta?.questionType,
        thinking_mode: message.meta?.thinkingMode,
        correction: correctedAnswer,
        user_comment: userComment,
      });
      rememberFeedback({
        messageId: message.id,
        question: message.question,
        answer: message.content,
        rating: value,
        correction: correctedAnswer,
      });
      setRating(value);
      setShowCorrection(false);
      setFeedbackNote(value === "helpful"
        ? "Feedback saved. Thank you!"
        : "Feedback saved for review. Thank you!");
    } catch {
      setFeedbackNote("Could not save feedback. Please try again.");
    } finally {
      setSaving(false);
    }
  }

  function rate(value) {
    if (rating || saving) return;
    if (value === "unhelpful" && commentsReady) { setShowCorrection(true); return; }
    saveRating(value);
  }

  async function compareAnswers() {
    if (comparing) return;
    setComparing(true); setPairNote("");
    try {
      const result = await requestPreference(message.question, message.requestHistory || []);
      if (result.available) setPair(result);
      else setPairNote(result.detail || "Tiada perbandingan tersedia.");
    } catch { setPairNote("Perbandingan belum tersedia. Sila cuba lagi."); }
    finally { setComparing(false); }
  }
  async function chooseAnswer(value) {
    if (choice || comparing) return;
    setComparing(true);
    try {
      await votePreference(pair.pair_id, value);
      setChoice(value);
      setPairNote("Pilihan disimpan untuk semakan manusia; model belum dilatih semula.");
    } catch { setPairNote("Pilihan tidak dapat disimpan. Sila cuba lagi."); }
    finally { setComparing(false); }
  }

  async function copyAnswer() {
    setCopyError(false);
    try {
      await navigator.clipboard.writeText(citationText(message.content));
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopyError(true);
    }
  }

  return (
    <div className="feedback-area">
      <div className="message-actions" role="group" aria-label="Tindakan dan maklum balas jawapan">
        <button className={`answer-copy ${copied ? "is-copied" : ""}`} onClick={copyAnswer} aria-label={copied ? "Answer copied" : "Salin jawapan"}>
          {copied ? <Check size={16} aria-hidden="true" /> : <Clipboard size={16} aria-hidden="true" />}
          <span>{copied ? "Copied" : "Salin"}</span>
        </button>
        <div className="answer-rating" role="group" aria-label="Adakah jawapan ini tepat?" aria-busy={saving}>
          <span className="rating-label">Jawapan ini tepat?</span>
          <button className={`rating-button rating-positive ${rating === "helpful" ? "is-active" : ""}`} onClick={() => rate("helpful")} disabled={saving || Boolean(rating)} aria-label="Jawapan betul" aria-pressed={rating === "helpful"}>
            {rating === "helpful" ? <Check size={16} aria-hidden="true" /> : <ThumbsUp size={16} aria-hidden="true" />} Betul
          </button>
          <button className={`rating-button rating-negative ${rating === "unhelpful" ? "is-active" : ""}`} onClick={() => rate("unhelpful")} disabled={saving || Boolean(rating)} aria-label="Jawapan tidak tepat" aria-pressed={rating === "unhelpful"}>
            {rating === "unhelpful" ? <Check size={16} aria-hidden="true" /> : <ThumbsDown size={16} aria-hidden="true" />} Tidak tepat
          </button>
        </div>
      </div>
      <div className="feedback-status" role="status" aria-live="polite">
        {saving && <span><LoaderCircle size={14} className="feedback-spinner" aria-hidden="true" /> Saving feedback…</span>}
        {!saving && feedbackNote && <span className={rating ? "is-saved" : "is-error"}>{rating && <Check size={14} aria-hidden="true" />}{feedbackNote}</span>}
        {copyError && <span className="is-error">Could not copy. Please select and copy the answer.</span>}
      </div>
      {!message.meta?.insufficientContext && message.meta?.answerMode === "research" && (
        <button className="compare-trigger" onClick={compareAnswers} disabled={comparing || Boolean(pair)}>
          {comparing && !pair ? "Menyediakan perbandingan…" : "Bandingkan dua jawapan"}
        </button>
      )}
      {pair && <section className="preference-panel" aria-label="Pilih jawapan yang lebih baik">
        <h3>Jawapan manakah lebih tepat dan membantu?</h3>
        <p>{pair.comparison_type === "presentation" ? "Dua gaya penyampaian dengan fakta yang sama. Pilih gaya yang lebih jelas; ini menilai penyampaian, bukan membuktikan ketepatan." : "Kedua-dua jawapan melalui semakan bukti automatik, yang masih boleh tersilap."} Pilih “Kedua-duanya tidak tepat” jika perlu.</p>
        <div className="preference-options">{pair.options.map(option => <article key={option.id}>
          <h4>Jawapan {option.id}</h4>
          <AnswerMarkdown>{citationText(option.answer)}</AnswerMarkdown>
          <button disabled={comparing || Boolean(choice)} aria-pressed={choice === option.id} onClick={() => chooseAnswer(option.id)}>
            {choice === option.id ? "✓ Dipilih" : `Pilih ${option.id}`}
          </button>
        </article>)}</div>
        <button disabled={comparing || Boolean(choice)} onClick={() => chooseAnswer("neither")}>Kedua-duanya tidak tepat</button>
      </section>}
      {pairNote && <p role="status">{pairNote}</p>}
      {showCorrection && (
        <div className="feedback-correction">
          <strong>Bantu kami memperbaik jawapan ini</strong>
          <p>Komen dan pembetulan adalah pilihan. Maklum balas dihantar untuk semakan manusia.</p>
          <label htmlFor={`feedback-comment-${message.id}`}>Apakah yang tidak tepat? (Pilihan)</label>
          <textarea id={`feedback-comment-${message.id}`} value={userComment}
            onChange={(event) => setUserComment(event.target.value.slice(0, 4000))}
            placeholder="Terangkan kesilapan atau maklumat yang tertinggal…" rows={2} />
          <label htmlFor={`feedback-correction-${message.id}`}>Cadangan jawapan yang betul (Pilihan)</label>
          <textarea id={`feedback-correction-${message.id}`}
            value={correction}
            onChange={(event) => setCorrection(event.target.value.slice(0, 2000))}
            placeholder="Tulis pembetulan atau terangkan kesilapan…"
            aria-label="Pembetulan jawapan"
            rows={3}
          />
          <div>
            <button className="feedback-cancel" onClick={() => setShowCorrection(false)}>Batal</button>
            <button className="feedback-save" onClick={() => saveRating("unhelpful", correction)} disabled={saving}>
              {saving ? "Saving feedback…" : "Hantar maklum balas"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

function SuppliedTextTranslation({ text }) {
  const [result, setResult] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function run() {
    setBusy(true); setError("");
    try { const response = await translateAnswer(text); setResult(response.text); }
    catch (failure) { setError(failure.message || "Translation could not be verified."); }
    finally { setBusy(false); }
  }
  return <section className="text-translation">
    <button onClick={run} disabled={busy || Boolean(result) || text.length > 4000} aria-label="Translate supplied answer to English">
      <Languages size={15}/>{busy ? "Translating supplied text…" : "Translate to English"}
    </button>
    {busy && <p role="status">Checking source faithfulness…</p>}
    {error && <p role="alert">{error}</p>}
    {result && <div aria-label="English translation"><AnswerMarkdown>{result}</AnswerMarkdown></div>}
  </section>;
}

function Message({ message, translationReady = false, feedbackCommentsReady = false }) {
  const assistant = message.role === "assistant";
  const quality = message.meta?.qualityBreakdown;
  const qualityTitle = quality
    ? `Asas fakta ${quality.grounding} · Relevan ${quality.relevance} · Lengkap ${quality.completeness} · Bahasa ${quality.language}`
    : "";

  return (
    <article className={`message-row ${assistant ? "assistant" : "user"}`}>
      {assistant && <div className="assistant-avatar"><Sparkles size={17} /></div>}
      <div className="message-column">
        <div className="message-author">{assistant ? "WATAN AI" : "Anda"}</div>
        <div className="message-bubble">
          {assistant ? <AnswerMarkdown>{message.content}</AnswerMarkdown> : <>{message.attachmentName && <span className="sent-attachment"><ImageIcon size={14}/>{message.attachmentName}</span>}<p>{message.content}</p></>}
        </div>
        {assistant && message.meta && (
          <>
            <div className="answer-meta">
              <span><BookMarked size={14} /> {message.meta.serviceStatus === "temporary_unavailable" ? "Perkhidmatan tergendala sementara" : message.meta.retrievalMethod === "user_text" ? "Pemprosesan teks anda" : message.meta.retrievalMethod === "general_assistance" ? "Pengetahuan umum · model" : message.meta.retrievalMethod === "source_unavailable" ? "Pengesahan sumber diperlukan" : message.meta.retrievalMethod === "language_assistance" ? (message.meta.model.startsWith("reviewed-") ? "Semakan bahasa · aturan disemak" : "Analisis bahasa · pengetahuan model") : message.meta.answerMode === "reading" ? "Analisis petikan anda" : message.meta.answerMode === "image" ? "Analisis imej" : message.meta.answerMode === "direct" ? "Tanpa carian" : !message.meta.searchPerformed ? "Makluman" : message.meta.insufficientContext ? "Bukti tidak mencukupi" : "Carian bersumber"}</span>
              <span className={message.meta.fallbackUsed ? "fallback-badge" : message.meta.thinkingMode === "thinking" ? "reasoning-badge" : "direct-badge"}>
                {message.meta.fallbackUsed ? <Database size={13} /> : message.meta.thinkingMode === "thinking" ? <Sparkles size={13} /> : <Zap size={13} />}
                {message.meta.serviceStatus === "temporary_unavailable" ? "Sila cuba lagi" : message.meta.answerMode === "reading" ? "Berdasarkan petikan" : message.meta.answerMode === "image" ? "Berdasarkan lampiran" : message.meta.answerMode === "direct" ? "Jawapan langsung" : message.meta.thinkingMode === "thinking" ? "Semakan mendalam" : "Semakan rujukan"}
              </span>
              {message.meta.topScore !== null && <span title="Padanan petikan, bukan kebarangkalian jawapan betul">Padanan sumber {message.meta.topScore.toFixed(2)}</span>}
              {message.meta.qualityScore !== null && (
                <span className="quality-badge" title={`${message.meta.qualityLabel}. ${qualityTitle}. ${message.meta.evaluationNote}`}>
                  <Gauge size={13} /> Kualiti {message.meta.fallbackUsed ? "dataset" : "Qwen3"} {message.meta.qualityScore}/100
                </span>
              )}
              {message.meta.feedbackMemoryUsed > 0 && (
                <span className="feedback-memory-badge" title="Jawapan ini mengambil kira maklum balas anda yang berkaitan.">
                  <ThumbsUp size={13} /> Maklum balas digunakan
                </span>
              )}
            </div>
            {message.meta.answerMode !== "direct" && <SourceList sources={message.meta.sources} />}
            {translationReady && !message.meta.retryable && message.meta.retrievalMethod !== "user_text" && !message.meta.insufficientContext && <SuppliedTextTranslation text={message.content} />}
            {!message.meta.retryable && <Feedback message={message} commentsReady={feedbackCommentsReady} />}
          </>
        )}
      </div>
    </article>
  );
}

function ThinkingMessage({ started }) {
  const [elapsed, setElapsed] = useState(0);
  useEffect(() => {
    const update = () => setElapsed((performance.now() - started) / 1000);
    update();
    const timer = window.setInterval(update, 100);
    return () => window.clearInterval(timer);
  }, [started]);
  return <div className="processing-status" role="status">
    <LoaderCircle size={16} className="processing-spinner" />
    <span>Analyzing…</span><time aria-hidden="true">{elapsed.toFixed(1)}s</time>
  </div>;
}

function Composer({ value, onChange, onSubmit, disabled, demo, deepThinking, onToggleDeepThinking, hasHistory, attachment, onFile, onRemoveFile, visionReady, uploadError }) {
  const textarea = useRef(null);
  const fileInput = useRef(null);
  useEffect(() => {
    const node = textarea.current;
    if (!node) return;
    node.style.height = "auto";
    node.style.height = `${Math.min(node.scrollHeight, 148)}px`;
  }, [value]);

  function handleKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      onSubmit();
    }
  }

  return (
    <div className="composer-wrap">
      <div className="route-preview" aria-live="polite"><span className="route-preview-label">MOD AUTOMATIK</span><span>{attachment ? "Analisis imej · berdasarkan lampiran" : !value.trim() ? "Jawapan disesuaikan dengan soalan anda" : directAnswerFor({question:value,history:hasHistory ? [{}] : [],reasoning_mode:deepThinking ? "deep" : "auto"}) ? "Jawapan langsung · tanpa carian" : "Carian & rujukan · semakan bukti"}</span></div>
      <div className={`composer ${disabled ? "is-disabled" : ""}`}
        onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); if (!disabled) onFile(e.dataTransfer.files); }}>
        {attachment && <div className="attachment-preview"><img src={attachment.preview} alt="Pratonton imej yang dilampirkan" /><span>{attachment.name}<small>Imej tidak disimpan dalam sejarah pelayar</small></span><button className="icon-button" onClick={onRemoveFile} disabled={disabled} aria-label="Buang imej"><X size={15}/></button></div>}
        {uploadError && <p className="upload-error" role="alert">{uploadError}</p>}
        <textarea
          ref={textarea}
          value={value}
          onChange={(event) => onChange(event.target.value.slice(0, MAX_QUESTION_LENGTH))}
          onKeyDown={handleKeyDown}
          placeholder="Tanyakan sesuatu tentang Bahasa Melayu…"
          rows={1}
          maxLength={MAX_QUESTION_LENGTH}
          disabled={disabled}
          aria-label="Soalan Bahasa Melayu"
        />
        <div className="composer-bottom">
          <div className="composer-options">
            <input ref={fileInput} type="file" accept="image/png,image/jpeg,image/webp" hidden onChange={(e) => { onFile(e.target.files); e.target.value = ""; }} />
            <button type="button" className="attachment-button" onClick={() => fileInput.current?.click()} disabled={disabled || !visionReady} aria-label="Lampirkan imej" title={visionReady ? "Lampirkan imej · JPEG, PNG, WebP · maksimum 2 MB" : "Analisis imej belum tersedia pada pelayan"}><Paperclip size={18}/></button>
            <button
              type="button"
              className={`reasoning-toggle ${deepThinking ? "is-active" : ""}`}
              onClick={onToggleDeepThinking}
              disabled={disabled}
              aria-pressed={deepThinking}
              title="Semakan bukti tambahan; proses dalaman tidak dipaparkan"
            >
              <Sparkles size={14} />
              <span>Carian mendalam</span>

            </button>
            <span className="composer-hint">{value.length ? `${value.length}/${MAX_QUESTION_LENGTH}` : deepThinking ? "Semakan bukti tambahan" : "Enter untuk hantar"}</span>
          </div>
          <button className="composer-send" onClick={onSubmit} disabled={disabled || (!attachment && value.trim().length < 2)} aria-label="Hantar soalan">
            <ArrowUp size={19} strokeWidth={2.4} />
          </button>
        </div>
      </div>
      <p className="composer-note">{demo ? "Demo menggunakan data sintetik. Skor Qwen3 bukan pengesahan rasmi." : "Rujukan dipaparkan untuk jawapan berasaskan carian. Sahkan maklumat penting."}</p>
    </div>
  );
}

export default function App() {
  const [chatState, setChatState] = useState(() => loadChatHistory());
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [attachment, setAttachment] = useState(null);
  const [uploadError, setUploadError] = useState("");
  const [streamText, setStreamText] = useState("");
  const [requestStarted, setRequestStarted] = useState(0);
  const uploadVersion = useRef(0);
  useEffect(() => () => { if (attachment?.preview) URL.revokeObjectURL(attachment.preview); }, [attachment]);
  const [pendingSessionId, setPendingSessionId] = useState(null);
  const [error, setError] = useState(null);
  const [storageError, setStorageError] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(() => {
    try {
      return window.localStorage.getItem("warisan.sidebar-collapsed.v1") === "true";
    } catch {
      return false;
    }
  });
  const [health, setHealth] = useState(null);
  const [theme, setTheme] = useState(() => resolveTheme());
  const [deepThinking, setDeepThinking] = useState(() => {
    try {
      return window.localStorage.getItem("warisan.deep-thinking.v1") === "true";
    } catch {
      return false;
    }
  });
  const bottomRef = useRef(null);
  const activeSession = chatState.sessions.find((session) => session.id === chatState.activeSessionId);
  const messages = activeSession?.messages || [];

  useEffect(() => {
    setStorageError(!saveChatHistory(chatState));
  }, [chatState]);

  useEffect(() => {
    const sync = (event) => {
      if (event.key !== HISTORY_STORAGE_KEY && !event.key?.startsWith(HISTORY_EVENT_PREFIX)) return;
      setChatState((current) => {
        const merged = mergeChatHistory(current, loadChatHistory());
        if (merged.activeSessionId && !merged.sessions.some((x) => x.id === merged.activeSessionId)) merged.activeSessionId = null;
        return JSON.stringify(merged) === JSON.stringify(current) ? current : merged;
      });
    };
    window.addEventListener("storage", sync);
    return () => window.removeEventListener("storage", sync);
  }, []);

  useLayoutEffect(() => {
    applyTheme(theme);
    saveTheme(theme);
  }, [theme]);

  useEffect(() => {
    try {
      window.localStorage.setItem("warisan.sidebar-collapsed.v1", String(sidebarCollapsed));
    } catch {
      // The layout still works when browser storage is unavailable.
    }
  }, [sidebarCollapsed]);

  useEffect(() => {
    try {
      window.localStorage.setItem("warisan.deep-thinking.v1", String(deepThinking));
    } catch {
      // The option remains usable for this visit when storage is unavailable.
    }
  }, [deepThinking]);

  useEffect(() => {
    let live = true;
    const refresh = () => getHealth().then((value) => { if (live) setHealth(value); })
      .catch(() => { if (live) setHealth((old) => ({ ...old, status: "degraded" })); });
    refresh();
    const timer = window.setInterval(refresh, 30_000);
    return () => { live = false; window.clearInterval(timer); };
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, loading, chatState.activeSessionId]);

  function clearAttachment() {
    uploadVersion.current += 1;
    setAttachment(null);
    setUploadError("");
  }
  async function selectFile(files) {
    const version = ++uploadVersion.current;
    setUploadError("");
    setAttachment(null);
    if (!health?.capabilities?.vision) { setUploadError("Analisis imej belum tersedia pada pelayan."); return; }
    if (files.length !== 1) { setUploadError("Lampirkan satu imej pada satu masa."); return; }
    const file = files[0];
    if (!["image/png", "image/jpeg", "image/webp"].includes(file.type) || file.size > 2_000_000) {
      setUploadError("Gunakan JPEG, PNG atau WebP di bawah 2 MB."); return;
    }
    try {
      const dataUrl = await new Promise((resolve, reject) => {
        const reader = new FileReader(); reader.onload = () => resolve(reader.result); reader.onerror = reject; reader.readAsDataURL(file);
      });
      const dimensions = await new Promise((resolve, reject) => {
        const image = new Image();
        image.onload = () => resolve([image.naturalWidth, image.naturalHeight]);
        image.onerror = () => reject(new Error("Imej tidak dapat dibaca."));
        image.src = dataUrl;
      });
      validateImageDimensions(...dimensions);
      if (uploadVersion.current !== version) return;
      setAttachment({ dataUrl, preview:URL.createObjectURL(file), name:file.name });
    } catch (error) {
      if (uploadVersion.current === version) setUploadError(error.message || "Imej tidak dapat dibaca. Sila cuba semula.");
    }
  }

  async function submitQuestion(forcedQuestion, appendUser = true, forceDeepThinking = deepThinking, imageOverride = undefined) {
    const prompt = (forcedQuestion ?? question).trim() || (attachment ? "Ringkaskan maksud imej ini dan perkara utama yang perlu saya fahami." : "");
    if (prompt.length < 2 || loading) return;
    const image = imageOverride === undefined ? attachment?.dataUrl : imageOverride;
    const sessionId = chatState.activeSessionId || crypto.randomUUID();
    const startingMessages = activeSession?.messages || [];
    const nextMessages = appendUser
      ? [...startingMessages, { id: crypto.randomUUID(), role: "user", content: prompt, ...(image ? { attachmentName: attachment?.name || "Imej dilampirkan" } : {}) }]
      : startingMessages;
    setQuestion("");
    setError(null);
    setLoading(true);
    setStreamText("");
    setRequestStarted(performance.now());
    setPendingSessionId(sessionId);
    setChatState((current) => updateConversation(current, sessionId, nextMessages));
    try {
      const history = startingMessages.slice(-6).map(({ role, content }) => ({ role, content }));
      const memory = relevantFeedback(prompt);
      const response = await askQuestion(prompt, history, undefined, forceDeepThinking ? "deep" : "auto", [], sessionId, {stream:true, image, onDelta:setStreamText});
      setChatState((current) => {
        const target = current.sessions.find((session) => session.id === sessionId);
        const targetMessages = target?.messages || nextMessages;
        const updated = updateConversation(current, sessionId, [...targetMessages, {
          id: crypto.randomUUID(),
          role: "assistant",
          requestHistory: history,
          question: prompt,
          content: response.answer,
          meta: response,
        }]);
        return current.activeSessionId === sessionId ? updated : {...updated,activeSessionId:current.activeSessionId};
      });
      clearAttachment();
    } catch (requestError) {
      setError({ message: requestError.message, prompt, sessionId, deepThinking: forceDeepThinking, image });
    } finally {
      setLoading(false);
      setStreamText("");
      setPendingSessionId(null);
    }
  }

  function startNewConversation() {
    clearAttachment();
    setChatState((current) => ({ ...current, activeSessionId: null }));
    setQuestion("");
    setError(null);
    setSidebarOpen(false);
  }

  function selectConversation(sessionId) {
    clearAttachment();
    setChatState((current) => ({ ...current, activeSessionId: sessionId }));
    setError(null);
    setSidebarOpen(false);
  }

  function deleteConversation(sessionId) {
    setChatState((current) => removeConversation(current, sessionId));
    if (error?.sessionId === sessionId) setError(null);
  }

  return (
    <div className="app-shell">
      <Sidebar
        open={sidebarOpen}
        collapsed={sidebarCollapsed}
        onClose={() => setSidebarOpen(false)}
        onToggleCollapse={() => setSidebarCollapsed((current) => !current)}
        onNewChat={startNewConversation}
        sessions={chatState.sessions}
        activeSessionId={chatState.activeSessionId}
        onSelectSession={selectConversation}
        onDeleteSession={deleteConversation}
        health={health}
      />

      <main className={`main-panel ${sidebarCollapsed ? "is-sidebar-collapsed" : ""}`}>
        <header className="topbar">
          <button className="icon-button menu-button" onClick={() => setSidebarOpen(true)} aria-label="Buka menu"><Menu size={21} /></button>
          <div className="mobile-brand"><Brand /></div>
          <div className="topbar-title">
            <span>{activeSession?.title || "Khidmat Nasihat Bahasa"}</span>
            <small>{health?.mode === "ui-fixture" ? "Pratonton tempatan · data ujian" : health?.mode === "vercel-demo" ? "Demo QA Melayu · dinilai Qwen3" : "Pembantu bahasa · langsung & bersumber"}</small>
          </div>
          <StatusPill health={health} />
          <button
            className="icon-button theme-toggle"
            onClick={() => setTheme((current) => current === "dark" ? "light" : "dark")}
            aria-label={theme === "dark" ? "Gunakan mod cerah" : "Gunakan mod gelap"}
            title={theme === "dark" ? "Mod cerah" : "Mod gelap"}
            aria-pressed={theme === "dark"}
          >
            {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
          </button>
          {messages.length > 0 && <button className="reset-button" onClick={startNewConversation}><RotateCcw size={15} /> Chat baharu</button>}
        </header>

        <div className={`conversation ${messages.length ? "has-messages" : "is-empty"}`}>
          {messages.length === 0 ? (
            <Welcome onSelect={(prompt) => submitQuestion(prompt)} demo={health?.mode === "vercel-demo"} />
          ) : (
            <div className="message-list">
              {messages.map((message) => <Message key={message.id} message={message} translationReady={Boolean(health?.capabilities?.translation)} feedbackCommentsReady={health?.capabilities?.feedback_comments === true} />)}
              {loading && pendingSessionId === chatState.activeSessionId && <><ThinkingMessage started={requestStarted} />{streamText && <Message message={{role:"assistant",content:streamText}} />}</>}
              {error?.sessionId === chatState.activeSessionId && (
                <div className="error-card" role="alert">
                  <HelpCircle size={18} />
                  <div><strong>Jawapan tidak dapat dijana</strong><p>{error.message}</p></div>
                  <button onClick={() => submitQuestion(error.prompt, false, error.deepThinking, error.image)}>Cuba lagi</button>
                </div>
              )}
              <div ref={bottomRef} />
            </div>
          )}
        </div>

        {storageError && <p role="alert">Sejarah tidak dapat disimpan pada peranti ini. Salin jawapan penting sebelum menutup halaman.</p>}
        <Composer
          hasHistory={messages.length > 0}
          attachment={attachment} onFile={selectFile} onRemoveFile={clearAttachment}
          visionReady={Boolean(health?.capabilities?.vision)} uploadError={uploadError}
          value={question}
          onChange={setQuestion}
          onSubmit={() => submitQuestion()}
          disabled={loading}
          demo={health?.mode === "vercel-demo"}
          deepThinking={deepThinking}
          onToggleDeepThinking={() => setDeepThinking((current) => !current)}
        />
      </main>
    </div>
  );
}
