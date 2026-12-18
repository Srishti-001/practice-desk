import { useEffect, useRef, useState } from 'react';
import { CitationDetail, evidenceBlob, getCitation } from './api';

export function CitationViewer({ token, firm, client, chunk, close }: {
  token: string; firm: string; client: string; chunk: string; close: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [detail, setDetail] = useState<CitationDetail | null>(null);
  const [image, setImage] = useState('');
  const [error, setError] = useState('');
  useEffect(() => {
    dialog.current?.showModal();
    let active = true;
    let objectUrl = '';
    setDetail(null); setImage(''); setError('');
    const prefix = `/firms/${firm}/clients/${client}/citations/${chunk}`;
    Promise.all([getCitation(token, firm, client, chunk), evidenceBlob(token, prefix + '/page')])
      .then(([data, blob]) => {
        if (!active) return;
        objectUrl = URL.createObjectURL(blob);
        setDetail(data); setImage(objectUrl);
      }).catch(() => { if (active) setError('Evidence unavailable or access denied. Run the question again.'); });
    return () => { active = false; if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [token, firm, client, chunk]);
  async function downloadOriginal() {
    if (!detail) return;
    try {
      const blob = await evidenceBlob(token, `/firms/${firm}/clients/${client}/documents/${detail.document_id}/original`);
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url; link.download = detail.filename; link.click();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch { setError('Original download unavailable or access denied.'); }
  }
  return <dialog ref={dialog} className="evidence-dialog" onCancel={close} onClose={close} aria-labelledby="evidence-title">
    <header className="panel-heading"><h2 id="evidence-title">{detail ? `${detail.filename} · Page ${detail.page}` : 'Loading evidence…'}</h2>
      <button autoFocus onClick={close}>Close</button></header>
    {error && <p role="alert" className="error">{error}</p>}
    {detail && <>
      <button onClick={downloadOriginal}>Download original</button>
      <p>{detail.boxes.length ? 'Highlighted text matches the cited passage.' : 'No reliable highlight found. Review the original page and passage below.'}</p>
      <div className="evidence-page">
        <img src={image} alt={`Original page ${detail.page} of ${detail.filename}`} />
        <svg viewBox="0 0 1 1" preserveAspectRatio="none" aria-hidden="true">
          {detail.boxes.map((b, i) => <rect key={i} x={b[0]} y={b[1]} width={b[2]-b[0]} height={b[3]-b[1]} />)}
        </svg>
      </div>
      <h3>Cited passage</h3><p className="evidence-passage">{detail.passage}</p>
    </>}
  </dialog>;
}
