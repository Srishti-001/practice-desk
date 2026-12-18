import { FormEvent } from "react";
import { ChatResult, Extraction } from "./api";

export function ExtractionView({ extraction }: { extraction: Extraction }) {
  return (
    <div className="extraction">
      {extraction.warnings.length > 0 && (
        <div className="warnings">
          <strong>Warnings</strong>
          {extraction.warnings.map((warning, index) => (
            <p key={index}>
              Page {String(warning.page ?? "?")}: {String(warning.message ?? warning.kind ?? "Needs review")}
            </p>
          ))}
        </div>
      )}

      <section>
        <h4>Structured fields</h4>
        <pre>{JSON.stringify(extraction.structured_fields, null, 2)}</pre>
      </section>

      <section>
        <h4>Tables</h4>
        {extraction.tables.length === 0 ? (
          <p className="muted">No table regions detected.</p>
        ) : (
          extraction.tables.map((table, index) => (
            <pre key={index}>{JSON.stringify(table, null, 2)}</pre>
          ))
        )}
      </section>

      <section>
        <h4>Page transcription</h4>
        {extraction.pages.map((page) => (
          <article className="page" key={page.page}>
            <div className="page-heading">
              <strong>Page {page.page}</strong>
              <span>{page.method}</span>
            </div>
            <p>{page.transcription || "No readable text extracted."}</p>
          </article>
        ))}
      </section>
    </div>
  );
}

export function ChatMessages({
  messages,
  query,
  setQuery,
  submit,
  openCitation,
}: {
  messages: ChatResult[];
  query: string;
  setQuery: (value: string) => void;
  submit: (event: FormEvent<HTMLFormElement>) => void;
  openCitation: (chunk: string) => void;
}) {
  return (
    <>
      <div className="messages">
        {messages.length === 0 && (
          <p className="muted">Ask a question about the Ready documents.</p>
        )}
        {messages.map((message, index) => (
          <article className="message" key={`${message.query}-${index}`}>
            <p className="question"><strong>Question:</strong> {message.query}</p>
            <p>{message.answer}</p>
            <div className="cache-row">
              <span className={message.cache === "HIT" ? "cache hit" : "cache miss"}>
                Cache {message.cache}
              </span>
              <span>{message.compute_time_ms.toFixed(2)} ms</span>
              <span>{message.mode}</span>
              <span>
                {message.retrieval_mode === "keyword_only"
                  ? "Keyword-only fallback (embeddings unavailable)"
                  : "Hybrid retrieval"}
              </span>
            </div>
            {message.conflict && (
              <div className="conflict">
                <strong>Possible conflict</strong>
                <p>{String(message.conflict.message ?? "")}</p>
              </div>
            )}
            {message.citations.length > 0 && (
              <div className="citations">
                {message.citations.map((citation) => (
                  <blockquote key={citation.chunk_id}>
                    <button className="text-button" onClick={() => openCitation(citation.chunk_id)}>
                      Open source · Page {citation.page}
                    </button>
                    {citation.parent_section && <em>{citation.parent_section}</em>}
                    <p>{citation.passage}</p>
                  </blockquote>
                ))}
              </div>
            )}
          </article>
        ))}
      </div>
      <form className="chat-form" onSubmit={submit}>
        <input
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Ask an evidence-backed question"
        />
        <button className="primary" type="submit">Ask</button>
      </form>
    </>
  );
}
