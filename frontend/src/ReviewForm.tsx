import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { SubmitEvent } from "react";
import { type Draft, type RequestDetail, type Status, saveDraft, setStatus } from "./api";
import { CheckIcon } from "./icons";
import { CATEGORY_LABELS, TEAM_LABELS, describeError } from "./labels";
import { requestQuery, useShowChanged } from "./queries";

type Fields = { [Field in keyof Draft]: Draft[Field] | "" };

/** Unsaved work and the version it started from. */
export interface Edit {
  version: number;
  fields: Fields;
}

interface Props {
  request: RequestDetail;
  edit: Edit | undefined;
  onEdit: (edit: Edit | undefined) => void;
}

export function ReviewForm({ request, edit, onEdit }: Props) {
  const queryClient = useQueryClient();
  const showChanged = useShowChanged();
  const version = edit?.version ?? request.version;
  const isOutdated = version !== request.version;
  const fields: Fields = edit?.fields ?? {
    category: request.category ?? "",
    team: request.team ?? "",
    reply: request.reply ?? "",
  };

  const review = useMutation({
    mutationFn: async (decision: Status | null) => {
      let seen = version;
      if (edit && decision !== "rejected") {
        // The required fields keep "" out, and the API checks again.
        const saved = await saveDraft(request.id, seen, fields as Draft);
        showChanged(saved);
        onEdit(undefined);
        seen = saved.version;
      }
      if (decision) {
        showChanged(await setStatus(request.id, seen, decision));
        onEdit(undefined);
      }
    },
    onError: () => queryClient.invalidateQueries({ queryKey: requestQuery(request.id).queryKey }),
  });

  function change(changed: Partial<Fields>) {
    onEdit({ version, fields: { ...fields, ...changed } });
  }

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const button = event.nativeEvent.submitter as HTMLButtonElement | null;
    review.mutate(button?.value === "approve" ? "approved" : null);
  }

  return (
    <form className="grid gap-4" onSubmit={submit}>
      <div className="grid gap-4 sm:grid-cols-2">
        <Choice
          label="Kategorie"
          options={CATEGORY_LABELS}
          value={fields.category}
          onChange={(category) => {
            change({ category });
          }}
        />
        <Choice
          label="Zuständig"
          options={TEAM_LABELS}
          value={fields.team}
          onChange={(team) => {
            change({ team });
          }}
        />
      </div>
      <label className="grid gap-1">
        Text
        <textarea
          className="field field-sizing-content min-h-56 px-4 py-3 font-letter text-lg leading-relaxed"
          maxLength={10_000}
          required
          value={fields.reply}
          onChange={(event) => {
            change({ reply: event.target.value });
          }}
        />
      </label>

      {isOutdated ? (
        <div role="alert" className="grid justify-items-start gap-3">
          <p className="text-alarm">
            Der Vorgang wurde inzwischen geändert. Ihre Eingaben sind noch nicht gespeichert.
          </p>
          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              className="button border border-forest text-forest"
              onClick={() => {
                review.reset();
                onEdit(undefined);
              }}
            >
              Neuen Stand übernehmen
            </button>
            <button
              type="button"
              className="button border border-forest text-forest"
              onClick={() => {
                review.reset();
                onEdit({ version: request.version, fields });
              }}
            >
              Meine Eingaben behalten
            </button>
          </div>
        </div>
      ) : (
        review.isError && (
          <p role="alert" className="text-alarm">
            {describeError(review.error)}
          </p>
        )
      )}

      <div className="flex flex-wrap gap-3">
        <button
          value="approve"
          className="button grow bg-gold text-ink sm:grow-0"
          disabled={review.isPending || isOutdated}
        >
          <CheckIcon />
          Freigeben
        </button>
        <button
          className="button grow border border-forest text-forest sm:grow-0"
          disabled={review.isPending || isOutdated || !edit}
        >
          Änderungen speichern
        </button>
        <button
          type="button"
          className="button grow text-alarm sm:grow-0"
          disabled={review.isPending || isOutdated}
          onClick={() => {
            review.mutate("rejected");
          }}
        >
          Ablehnen
        </button>
      </div>
    </form>
  );
}

interface ChoiceProps<Value extends string> {
  label: string;
  options: Record<Value, string>;
  value: Value | "";
  onChange: (value: Value) => void;
}

function Choice<Value extends string>({ label, options, value, onChange }: ChoiceProps<Value>) {
  return (
    <label className="grid gap-1">
      {label}
      <select
        className="field"
        required
        value={value}
        onChange={(event) => {
          onChange(event.target.value as Value);
        }}
      >
        <option value="" disabled>
          Bitte wählen
        </option>
        {(Object.entries(options) as [Value, string][]).map(([option, text]) => (
          <option key={option} value={option}>
            {text}
          </option>
        ))}
      </select>
    </label>
  );
}
