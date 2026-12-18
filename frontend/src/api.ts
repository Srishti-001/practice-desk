export type Firm = {
  id: string;
  name: string;
  role: "owner" | "admin" | "accountant" | "client";
};

export type ClientWorkspace = {
  id: string;
  firm_id: string;
  name: string;
  created_at: string;
};

export type Document = {
  id: string;
  original_filename: string;
  sha256: string;
  content_type: string;
  size_bytes: number;
  page_count: number | null;
  status: "Queued" | "Processing" | "Ready" | "Failed";
  failure_stage: string | null;
  error_message: string | null;
  created_at: string;
  duplicate: boolean;
};

export type Extraction = {
  document_id: string;
  pages: Array<{
    page: number;
    document_id: string;
    bbox: number[] | null;
    text_anchor: string | null;
    method: string;
    transcription: string;
    words: Array<Record<string, unknown>>;
  }>;
  tables: Array<Record<string, unknown>>;
  structured_fields: Record<string, unknown>;
  warnings: Array<Record<string, unknown>>;
};

export type ChatResult = {
  query: string;
  document_scope: string;
  answer: string;
  citations: Array<{
    chunk_id: string;
    document_id: string;
    page: number;
    passage: string;
    parent_section: string | null;
  }>;
  mode: "extractive" | "gemini";
  retrieval_mode: "hybrid" | "keyword_only";
  conflict: null | Record<string, unknown>;
  cache: "HIT" | "MISS";
  compute_time_ms: number;
};

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";

export type CitationDetail = {
  chunk_id: string; document_id: string; filename: string; page: number;
  passage: string; boxes: number[][];
};

export const getCitation = (token: string, firm: string, client: string, chunk: string) =>
  request<CitationDetail>(`/firms/${firm}/clients/${client}/citations/${chunk}`, {}, token);

export async function evidenceBlob(token: string, path: string) {
  const response = await fetch(`${API_BASE}${path}`, { headers: { Authorization: `Bearer ${token}` } });
  if (!response.ok) throw new ApiError(response.status, "Evidence unavailable or access denied");
  return response.blob();
}

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string,
): Promise<T> {
  const headers = new Headers(options.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (!(options.body instanceof FormData) && options.body) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") message = body.detail;
    } catch {
      // Keep the generic status message.
    }
    throw new ApiError(response.status, message);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export async function login(email: string, password: string) {
  return request<{
    access_token: string;
    user: { id: string; email: string; display_name: string };
    firms: Firm[];
  }>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export async function signup(
  email: string,
  password: string,
  displayName: string,
  firmName: string,
  invitationToken?: string,
) {
  return request<{
    access_token: string;
    user: { id: string; email: string; display_name: string };
    firms: Firm[];
  }>("/auth/signup", {
    method: "POST",
    body: JSON.stringify({
      email,
      password,
      display_name: displayName,
      firm_name: invitationToken ? null : firmName,
      invitation_token: invitationToken || null,
    }),
  });
}

export const listFirms = (token: string) =>
  request<Firm[]>("/firms", {}, token);

export type Member = { user_id: string; display_name: string; email: string;
  role: Firm['role']; client_ids: string[]; can_manage: boolean };
export type Invitation = { id: string; email: string; role: string; expires_at: string };
export const listMembers = (token: string, firm: string) => request<Member[]>(`/firms/${firm}/members`, {}, token);
export const listInvitations = (token: string, firm: string) => request<Invitation[]>(`/firms/${firm}/invitations`, {}, token);
export const inviteMember = (token: string, firm: string, email: string, role: string) =>
  request<Invitation & { invitation_token: string }>(`/firms/${firm}/invitations`, { method: 'POST', body: JSON.stringify({email, role}) }, token);
export const revokeInvitation = (token: string, firm: string, id: string) =>
  request<void>(`/firms/${firm}/invitations/${id}`, {method: 'DELETE'}, token);
export const changeMemberRole = (token: string, firm: string, user: string, role: string) =>
  request<void>(`/firms/${firm}/members/${user}`, {method: 'PATCH', body: JSON.stringify({role})}, token);
export const removeMember = (token: string, firm: string, user: string) =>
  request<void>(`/firms/${firm}/members/${user}`, {method: 'DELETE'}, token);
export const assignMember = (token: string, firm: string, client: string, user: string, assigned: boolean) =>
  request<void>(`/firms/${firm}/clients/${client}/assignments${assigned ? '' : '/' + user}`,
    {method: assigned ? 'POST' : 'DELETE', ...(assigned ? {body: JSON.stringify({user_id: user})} : {})}, token);
export const acceptInvitation = (token: string, code: string) =>
  request<void>('/auth/accept-invitation', {method: 'POST', body: JSON.stringify({token: code})}, token);

export const listClients = (token: string, firmId: string) =>
  request<ClientWorkspace[]>(`/firms/${firmId}/clients`, {}, token);

export const createClient = (
  token: string,
  firmId: string,
  name: string,
) =>
  request<ClientWorkspace>(`/firms/${firmId}/clients`, {
    method: "POST",
    body: JSON.stringify({ name }),
  }, token);

export const listDocuments = (token: string, firmId: string, clientId: string) =>
  request<Document[]>(`/firms/${firmId}/clients/${clientId}/documents`, {}, token);

export async function uploadDocuments(
  token: string,
  firmId: string,
  clientId: string,
  files: File[],
) {
  const form = new FormData();
  files.forEach((file) => form.append("files", file));
  return request<{ documents: Document[] }>(
    `/firms/${firmId}/clients/${clientId}/documents`,
    { method: "POST", body: form },
    token,
  );
}

export const extractDocument = (
  token: string,
  firmId: string,
  clientId: string,
  documentId: string,
) =>
  request<Extraction>(
    `/firms/${firmId}/clients/${clientId}/documents/${documentId}/extract`,
    { method: "POST" },
    token,
  );

export const getExtraction = (
  token: string,
  firmId: string,
  clientId: string,
  documentId: string,
) =>
  request<Extraction>(
    `/firms/${firmId}/clients/${clientId}/documents/${documentId}/extraction`,
    {},
    token,
  );

export const chat = (
  token: string,
  firmId: string,
  clientId: string,
  query: string,
  documentId?: string,
) =>
  request<ChatResult>(
    `/firms/${firmId}/clients/${clientId}/chat`,
    {
      method: "POST",
      body: JSON.stringify({
        query,
        document_id: documentId ?? null,
        top_k: 5,
      }),
    },
    token,
  );

