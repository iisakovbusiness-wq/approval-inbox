import { useMutation } from "@tanstack/react-query";
import { type RequestDetail, setStatus } from "./api";
import { CheckIcon } from "./icons";
import { CATEGORY_LABELS, TEAM_LABELS, describeError, formatDate } from "./labels";
import { useShowChanged } from "./queries";

/** A decided request is read-only. The release stands under the text like a signature. */
export function Decision({ request }: { request: RequestDetail }) {
  const showChanged = useShowChanged();
  const reopen = useMutation({
    mutationFn: () => setStatus(request.id, request.version, "open"),
    onSuccess: showChanged,
  });
  const isApproved = request.status === "approved";
  const decided = request.events.findLast((event) => event.action === request.status);

  return (
    <div className="grid justify-items-start gap-5">
      {request.category && request.team && (
        <p>
          {CATEGORY_LABELS[request.category]}, zuständig: {TEAM_LABELS[request.team]}
        </p>
      )}
      <p className="font-letter text-lg leading-relaxed whitespace-pre-line">{request.reply}</p>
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
      {!isApproved && (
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
