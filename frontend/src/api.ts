export type Status = "open" | "approved" | "rejected";
export type Category = "appointment" | "complaint" | "invoice" | "offer" | "other";
export type Team = "accounting" | "office" | "sales" | "service";

export interface Session {
  name: string;
  tenant_name: string;
}

export interface Draft {
  category: Category;
  team: Team;
  reply: string;
}

export interface RequestSummary {
  id: string;
  subject: string;
  sender_name: string;
  received_at: string;
  status: Status;
  category: Category | null;
}

export interface AuditEvent {
  id: number;
  action: "received" | "suggested" | "edited" | "approved" | "rejected" | "reopened";
  actor: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface RequestDetail extends RequestSummary {
  sender_email: string;
  body: string;
  team: Team | null;
  reply: string | null;
  version: number;
  events: AuditEvent[];
}

/** `code` is the machine-readable reason of the API, for example "version_outdated". */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
  ) {
    super(code);
  }
}

async function call(method: string, path: string, body?: unknown): Promise<unknown> {
  const response = await fetch(`/api${path}`, {
    method,
    ...(body !== undefined && {
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  });
  const answer: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = (answer as { detail?: unknown } | null)?.detail;
    throw new ApiError(response.status, typeof detail === "string" ? detail : "unexpected");
  }
  return answer;
}

export async function getSession(): Promise<Session | null> {
  try {
    return (await call("GET", "/session")) as Session;
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) return null;
    throw error;
  }
}

export async function signIn(name: string, accessCode: string): Promise<Session> {
  return (await call("POST", "/session", { name, access_code: accessCode })) as Session;
}

export async function signOut(): Promise<void> {
  await call("DELETE", "/session");
}

export async function listRequests(status: Status): Promise<RequestSummary[]> {
  return (await call("GET", `/requests?status=${status}`)) as RequestSummary[];
}

export async function getRequest(id: string): Promise<RequestDetail> {
  return (await call("GET", `/requests/${id}`)) as RequestDetail;
}

export async function saveDraft(id: string, version: number, draft: Draft): Promise<RequestDetail> {
  return (await call("PUT", `/requests/${id}/draft`, { version, draft })) as RequestDetail;
}

export async function setStatus(
  id: string,
  version: number,
  status: Status,
): Promise<RequestDetail> {
  return (await call("POST", `/requests/${id}/status`, { version, status })) as RequestDetail;
}

export function documentUrl(id: string): string {
  return `/api/requests/${id}/document`;
}
