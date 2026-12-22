import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { type Session, type Status, signOut } from "./api";
import { TrayIcon } from "./icons";
import { STATUS_LABELS } from "./labels";
import { Notice } from "./Notice";
import { startOver } from "./queries";
import { RequestList } from "./RequestList";
import { RequestView } from "./RequestView";
import type { Edit } from "./ReviewForm";
import { routeTo, useRoute } from "./route";

export function Inbox({ session }: { session: Session }) {
  const { status, requestId } = useRoute();
  // Kept here, so that unsaved work survives a look at another request.
  const [edits, setEdits] = useState<Partial<Record<string, Edit>>>({});

  return (
    <div className="flex min-h-dvh flex-col lg:h-dvh">
      <Header session={session} />
      <div className="grid min-h-0 flex-1 lg:grid-cols-[24rem_1fr]">
        <section
          aria-label="Anfragen"
          className={`min-h-0 flex-col border-line lg:flex lg:border-r ${requestId ? "hidden" : "flex"}`}
        >
          <StatusTabs current={status} />
          <RequestList status={status} selectedId={requestId} />
        </section>
        <main className={`min-h-0 overflow-y-auto lg:block ${requestId ? "" : "hidden"}`}>
          {requestId ? (
            <RequestView
              key={requestId}
              id={requestId}
              listStatus={status}
              edit={edits[requestId]}
              onEdit={(edit) => {
                setEdits((previous) => ({ ...previous, [requestId]: edit }));
              }}
            />
          ) : (
            <Notice>Wählen Sie links eine Anfrage aus.</Notice>
          )}
        </main>
      </div>
    </div>
  );
}

function Header({ session }: { session: Session }) {
  const queryClient = useQueryClient();
  const leave = useMutation({
    mutationFn: signOut,
    onSuccess: () => startOver(queryClient),
  });

  return (
    <header className="flex flex-wrap items-center gap-x-6 bg-ink px-4 py-2 text-paper lg:px-6">
      <h1 className="flex items-center gap-3 text-lg font-semibold">
        <TrayIcon />
        Freigabe-Eingang
      </h1>
      <p className="order-last w-full lg:order-none lg:w-auto">{session.tenant_name}</p>
      <p className="ml-auto max-lg:hidden">{session.name}</p>
      <button
        type="button"
        className="button max-lg:ml-auto"
        onClick={() => {
          leave.mutate();
        }}
      >
        Abmelden
      </button>
    </header>
  );
}

function StatusTabs({ current }: { current: Status }) {
  return (
    <nav aria-label="Status" className="flex border-b border-line px-2">
      {(Object.keys(STATUS_LABELS) as Status[]).map((status) => (
        <a
          key={status}
          href={routeTo(status)}
          aria-current={status === current ? "page" : undefined}
          className="flex min-h-12 items-center border-b-2 border-transparent px-3 aria-[current]:border-forest aria-[current]:font-semibold"
        >
          {STATUS_LABELS[status]}
        </a>
      ))}
    </nav>
  );
}
