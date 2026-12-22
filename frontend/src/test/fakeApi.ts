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

const BIKE_SHOP = "Fahrradhaus Beispiel";
const BOOK_SHOP = "Buchhandlung Muster";
const TENANTS: Partial<Record<string, string>> = { demo: BIKE_SHOP, "buch-demo": BOOK_SHOP };

export const JANA: Session = { name: "Jana Beispiel", tenant_name: BIKE_SHOP };
export const TOM: Session = { name: "Tom Muster", tenant_name: BOOK_SHOP };

/** The only request of the second tenant. */
const IDA: RequestDetail = {
  ...CLARA,
  id: "ida",
  subject: "Bildband beschädigt",
  sender_name: "Ida Probe",
  reply: "Wir tauschen den Bildband um.",
};

interface Call {
  method: string;
  path: string;
  body: unknown;
}

/** An in-memory stand-in for the API behind fetch: two tenants, and the same version check. */
export class FakeApi {
  readonly calls: Call[] = [];
  /** The requests of the first tenant. */
  readonly requests: Map<string, RequestDetail>;
  session: Session | null = JANA;
  isDown = false;
  private readonly held = new Map<string, Promise<void>>();

  constructor(...requests: RequestDetail[]) {
    this.requests = new Map(requests.map((request) => [request.id, request]));
    vi.stubGlobal("fetch", (url: string, init: RequestInit) => this.fetch(url, init));
  }

  /** Somebody else saves a new text. */
  editElsewhere(id: string, reply: string) {
    const request = this.requests.get(id);
    if (request) this.requests.set(id, { ...request, reply, version: request.version + 1 });
  }

  /** Somebody else approves or rejects. */
  decideElsewhere(id: string, status: "approved" | "rejected") {
    const request = this.requests.get(id);
    if (request) this.requests.set(id, withStatus(request, status, "Kim Muster"));
  }

  /** The next answer for this path is worked out at once, but only arrives after `release()`. */
  hold(path: string): () => void {
    let release!: () => void;
    const released = new Promise<void>((resolve) => {
      release = resolve;
    });
    this.held.set(path, released);
    return release;
  }

  private async fetch(url: string, init: RequestInit): Promise<Response> {
    if (this.isDown) throw new TypeError("Failed to fetch");
    const path = url.replace("/api", "");
    const body: unknown = typeof init.body === "string" ? JSON.parse(init.body) : null;
    const method = init.method ?? "GET";
    if (method !== "GET") this.calls.push({ method, path, body });
    const [status, answer] = this.answer(method, path, body);
    const released = this.held.get(path);
    this.held.delete(path);
    await released;
    return Response.json(answer, { status });
  }

  private answer(method: string, path: string, body: unknown): [number, unknown] {
    if (path === "/session") {
      if (method === "POST") {
        const { name, access_code } = body as { name: string; access_code: string };
        const tenant = TENANTS[access_code];
        if (!tenant) return [401, { detail: "unknown_access_code" }];
        this.session = { name, tenant_name: tenant };
      }
      if (method === "DELETE") {
        this.session = null;
        return [200, null];
      }
      return this.session ? [200, this.session] : [401, { detail: "not_signed_in" }];
    }
    if (!this.session) return [401, { detail: "not_signed_in" }];
    const requests =
      this.session.tenant_name === BIKE_SHOP ? this.requests : new Map([[IDA.id, IDA]]);
    if (path.startsWith("/requests?status=")) {
      const status = path.split("=")[1];
      return [200, [...requests.values()].filter((request) => request.status === status)];
    }

    const [, , id = "", action] = path.split("/");
    if (id.includes("%")) return [422, { detail: [] }]; // not an id at all
    const request = requests.get(id);
    if (!request) return [404, { detail: "request_not_found" }];
    if (!action) return [200, request];

    const change = body as { version: number; draft?: Draft; status?: Status };
    if (change.version !== request.version) return [409, { detail: "version_outdated" }];
    const updated = change.status
      ? withStatus(request, change.status, this.session.name)
      : { ...request, ...change.draft, version: request.version + 1 };
    requests.set(id, updated);
    return [200, updated];
  }
}

function withStatus(request: RequestDetail, status: Status, actor: string): RequestDetail {
  return {
    ...request,
    status,
    version: request.version + 1,
    events: [
      ...request.events,
      {
        id: request.events.length + 1,
        action: status === "open" ? "reopened" : status,
        actor,
        details: {},
        created_at: "2026-12-22T10:00:00Z",
      },
    ],
  };
}
