import { vi } from "vitest";
import type { Draft, RequestDetail, Session, Status } from "../api";

export const CLARA: RequestDetail = {
  id: "clara",
  subject: "Bremse defekt",
  sender_name: "Clara Muster",
  sender_email: "clara@example.com",
  body: "Die hintere Bremse schleift.",
  received_at: "2026-12-22T09:00:00Z",
  status: "open",
  category: "complaint",
  team: "service",
  reply: "Wir sehen uns das an.",
  version: 2,
  events: [
    {
      id: 1,
      action: "suggested",
      actor: "Vorschlagsdienst",
      details: { source: "rules", fallback_reason: "timeout" },
      created_at: "2026-12-22T09:00:01Z",
    },
  ],
};

export const EMIL: RequestDetail = {
  ...CLARA,
  id: "emil",
  subject: "Frage zur Rechnung",
  sender_name: "Emil Testmann",
  category: "invoice",
  team: "accounting",
  reply: "Wir prüfen die Rechnung.",
};

interface Call {
  method: string;
  path: string;
  body: unknown;
}

/** An in-memory stand-in for the API behind fetch, with the same version check. */
export class FakeApi {
  readonly calls: Call[] = [];
  readonly requests: Map<string, RequestDetail>;
  session: Session | null = { name: "Jana Beispiel", tenant_name: "Fahrradhaus Beispiel" };
  isDown = false;

  constructor(...requests: RequestDetail[]) {
    this.requests = new Map(requests.map((request) => [request.id, request]));
    vi.stubGlobal("fetch", (url: string, init: RequestInit) => this.fetch(url, init));
  }

  /** Somebody else saves a new text. */
  editElsewhere(id: string, reply: string) {
    const request = this.requests.get(id);
    if (request) this.requests.set(id, { ...request, reply, version: request.version + 1 });
  }

  private fetch(url: string, init: RequestInit): Promise<Response> {
    if (this.isDown) return Promise.reject(new TypeError("Failed to fetch"));
    const path = url.replace("/api", "");
    const body: unknown = typeof init.body === "string" ? JSON.parse(init.body) : null;
    const method = init.method ?? "GET";
    if (method !== "GET") this.calls.push({ method, path, body });
    const [status, answer] = this.answer(method, path, body);
    return Promise.resolve(Response.json(answer, { status }));
  }

  private answer(method: string, path: string, body: unknown): [number, unknown] {
    if (path === "/session") {
      if (method === "POST") {
        if ((body as { access_code: string }).access_code !== "demo") {
          return [401, { detail: "unknown_access_code" }];
        }
        this.session = { name: "Jana Beispiel", tenant_name: "Fahrradhaus Beispiel" };
      }
      return this.session ? [200, this.session] : [401, { detail: "not_signed_in" }];
    }
    if (!this.session) return [401, { detail: "not_signed_in" }];
    if (path.startsWith("/requests?status=")) {
      const status = path.split("=")[1];
      return [200, [...this.requests.values()].filter((request) => request.status === status)];
    }

    const [, , id = "", action] = path.split("/");
    const request = this.requests.get(id);
    if (!request) return [404, { detail: "request_not_found" }];
    if (!action) return [200, request];

    const change = body as { version: number; draft?: Draft; status?: Status };
    if (change.version !== request.version) return [409, { detail: "version_outdated" }];
    const updated: RequestDetail = {
      ...request,
      ...change.draft,
      status: change.status ?? request.status,
      version: request.version + 1,
      events: change.status
        ? [
            ...request.events,
            {
              id: request.events.length + 1,
              action: change.status === "open" ? "reopened" : change.status,
              actor: this.session.name,
              details: {},
              created_at: "2026-12-22T10:00:00Z",
            },
          ]
        : request.events,
    };
    this.requests.set(id, updated);
    return [200, updated];
  }
}
