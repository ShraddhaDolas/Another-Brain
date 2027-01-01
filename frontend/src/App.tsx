import {
  ArrowUp,
  BookOpen,
  BrainCircuit,
  Check,
  FileText,
  FileUp,
  Menu,
  MessageSquareText,
  Plus,
  ShieldCheck,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import type { ChangeEvent, DragEvent, FormEvent } from "react";
import { askQuestion, fetchDocuments, fetchHealth, removeDocument, uploadDocument } from "./api";
import type { ChatTurn, DocumentRecord } from "./types";

const formats = ".pdf,.docx,.epub,.txt,.md";
const suggestions = [
  { title: "Give me the big picture", prompt: "Summarize the main ideas in my documents." },
  { title: "Find something specific", prompt: "What are the most important facts I should know?" },
  { title: "Make a connection", prompt: "How do the key ideas across these documents relate?" },
];

function formatSize(chunks: number) {
  return `${chunks} ${chunks === 1 ? "chunk" : "chunks"}`;
}

function App() {
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const [configured, setConfigured] = useState<boolean | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [removingId, setRemovingId] = useState("");
  const fileInput = useRef<HTMLInputElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  const refreshDocuments = useCallback(async () => {
    const found = await fetchDocuments();
    setDocuments(found);
    setSelectedIds((previous) => {
      const next = new Set([...previous].filter((id) => found.some((item) => item.id === id)));
      if (next.size === 0 && found.length > 0) {
        found.forEach((item) => next.add(item.id));
      }
      return next;
    });
    return found;
  }, []);

  useEffect(() => {
    void Promise.all([refreshDocuments(), fetchHealth()])
      .then(([, health]) => setConfigured(health.gemini_configured))
      .catch((reason: unknown) => {
        setError(reason instanceof Error ? reason.message : "Could not connect to the API.");
      });
  }, [refreshDocuments]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [turns, loading]);

  async function handleFiles(files: FileList | File[]) {
    const chosen = Array.from(files);
    if (chosen.length === 0) return;
    setError("");
    setUploading(true);
    let succeeded = 0;
    for (const file of chosen) {
      try {
        const added = await uploadDocument(file);
        setDocuments((current) => [added, ...current.filter((item) => item.id !== added.id)]);
        setSelectedIds((current) => new Set(current).add(added.id));
        succeeded += 1;
      } catch (reason) {
        setError(reason instanceof Error ? `${file.name}: ${reason.message}` : `Could not upload ${file.name}.`);
      }
    }
    if (succeeded > 0) {
      await refreshDocuments();
      setTurns([]);
    }
    setUploading(false);
    if (fileInput.current) fileInput.current.value = "";
  }

  function onFileChange(event: ChangeEvent<HTMLInputElement>) {
    if (event.target.files) void handleFiles(event.target.files);
  }

  function onDrop(event: DragEvent<HTMLElement>) {
    event.preventDefault();
    setDragging(false);
    void handleFiles(event.dataTransfer.files);
  }

  function toggleDocument(id: string) {
    setSelectedIds((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  async function deleteDocument(id: string) {
    setRemovingId(id);
    setError("");
    try {
      await removeDocument(id);
      setDocuments((current) => current.filter((item) => item.id !== id));
      setSelectedIds((current) => {
        const next = new Set(current);
        next.delete(id);
        return next;
      });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not remove the document.");
    } finally {
      setRemovingId("");
    }
  }

  async function submitQuestion(event?: FormEvent) {
    event?.preventDefault();
    const value = question.trim();
    if (!value || loading || selectedIds.size === 0) return;
    const previousTurns = turns;
    setTurns((current) => [...current, { role: "user", content: value }]);
    setQuestion("");
    setLoading(true);
    setError("");
    try {
      const response = await askQuestion(value, [...selectedIds], previousTurns);
      setTurns((current) => [
        ...current,
        { role: "assistant", content: response.answer, sources: response.sources },
      ]);
    } catch (reason) {
      setTurns((current) => [
        ...current,
        {
          role: "assistant",
          content: reason instanceof Error ? reason.message : "I couldn't answer that just now.",
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  const activeCount = selectedIds.size;
  const selectionLabel = activeCount === documents.length
    ? "your documents"
    : `${activeCount} selected ${activeCount === 1 ? "document" : "documents"}`;

  return (
    <main className={`app-shell${dragging ? " is-dragging" : ""}`} onDragEnter={(event) => { event.preventDefault(); if (event.dataTransfer.types.includes("Files")) setDragging(true); }} onDragOver={(event) => event.preventDefault()} onDragLeave={(event) => { if (event.currentTarget === event.target) setDragging(false); }} onDrop={onDrop}>
      <aside className={`sidebar${sidebarOpen ? " sidebar-open" : ""}`}>
        <div className="brand-row">
          <div className="brand-mark"><BrainCircuit size={20} strokeWidth={2.2} /></div>
          <div className="brand-name">another<span>brain</span></div>
          <button className="icon-button sidebar-close" aria-label="Close library" onClick={() => setSidebarOpen(false)}><X size={18} /></button>
        </div>

        <button className="new-chat-button" onClick={() => { setTurns([]); setError(""); }}>
          <Plus size={17} /> New conversation
        </button>

        <div className="library-heading">
          <div>
            <span className="eyebrow">YOUR LIBRARY</span>
            <span className="library-count">{documents.length}</span>
          </div>
          <button className="icon-button add-button" aria-label="Add documents" onClick={() => fileInput.current?.click()}><Plus size={18} /></button>
          <input ref={fileInput} className="visually-hidden" type="file" accept={formats} multiple onChange={onFileChange} />
        </div>

        <div className="document-list">
          {documents.map((document) => {
            const selected = selectedIds.has(document.id);
            return (
              <div className={`document-row${selected ? " document-selected" : ""}`} key={document.id}>
                <button className="document-select" onClick={() => toggleDocument(document.id)} aria-label={`${selected ? "Remove" : "Use"} ${document.filename}`}>
                  <span className={`doc-icon ${document.filename.toLowerCase().endsWith(".pdf") ? "pdf" : ""}`}><FileText size={16} /></span>
                  <span className="document-copy">
                    <span className="document-name" title={document.filename}>{document.filename}</span>
                    <span className="document-meta">{document.pages > 0 ? `${document.pages} ${document.pages === 1 ? "page" : "pages"} · ` : ""}{formatSize(document.chunks)}</span>
                  </span>
                  <span className="selection-check">{selected && <Check size={12} />}</span>
                </button>
                <button className="document-remove icon-button" aria-label={`Delete ${document.filename}`} disabled={removingId === document.id} onClick={() => void deleteDocument(document.id)}><Trash2 size={14} /></button>
              </div>
            );
          })}
          {documents.length === 0 && !uploading && (
            <button className="library-empty" onClick={() => fileInput.current?.click()}>
              <FileUp size={17} /><span>Your reading list is empty.<br /><b>Add a document to begin.</b></span>
            </button>
          )}
          {uploading && <div className="uploading-row"><span className="spinner" /> Indexing your document…</div>}
        </div>

        <div className="sidebar-spacer" />
        <div className="privacy-card">
          <div className="privacy-icon"><ShieldCheck size={16} /></div>
          <div><strong>Private by design</strong><p>Files stay on this device. Text is sent to Gemini for indexing and grounded answers.</p></div>
        </div>
        <div className="profile-row">
          <div className="avatar">AB</div>
          <div><strong>Private workspace</strong><span>Personal library</span></div>
          <span className="status-dot" />
        </div>
      </aside>

      {sidebarOpen && <button className="mobile-scrim" aria-label="Close menu" onClick={() => setSidebarOpen(false)} />}

      <section className="main-panel">
        <header className="topbar">
          <div className="topbar-left">
            <button className="icon-button mobile-menu" aria-label="Open library" onClick={() => setSidebarOpen(true)}><Menu size={19} /></button>
            <span className="breadcrumb-muted">Workspace</span><span className="breadcrumb-slash">/</span><span className="breadcrumb-current">Document chat</span>
          </div>
          <div className="topbar-right">
            <span className="model-badge"><span className="model-dot" /> Gemini · grounded</span>
            <div className="top-avatar">S</div>
          </div>
        </header>

        {configured === false && (
          <div className="config-banner"><Sparkles size={16} /><span><strong>One small setup step:</strong> add your Gemini API key to <code>backend/.env</code> to start chatting.</span></div>
        )}
        {error && <div className="error-banner" role="alert"><span>{error}</span><button className="icon-button" aria-label="Dismiss error" onClick={() => setError("")}><X size={16} /></button></div>}

        <div className="chat-scroll">
          <div className="chat-content">
            {turns.length === 0 ? (
              <div className="welcome">
                <div className="welcome-emblem"><BookOpen size={22} /><span><Sparkles size={12} /></span></div>
                <div className="welcome-kicker"><span className="welcome-rule" /> YOUR DOCUMENTS, UNDERSTOOD <span className="welcome-rule" /></div>
                <h1>A second brain for<br /><span>everything you read.</span></h1>
                <p className="welcome-intro">
                  {documents.length > 0
                    ? `I've read ${selectionLabel}. Ask me anything and I'll find the answer, with sources.`
                    : "Upload your notes, reports, or favorite books. Then ask anything — every answer comes with a source."}
                </p>
                {documents.length === 0 ? (
                  <button className="welcome-upload" onClick={() => fileInput.current?.click()} disabled={uploading}>
                    <span className="upload-icon"><FileUp size={19} /></span>
                    <span><strong>{uploading ? "Indexing your files…" : "Drop in your first document"}</strong><small>PDF, Word, EPUB, TXT, or Markdown · up to 50 MB</small></span>
                    <span className="upload-key">Browse files</span>
                  </button>
                ) : (
                  <div className="suggestion-grid">
                    {suggestions.map((suggestion, index) => (
                      <button key={suggestion.title} className="suggestion-card" onClick={() => setQuestion(suggestion.prompt)}>
                        <span className={`suggestion-icon suggestion-icon-${index}`}><MessageSquareText size={16} /></span>
                        <span><strong>{suggestion.title}</strong><small>{suggestion.prompt}</small></span>
                        <ArrowUp size={15} className="suggestion-arrow" />
                      </button>
                    ))}
                  </div>
                )}
                {documents.length === 0 && <div className="supported-note"><ShieldCheck size={14} /> Files stay local; text is sent to Gemini for answers</div>}
              </div>
            ) : (
              <div className="conversation">
                <div className="conversation-meta"><span className="conversation-line" /> CONVERSATION <span className="conversation-line" /></div>
                {turns.map((turn, index) => (
                  <article className={`message message-${turn.role}`} key={`${index}-${turn.role}`}>
                    <div className={`message-avatar ${turn.role === "assistant" ? "assistant-avatar" : "user-avatar"}`}>{turn.role === "assistant" ? <BrainCircuit size={17} /> : "S"}</div>
                    <div className="message-body">
                      <div className="message-author">{turn.role === "assistant" ? "Another Brain" : "You"}<span>{turn.role === "assistant" ? "· GROUNDED ANSWER" : ""}</span></div>
                      <div className="message-text">{turn.content}</div>
                      {turn.sources && turn.sources.length > 0 && (
                        <div className="sources-block">
                          <div className="sources-label"><BookOpen size={13} /> Sources from your library <span>{turn.sources.length}</span></div>
                          <div className="source-list">
                            {turn.sources.map((source, sourceIndex) => (
                              <div className="source-card" key={`${source.filename}-${source.page}-${sourceIndex}`}>
                                <span className="source-file-icon"><FileText size={14} /></span>
                                <span className="source-details"><strong>{source.filename}</strong><small>{source.page ? `Page ${source.page}` : source.section ? `Section ${source.section}` : "Document excerpt"} · “{source.excerpt}”</small></span>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  </article>
                ))}
                {loading && (
                  <div className="message message-assistant">
                    <div className="message-avatar assistant-avatar"><BrainCircuit size={17} /></div>
                    <div className="message-body"><div className="message-author">Another Brain<span>· SEARCHING YOUR LIBRARY</span></div><div className="thinking"><span /><span /><span /></div></div>
                  </div>
                )}
                <div ref={bottomRef} />
              </div>
            )}
          </div>
        </div>

        <div className="composer-wrap">
          <form className="composer" onSubmit={(event) => void submitQuestion(event)}>
            <textarea
              aria-label="Ask a question about your documents"
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  void submitQuestion();
                }
              }}
              placeholder={documents.length ? "Ask a question about your documents…" : "Add a document to start asking questions"}
              rows={1}
              disabled={documents.length === 0 || configured !== true}
            />
            <div className="composer-bottom">
              <div className="context-indicator">
                <span className={`context-dot${activeCount > 0 ? " context-active" : ""}`} />
                {activeCount > 0 ? `${activeCount} ${activeCount === 1 ? "document" : "documents"} in context` : "Select a document to chat"}
                {documents.length > 0 && <button type="button" className="context-edit" onClick={() => setSidebarOpen(true)}>Edit</button>}
              </div>
              <div className="composer-actions">
                <span className="enter-hint">↵ to send</span>
                <button className="send-button" type="submit" aria-label="Send question" disabled={!question.trim() || loading || activeCount === 0 || configured !== true}><ArrowUp size={18} /></button>
              </div>
            </div>
          </form>
          <div className="footnote"><ShieldCheck size={12} /> Answers are generated from your selected documents. Always verify important details.</div>
        </div>
      </section>

      {dragging && <div className="drop-overlay"><div><FileUp size={34} /><strong>Drop your documents here</strong><span>PDF · DOCX · EPUB · TXT · MD</span></div></div>}
    </main>
  );
}

export default App;
