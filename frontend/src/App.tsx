import { FormEvent, useEffect, useMemo, useState } from "react";
import {
  ApiError,
  ChatResult,
  ClientWorkspace,
  Document,
  Extraction,
  Firm,
  chat,
  createClient,
  extractDocument,
  getExtraction,
  listClients,
  listDocuments,
  listFirms,
  login,
  signup,
  uploadDocuments,
  acceptInvitation,
} from "./api";
import { ChatMessages, ExtractionView } from "./components";
import { CitationViewer } from "./CitationViewer";
import { MembersPanel } from "./MembersPanel";

const TOKEN_KEY = "practice-desk-token";

export default function App() {
  const [token, setToken] = useState<string | null>(() =>
    sessionStorage.getItem(TOKEN_KEY),
  );
  const [mode, setMode] = useState<"login" | "signup">("login");
  const [firms, setFirms] = useState<Firm[]>([]);
  const [activeFirm, setActiveFirm] = useState<Firm | null>(null);
  const [clients, setClients] = useState<ClientWorkspace[]>([]);
  const [activeClient, setActiveClient] = useState<ClientWorkspace | null>(null);
  const [documents, setDocuments] = useState<Document[]>([]);
  const [selectedDocument, setSelectedDocument] = useState<Document | null>(null);
  const [extraction, setExtraction] = useState<Extraction | null>(null);
  const [query, setQuery] = useState("");
  const [scopeDocument, setScopeDocument] = useState("");
  const [messages, setMessages] = useState<ChatResult[]>([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [uploading, setUploading] = useState(false);
  const [citation, setCitation] = useState<string | null>(null);
  const [joinCode, setJoinCode] = useState('');
  useEffect(() => { setCitation(null); }, [token, activeFirm?.id, activeClient?.id]);

  useEffect(() => {
    if (!token) return;
    listFirms(token).then((items) => {
      setFirms(items);
      setActiveFirm((current) => current ?? items[0] ?? null);
    }).catch(handleError);
  }, [token]);

  useEffect(() => {
    if (!token || !activeFirm) {
      setClients([]);
      setActiveClient(null);
      return;
    }
    listClients(token, activeFirm.id).then((items) => {
      setClients(items);
      setActiveClient((current) =>
        current?.firm_id === activeFirm.id &&
        items.some((item) => item.id === current.id)
          ? items.find((item) => item.id === current!.id) ?? null
          : items[0] ?? null,
      );
    }).catch(handleError);
  }, [token, activeFirm?.id]);

  useEffect(() => {
    if (!token || !activeFirm || !activeClient) {
      setDocuments([]);
      setSelectedDocument(null);
      setExtraction(null);
      setMessages([]);
      return;
    }
    setMessages([]);
    refreshDocuments(token, activeFirm.id, activeClient.id);
  }, [token, activeFirm?.id, activeClient?.id]);

  useEffect(() => {
    if (!token || !activeFirm || !activeClient) return;
    const hasPending = documents.some(
      (document) => document.status === "Queued" || document.status === "Processing",
    );
    if (!hasPending) return;
    const timer = window.setInterval(() => {
      refreshDocuments(token, activeFirm.id, activeClient.id);
    }, 3000);
    return () => window.clearInterval(timer);
  }, [documents, token, activeFirm?.id, activeClient?.id]);

  function handleError(reason: unknown) {
    setError(
      reason instanceof ApiError
        ? reason.message
        : reason instanceof Error
          ? reason.message
          : "Unexpected error",
    );
  }

  async function refreshDocuments(
    authToken: string,
    firmId: string,
    clientId: string,
  ) {
    try {
      const items = await listDocuments(authToken, firmId, clientId);
      setDocuments(items);
    } catch (reason) {
      handleError(reason);
    }
  }

  async function submitAuth(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    const form = new FormData(event.currentTarget);
    const email = String(form.get("email") ?? "");
    const password = String(form.get("password") ?? "");
    try {
      const result =
        mode === "login"
          ? await login(email, password)
          : await signup(
              email,
              password,
              String(form.get("displayName") ?? ""),
              String(form.get("firmName") ?? ""),
              joinCode.trim() || undefined,
            );
      sessionStorage.setItem(TOKEN_KEY, result.access_token);
      setToken(result.access_token);
    } catch (reason) {
      handleError(reason);
    }
  }

  function logout() {
    sessionStorage.removeItem(TOKEN_KEY);
    setToken(null);
    setActiveFirm(null);
    setActiveClient(null);
    setFirms([]);
    setClients([]);
    setMessages([]);
  }

  async function createClientWorkspace(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !activeFirm) return;
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    const name = String(form.get("name") ?? "").trim();
    if (!name) return;
    try {
      const workspace = await createClient(token, activeFirm.id, name);
      setClients((current) => [...current, workspace]);
      setActiveClient(workspace);
      setNotice(`Created client workspace ${workspace.name}`);
      formElement.reset();
    } catch (reason) {
      handleError(reason);
    }
  }

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !activeFirm || !activeClient) return;
    const form = event.currentTarget;
    const input = form.elements.namedItem("files") as HTMLInputElement;
    const files = Array.from(input.files ?? []);
    if (!files.length) return;
    setUploading(true);
    setError("");
    try {
      const result = await uploadDocuments(
        token,
        activeFirm.id,
        activeClient.id,
        files,
      );
      setNotice(
        `${result.documents.length} upload(s) acknowledged; ` +
        `${result.documents.filter((document) => document.duplicate).length} duplicate(s)`,
      );
      await refreshDocuments(token, activeFirm.id, activeClient.id);
    } catch (reason) {
      handleError(reason);
    } finally {
      setUploading(false);
      form.reset();
    }
  }

  async function openDocument(document: Document) {
    setSelectedDocument(document);
    setExtraction(null);
    setError("");
    if (!token || !activeFirm || !activeClient) return;
    try {
      const existing = await getExtraction(
        token,
        activeFirm.id,
        activeClient.id,
        document.id,
      );
      setExtraction(existing);
    } catch (reason) {
      if (reason instanceof ApiError && reason.status === 404) {
        setNotice("Extraction is not ready. Start extraction from this document.");
      } else {
        handleError(reason);
      }
    }
  }

  async function runExtraction() {
    if (!token || !activeFirm || !activeClient || !selectedDocument) return;
    setError("");
    try {
      const result = await extractDocument(
        token,
        activeFirm.id,
        activeClient.id,
        selectedDocument.id,
      );
      setExtraction(result);
      setNotice("Extraction complete");
      await refreshDocuments(token, activeFirm.id, activeClient.id);
    } catch (reason) {
      handleError(reason);
    }
  }

  async function askQuestion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const question = query.trim();
    if (!token || !activeFirm || !activeClient || !question) return;
    setError("");
    try {
      const result = await chat(
        token,
        activeFirm.id,
        activeClient.id,
        question,
        scopeDocument || undefined,
      );
      setMessages((current) => [...current, result]);
      setQuery("");
    } catch (reason) {
      handleError(reason);
    }
  }

  const activeBanner = useMemo(
    () =>
      activeFirm && activeClient
        ? `${activeFirm.name} › ${activeClient.name}`
        : "Select a firm and client",
    [activeFirm, activeClient],
  );

  if (!token) {
    return (
      <main className="auth-shell">
        <section className="auth-card">
          <div>
            <p className="eyebrow">Practice Desk</p>
            <h1>Document intelligence for accountants</h1>
          </div>
          <div className="segmented">
            <button className={mode === "login" ? "active" : ""} onClick={() => setMode("login")}>Log in</button>
            <button className={mode === "signup" ? "active" : ""} onClick={() => setMode("signup")}>Sign up</button>
          </div>
          <form className="form" onSubmit={submitAuth}>
            {mode === "signup" && (
              <>
                <label>Display name<input name="displayName" required /></label>
                <label>Invitation code (optional)<input name="invitation" type="password" value={joinCode} onChange={event => setJoinCode(event.target.value)} /></label>
                {!joinCode && <label>Firm name<input name="firmName" required /></label>}
              </>
            )}
            <label>Email<input name="email" type="email" required /></label>
            <label>Password<input name="password" type="password" minLength={12} required /></label>
            {error && <p className="error">{error}</p>}
            <button className="primary" type="submit">{mode === "login" ? "Log in" : joinCode ? "Join firm" : "Create firm"}</button>
          </form>
        </section>
      </main>
    );
  }

  return (
    <main className="app-shell">
      <header className="topbar">
        <div>
          <p className="eyebrow">Practice Desk</p>
          <strong>{activeBanner}</strong>
        </div>
        <button className="text-button" onClick={logout}>Log out</button>
      </header>

      <nav className="selectors">
        <label>
          Firm
          <select
            value={activeFirm?.id ?? ""}
            onChange={(event) =>
              setActiveFirm(firms.find((firm) => firm.id === event.target.value) ?? null)
            }
          >
            {firms.map((firm) => (
              <option key={firm.id} value={firm.id}>{firm.name}</option>
            ))}
          </select>
        </label>
        <label>
          Client
          <select
            value={activeClient?.id ?? ""}
            onChange={(event) =>
              setActiveClient(clients.find((client) => client.id === event.target.value) ?? null)
            }
          >
            {clients.map((client) => (
              <option key={client.id} value={client.id}>{client.name}</option>
            ))}
          </select>
        </label>
      </nav>

      <details className="members-panel"><summary>Join a firm with an invitation</summary>
        <form className="inline-form" onSubmit={async event => {
          event.preventDefault();
          const form = event.currentTarget;
          const code = String(new FormData(form).get('code') ?? '');
          try { await acceptInvitation(token, code); setFirms(await listFirms(token)); form.reset(); setNotice('Invitation accepted. Select the firm above.'); }
          catch (reason) { handleError(reason); }
        }}><label>Invitation code<input name="code" type="password" required /></label><button type="submit">Accept invitation</button></form>
      </details>
      {activeFirm && ['owner', 'admin'].includes(activeFirm.role) && <MembersPanel key={activeFirm.id} token={token} firm={activeFirm} clients={clients} />}

      {error && <p className="global error">{error}</p>}
      {notice && <p className="global notice">{notice}</p>}

      <div className="workspace-grid">
        <aside className="panel documents-panel">
          <div className="panel-heading">
            <h2>Documents</h2>
            <span>{documents.length}</span>
          </div>
          {activeFirm && (activeFirm.role === "owner" || activeFirm.role === "admin") && (
            <form className="inline-form" onSubmit={createClientWorkspace}>
              <input name="name" placeholder="New client workspace" />
              <button type="submit">Add</button>
            </form>
          )}
          {activeFirm && activeClient && (
            <form className="upload" onSubmit={upload}>
              <input name="files" type="file" multiple accept=".pdf,.png,.jpg,.jpeg" />
              <button className="primary" type="submit" disabled={uploading}>
                {uploading ? "Uploading…" : "Upload"}
              </button>
            </form>
          )}
          <div className="document-list">
            {documents.map((document) => (
              <button
                className={selectedDocument?.id === document.id ? "document active" : "document"}
                key={document.id}
                onClick={() => openDocument(document)}
              >
                <strong>{document.original_filename}</strong>
                <span className={`status ${document.status.toLowerCase()}`}>{document.status}</span>
                {document.failure_stage && <small>{document.failure_stage}: {document.error_message}</small>}
              </button>
            ))}
          </div>
        </aside>

        <section className="panel extraction-panel">
          <div className="panel-heading">
            <h2>Extraction</h2>
            {selectedDocument && (
              <button className="text-button" onClick={runExtraction}>Extract now</button>
            )}
          </div>
          {selectedDocument ? (
            <>
              <h3>{selectedDocument.original_filename}</h3>
              {extraction ? (
                <ExtractionView extraction={extraction} />
              ) : (
                <p className="muted">No extraction payload yet.</p>
              )}
            </>
          ) : (
            <p className="muted">Select a document to inspect transcription and tables.</p>
          )}
        </section>

        <section className="panel chat-panel">
          <div className="panel-heading">
            <h2>Evidence chat</h2>
          </div>
          <label className="scope">
            Evidence scope
            <select value={scopeDocument} onChange={(event) => setScopeDocument(event.target.value)}>
              <option value="">All ready documents</option>
              {documents.filter((document) => document.status === "Ready").map((document) => (
                <option key={document.id} value={document.id}>{document.original_filename}</option>
              ))}
            </select>
          </label>
          <ChatMessages
            messages={messages}
            query={query}
            setQuery={setQuery}
            submit={askQuestion}
            openCitation={setCitation}
          />
        </section>
      </div>
      {citation && activeFirm && activeClient && <CitationViewer token={token}
        firm={activeFirm.id} client={activeClient.id} chunk={citation} close={() => setCitation(null)} />}
    </main>
  );
}
