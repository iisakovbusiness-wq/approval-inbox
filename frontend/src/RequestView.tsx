import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { ApiError, type RequestDetail, type Status } from "./api";
import { Decision } from "./Decision";
import { BackIcon } from "./icons";
import { describeError, describeEvent, formatDate } from "./labels";
import { Notice } from "./Notice";
import { requestQuery } from "./queries";
import { type Edit, ReviewForm } from "./ReviewForm";
import { routeTo } from "./route";

interface Props {
  id: string;
  listStatus: Status;
  edit: Edit | undefined;
  onEdit: (edit: Edit | undefined) => void;
}

export function RequestView({ id, listStatus, edit, onEdit }: Props) {
  const request = useQuery(requestQuery(id));

  return (
    <>
      <a
        href={routeTo(listStatus)}
        className="flex min-h-12 items-center gap-2 border-b border-line px-4 font-semibold lg:hidden"
      >
        <BackIcon />
        Zur Liste
      </a>
      {request.data ? (
        <Content request={request.data} edit={edit} onEdit={onEdit} />
      ) : request.isPending ? (
        <Notice>Vorgang wird geladen …</Notice>
      ) : request.error instanceof ApiError && request.error.status < 500 ? (
        <Notice>{describeError(request.error)}</Notice>
      ) : (
        <Notice onRetry={() => void request.refetch()}>
          Der Vorgang konnte nicht geladen werden.
        </Notice>
      )}
    </>
  );
}

function Content({
  request,
  edit,
  onEdit,
}: { request: RequestDetail } & Pick<Props, "edit" | "onEdit">) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    heading.current?.focus();
  }, []);

  return (
    <article className="grid max-w-6xl gap-x-12 gap-y-8 p-4 lg:p-8 xl:grid-cols-2">
      <header className="xl:col-span-2">
        <h2
          ref={heading}
          tabIndex={-1}
          className="text-2xl font-semibold text-balance outline-none"
        >
          {request.subject}
        </h2>
        <p className="mt-2 text-muted">
          {request.sender_name}, {request.sender_email}
        </p>
      </header>

      <section aria-labelledby="inquiry">
        <h3 id="inquiry" className="mb-3 text-lg font-semibold">
          Anfrage
        </h3>
        <p className="font-letter text-lg leading-relaxed whitespace-pre-line">{request.body}</p>
      </section>

      <section aria-labelledby="reply">
        <h3 id="reply" className="mb-3 text-lg font-semibold">
          Antwort
        </h3>
        {request.status === "open" ? (
          <ReviewForm request={request} edit={edit} onEdit={onEdit} />
        ) : (
          <Decision
            request={request}
            unsaved={edit?.fields}
            onDiscard={() => {
              onEdit(undefined);
            }}
          />
        )}
      </section>

      <section aria-labelledby="trail" className="xl:col-span-2">
        <h3 id="trail" className="mb-3 text-lg font-semibold">
          Protokoll
        </h3>
        <ol className="grid gap-2">
          {request.events.map((event) => (
            <li key={event.id} className="grid gap-x-4 sm:grid-cols-[11rem_1fr]">
              <time dateTime={event.created_at} className="text-muted">
                {formatDate(event.created_at)}
              </time>
              <span>{describeEvent(event)}</span>
            </li>
          ))}
        </ol>
      </section>
    </article>
  );
}
