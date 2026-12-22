import { ApiError, type AuditEvent, type Category, type Status, type Team } from "./api";

export const STATUS_LABELS: Record<Status, string> = {
  open: "Offen",
  approved: "Freigegeben",
  rejected: "Abgelehnt",
};

export const CATEGORY_LABELS: Record<Category, string> = {
  appointment: "Termin",
  complaint: "Reklamation",
  invoice: "Rechnung",
  offer: "Angebot",
  other: "Sonstiges",
};

export const TEAM_LABELS: Record<Team, string> = {
  accounting: "Buchhaltung",
  office: "Büro",
  sales: "Vertrieb",
  service: "Kundendienst",
};

const FIELD_LABELS: Record<string, string> = {
  category: "Kategorie",
  team: "Zuständigkeit",
  reply: "Antwort",
};

const FALLBACK_LABELS: Record<string, string> = {
  timeout: "das Sprachmodell hat nicht rechtzeitig geantwortet",
  http_error: "das Sprachmodell war nicht erreichbar",
  invalid_answer: "die Antwort des Sprachmodells war nicht brauchbar",
};

const ERROR_LABELS: Record<string, string> = {
  version_outdated: "Der Vorgang wurde inzwischen geändert.",
  not_open: "Der Vorgang wurde inzwischen entschieden.",
  transition_not_allowed: "Der Vorgang wurde inzwischen entschieden.",
  draft_incomplete: "Kategorie, Zuständigkeit und Antwort müssen ausgefüllt sein.",
  request_not_found: "Diesen Vorgang gibt es nicht.",
  unknown_access_code: "Dieser Zugangscode ist nicht bekannt.",
};

export function describeError(error: Error): string {
  if (!(error instanceof ApiError)) return "Der Server ist nicht erreichbar.";
  if (error.status === 422) return "Bitte prüfen Sie Ihre Eingaben.";
  return ERROR_LABELS[error.code] ?? "Der Server hat die Anfrage nicht angenommen.";
}

export function describeEvent({ action, actor, details }: AuditEvent): string {
  switch (action) {
    case "received":
      return "Über die Schnittstelle eingegangen";
    case "suggested": {
      if (details.source === "model") return "Entwurf vom Sprachmodell";
      const reason = FALLBACK_LABELS[String(details.fallback_reason)];
      return `Entwurf nach festen Regeln${reason ? `, ${reason}` : ""}`;
    }
    case "edited": {
      const fields = Object.keys(details).map((field) => FIELD_LABELS[field] ?? field);
      return `${actor} hat geändert: ${fields.join(", ")}`;
    }
    case "approved":
      return `${actor} hat freigegeben`;
    case "rejected":
      return `${actor} hat abgelehnt`;
    case "reopened":
      return `${actor} hat wieder geöffnet`;
  }
}

const dateAndTime = new Intl.DateTimeFormat("de-DE", { dateStyle: "medium", timeStyle: "short" });

export function formatDate(iso: string): string {
  return dateAndTime.format(new Date(iso));
}
