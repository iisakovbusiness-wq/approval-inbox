import { useMutation } from "@tanstack/react-query";
import { type RequestDetail, documentUrl, setStatus } from "./api";
import { CheckIcon, DocumentIcon } from "./icons";
import { CATEGORY_LABELS, TEAM_LABELS, describeError, formatDate } from "./labels";
import { useShowChanged } from "./queries";
import type { Fields } from "./ReviewForm";

interface Props {
  request: RequestDetail;
  /** What the reviewer had typed, but not saved, when the decision fell. */
  unsaved: Fields | undefined;
  onDiscard: () => void;
}

/** A decided request is read-only. The release stands under the text like a signature. */
export function Decision({ request, unsaved, onDiscard }: Props) {
  const showChanged = useShowChanged();
  const reopen = useMutation({
    mutationFn: () => setStatus(request.id, request.version, "open"),
    onSuccess: showChanged,
  });
  const isApproved = request.status === "approved";
  const decided = request.events.findLast((event) => event.action === request.status);

  return (
    <div className="grid justify-items-start gap-5">
      {unsaved && (
        <div
          role="alert"
          className="grid w-full justify-items-start gap-3 rounded border border-muted bg-white p-4"
        >
          <p className="text-alarm">Ihre Eingaben wurden nicht gespeichert:</p>
          <Answer {...unsaved} />
          <button
            type="button"
            className="button border border-forest text-forest"
            onClick={onDiscard}
          >
            Verwerfen
          </button>
        </div>
      )}
      <Answer category={request.category} team={request.team} reply={request.reply} />
      <p
        className={`flex min-w-72 items-start gap-2 border-t-4 pt-3 ${isApproved ? "border-gold" : "border-alarm"}`}
      >
        {isApproved && <CheckIcon />}
        <span>
          <strong className="font-semibold">
            {isApproved ? "Freigegeben" : "Abgelehnt"} von {decided?.actor}
          </strong>
          <br />
          {decided && formatDate(decided.created_at)}
        </span>
      </p>
      {isApproved ? (
        <a className="button bg-forest text-paper" href={documentUrl(request.id)} download>
          <DocumentIcon />
          Word-Datei laden
        </a>
      ) : (
        <button
          type="button"
          className="button border border-forest text-forest"
          disabled={reopen.isPending}
          onClick={() => {
            reopen.mutate();
          }}
        >
          Wieder öffnen
        </button>
      )}
      {reopen.isError && (
        <p role="alert" className="text-alarm">
          {describeError(reopen.error)}
        </p>
      )}
    </div>
  );
}

function Answer({ category, team, reply }: Fields | Pick<RequestDetail, keyof Fields>) {
  return (
    <>
      {category && team && (
        <p>
          {CATEGORY_LABELS[category]}, zuständig: {TEAM_LABELS[team]}
        </p>
      )}
      <p className="font-letter text-lg leading-relaxed whitespace-pre-line">{reply}</p>
    </>
  );
}
