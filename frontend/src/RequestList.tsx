import { useQuery } from "@tanstack/react-query";
import type { KeyboardEvent } from "react";
import type { RequestSummary, Status } from "./api";
import { CATEGORY_LABELS, formatDate } from "./labels";
import { Notice } from "./Notice";
import { listQuery } from "./queries";
import { routeTo } from "./route";

const EMPTY: Record<Status, string> = {
  open: "Nichts offen. Neue Anfragen erscheinen hier von selbst.",
  approved: "Noch nichts freigegeben.",
  rejected: "Noch nichts abgelehnt.",
};

interface Props {
  status: Status;
  selectedId: string | null;
}

export function RequestList({ status, selectedId }: Props) {
  const list = useQuery(listQuery(status));

  if (list.isPending) return <Notice>Anfragen werden geladen …</Notice>;
  if (!list.data) {
    return (
      <Notice onRetry={() => void list.refetch()}>
        Die Anfragen konnten nicht geladen werden.
      </Notice>
    );
  }

  return (
    <>
      {list.isError && (
        <p role="alert" className="border-b border-line px-5 py-3 text-alarm">
          Die Liste konnte nicht aktualisiert werden.
        </p>
      )}
      {list.data.length === 0 ? (
        <Notice>{EMPTY[status]}</Notice>
      ) : (
        <Links requests={list.data} status={status} selectedId={selectedId} />
      )}
    </>
  );
}

function Links({ requests, status, selectedId }: Props & { requests: RequestSummary[] }) {
  return (
    <ul className="min-h-0 divide-y divide-line overflow-y-auto" onKeyDown={moveFocus}>
      {requests.map((request) => (
        <li key={request.id}>
          <a
            href={routeTo(status, request.id)}
            aria-current={request.id === selectedId ? "true" : undefined}
            className="group grid grid-cols-1 gap-1 px-5 py-4 -outline-offset-2 hover:bg-line/40 aria-[current]:bg-forest aria-[current]:text-paper aria-[current]:outline-gold"
          >
            <span className="flex items-baseline justify-between gap-3">
              <span className="truncate font-semibold">{request.sender_name}</span>
              <time
                dateTime={request.received_at}
                className="shrink-0 text-sm text-muted group-aria-[current]:text-paper"
              >
                {formatDate(request.received_at)}
              </time>
            </span>
            <span>{request.subject}</span>
            <span className="text-sm text-muted group-aria-[current]:text-paper">
              {request.category ? CATEGORY_LABELS[request.category] : "Noch ohne Vorschlag"}
            </span>
          </a>
        </li>
      ))}
    </ul>
  );
}

function moveFocus(event: KeyboardEvent<HTMLUListElement>) {
  const step = event.key === "ArrowDown" ? 1 : event.key === "ArrowUp" ? -1 : 0;
  if (step === 0) return;
  event.preventDefault();
  const links = [...event.currentTarget.querySelectorAll("a")];
  links[links.findIndex((link) => link === document.activeElement) + step]?.focus();
}
